"""Ortsangaben vergleichen, ohne Frankfurt am Main und Frankfurt (Oder) zu vermischen."""

import re
from collections.abc import Iterable

from .core import _words
from .names import fold

_POSTCODE = re.compile(r"^\s*(?:[A-Z]{1,2}[- ])?\d{5}\s+", re.IGNORECASE)
# Ab dem Bindewort oder dem Flussnamen beginnt der Zusatz, frühestens nach dem ersten Wort.
_SUFFIX = re.compile(
    r"(?<=\w) (?:(?:am|an|im|in|a|i|v|vor|ob|bei) |(?=(?:main|oder|lahn|rhein|taunus|hessen)\b))"
)
_FILLER = frozenset({"der", "dem", "den", "d"})
_SHORT = {"m": "main", "o": "oder", "l": "lahn", "rh": "rhein", "ts": "taunus"}


def place_key(place: str) -> str:
    """Grundname und Zusatz, getrennt durch „/“, etwa „frankfurt/main“."""
    head, *tail = re.split(r"[(/,]", _POSTCODE.sub("", place), maxsplit=1)
    words = fold(_words(head))
    found = _SUFFIX.search(words)
    base = words[: found.start()] if found else words
    rest = (words[found.end() :] if found else "") + " " + fold(_words(" ".join(tail)))
    suffix = " ".join(_SHORT.get(word, word) for word in rest.split() if word not in _FILLER)
    return f"{base}/{suffix}" if base and suffix else base


def _covers(general: str, exact: str) -> bool:
    """Ist die erste Angabe eine ungenauere Fassung der zweiten?"""
    return general != exact and (not general or exact.startswith(f"{general}/"))


def compatible(left: str, right: str) -> bool:
    """Gleicher Ort oder eine der Angaben ist ungenauer als die andere."""
    return left == right or _covers(left, right) or _covers(right, left)


def distinct(places: Iterable[str]) -> set[str]:
    """Verschiedene Orte ohne die ungenaueren Fassungen derselben Angabe."""
    known = set(places)
    return {place for place in known if not any(_covers(place, other) for other in known)}


def resolve(place: str, known: Iterable[str]) -> str:
    """Ergänzt eine ungenaue Angabe, wenn nur ein genauer Ort in Frage kommt."""
    exact = distinct(other for other in known if _covers(place, other))
    return next(iter(exact)) if len(exact) == 1 else place
