"""Erkennt Suchangaben in Texten, die den Rechner verlassen sollen."""

from collections.abc import Iterable, Iterator
from html import unescape
from urllib.parse import unquote

from ..core import _words
from ..names import fold

# So oft ineinander maskiert wird eine Angabe noch erkannt.
_ROUNDS = 5


def _readings(text: str) -> Iterator[str]:
    """Text ohne Prozentkodierung und HTML-Maskierung, gelesen als UTF-8 und als Latin-1."""
    for encoding in ("utf-8", "latin-1"):
        found = text
        for _ in range(_ROUNDS):
            found, before = unescape(unquote(found, encoding)), found
            if found == before:
                break
        yield found


def _forms(words: Iterable[str]) -> tuple[str, str]:
    """Wörter ohne Trennzeichen, einmal wie geschrieben und einmal mit ü, ue und u gleich."""
    joined = "".join(words)
    return joined, fold(joined)


class Terms:
    """Suchangaben, die in keiner übertragenen Angabe vorkommen dürfen."""

    def __init__(self, texts: Iterable[str]) -> None:
        self._words = {word for text in texts for word in _words(text).split()}
        self._forms = [(word, _forms([word])) for word in self._words]

    def plus(self, texts: Iterable[str]) -> "Terms":
        """Mit weiteren Angaben, etwa den Treffergründen einer Zeile."""
        added = {word for text in texts for word in _words(text).split()}
        return self if added <= self._words else Terms((*self._words, *added))

    def within(self, text: str) -> bool:
        """Im Zweifel ja. Ein bis zwei Zeichen zählen nur als eigenes Wort."""
        for reading in _readings(text):
            words = _words(reading).split()
            written, folded = _forms(words)
            for word, (plain, short) in self._forms:
                if word in words or len(word) > 2 and (plain in written or short in folded):
                    return True
        return False

    def within_host(self, host: str) -> bool:
        """Prüft einen Rechnernamen in lesbarer Form; die Länderendung zählt nicht."""
        labels = host.split(".")[:-1]
        return self.within(" ".join(map(_readable, labels)))


def _readable(label: str) -> str:
    if not label.startswith("xn--"):
        return label
    try:
        return label[4:].encode().decode("punycode")
    except UnicodeError:
        return label
