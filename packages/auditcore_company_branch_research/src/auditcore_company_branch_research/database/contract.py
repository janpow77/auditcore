"""Prüft Nachrichten gegen den Vertrag in data/company_database_contract.json.

Der Vertrag ist ein JSON-Schema. Geprüft wird die dort verwendete Teilmenge der Regeln,
damit der Baustein ohne Zusatzpaket auskommt.
"""

import json
import re
from collections.abc import Mapping
from datetime import datetime
from functools import lru_cache
from importlib.resources import files

_Schema = Mapping[str, object]
_TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "boolean": (bool,),
    "array": (list,),
    "object": (dict,),
    "null": (type(None),),
}


class ContractError(ValueError):
    """Eine Nachricht entspricht nicht dem Vertrag. Der Text nennt nur Stelle und Regel."""


@lru_cache(maxsize=1)
def interface_contract() -> dict[str, object]:
    """Vertrag als JSON-Schema, auch zur Weitergabe an den Betreiber der Datenbank."""
    path = files("auditcore_company_branch_research").joinpath("data")
    text = path.joinpath("company_database_contract.json").read_text(encoding="utf-8")
    return _mapping(json.loads(text))


def _mapping(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise TypeError("Der Vertrag ist beschädigt.")
    return value


def _definition(reference: str) -> _Schema:
    return _mapping(_mapping(interface_contract()["$defs"])[reference.removeprefix("#/$defs/")])


@lru_cache(maxsize=64)
def _pattern(text: str) -> re.Pattern[str]:
    return re.compile(text)


def _number(schema: _Schema, key: str) -> int | None:
    value = schema.get(key)
    return value if isinstance(value, int) else None


def _within(size: int, schema: _Schema, low: str, high: str, where: str) -> None:
    minimum, maximum = _number(schema, low), _number(schema, high)
    if minimum is not None and size < minimum or maximum is not None and size > maximum:
        raise ContractError(f"{where}: außerhalb der erlaubten Grenzen")


def _check_type(value: object, schema: _Schema, where: str) -> None:
    kind = schema.get("type")
    # In Python ist bool eine Unterart von int, im Vertrag nicht.
    if kind and type(value) not in _TYPES[str(kind)]:
        raise ContractError(f"{where}: {kind} erwartet")


def _check_text(value: str, schema: _Schema, where: str) -> None:
    _within(len(value), schema, "minLength", "maxLength", where)
    pattern = schema.get("pattern")
    # fullmatch, weil $ in Python auch vor einem Zeilenumbruch am Ende passt.
    if isinstance(pattern, str) and not _pattern(pattern).fullmatch(value):
        raise ContractError(f"{where}: unzulässige Schreibweise")
    if "format" in schema:
        # Nur date und date-time kommen im Vertrag vor.
        try:
            datetime.fromisoformat(value)
        except ValueError:
            raise ContractError(f"{where}: kein gültiges Datum") from None


def _check_items(value: list[object], schema: _Schema, where: str) -> None:
    _within(len(value), schema, "minItems", "maxItems", where)
    for position, entry in enumerate(value):
        _check(entry, _mapping(schema["items"]), f"{where}[{position}]")


def _check_object(value: dict[str, object], schema: _Schema, where: str) -> None:
    properties = _mapping(schema["properties"])
    required = schema["required"]
    missing = [key for key in required if key not in value] if isinstance(required, list) else []
    if missing:
        raise ContractError(f"{where}: {', '.join(missing)} fehlt")
    if schema.get("additionalProperties") is False and value.keys() - properties.keys():
        raise ContractError(f"{where}: unbekannte Angabe")
    # In der Reihenfolge des Vertrags, damit die Meldung immer denselben Verstoß nennt.
    for key in (name for name in properties if name in value):
        _check(value[key], _mapping(properties[key]), f"{where}.{key}")


def _check_choice(value: object, schema: _Schema, where: str) -> None:
    choices = schema.get("enum")
    if isinstance(choices, list) and value not in choices:
        raise ContractError(f"{where}: unbekannter Wert")
    if "const" in schema and value != schema["const"]:
        raise ContractError(f"{where}: unerwarteter Wert")


def _check_any(value: object, schema: _Schema, where: str) -> None:
    """Alle Alternativen des Vertrags sind „Wert oder leer“; None ist damit erlaubt."""
    options = schema["anyOf"]
    if value is not None and isinstance(options, list):
        _check(value, _mapping(options[0]), where)


def _check(value: object, schema: _Schema, where: str) -> None:
    if "anyOf" in schema:
        _check_any(value, schema, where)
        return
    if "$ref" in schema:
        _check(value, _definition(str(schema["$ref"])), where)
        return
    _check_type(value, schema, where)
    _check_choice(value, schema, where)
    if isinstance(value, str):
        _check_text(value, schema, where)
    elif isinstance(value, list) and "items" in schema:
        _check_items(value, schema, where)
    elif isinstance(value, dict) and "properties" in schema:
        _check_object(value, schema, where)
    elif type(value) is int:
        _within(value, schema, "minimum", "maximum", where)


def check(name: str, value: object) -> None:
    """Prüft einen Wert gegen eine Definition des Vertrags oder wirft ContractError."""
    _check(value, _definition(name), name)


def endpoint(name: str) -> dict[str, object]:
    """Methode, Pfad und Definitionen eines Endpunkts."""
    return _mapping(_mapping(interface_contract()["x-endpunkte"])[name])


class Fields:
    """Liest geprüfte Angaben eines Objekts. Fehlende Texte sind leer."""

    def __init__(self, value: object) -> None:
        self._values = _mapping(value)

    def text(self, key: str) -> str:
        """Text oder leer."""
        value = self._values.get(key)
        return value if isinstance(value, str) else ""

    def optional(self, key: str) -> str | None:
        """Text oder None."""
        value = self._values.get(key)
        return value if isinstance(value, str) else None

    def number(self, key: str) -> int | None:
        """Ganze Zahl oder None."""
        value = self._values.get(key)
        return value if isinstance(value, int) else None

    def flag(self, key: str, default: bool = False) -> bool:
        """Ja oder nein."""
        value = self._values.get(key)
        return value if isinstance(value, bool) else default

    def entries(self, key: str) -> list[object]:
        """Liste oder leer."""
        value = self._values.get(key)
        return value if isinstance(value, list) else []

    def texts(self, key: str) -> tuple[str, ...]:
        """Liste von Texten."""
        return tuple(entry for entry in self.entries(key) if isinstance(entry, str))

    def child(self, key: str) -> "Fields | None":
        """Unterobjekt oder None."""
        value = self._values.get(key)
        return None if value is None else Fields(value)
