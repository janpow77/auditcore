"""Hinweise, die der Baustein selbst in eine Antwort der Firmendatenbank einträgt."""

from collections.abc import Mapping

from .contract import ContractError, check

UNCLEAR = "weitergabe_ungeklaert"
# Eigene Codes; sie bleiben auch im gespeicherten Stand erhalten.
OWN = frozenset(("stand_gekuerzt", "webadresse_ungueltig", "weitergabe_unbekannt"))
SHORTENED = (
    "Aus diesem gespeicherten Stand sind Einträge entfernt, weil die Firmendatenbank sie oder "
    "ihre Belege nicht mehr ausgibt."
)
_FORBIDDEN = "Einträge fehlen, weil ihre Quelle die Weitergabe untersagt."
_UNKNOWN = "Unbekannte Angaben zur Weitergabe gelten als ungeklärt."
_WEBSITE = "Webadressen ohne gültige Schreibweise sind weggelassen."
# Diese Sätze stammen vom Baustein und stehen nicht als Hinweis des Betreibers da.
TEXTS = frozenset((SHORTENED, _FORBIDDEN, _UNKNOWN, _WEBSITE))
_SHARING = ("erlaubt", "mit_vermerk", "ungeklaert")
_LISTS = ("branchentrefferliste", "belegliste")
# So viele Hinweise erlaubt der Vertrag je Antwort.
_NOTES = 50


def with_note(
    page: Mapping[str, object], code: str, text: str, *, reduces: bool = True
) -> dict[str, object]:
    """Antwort mit einem weiteren Hinweis; derselbe steht nur einmal darin."""
    found = page.get("hinweise")
    if found is not None and not isinstance(found, list):
        return dict(page)
    entry = {"text": text, "mindert": reduces, "code": code}
    others = [other for other in found or [] if other != entry]
    return {**page, "hinweise": [entry, *others[: _NOTES - 1]]}


def _is_link(value: object) -> bool:
    try:
        check("link", value)
    except ContractError:
        return False
    return True


def entries_of(page: object) -> list[dict[str, object]]:
    """Einträge einer Antwort; eine einzelne Firma zählt als ein Eintrag."""
    data = page.get("daten") if isinstance(page, Mapping) else None
    listed = data if isinstance(data, list) else [data]
    return [entry for entry in listed if isinstance(entry, dict)]


def untold(page: object, definition: str) -> list[dict[str, object]]:
    """Einträge, die tidy wegen untersagter Weitergabe entfernt."""
    found = entries_of(page) if definition in _LISTS else []
    return [entry for entry in found if entry.get("weitergabe") == "untersagt"]


def tidy(page: Mapping[str, object], definition: str) -> dict[str, object]:
    """Lässt einzelne unbrauchbare Angaben weg, statt die ganze Antwort zu verwerfen.

    Einträge mit untersagter Weitergabe entfallen, bevor sie jemand sieht oder speichert.
    """
    data = page.get("daten")
    if definition not in _LISTS or not isinstance(data, list):
        return dict(page)
    kept: list[object] = []
    unknown = website = False
    for entry in data:
        if isinstance(entry, dict):
            sharing, address = entry.get("weitergabe"), entry.get("webadresse")
            if sharing == "untersagt":
                continue
            if isinstance(sharing, str) and sharing not in _SHARING:
                entry, unknown = {**entry, "weitergabe": "ungeklaert"}, True
            if address is not None and not _is_link(address):
                entry, website = {**entry, "webadresse": None}, True
        kept.append(entry)
    result = {**page, "daten": kept}
    if len(kept) < len(data):
        result = with_note(result, UNCLEAR, _FORBIDDEN)
    if unknown:
        result = with_note(result, "weitergabe_unbekannt", _UNKNOWN, reduces=False)
    if website:
        result = with_note(result, "webadresse_ungueltig", _WEBSITE, reduces=False)
    return result
