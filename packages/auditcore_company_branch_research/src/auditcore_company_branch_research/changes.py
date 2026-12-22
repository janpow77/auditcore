"""Veränderungssuche zwischen zwei Ständen derselben Erhebung."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

_Row = Mapping[str, object]


@dataclass(frozen=True)
class Change:
    """Unterschied je Profil; ``kind`` ist neu, entfallen oder geändert."""

    profile: str
    kind: str
    fields: tuple[tuple[str, object, object], ...] = ()


def _index(rows: Iterable[_Row], key: str, label: str) -> dict[str, _Row]:
    result: dict[str, _Row] = {}
    for row in rows:
        raw = row.get(key)
        if type(raw) not in (str, int):
            raise ValueError(f"{label}: {key} muss eine ID sein.")
        value = str(raw).strip()
        if not value:
            raise ValueError(f"{label}: Zeile ohne {key}.")
        if value in result:
            raise ValueError(f"{label}: {key} {value} doppelt.")
        result[value] = row
    return result


def _field_names(values: Iterable[str]) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise TypeError("Feldnamen als Liste übergeben.")
    names = tuple(dict.fromkeys(values))
    if any(not isinstance(n, str) or not n.strip() for n in names):
        raise ValueError("Leerer oder ungültiger Feldname.")
    return names


def compare(
    old: Iterable[_Row],
    new: Iterable[_Row],
    *,
    key: str,
    fields: Iterable[str],
) -> list[Change]:
    """Vergleicht zwei Stände über eine stabile ID.

    Nur die genannten ``fields`` werden verglichen, etwa Status, Impressum-Hash, Name, Ort,
    URL oder HTTP-Status. Fehlt ein Feld in einem Stand, gilt es als None, nicht als leer.
    Unveränderte Profile erscheinen nicht.
    """
    names = _field_names(fields)
    if not names:
        raise ValueError("Mindestens ein Vergleichsfeld erforderlich.")
    before, after = _index(old, key, "Alter Stand"), _index(new, key, "Neuer Stand")
    result = [Change(p, "entfallen") for p in sorted(before.keys() - after.keys())]
    result += [Change(p, "neu") for p in sorted(after.keys() - before.keys())]
    for profile in sorted(before.keys() & after.keys()):
        diff = tuple(
            (f, before[profile].get(f), after[profile].get(f))
            for f in names
            if before[profile].get(f) != after[profile].get(f)
        )
        if diff:
            result.append(Change(profile, "geändert", diff))
    return result


def recheck(changes: Iterable[Change], *, triggers: Iterable[str]) -> list[str]:
    """Profile, die erneut fachlich zu prüfen sind: neu oder Änderung in einem Auslösefeld."""
    watched = set(_field_names(triggers))
    return [
        c.profile
        for c in changes
        if c.kind == "neu" or (c.kind == "geändert" and any(f in watched for f, *_ in c.fields))
    ]
