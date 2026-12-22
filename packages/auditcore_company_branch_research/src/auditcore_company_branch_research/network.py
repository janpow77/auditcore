"""Netzwerksuche: Partner bestätigter Profile aus Förder-, Patent- oder Publikationslisten."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .core import _FORM, _region, _words

_Row = Mapping[str, object]
_KINDS = frozenset({"foerderung", "patent", "publikation"})


def name_key(name: str) -> str:
    """Vergleichsschlüssel ohne Rechtsform; ersetzt keine Identitätsprüfung."""
    return " ".join(_FORM.sub(" ", _words(name)).split())


@dataclass(frozen=True)
class NetworkCandidate:
    """Ein Hinweis auf Zusammenarbeit, kein Branchennachweis."""

    name: str
    region: str
    partners: tuple[str, ...]
    links: tuple[str, ...]
    kinds: tuple[str, ...]
    sources: tuple[str, ...]

    organization_id: str = ""
    # Art, Quellsystem, Verbund-ID, Quelle des Kandidaten, Partner, Partnerquelle, Partner-ID
    evidence: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class _Member:
    name: str
    source: str
    region: str
    organization: str
    confirmed: bool


def _text(row: _Row, field: str) -> str:
    value = row.get(field)
    if type(value) not in (str, int) or not str(value).strip():
        raise ValueError(f"{field} erforderlich.")
    return str(value).strip()


def _link(row: _Row, known: set[str], ids: set[str]) -> tuple[tuple[str, str, str], _Member]:
    link = _text(row, "Verbund")
    name = _text(row, "Name")
    kind = _text(row, "Art")
    source = _text(row, "Quelle")
    system = _text(row, "Quellsystem") if "Quellsystem" in row else source
    if kind not in _KINDS:
        raise ValueError(f"Art muss eine von {sorted(_KINDS)} sein.")
    org = _text(row, "Organisations_ID") if row.get("Organisations_ID") not in (None, "") else ""
    if not name_key(name):
        raise ValueError("Name ohne unterscheidbare Wörter.")
    confirmed = org in ids if org else name_key(name) in known
    raw = row.get("NUTS")
    if not isinstance(raw, str) or "*" in raw or not raw.strip():
        raise ValueError("Konkrete NUTS-Kennung erforderlich.")
    nuts = _region(raw)
    return (kind, system, link), _Member(name, source, nuts, org, confirmed)


def _members(
    links: Iterable[_Row], known: set[str], ids: set[str]
) -> dict[tuple[str, str, str], list[_Member]]:
    groups: dict[tuple[str, str, str], list[_Member]] = defaultdict(list)
    for i, row in enumerate(links, 1):
        try:
            key, member = _link(row, known, ids)
        except ValueError as exc:
            raise ValueError(f"Zeile {i}: {exc}") from exc
        groups[key].append(member)
    return groups


def network(
    links: Iterable[_Row],
    confirmed: Iterable[str],
    *,
    region: str,
    confirmed_ids: Iterable[str] = (),
) -> list[NetworkCandidate]:
    """Teilnehmer gemeinsamer Verbünde mit bestätigten Profilen in der Region.

    Verbund-IDs gelten nur innerhalb einer Art und eines Quellsystems.
    Organisations_ID hat Vorrang vor Namensähnlichkeit. Nur bei fehlender
    ID wird der Name mit den bestätigten Namen verglichen.
    """
    area = _region(region)
    if not area:
        raise ValueError("Region erforderlich.")
    if isinstance(confirmed, str) or isinstance(confirmed_ids, str):
        raise TypeError("Bestätigte Namen und IDs als Listen übergeben.")
    known = {name_key(n) for n in confirmed}
    ids = {i.strip() for i in confirmed_ids}
    found: dict[tuple[str, str, str], set[tuple[str, ...]]] = defaultdict(set)
    names: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for (kind, system, link), members in _members(links, known, ids).items():
        partners = [m for m in members if m.confirmed]
        if not partners:
            continue
        for m in members:
            if m.confirmed or not m.region.startswith(area):
                continue
            key = (m.organization, "" if m.organization else name_key(m.name), m.region)
            names[key].add(m.name)
            for partner in partners:
                found[key].add(
                    (
                        kind,
                        system,
                        link,
                        m.source,
                        partner.name,
                        partner.source,
                        partner.organization,
                    )
                )
    result = [
        NetworkCandidate(
            min(names[key]),
            key[2],
            tuple(sorted({e[4] for e in rows})),
            tuple(sorted({e[2] for e in rows})),
            tuple(sorted({e[0] for e in rows})),
            tuple(sorted({e[3] for e in rows})),
            organization_id=key[0],
            evidence=tuple(sorted(rows)),
        )
        for key, rows in found.items()
    ]
    return sorted(
        result, key=lambda c: (-len(c.partners), -len(c.links), c.name, c.region, c.organization_id)
    )
