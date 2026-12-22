"""Eigenen Namen im Satz erkennen und durch eine feste Selbstbezeichnung ersetzen."""

import re
from functools import lru_cache

from .core import _words
from .names import name_parts

_SPELLINGS = (("ae", "ä"), ("oe", "ö"), ("ue", "ü"), ("ss", "ß"))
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


# Danach geht der Name weiter oder ein Zweiter handelt mit: „Muster und Beispiel“.
_MORE = (
    r"(?!\w|\s*[&+/(–-]|\s+(?:\d|(?:und|sowie|and|u|ggmbh|gmbh|mbh|ag|kg|se|ug|ohg|gbr|"
    r"ltd|inc|e|i)\b))"
)


@lru_cache(maxsize=4096)
def _patterns(name: str, terms: tuple[str, ...]) -> tuple[tuple[re.Pattern[str], str], ...]:
    words = re.findall(r"\w+", name)
    short = name_parts(name).spelling.split()
    head = words[: len(short)]
    if _words(" ".join(head)).split() != short:
        head = words
    choices = [_joined(words)] if len(words) > len(head) else []
    # „Natur“ oder „Labor“ allein kann alles meinen; ein Wort braucht seine Rechtsform.
    if len(head) > 1:
        choices.append(_joined(head))
    if not choices:
        return ()
    own = rf"(?:{'|'.join(choices)}){_MORE}"
    # Folgt ein großes Wort, gehört es zum Namen, außer hinter dem Verb als Fachwort.
    closed = r"(?!(?-i:\s+[A-ZÄÖÜ]))"
    subject = "|".join(_joined(term.split()) for term in terms)
    object_ = rf"(?:{closed}|(?=\s+(?:{subject})\b))" if subject else closed
    rules = (
        (rf"\b(von|durch|bei)\s+(?:der\s+|dem\s+)?{own}{closed}", r"\1 uns"),
        (rf"\bby\s+(?:the\s+)?{own}{closed}", "by us"),
        (rf"(^\W*|[,;:]\s*)(?:(?:die|der|das|the)\s+)?{own}{closed}", r"\1unser Unternehmen"),
        (rf"({_VERB})\s+(?:die\s+|der\s+|das\s+)?{own}{object_}", r"\1 unser Unternehmen"),
    )
    return tuple((re.compile(pattern, re.IGNORECASE), text) for pattern, text in rules)


def replace_own_names(sentence: str, names: tuple[str, ...], terms: tuple[str, ...]) -> str:
    """Ersetzt den eigenen Namen dort, wo er handelt. „Kunden der Muster GmbH“ bleibt stehen."""
    for name in sorted(names, key=lambda text: (-len(text), text)):
        for pattern, text in _patterns(name, terms):
            sentence = pattern.sub(text, sentence)
    return sentence
