"""Line rounding and separate totals using synthetic personnel codes."""

from decimal import Decimal

import pytest

from auditcore_compute.finance import personnel_costs


def test_round_per_line_then_sum_in_input_order() -> None:
    result = personnel_costs(["A", "B", "A"], ["0.5", 2, 0.5], ["0.01", 21, "0.01"])
    assert result.line_cents == (1, 4200, 1)
    assert result.person_cents == (2, 4200, 2)
    assert result.total_cents == 4202


def test_precision_and_correction() -> None:
    result = personnel_costs(["01", "1", "01"], [Decimal("1.5"), 0, -0.5], [12.345, 20, "0.01"])
    assert result.line_cents == (1852, 0, -1)
    assert result.person_cents == (1851, 0, 1851)


@pytest.mark.parametrize("bad", [None, True, "", " ", "12,3", float("nan"), "Inf", {}, "1e100000"])
def test_invalid_input(bad: object) -> None:
    with pytest.raises(ValueError):
        personnel_costs(["X"], [bad], [20])
    with pytest.raises(ValueError):
        personnel_costs(["X"], [2], [bad])


def test_identity_and_limits() -> None:
    for code in ["", " ", True, 1, None]:
        with pytest.raises(ValueError):
            personnel_costs([code], [1], [1])
    with pytest.raises(ValueError):
        personnel_costs(["X"], [1], [-1])
    with pytest.raises(ValueError):
        personnel_costs(["X"], [], [1])
    with pytest.raises(ValueError):
        personnel_costs(["X"], [10**9], [1000])
    assert personnel_costs([], [], []).line_cents == ()


def test_columns_and_decimal_text_limits() -> None:
    with pytest.raises(ValueError, match="columns"):
        personnel_costs("A", [1], [1])
    for text in ("1_000", "0" * 65, "1" * 29 + "e-28", "1e-29"):
        with pytest.raises(ValueError, match="hours in row 1"):
            personnel_costs(["A"], [text], [1])
    assert personnel_costs(["X" * 65], ["0" * 63 + "1"], [1]).total_cents == 100
