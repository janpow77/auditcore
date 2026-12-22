"""Branchenprofile und Offline-Adapter für vorhandene Tabellen."""

from collections.abc import Iterable, Mapping
from typing import TypeAlias
from urllib.parse import urlsplit

from .core import Branch, _code, _region
from .organisations import field_text, organisation

_Row: TypeAlias = Mapping[str, object]
_ADAPTERS = ("verzeichnis", "foerderung")


def _text(value: object, key: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} erfordert einen nicht leeren Text.")
    return value.strip()


def _strings(value: object, key: str) -> tuple[str, ...]:
    if not isinstance(value, (tuple, list)):
        raise TypeError(f"{key} muss eine Liste oder ein Tupel sein.")
    return tuple(_text(x, key) for x in value)


def _terms(raw: _Row) -> tuple[str, ...]:
    terms = list(_strings(raw.get("begriffe", []), "begriffe"))
    synonyms = raw.get("synonyme", {})
    if not isinstance(synonyms, dict):
        raise TypeError("synonyme erfordert ein Wörterbuch aus Begriffen und Listen.")
    for term, entries in synonyms.items():
        terms.append(_text(term, "synonyme"))
        terms.extend(_strings(entries, "synonyme"))
    return tuple(dict.fromkeys(terms))


def _codes(raw: _Row) -> tuple[str, ...]:
    positive = _strings(raw.get("wz_kern", []), "wz_kern") + _strings(
        raw.get("wz_rand", []), "wz_rand"
    )
    negative = _strings(raw.get("wz_ausschluss", []), "wz_ausschluss")
    if any(not _code(v) for v in negative):
        raise ValueError("Ungültiger Ausschlusscode.")
    if negative and not raw.get("wz_version"):
        raise ValueError("Ausschlusscodes erfordern eine WZ-Fassung.")
    return tuple(dict.fromkeys(positive))


def _rules(value: object) -> None:
    if not isinstance(value, dict) or not isinstance(value.get("zweitquelle"), bool):
        raise ValueError("regeln erfordert die boolesche Angabe zweitquelle.")
    for field in ("aufnahme", "umfeld"):
        _strings(value.get(field), field)


def load_profile(raw: _Row) -> Branch:
    """Erzeugt einen Suchfilter. Die Freigaberegeln bleiben fachliche Prüfvorgaben."""
    _text(raw.get("id"), "id")
    _text(raw.get("version"), "version")
    if "regeln" in raw:
        _rules(raw["regeln"])
    region = raw.get("region", "")
    version = raw.get("wz_version", "")
    if not isinstance(region, str) or not isinstance(version, str):
        raise TypeError("region und wz_version erfordern Text.")
    return Branch(
        terms=_terms(raw),
        exclusions=_strings(raw.get("negativbegriffe", []), "negativbegriffe"),
        region=region,
        version=version,
        codes=_codes(raw),
    )


def _source(value: object) -> str:
    source = _text(value, "Quelle")
    if "://" in source or ":" in source.split(" ", 1)[0].rstrip(":"):
        parsed = urlsplit(source)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
            raise ValueError(
                "Als Quellenlink ist eine HTTPS-Adresse ohne Zugangsdaten erforderlich."
            )
    return source


def _candidate(row: _Row, adapter: str, area: str, profile: _Row) -> dict[str, object] | None:
    region = _region(_text(field_text(row, "Ausführende_NUTS", "NUTS"), "NUTS"))
    if not region.startswith(area):
        return None
    body = organisation(row)
    return {
        "Name": _text(row.get("Name"), "Name"),
        "Quelle": _source(row.get("Quelle")),
        "NUTS": region,
        "Suchtext": row.get("Suchtext"),
        "Projekt": row.get("Projekt"),
        "Betragsart": row.get("Betragsart"),
        "Betrag": row.get("Betrag"),
        "Adapter": adapter,
        "Branche": _text(profile["id"], "id"),
        "Profilversion": _text(profile["version"], "version"),
        "Prüfstatus": "Offen",
        "Einrichtung": body.name,
        "Ort": body.place,
        "Einrichtungsart": body.kind,
        "Artregel": body.rule,
    }


def load_candidates(
    rows: Iterable[_Row], *, adapter: str, region: str, profile: _Row
) -> list[dict[str, object]]:
    """Importiert je Regionaltreffer eine offene Zeile ohne Textzwang oder Summierung."""
    if adapter not in _ADAPTERS:
        raise ValueError("Adapter muss verzeichnis oder foerderung sein.")
    branch = load_profile(profile)
    area = _region(region) or branch.region
    if not area:
        raise ValueError("Region fehlt im Aufruf und im Profil.")
    result = []
    for i, row in enumerate(rows, 1):
        try:
            candidate = _candidate(row, adapter, area, profile)
        except ValueError as exc:
            raise ValueError(f"Datensatz {i} im Adapter {adapter}. {exc}") from exc
        if candidate is not None:
            result.append(candidate)
    return result
