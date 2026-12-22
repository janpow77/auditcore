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


_CAPITAL = re.compile(r"\s+[A-ZÄÖÜ]")
# Reicht für jedes Fachwort und hält den Aufwand je Fundstelle klein.
_LOOK_AHEAD = 200


@lru_cache(maxsize=4096)
def _name_words(name: str) -> tuple[list[str], list[str]]:
    """Alle Wörter des Namens und die Wörter vor der Rechtsform."""
    words = re.findall(r"\w+", name)
    short = name_parts(name).spelling.split()
    head = words[: len(short)]
    return words, head if _words(" ".join(head)).split() == short else words


@lru_cache(maxsize=4096)
def _needed(name: str) -> tuple[str, ...]:
    return tuple(_words(" ".join(_name_words(name)[1])).split())


@lru_cache(maxsize=4096)
def _patterns(name: str) -> tuple[tuple[re.Pattern[str], str, bool], ...]:
    words, head = _name_words(name)
    choices = [_joined(words)] if len(words) > len(head) else []
    # „Natur“ oder „Labor“ allein kann alles meinen; ein Wort braucht seine Rechtsform.
    if len(head) > 1:
        choices.append(_joined(head))
    if not choices:
        return ()
    own = rf"(?:{'|'.join(choices)}){_MORE}"
    # Folgt ein großes Wort, gehört es zum Namen. Hinter dem Verb darf es ein Fachwort sein,
    # das prüft _subject, damit die Muster nicht von den Fachwörtern abhängen.
    closed = r"(?!(?-i:\s+[A-ZÄÖÜ]))"
    rules = (
        (rf"\b(von|durch|bei)\s+(?:der\s+|dem\s+)?{own}{closed}", r"\1 uns"),
        (rf"\bby\s+(?:the\s+)?{own}{closed}", "by us"),
        (rf"(^\W*|[,;:]\s*)(?:(?:die|der|das|the)\s+)?{own}{closed}", r"\1unser Unternehmen"),
        (rf"({_VERB})\s+(?:die\s+|der\s+|das\s+)?{own}", r"\1 unser Unternehmen"),
    )
    return tuple(
        (re.compile(pattern, re.IGNORECASE), text, _VERB in pattern) for pattern, text in rules
    )


def _subject(sentence: str, end: int, starts: tuple[str, ...]) -> bool:
    """Endet der Name hier? Dahinter steht kein großes Wort oder eines der Fachwörter."""
    rest = sentence[end : end + _LOOK_AHEAD]
    return not _CAPITAL.match(rest) or (" ".join(_words(rest).split()) + " ").startswith(starts)


def replace_own_names(sentence: str, names: tuple[str, ...], terms: tuple[str, ...]) -> str:
    """Ersetzt den eigenen Namen dort, wo er handelt. „Kunden der Muster GmbH“ bleibt stehen."""
    plain = _words(sentence)
    # Muster entstehen nur für Namen, deren Wörter im Satz stehen; das spart fast alle Fälle.
    present = (name for name in names if all(word in plain for word in _needed(name)))
    for name in sorted(present, key=lambda text: (-len(text), text)):
        for pattern, text, after_verb in _patterns(name):
            found = list(pattern.finditer(sentence))
            starts = tuple(f"{term} " for term in terms) if found and after_verb else ()
            for match in reversed(found):
                if not after_verb or _subject(sentence, match.end(), starts):
                    head, tail = sentence[: match.start()], sentence[match.end() :]
                    sentence = head + match.expand(text) + tail
    return sentence
