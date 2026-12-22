"""Namensschlüssel und Ähnlichkeitshinweise. Beides ersetzt keine Identitätsprüfung."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache

from .core import _words

_Row = Mapping[str, object]
_LIMITED = r"(?:mit )?beschr\w* haftung"
_FORM = re.compile(
    rf"\b(?:gemeinn(?:ue|u)tzige )?(?:gesellschaft {_LIMITED}|gesellschaft (?:mbh|m b h)|"
    r"kommanditgesellschaft auf aktien|gesellschaft b(?:ue|u)rgerlichen rechts|"
    rf"offene handelsgesellschaft|{_LIMITED}|haftungsbeschr\w*|unternehmergesellschaft|"
    r"aktiengesellschaft|kommanditgesellschaft|g ?gmbh|g m b h|m b h|gmbh|mbh|kgaa|ag|kg|se|gbr|"
    r"ug|ohg|ltd|limited|inc|llc|sarl|e k|e v|(?:ev|eg)$)\b"
)
# Ausgeschriebene und abgekürzte Rechtsformen sind dieselbe; der erste Treffer gilt.
_SHORT_FORMS = (
    ("ggmbh", re.compile(r"g ?gmbh|gemeinn\w* .*(?:mbh|m b h|haftung)")),
    ("kgaa", re.compile(r"kgaa|.*auf aktien")),
    ("gbr", re.compile(r"gbr|.*rechts")),
    ("ohg", re.compile(r"ohg|offene.*")),
    ("ug", re.compile(r"ug|unternehmergesellschaft|haftungsbeschr\w*")),
    ("gmbh", re.compile(r".*(?:gmbh|mbh|m b h)|.*haftung")),
    ("ag", re.compile(r"aktiengesellschaft")),
    ("kg", re.compile(r"kommanditgesellschaft")),
    ("ltd", re.compile(r"limited")),
)
_COMPANY = re.compile(r"(?: und)? co$")
_BREAK = re.compile(r"\s[-–—]\s|[,;]|\s/\s")
# „AG“ am Anfang eines Namensteils oder in Instituten ist eine Arbeitsgruppe.
_TEAM = re.compile(r"(^\s*|\s[-–—]\s+|[,;(]\s*)AG(?=\s+\w)", re.IGNORECASE)
_INSTITUTE = re.compile(
    r"institut|universit|hochschul|fachbereich|abteilung|zentrum|klinik", re.IGNORECASE
)
_TEAM_INSIDE = re.compile(r"\bAG(?=\s+(?!und\b|co\b)\w)", re.IGNORECASE)
_UNIT = re.compile(
    r" (?:abteilung|abt|gesch(?:ae|a)ftsbereich|niederlassung|zweigniederlassung|"
    r"betriebsst(?:ae|a)tte|standort|werk)\b"
)
# Allgemeine Wörter, die zwei Unternehmen nicht unterscheiden.
_GENERIC = re.compile(
    r"gesellschaft|deutsche[rs]?|hessische[rs]?|fur|und|der|die|das|the|of|institut|medizinische[s]?|diagnosti(?:k|cs)|"
    r"deutschland|germany|hessen|frankfurt|marburg|kassel|darmstadt|giessen|wiesbaden|biotech|"
    r"bio|pharma|products|services?|therapeutics|medical|labor|international|europe"
)
_RATIO = 0.88


@dataclass(frozen=True)
class NameParts:
    """Name in Vergleichsform und das, was dabei weggefallen ist."""

    key: str
    # Wie der Schlüssel, aber mit unterschiedenem ü, ue und u.
    spelling: str
    legal_form: str
    extra: str


def fold(words: str) -> str:
    """Vergleichsform, in der ü, ue und u gleich sind; „Bauer“ und „Baur“ bleiben verschieden."""
    return re.sub(r"(?<![aeoq])ue", "u", words).replace("ae", "a").replace("oe", "o")


def _short_form(form: str) -> str:
    return next((short for short, pattern in _SHORT_FORMS if pattern.fullmatch(form)), form)


def _without_teams(name: str) -> str:
    name = _TEAM.sub(r"\1Arbeitsgruppe", name)
    return _TEAM_INSIDE.sub("Arbeitsgruppe", name) if _INSTITUTE.search(name) else name


def _split(name: str) -> tuple[str, str]:
    """Trennt Zusätze nach der Rechtsform ab, nie eine weitere Rechtsform."""
    for match in _BREAK.finditer(name):
        head, tail = name[: match.start()], name[match.end() :]
        if _FORM.search(_words(head)) and not _FORM.search(_words(tail)):
            return head, tail.strip()
    return name, ""


@lru_cache(maxsize=65536)
def name_parts(name: str) -> NameParts:
    """Zerlegt einen Namen in Schlüssel, Rechtsform und abgetrennten Zusatz."""
    head, tail = _split(_without_teams(name))
    full = _words(head)
    forms = list(_FORM.finditer(full))
    unit = _UNIT.search(full, forms[-1].end()) if forms else None
    text = full[: unit.start()] if unit else full
    extra = " ".join(part for part in (full[unit.start() + 1 :] if unit else "", tail) if part)
    short = _COMPANY.sub("", " ".join(_FORM.sub(" ", text).split())) or full
    legal = dict.fromkeys(_short_form(match.group()) for match in forms)
    return NameParts(fold(short), short, " ".join(legal), extra)


def company_key(name: str) -> str:
    """Schlüssel ohne Rechtsform und Abteilungszusatz; ü, ue und u sind gleich.

    Unterschiedliche Rechtsformen fallen zusammen. Der Schlüssel ist deshalb nur ein
    Hinweis; die Originalnamen sind immer mitzuführen.
    """
    return name_parts(name).key


def entry_name(entry: str | _Row) -> str:
    """Name aus einem Bestandseintrag, der ein Text oder eine Tabellenzeile sein darf."""
    value = entry if isinstance(entry, str) else entry.get("Name")
    if not isinstance(value, str) or not _words(value):
        raise ValueError("Bestandseintrag ohne Name.")
    return value.strip()


def _lead(key: str) -> str:
    return next((w for w in key.split() if len(w) > 2 and not _GENERIC.fullmatch(w)), "")


def _similar(left: str, right: str) -> bool:
    if left == right or _lead(left) and _lead(left) == _lead(right):
        return True
    matcher = SequenceMatcher(None, left, right)
    return matcher.quick_ratio() >= _RATIO and matcher.ratio() >= _RATIO


def similar_names(name: str, inventory: Iterable[str | _Row]) -> tuple[str, ...]:
    """Ähnliche Bestandsnamen als Hinweis zur Sichtung, nie als Zusammenführung."""
    if isinstance(inventory, str):
        raise TypeError("Bestand als Liste übergeben.")
    key = company_key(name)
    names = {entry_name(entry) for entry in inventory}
    return tuple(sorted(n for n in names if _similar(key, company_key(n))))


_SHOWN = 3


def listed(values: Iterable[str]) -> str:
    """Höchstens drei Werte und die Zahl der übrigen."""
    found = sorted(set(values))
    more = f" und {len(found) - _SHOWN} weitere" if len(found) > _SHOWN else ""
    return ", ".join(found[:_SHOWN]) + more


def name_notes(names: Iterable[str]) -> list[str]:
    """Hinweise auf Rechtsformen, Schreibweisen und Zusätze, die der Schlüssel weglässt."""
    parts = [name_parts(name) for name in sorted(names)]
    notes = []
    if len({part.legal_form for part in parts}) > 1:
        notes.append("Abweichende Rechtsform")
    if len({part.spelling for part in parts}) > len({part.key for part in parts}):
        notes.append("Abweichende Schreibweise")
    extras = {part.extra for part in parts} - {""}
    if extras:
        notes.append("Zusätze zusammengefasst: " + listed(extras))
    return notes
