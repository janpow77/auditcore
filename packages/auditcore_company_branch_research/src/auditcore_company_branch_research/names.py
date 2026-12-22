"""Namensschlüssel und Ähnlichkeitshinweise. Beides ersetzt keine Identitätsprüfung."""

import re
from collections.abc import Iterable, Mapping
from difflib import SequenceMatcher
from functools import lru_cache

from .core import _words
from .organisations import _key

_Row = Mapping[str, object]
# Alle Muster gelten für die Vergleichsform aus _key: ü, ue und u sind dort gleich.
_LIMITED = r"(?:mit )?(?:beschr\w*) haftung"
_FORM = re.compile(
    rf"\b(?:gemeinnutzige )?(?:gesellschaft {_LIMITED}|gesellschaft (?:mbh|m b h)|"
    r"kommanditgesellschaft auf aktien|gesellschaft burgerlichen rechts|"
    rf"offene handelsgesellschaft|{_LIMITED}|haftungsbeschrankt|unternehmergesellschaft|"
    r"aktiengesellschaft|kommanditgesellschaft|g ?gmbh|g m b h|m b h|gmbh|mbh|kgaa|ag|kg|se|gbr|"
    r"ug|ohg|ltd|limited|inc|llc|sarl|e k|e v|(?:ev|eg)$)\b"
)
_COMPANY = re.compile(r"(?: und)? co$")
_BREAK = re.compile(r"\s[-–—]\s|[,;(]|\s/\s")
_UNIT = re.compile(
    r" (?:abteilung|abt|geschaftsbereich|niederlassung|zweigniederlassung|betriebsstatte|"
    r"standort|werk)\b"
)
# Allgemeine Wörter, die zwei Unternehmen nicht unterscheiden.
_GENERIC = re.compile(
    r"gesellschaft|deutsche[rs]?|hessische[rs]?|fur|und|der|die|das|the|of|institut|medizinische[s]?|diagnosti(?:k|cs)|"
    r"deutschland|germany|hessen|frankfurt|marburg|kassel|darmstadt|giessen|wiesbaden|biotech|"
    r"bio|pharma|products|services?|therapeutics|medical|labor|international|europe"
)
_RATIO = 0.88


def _own_part(name: str) -> str:
    """Schneidet Zusätze nach der Rechtsform ab, nie eine weitere Rechtsform."""
    for match in _BREAK.finditer(name):
        head, tail = name[: match.start()], name[match.end() :]
        if _FORM.search(_key(head)) and not _FORM.search(_key(tail)):
            return head
    return name


@lru_cache(maxsize=65536)
def company_key(name: str) -> str:
    """Schlüssel ohne Rechtsform und Abteilungszusatz; ü, ue und u sind gleich.

    Unterschiedliche Rechtsformen fallen zusammen. Der Schlüssel ist deshalb nur ein
    Hinweis; die Originalnamen sind immer mitzuführen.
    """
    full = _key(_own_part(name))
    forms = list(_FORM.finditer(full))
    unit = _UNIT.search(full, forms[-1].end()) if forms else None
    text = full[: unit.start()] if unit else full
    short = " ".join(_FORM.sub(" ", text).split())
    return _COMPANY.sub("", short) or full


def legal_form(name: str) -> str:
    """Rechtsform in Vergleichsform, leer ohne erkennbare Angabe."""
    return " ".join(m.group() for m in _FORM.finditer(_key(_own_part(name))))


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
