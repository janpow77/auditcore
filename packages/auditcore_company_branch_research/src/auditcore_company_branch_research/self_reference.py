"""Eigenen Namen im Satz erkennen und durch eine feste Selbstbezeichnung ersetzen."""

import re
from functools import lru_cache

from .core import _words
from .names import name_parts

_SPELLINGS = (("ae", "ä"), ("oe", "ö"), ("ue", "ü"), ("ss", "ß"))
_MIN_LETTERS = 3
# Vor dem Namen als Satzgegenstand steht hier das Verb: „Seit 1990 entwickelt Muster …“.
_VERB = (
    r"\b(?:(?:er)?forscht|(?:weiter)?entwickelt|produziert|fertigt|züchtet|sequenziert|"
    r"synthetisiert|kultiviert|fermentiert|isoliert|charakterisiert|analysiert|stellt)"
)


def _token(word: str) -> str:
    text = re.escape(word.casefold())
    for plain, umlaut in _SPELLINGS:
        text = re.sub(f"{plain}|{umlaut}", f"(?:{plain}|{umlaut})", text)
    return text


def _joined(words: list[str]) -> str:
    return r"\W{1,3}".join(map(_token, words))


@lru_cache(maxsize=4096)
def _patterns(name: str, terms: tuple[str, ...]) -> tuple[tuple[re.Pattern[str], str], ...]:
    words = re.findall(r"\w+", name)
    short = name_parts(name).spelling.split()
    head = words[: len(short)] if _words(" ".join(words[: len(short)])).split() == short else words
    form = words[len(head) :]
    key = " ".join(short)
    choices = [rf"{_joined(words)}(?!\w|\s*&)"] if form else []
    # Ohne Rechtsform darf kein weiterer Namensteil folgen und der Name kein Fachwort sein.
    if len(key) >= _MIN_LETTERS and key not in terms:
        choices.append(rf"{_joined(head)}(?!\w|\s*&|-|(?-i:\s+[A-ZÄÖÜ]))")
    if not choices:
        return ()
    own = f"(?:{'|'.join(choices)})"
    rules = (
        (rf"\b(von|durch|bei)\s+(?:der\s+|dem\s+)?{own}", r"\1 uns"),
        (rf"\bby\s+(?:the\s+)?{own}", "by us"),
        (rf"(^\W*|[,;:]\s*)(?:(?:die|der|das|the)\s+)?{own}", r"\1unser Unternehmen"),
        (rf"({_VERB})\s+(?:die\s+|der\s+|das\s+)?{own}", r"\1 unser Unternehmen"),
    )
    return tuple((re.compile(pattern, re.IGNORECASE), text) for pattern, text in rules)


def replace_own_names(sentence: str, names: tuple[str, ...], terms: tuple[str, ...]) -> str:
    """Ersetzt den eigenen Namen dort, wo er handelt. „Kunden der Muster GmbH“ bleibt stehen."""
    for name in sorted(names, key=lambda text: (-len(text), text)):
        for pattern, text in _patterns(name, terms):
            sentence = pattern.sub(text, sentence)
    return sentence
