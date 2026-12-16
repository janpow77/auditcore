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


def _link(row: _Row) -> tuple[str, str, str, str, str]:
    values = [str(row.get(k, "")).strip() for k in ("Verbund", "Name", "Art", "Quelle")]
    link, name, kind, source = values
    if not link or not name or not source:
        raise ValueError("Verbund, Name und Quelle erforderlich.")
    if kind not in _KINDS:
        raise ValueError(f"Art muss eine von {sorted(_KINDS)} sein.")
    return link, name, kind, source, _region(str(row.get("NUTS", "")))


def network(
    links: Iterable[_Row], confirmed: Iterable[str], *, region: str
) -> list[NetworkCandidate]:
    """Findet Teilnehmer gemeinsamer Verbünde mit bestätigten Profilen in der Region.

    Jede Zeile ist eine Teilnahme (Verbund = Projekt, Patentfamilie oder Publikation).
    Bekannte Profile werden über den Namensschlüssel ausgeschlossen; Gleichnamige
    werden nicht zusammengeführt, wenn die Region abweicht.
    """
    area = _region(region)
    if not area:
        raise ValueError("Region erforderlich.")
    known = {name_key(n) for n in confirmed}
    groups: dict[str, list[tuple[str, str, str, str, str]]] = defaultdict(list)
    for i, row in enumerate(links, 1):
        try:
            item = _link(row)
        except ValueError as exc:
            raise ValueError(f"Zeile {i}: {exc}") from exc
        groups[item[0]].append(item)
    found: dict[tuple[str, str], dict[str, set[str]]] = {}
    for link, members in groups.items():
        partners = {m[1] for m in members if name_key(m[1]) in known}
        if not partners:
            continue
        for _, name, kind, source, nuts in members:
            if name_key(name) in known or not nuts.startswith(area):
                continue
            entry = found.setdefault((name_key(name), nuts), defaultdict(set))
            entry["name"].add(name)
            entry["partners"] |= partners
            entry["links"].add(link)
            entry["kinds"].add(kind)
            entry["sources"].add(source)
    result = [
        NetworkCandidate(
            sorted(e["name"])[0],
            nuts,
            *(tuple(sorted(e[k])) for k in ("partners", "links", "kinds", "sources")),
        )
        for (_, nuts), e in found.items()
    ]
    return sorted(result, key=lambda c: (-len(c.partners), -len(c.links), c.name))
