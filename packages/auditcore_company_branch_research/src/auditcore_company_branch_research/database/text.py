"""Zeichen und Rechnernamen prüfen, bevor sie gespeichert oder verschickt werden."""

import re
from collections.abc import Mapping
from dataclasses import fields, is_dataclass, replace
from ipaddress import ip_address
from typing import TypeVar
from unicodedata import normalize

_SURROGATE = re.compile("[\ud800-\udfff]")
_LABEL = re.compile(r"[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?")
# Endet ein Name so, lesen Betriebssysteme ihn als IP-Adresse, etwa 127.1 oder 0x7f.1.
_NUMBER = re.compile(r"\d+|0x[0-9a-f]*")
_QUOTES = str.maketrans(dict.fromkeys('„“”‟«»"', "'"))
_SHOWN = 200
T = TypeVar("T")


def _clean(value: object) -> object:
    if isinstance(value, str):
        if not _SURROGATE.search(value):
            return value
        # Zusammengehörige Paare ergeben wieder ein Zeichen, einzelne Hälften das Ersatzzeichen.
        return value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    if isinstance(value, (list, tuple)):
        entries = [_clean(entry) for entry in value]
        if all(new is old for new, old in zip(entries, value, strict=True)):
            return value
        return entries if isinstance(value, list) else tuple(entries)
    if isinstance(value, Mapping):
        pairs = {_clean(key): _clean(entry) for key, entry in value.items()}
        same = all(key in value and pairs.get(key) is entry for key, entry in value.items())
        return value if same else pairs
    if is_dataclass(value) and not isinstance(value, type):
        old = {entry.name: getattr(value, entry.name) for entry in fields(value) if entry.init}
        new = {key: _clean(entry) for key, entry in old.items()}
        return value if all(new[key] is old[key] for key in old) else replace(value, **new)
    return value


def storable(value: T) -> T:
    """Ersetzt einzelne Ersatzzeichen (halbe Zeichenpaare), die kein UTF-8 kennt.

    Ohne solche Zeichen kommt dasselbe Objekt zurück; daran erkennt der Aufrufer eine Änderung.
    """
    cleaned = _clean(value)
    # Der Aufbau bleibt gleich, nur Texte ändern sich.
    return cleaned  # type: ignore[return-value]


def visible(text: str) -> str:
    """Text ohne Steuerzeichen und ohne unsichtbare Formatzeichen."""
    return text if text.isprintable() else "".join(char for char in text if char.isprintable())


def foreign(text: str) -> str:
    """Fremdtext für eine Meldung: einzeilig, begrenzt und als Hinweis des Betreibers erkennbar."""
    line = " ".join(visible(part) for part in text.split())
    # Anführungszeichen im Text könnten sein Ende vortäuschen.
    line = " ".join(line.translate(_QUOTES).split())
    if not line:
        return "Hinweis des Betreibers ohne lesbaren Text"
    shown = line if len(line) <= _SHOWN else line[: _SHOWN - 1].rstrip() + "…"
    return f"Hinweis des Betreibers: „{shown}“"


def _label(text: str) -> str:
    """Teil eines Rechnernamens in ASCII. ß bleibt ein eigenes Zeichen und wird nicht zu ss."""
    lower = normalize("NFC", text).lower()
    if "ß" not in lower:
        return lower.encode("idna").decode("ascii") if lower else ""
    if not all(char.isalnum() or char == "-" for char in lower):
        raise UnicodeError("unzulässiges Zeichen")
    return "xn--" + lower.encode("punycode").decode("ascii")


def host_name(host: str) -> str:
    """Rechnername oder IP-Adresse in einheitlicher Schreibweise; leer, wenn unzulässig."""
    try:
        # Eine Zone wie %eth0 gilt nur auf einem einzelnen Rechner.
        return "" if "%" in host else str(ip_address(host))
    except ValueError:
        pass
    try:
        labels = [_label(part) for part in re.split("[.\u3002\uff0e\uff61]", host)]
    except UnicodeError:
        return ""
    if len(labels) > 1 and not labels[-1]:
        labels.pop()
    name = ".".join(labels)
    if len(name) > 253 or not all(map(_LABEL.fullmatch, labels)) or _NUMBER.fullmatch(labels[-1]):
        return ""
    return name
