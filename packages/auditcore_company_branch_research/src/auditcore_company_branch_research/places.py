"""Ortsangaben vergleichen, ohne Frankfurt am Main und Frankfurt (Oder) zu vermischen."""

import re
from collections.abc import Iterable
from functools import lru_cache

from .core import _words
from .names import fold

_POSTCODE = re.compile(r"\b(?:[A-Z]{1,2}[- ])?\d{5}\b", re.IGNORECASE)
_PART = re.compile(r"([(/,])")
# Ab dem Bindewort oder dem Flussnamen beginnt der Zusatz, frühestens nach dem ersten Wort.
_SUFFIX = re.compile(
    r"(?<=\w) (?:(?:am|an|im|in|a|i|v|vor|ob|bei) |(?=(?:main|oder|lahn|rhein|taunus)\b))"
)
_FILLER = frozenset({"am", "an", "a", "der", "dem", "den", "d", "im", "in", "i", "v", "vor"})
_SHORT = {"m": "main", "o": "oder", "l": "lahn", "rh": "rhein", "ts": "taunus", "h": "hohe"}
_COUNTRIES = frozenset({"deutschland", "bundesrepublik deutschland", "germany", "brd", "de"})
_STATES = frozenset(
    fold(state)
    for state in (
        "baden wuerttemberg",
        "bayern",
        "berlin",
        "brandenburg",
        "bremen",
        "hamburg",
        "hessen",
        "hesse",
        "mecklenburg vorpommern",
        "niedersachsen",
        "nordrhein westfalen",
        "nrw",
        "rheinland pfalz",
        "saarland",
        "sachsen",
        "sachsen anhalt",
        "schleswig holstein",
        "thueringen",
    )
)


def _suffix(words: str) -> str:
    """Zusatz ohne Bindewörter; hinter einem Flussnamen folgt nur noch der Ortsteil."""
    found = [_SHORT.get(word, word) for word in words.split() if word not in _FILLER]
    return found[0] if found and found[0] in _SHORT.values() else " ".join(found)


def _suffixes(tail: list[str]) -> list[str]:
    """Zusätze nach Klammer, Komma oder Schrägstrich ohne Staat und ohne angehängtes Land.

    In Klammern gehört das Land zum Namen wie bei Neustadt (Hessen) und bleibt stehen.
    """
    pairs = zip(tail[::2], (fold(_words(text)) for text in tail[1::2]), strict=True)
    return [
        _suffix(words)
        for mark, words in pairs
        if words and words not in _COUNTRIES and (mark == "(" or words not in _STATES)
    ]


def _without_area(words: str) -> str:
    """„Kassel Hessen Deutschland“ ohne Land und Staat, „Berlin“ bleibt „Berlin“."""
    for area in (*sorted(_COUNTRIES), *sorted(_STATES, key=len, reverse=True)):
        words = words.removesuffix(f" {area}")
    return words


@lru_cache(maxsize=65536)
def place_key(place: str) -> str:
    """Grundname und Zusatz, getrennt durch „/“, etwa „frankfurt/main“.

    Nur der erste Zusatz zählt. Ein Ortsteil hinter dem Flussnamen ist derselbe Ort.
    """
    head, *tail = _PART.split(_POSTCODE.sub(" ", place))
    words = _without_area(fold(_words(head)))
    found = _SUFFIX.search(words)
    base = words[: found.start()] if found else words
    named = _suffix(words[found.end() :]).split()[:1] if found else []
    suffixes = [suffix for suffix in (*named, *_suffixes(tail)) if suffix]
    return f"{base}/{suffixes[0]}" if base and suffixes else base


def _covers(general: str, exact: str) -> bool:
    """Ist die erste Angabe eine ungenauere Fassung der zweiten?"""
    return general != exact and (not general or exact.startswith(f"{general}/"))


def compatible(left: str, right: str) -> bool:
    """Gleicher Ort oder eine der Angaben ist ungenauer als die andere."""
    return left == right or _covers(left, right) or _covers(right, left)


def distinct(places: Iterable[str]) -> set[str]:
    """Verschiedene Orte ohne die ungenaueren Fassungen derselben Angabe."""
    known = set(places)
    general = {place.partition("/")[0] for place in known if "/" in place}
    if len(known) > 1:
        general.add("")
    return known - general


def resolve(place: str, known: Iterable[str]) -> str:
    """Ergänzt eine ungenaue Angabe, wenn nur ein genauer Ort in Frage kommt."""
    if "/" in place:
        return place
    exact = distinct(other for other in known if _covers(place, other))
    return next(iter(exact)) if len(exact) == 1 else place
