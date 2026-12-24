"""Stellt die Antwort einer Suche aus mehreren Datenquellen zusammen."""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import replace

from ..names import name_parts
from ..places import has_town, place_key
from .model import Answer, CompanyHit, Limitation, Origin, Withheld


class Report:
    """Sammelt Treffer, Herkunft und Einschränkungen eines Suchlaufs."""

    def __init__(self) -> None:
        self.hits: list[CompanyHit] = []
        self.origins: dict[Origin, None] = {}
        self.limitations: dict[Limitation, None] = {}
        self.withheld: dict[Withheld, None] = {}

    def add(self, answer: Answer[tuple[CompanyHit, ...]]) -> None:
        self.origins.update(dict.fromkeys(answer.origins))
        self.limitations.update(dict.fromkeys(answer.limitations))
        self.withheld.update(dict.fromkeys(answer.withheld))
        self.hits = _merged(self.hits, answer.data)

    def note(self, code: str, text: str, *, reduces: bool = True) -> None:
        self.limitations[Limitation(code, text, reduces)] = None

    def answer(self, limit: int) -> Answer[tuple[CompanyHit, ...]]:
        if len(self.hits) > limit:
            self.note("treffer_begrenzt", f"{len(self.hits)} Treffer, Höchstzahl erreicht.")
        return Answer(
            tuple(self.hits[:limit]),
            tuple(self.origins),
            tuple(self.limitations),
            withheld=tuple(self.withheld),
        )


_Identity = tuple[str, str, frozenset[str]]


def _identity(hit: CompanyHit) -> _Identity | None:
    """Name, Rechtsform und Orte als Vergleichsform; ohne Ort bleibt ein Treffer für sich."""
    towns = frozenset(key for place in hit.places if has_town(key := place_key(place)))
    parts = name_parts(hit.name)
    return (parts.key, parts.legal_form, towns) if towns else None


def _combined(target: CompanyHit, own: CompanyHit) -> CompanyHit:
    return replace(
        target,
        keys=tuple(dict.fromkeys((*target.keys, *own.keys))),
        evidence=own.evidence,
        notes=(*target.notes, "Auch in eigenen Funden"),
    )


def _merged(shared: list[CompanyHit], own: Sequence[CompanyHit]) -> list[CompanyHit]:
    """Ein eigener Fund geht nur bei eindeutiger Entsprechung auf, sonst bleibt er getrennt."""
    positions: dict[_Identity | None, list[int]] = defaultdict(list)
    for position, hit in enumerate(shared):
        positions[_identity(hit)].append(position)
    counts = Counter(map(_identity, own))
    result = list(shared)
    for hit in own:
        same = _identity(hit)
        found = positions.get(same, []) if same and counts[same] == 1 else []
        if len(found) == 1:
            result[found[0]] = _combined(result[found[0]], hit)
        else:
            result.append(hit)
    return result
