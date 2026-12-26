"""Hourly cost checks using decimal hours and EUR per hour."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from ._intmath import MAX_ABS_CENTS


@dataclass(frozen=True)
class PersonnelCosts:
    """Line and person values in input order. Only line values are additive."""

    line_cents: tuple[int, ...]
    person_cents: tuple[int, ...]
    total_cents: int


def _ratio(value: object, field: str, row: int) -> tuple[int, int]:
    if isinstance(value, str) and ("_" in value or len(value) > 64):
        raise ValueError(f"Invalid {field} in row {row}")
    if isinstance(value, (str, Decimal, int, float)) and not isinstance(value, bool):
        try:
            number = Decimal(str(value))
        except (InvalidOperation, ValueError):
            pass
        else:
            if (
                number.is_finite()
                and (number.is_zero() or -28 <= number.adjusted() <= 12)
                and len(number.as_tuple().digits) <= 28
            ):
                return (0, 1) if number.is_zero() else number.as_integer_ratio()
    raise ValueError(f"Invalid {field} in row {row}")


def personnel_costs(
    codes: Iterable[object], hours: Iterable[object], rates: Iterable[object]
) -> PersonnelCosts:
    """Round each hours × rate product to cents, ties away from zero.

    Codes are opaque nonblank strings, compared exactly. Negative hours
    allow corrections. Rates must be nonnegative. No currency conversion,
    rate lookup or interpretation of eligibility takes place.
    """
    identities: list[str] = []
    lines: list[int] = []
    groups: dict[str, int] = {}
    if any(isinstance(column, (str, bytes)) for column in (codes, hours, rates)):
        raise ValueError("Expected three columns")
    for row, (code, duration, rate) in enumerate(zip(codes, hours, rates, strict=True), 1):
        if not isinstance(code, str) or not code.strip():
            raise ValueError(f"Invalid personnel code in row {row}")
        h, hd = _ratio(duration, "hours", row)
        r, rd = _ratio(rate, "rate", row)
        if r < 0:
            raise ValueError(f"Negative hourly rate in row {row}")
        # Python integers preserve the exact product even for fractional cents.
        denominator = hd * rd
        amount = (abs(h) * r * 200 + denominator) // (2 * denominator)
        if amount > MAX_ABS_CENTS:
            raise ValueError(f"Cost out of range in row {row}")
        cents = -amount if h < 0 else amount
        identities.append(code)
        lines.append(cents)
        groups[code] = groups.get(code, 0) + cents
    return PersonnelCosts(tuple(lines), tuple(groups[code] for code in identities), sum(lines))
