"""Lokaler Abgleich öffentlicher eCohesion-Beihilfemeldungen, ohne Betragsaggregation."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import date

from .core import _region
from .network import name_key
from .profiles import _source, _text

_Row = Mapping[str, object]


def _index(profiles: Iterable[_Row]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = defaultdict(set)
    for row in profiles:
        key = name_key(_text(row.get("Name"), "Name"))
        if key:
            result[key].add(_text(row.get("Profil"), "Profil"))
    return result


def _award(row: _Row, index: dict[str, set[str]], area: str) -> dict[str, str] | None:
    region = _region(_text(row.get("nuts_code"), "nuts_code"))
    if not region.startswith(area):
        return None
    name = _text(row.get("beneficiary_name"), "beneficiary_name")
    candidates = sorted(index.get(name_key(name), set()))
    return {
        "Name": name,
        "NUTS": region,
        "Quellsystem": _text(row.get("source_key"), "source_key"),
        "Meldung": _text(row.get("source_record_id"), "source_record_id"),
        "Quelle": _source(row.get("source_url")),
        "Gewährt": date.fromisoformat(_text(row.get("granting_date"), "granting_date")).isoformat(),
        "Beihilfeziel": str(row.get("aid_objective") or ""),
        "Maßnahme": str(row.get("aid_measure_title") or ""),
        "SA": str(row.get("sa_reference") or ""),
        "NACE_Quellwert": str(row.get("nace_code") or ""),
        "Profilhinweise": " | ".join(candidates),
        "Namensabgleich": "mehrdeutig"
        if len(candidates) > 1
        else ("Namenshinweis" if candidates else "kein Namenshinweis"),
        "Prüfstatus": "Offen",
    }


def state_aid_candidates(
    rows: Iterable[_Row], profiles: Iterable[_Row], *, region: str
) -> list[dict[str, str]]:
    """Verknüpft nach Namen. Keine automatische Freigabe oder Ableitung eines Sitzes."""
    area = _region(region)
    if not area:
        raise ValueError("NUTS-Präfix fehlt.")
    index = _index(profiles)
    result: dict[tuple[str, str], dict[str, str]] = {}
    for row in rows:
        item = _award(row, index, area)
        if item is None:
            continue
        key = item["Quellsystem"], item["Meldung"]
        if result.setdefault(key, item) != item:
            raise ValueError(f"Widersprüchliche Beihilfemeldung {key}")
    return list(result.values())
