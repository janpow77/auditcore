"""Trefferregeln eines Branchenprofils. Jeder Treffer ist ein Hinweis, keine Aufnahme."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .core import Branch, _term_key, _words
from .organisations import field_text
from .profiles import _strings, _text

_Row = Mapping[str, object]
STRENGTHS = ("stark", "mittel", "schwach")
# Projektziel und Fachklassifikation beschreiben den Verbund, nicht das einzelne Unternehmen.
KINDS = {
    "fachwort_name": "stark",
    "fachwort_titel": "stark",
    "foerderbereich": "mittel",
    "patentklasse": "mittel",
    "projektziel": "schwach",
    "fachklassifikation": "schwach",
    "wortstamm": "schwach",
    "namensbestandteil": "schwach",
    "verzeichniseintrag": "schwach",
}
# Diese Gründe liegen allein im Namen oder in einem Verzeichnis und belegen keine Tätigkeit.
NO_ACTIVITY_KINDS = frozenset({"fachwort_name", "namensbestandteil", "verzeichniseintrag"})
PLACE_DIRECTORY = "Ortsverzeichnis"
DIRECTORIES = {"eudamed_akteur": "EUDAMED-Akteur", "ortsverzeichnis": PLACE_DIRECTORY}
# Nur zum Sortieren: Schwache Gründe überholen zusammen keinen mittleren.
_POINTS = {"stark": 20, "mittel": 8, "schwach": 1}
_NAME_FIELDS = ("Name", "Ausführende_Stelle")
_TITLE_FIELDS = ("Projekt", "Suchtext")
_PATENT = re.compile(r"[A-HY][0-9]{2}(?:[A-Z](?:[0-9]{1,4}(?:/[0-9]{1,6})?)?)?")
_FUNDING = re.compile(r"[A-Z][A-Z0-9]{0,7}")


@dataclass(frozen=True)
class Hit:
    """Ein Treffergrund mit auslösendem Begriff und Stärke stark, mittel oder schwach."""

    kind: str
    term: str
    strength: str


@dataclass(frozen=True)
class Stem:
    """Wortteil in Vergleichsform; ``exceptions`` sind Wortteile, die nicht zählen."""

    text: str
    exceptions: tuple[str, ...] = ()

    def found(self, words: str) -> bool:
        """Sucht den Wortteil, nachdem die Ausnahmen entfernt sind."""
        if self.text not in words:
            return False
        for exception in self.exceptions:
            words = words.replace(exception, " ")
        return self.text in words


@dataclass(frozen=True)
class BranchRules:
    """Zusätzliche Regeln eines Profils. Leere Felder ergeben keine zusätzlichen Treffer."""

    stems: tuple[Stem, ...] = ()
    funding_codes: tuple[str, ...] = ()
    funding_exclusions: tuple[str, ...] = ()
    science_paths: tuple[str, ...] = ()
    patent_classes: tuple[str, ...] = ()
    name_parts: tuple[str, ...] = ()


def _part(value: object, key: str) -> str:
    word = _words(_text(value, key))
    if " " in word or len(word) < 4:
        raise ValueError(f"{key} erfordert einzelne Wortteile ab vier Zeichen.")
    return word


def _stem(value: object) -> Stem:
    if not isinstance(value, dict):
        return Stem(_part(value, "wortstaemme"))
    exceptions = _strings(value.get("ausnahmen", []), "ausnahmen")
    return Stem(
        _part(value.get("stamm"), "wortstaemme"),
        tuple(_part(entry, "ausnahmen") for entry in exceptions),
    )


def _patterns(raw: _Row, key: str, allowed: re.Pattern[str]) -> tuple[str, ...]:
    values = tuple(
        "".join(entry.split()).upper().removesuffix("*")
        for entry in _strings(raw.get(key, []), key)
    )
    if any(not allowed.fullmatch(value) for value in values):
        raise ValueError(f"{key} enthält eine ungültige Kennung.")
    return tuple(dict.fromkeys(values))


def _path(value: str) -> str:
    """Pfad mit Trennzeichen an beiden Enden, damit nur ganze Ebenen verglichen werden."""
    parts = [_words(part) for part in value.split("/")]
    return "/" + "".join(f"{part}/" for part in parts if part)


def load_rules(profile: _Row) -> BranchRules:
    """Liest die optionalen Trefferregeln eines Profils. Fehlende Felder bleiben leer."""
    stems = profile.get("wortstaemme", [])
    if not isinstance(stems, (tuple, list)):
        raise TypeError("wortstaemme muss eine Liste oder ein Tupel sein.")
    paths = tuple(_path(v) for v in _strings(profile.get("euroscivoc", []), "euroscivoc"))
    if "/" in paths:
        raise ValueError("euroscivoc enthält einen leeren Pfad.")
    parts = _strings(profile.get("namensbestandteile", []), "namensbestandteile")
    return BranchRules(
        stems=tuple(dict.fromkeys(_stem(value) for value in stems)),
        funding_codes=_patterns(profile, "lps_codes", _FUNDING),
        funding_exclusions=_patterns(profile, "lps_ausschluss", _FUNDING),
        science_paths=tuple(dict.fromkeys(paths)),
        patent_classes=_patterns(profile, "patentklassen", _PATENT),
        name_parts=tuple(dict.fromkeys(_part(v, "namensbestandteile") for v in parts)),
    )


def _items(value: object) -> list[str]:
    """Liste oder mit „|“ getrennter Text. Fehlwerte aus Tabellen ergeben keine Einträge."""
    raw = value.split("|") if isinstance(value, str) else value
    if not isinstance(raw, (tuple, list)):
        return []
    return [entry.strip() for entry in raw if isinstance(entry, str) and entry.strip()]


def _texts(row: _Row, fields: Iterable[str]) -> str:
    """Felder in Vergleichsform; der Trenner verhindert Wortfolgen über Feldgrenzen."""
    return " " + " | ".join(_words(field_text(row, field)) for field in fields) + " "


def _terms(branch: Branch, words: str) -> list[str]:
    return [term for term in branch.terms if f" {_term_key(term)} " in words]


def _rest(words: str, terms: Iterable[str]) -> str:
    """Text ohne die gefundenen Fachwörter; deren Wortteile sind kein zusätzlicher Grund."""
    for term in terms:
        words = words.replace(f" {_term_key(term)} ", "  ")
    return words


def _names(rules: BranchRules, branch: Branch, row: _Row) -> list[tuple[str, str]]:
    words = _texts(row, _NAME_FIELDS)
    terms = _terms(branch, words)
    rest = _rest(words, terms)
    parts = [part for part in rules.name_parts if part in rest]
    parts += [stem.text for stem in rules.stems if stem.found(rest)]
    return [("fachwort_name", term) for term in terms] + [
        ("namensbestandteil", part) for part in parts
    ]


def _titles(rules: BranchRules, branch: Branch, row: _Row) -> list[tuple[str, str]]:
    words = _texts(row, _TITLE_FIELDS)
    terms = _terms(branch, words)
    rest = _rest(words, terms)
    goal = _terms(branch, _texts(row, ("Projektziel",)))
    return (
        [("fachwort_titel", term) for term in terms]
        + [("projektziel", term) for term in goal]
        + [("wortstamm", stem.text) for stem in rules.stems if stem.found(rest)]
    )


def _funding(rules: BranchRules, row: _Row) -> list[tuple[str, str]]:
    code = field_text(row, "LPS_Code").upper()
    if not rules.funding_codes or not code.startswith(rules.funding_codes):
        return []
    if rules.funding_exclusions and code.startswith(rules.funding_exclusions):
        return []
    return [("foerderbereich", f"{code} {field_text(row, 'LPS_Text')}".strip())]


def _in_class(value: str, prefix: str) -> bool:
    """C12N1 umfasst C12N1/20, aber nicht C12N15."""
    rest = value[len(prefix) :]
    return value.startswith(prefix) and not (prefix[-1].isdigit() and rest[:1].isdigit())


def _classes(rules: BranchRules, row: _Row) -> list[tuple[str, str]]:
    patents = ["".join(v.split()).upper() for v in _items(row.get("Patentklassen"))]
    paths = [_path(v) for v in _items(row.get("Fachklassifikation"))]
    return [
        ("patentklasse", prefix)
        for prefix in rules.patent_classes
        if any(_in_class(value, prefix) for value in patents)
    ] + [
        ("fachklassifikation", rule.strip("/"))
        for rule in rules.science_paths
        if any(path.startswith(rule) for path in paths)
    ]


def _directory(row: _Row) -> list[tuple[str, str]]:
    name = field_text(row, "Verzeichnis")
    if name and name not in DIRECTORIES:
        raise ValueError("Verzeichnis muss eudamed_akteur oder ortsverzeichnis sein.")
    return [("verzeichniseintrag", DIRECTORIES[name])] if name else []


def match_row(rules: BranchRules, branch: Branch, row: _Row) -> tuple[Hit, ...]:
    """Alle Treffergründe einer Registerzeile, starke zuerst. Ohne Treffer ein leeres Tupel.

    Ausgewertet werden Name, Ausführende_Stelle, Projekt, Suchtext, Projektziel,
    Fachklassifikation, LPS_Code, LPS_Text, Patentklassen und
    Verzeichnis. Fehlende Felder sind zulässig.
    """
    found = [
        *_names(rules, branch, row),
        *_titles(rules, branch, row),
        *_funding(rules, row),
        *_classes(rules, row),
        *_directory(row),
    ]
    hits = [Hit(kind, term, KINDS[kind]) for kind, term in dict.fromkeys(found)]
    return tuple(sorted(hits, key=lambda hit: STRENGTHS.index(hit.strength)))


def contributions(hits: Iterable[Hit], evidence: int, sources: int) -> tuple[tuple[str, int], ...]:
    """Punkte je Trefferart sowie für weitere Belege und Quellen; dient nur der Sortierung.

    Kommt eine Art in mehreren Stärken vor, zählt die höchste.
    """
    found: dict[str, int] = {}
    for hit in hits:
        found[hit.kind] = max(found.get(hit.kind, 0), _POINTS[hit.strength])
    return (
        *((kind, found[kind]) for kind in KINDS if kind in found),
        ("weitere_belege", min(evidence - 1, 2)),
        ("mehrere_quellen", int(sources > 1)),
    )
