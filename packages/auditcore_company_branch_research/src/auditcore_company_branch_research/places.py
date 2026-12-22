"""Ortsangaben vergleichen: Grundname, Zusatz und Land sind getrennte Merkmale."""

import re
from collections import defaultdict
from collections.abc import Iterable
from functools import lru_cache
from itertools import pairwise

from .core import _words
from .names import fold

_POSTCODE = re.compile(r"\b(?:[A-Z]{1,2}[- ])?\d{5}\b", re.IGNORECASE)
_PART = re.compile(r"[(/,)]")
# Ab dem Bindewort oder dem Flussnamen beginnt der Zusatz, frühestens nach dem ersten Wort.
_SUFFIX = re.compile(
    r"(?<=\w) (?:(?:am|an|im|in|a|i|v|vor|ob|bei) |(?=(?:main|oder|lahn|rhein|taunus)\b))"
)
_FILLER = frozenset({"am", "an", "a", "der", "dem", "den", "d", "im", "in", "i", "v", "vor"})
_SHORT = {"m": "main", "o": "oder", "l": "lahn", "rh": "rhein", "ts": "taunus", "h": "hohe"}
_COUNTRIES = ("bundesrepublik deutschland", "deutschland", "germany", "brd", "de")
_STATES = {
    "baden wurttemberg": "baden wurttemberg",
    "bayern": "bayern",
    "bay": "bayern",
    "berlin": "berlin",
    "brandenburg": "brandenburg",
    "bremen": "bremen",
    "hamburg": "hamburg",
    "hessen": "hessen",
    "hesse": "hessen",
    "hess": "hessen",
    "mecklenburg vorpommern": "mecklenburg vorpommern",
    "niedersachsen": "niedersachsen",
    "nordrhein westfalen": "nordrhein westfalen",
    "nrw": "nordrhein westfalen",
    "rheinland pfalz": "rheinland pfalz",
    "saarland": "saarland",
    "sachsen": "sachsen",
    "sachsen anhalt": "sachsen anhalt",
    "schleswig holstein": "schleswig holstein",
    "thuringen": "thuringen",
}
# Diese Ländernamen sind allein stehend eine Stadt.
_CITIES = frozenset({"berlin", "brandenburg", "bremen", "hamburg"})
_TITLES = frozenset({"land", "bundesland", "freistaat", "freie", "und", "hansestadt", "stadt"})
_Place = tuple[str, str, str]


def _suffix(words: str) -> str:
    """Zusatz ohne Bindewörter; hinter einem Flussnamen folgt nur noch der Ortsteil."""
    found = [_SHORT.get(word, word) for word in words.split() if word not in _FILLER]
    return found[0] if found and found[0] in _SHORT.values() else " ".join(found)


def _strip_area(words: str) -> tuple[str, str]:
    """Trennt Staat und Land am Ende ab: „kassel hessen“ wird („kassel“, „hessen“)."""
    for country in _COUNTRIES:
        words = f" {words}".removesuffix(f" {country}").strip()
    if words in _CITIES:
        return words, ""
    for state in sorted(_STATES, key=len, reverse=True):
        if f" {words}".endswith(f" {state}"):
            rest = words.removesuffix(state).split()
            if _TITLES.issuperset(rest):
                # „Freie und Hansestadt Hamburg“ ist eine Stadt, „Land Hessen“ kein Ort.
                return (state, "") if state in _CITIES else ("", _STATES[state])
            while rest and rest[-1] in _FILLER:
                rest.pop()
            return " ".join(rest), _STATES[state]
    return words, ""


@lru_cache(maxsize=65536)
def place_key(place: str) -> str:
    """Schlüssel wie „frankfurt/main@hessen“ aus Grundname, erstem Zusatz und Land.

    Fehlendes bleibt weg, „Deutschland“ allein ist eine offene Ortsangabe. Ein Ortsteil
    hinter dem Flussnamen ist derselbe Ort.
    """
    head, *tail = _PART.split(_POSTCODE.sub(" ", place))
    base, state = _strip_area(fold(_words(head)))
    # „34117, Kassel“ oder „Germany, Kassel“: Der Ort steht erst im nächsten Teil.
    while tail and not base:
        base, area = _strip_area(fold(_words(tail.pop(0))))
        state = state or area
    found = _SUFFIX.search(base)
    suffix = ""
    if found:
        base, rest = base[: found.start()], base[found.end() :]
        suffix = next(iter(_suffix(rest).split()), "")
    for text in tail:
        words = fold(_words(text))
        rest, area = ("", _STATES[words]) if words in _STATES else _strip_area(words)
        suffix, state = suffix or _suffix(rest), state or area
    if not base:
        return f"@{state}" if state else ""
    if base == state:
        state = ""
    return base + (f"/{suffix}" if suffix else "") + (f"@{state}" if state else "")


@lru_cache(maxsize=65536)
def _parts(key: str) -> _Place:
    name, _, state = key.partition("@")
    base, _, suffix = name.partition("/")
    return base, suffix, state


def _within(general: str, exact: str) -> bool:
    """Widerspricht die erste Angabe der zweiten in nichts und nennt nichts darüber hinaus?"""
    base, suffix, state = _parts(general)
    other = _parts(exact)
    return (
        (not base or base == other[0])
        and (not suffix or suffix == other[1])
        and (not state or state == other[2])
    )


def compatible(left: str, right: str) -> bool:
    """Gleicher Ort oder eine Angabe ist die ungenauere Fassung der anderen.

    „Frankfurt am Main“ und „Frankfurt, Hessen“ sagen Verschiedenes und bleiben getrennt.
    """
    return _within(left, right) or _within(right, left)


def has_town(key: str) -> bool:
    """Nennt der Schlüssel einen Ort? „Hessen“ allein ist nur ein Land."""
    return bool(_parts(key)[0])


def best_gap(gaps: Iterable[int]) -> int:
    """Die genaueste Zuordnung zählt, ohne Angabe 0."""
    return min(gaps, key=lambda gap: (gap != 0, gap), default=0)


def _gap(stored: str, place: str) -> int:
    if stored == place:
        return 0
    if _within(place, stored):
        return -1
    return 1 if has_town(stored) else 2


def place_gap(stored: Iterable[str], places: Iterable[str]) -> int:
    """Vergleicht die am besten passende gespeicherte Angabe mit der heutigen.

    0 gleich genau, -1 heute ungenauer, 1 gespeichert ohne Zusatz oder Land, 2 ohne Ort.
    """
    now = list(places)
    return best_gap(_gap(old, new) for old in stored for new in now if compatible(new, old))


def gap_note(where: str, gap: int) -> list[str]:
    """Hinweis zu place_gap; ein fehlender gespeicherter Ort ist zu klären."""
    texts = {
        -1: f"Ort heute ungenauer als {where}",
        1: f"Ort {where} ungenauer als heute",
        2: f"Klären, Ort {where} offen",
    }
    return [texts[gap]] if gap else []


def place_text(key: str) -> str:
    """Lesbare Ortsangabe aus dem Schlüssel."""
    return ", ".join(filter(None, _parts(key))) or "Ort offen"


def _detail(key: str) -> tuple[int, str]:
    return sum(map(bool, _parts(key))), key


def one_place(places: Iterable[str]) -> bool:
    """Können alle Angaben denselben Ort meinen, jede genauer als die vorige?"""
    ordered = sorted(set(places), key=_detail)
    return all(_within(left, right) for left, right in pairwise(ordered))


def same_place(place: str, other: str, places: Iterable[str], others: Iterable[str]) -> bool:
    """Meinen Angaben zweier Läufe eindeutig denselben Ort?

    Von der ungenaueren Angabe aus darf in keinem der Läufe mehr als ein Ort in Frage kommen.
    """
    if not compatible(place, other):
        return False
    general = place if _within(place, other) else other
    return all(one_place(p for p in known if _within(general, p)) for known in (places, others))


def _with_state(known: set[str]) -> dict[str, str]:
    """Ergänzt das Land bei gleichem Grundnamen und Zusatz, wenn nur eines vorkommt."""
    states: dict[tuple[str, str], set[str]] = defaultdict(set)
    for base, suffix, state in map(_parts, known):
        if suffix and state:
            states[base, suffix].add(state)
    result = {}
    for key in known:
        base, suffix, state = _parts(key)
        found = states.get((base, suffix), set())
        result[key] = f"{key}@{next(iter(found))}" if len(found) == 1 and not state else key
    return result


def resolve(places: Iterable[str]) -> tuple[dict[str, str], set[str]]:
    """Ergänzt ungenaue Angaben und nennt jene, zu denen mehrere Orte passen.

    Eine mehrdeutige Angabe bleibt für sich und verbindet nie zwei Orte.
    """
    filled = _with_state(set(places))
    groups: dict[str, set[str]] = defaultdict(set)
    for key in filled.values():
        groups[_parts(key)[0]].add(key)
    near = {
        key: [other for other in _near(key, groups) if compatible(key, other)]
        for key in set(filled.values())
    }
    clear = {key for key, found in near.items() if one_place(found)}
    best = {
        key: max((o for o in found if o in clear), key=_detail) if key in clear else key
        for key, found in near.items()
    }
    return (
        {place: best[key] for place, key in filled.items()},
        {place for place, key in filled.items() if key not in clear},
    )


def _near(key: str, groups: dict[str, set[str]]) -> set[str]:
    """Angaben mit demselben oder ohne Grundnamen; ohne eigenen Grundnamen alle."""
    base = _parts(key)[0]
    return groups[base] | groups.get("", set()) if base else set().union(*groups.values())
