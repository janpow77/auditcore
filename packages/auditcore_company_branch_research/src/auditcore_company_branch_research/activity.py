"""Eigene Tätigkeit auf Webseiten von Erwähnung, Vertrieb und Stellenanzeige trennen."""

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlsplit

from .clauses import own_activity
from .core import Branch, Evidence, _term_key, _words, assess
from .methods import NOT_PROVEN, Measure, Reference, measure, share

CLASSES = ("eigene_taetigkeit", "vertrieb", "stellenanzeige", "erwaehnung", "ohne_bezug")
# Nur eine gelesene Webseite erlaubt eine Aussage. Die anderen Zustände sind keine Null.
WEBSITE_STATES = {
    "keine_webseite_bekannt": "keine Webseite bekannt",
    "nicht_abrufbar": "Webseite nicht abrufbar",
    "gelesen": "Webseite gelesen",
}
READ_WITHOUT_RESULT = "gelesen, nichts gefunden"
_MIN_WORDS = 5
# Überlange Absätze sind meist zusammengezogene Seiten; der Rest wird gemeldet.
MAX_CHARS = 20_000
_SENTENCE = re.compile(r"(?<=[.!?])(?<!\bCo\.)\s+|\n+")
_JOB_PAGE = re.compile(r"karriere|stellenangebot|stellenanzeige|career|vacanc|(?:^|/)jobs?(?:/|$)")
_JOB = re.compile(
    r"\b(?:m w d|w m d|m f d|wir suchen|ihre aufgaben|ihr profil|bewerbung\w*|bewerben sie|"
    r"stellenanzeige|we are hiring|we are looking for|your profile|your responsibilities|"
    r"apply now)\b"
)
_TRADE = re.compile(
    r"\b(?:vertreib\w*|vertrieb\w*|grosshandel\w*|haendler\w*|fachhandel\w*|handelsvertret\w*|"
    r"onlineshop|sortiment|lieferprogramm|distribut\w*|resell\w*|wholesal\w*|online shop)\b"
)


@dataclass(frozen=True)
class Paragraph:
    """Ein gelesener Absatz einer Webseite mit seiner HTTPS-Adresse."""

    text: str
    url: str


@dataclass(frozen=True)
class Finding:
    """Einordnung eines Absatzes mit Fachwörtern und dem ausschlaggebenden Satz."""

    paragraph: Paragraph
    kind: str
    terms: tuple[str, ...] = ()
    sentence: str = ""
    # Satz über eigene Forschung oder Entwicklung, falls vorhanden.
    research: str = ""
    warnings: tuple[str, ...] = ()


def _is_job(paragraph: Paragraph, words: str) -> bool:
    path = urlsplit(paragraph.url).path.casefold()
    return bool(_JOB_PAGE.search(path) or _JOB.search(words))


def _own_sentences(text: str, terms: tuple[str, ...], names: tuple[str, ...]) -> tuple[str, str]:
    """Erster Satz über eigene Tätigkeit und erster über eigene Forschung oder Entwicklung."""
    keys = tuple(_term_key(term) for term in terms)
    own = ""
    for sentence in _SENTENCE.split(text):
        active, develops = own_activity(sentence, keys, names)
        if active:
            own = own or sentence.strip()
        if develops:
            return own, sentence.strip()
    return own, ""


def classify(paragraph: Paragraph, branch: Branch, own_names: tuple[str, ...] = ()) -> Finding:
    """Ordnet einen Absatz genau einer Gruppe zu. Ein Vorschlag nach festen Regeln.

    Mit ``own_names`` zählt auch „Die Muster GmbH entwickelt …“, andere Firmen nie.
    """
    text = paragraph.text[:MAX_CHARS]
    found = assess(branch, "webseite", [Evidence(paragraph.url, "Webseite", text)])
    if not found.matches:
        return Finding(paragraph, "ohne_bezug")
    words = _words(text)
    if _is_job(paragraph, words):
        return Finding(paragraph, "stellenanzeige", found.matches, warnings=found.warnings)
    own, research = _own_sentences(text, found.matches, own_names)
    other = "vertrieb" if _TRADE.search(words) else "erwaehnung"
    kind = "eigene_taetigkeit" if own else other
    return Finding(paragraph, kind, found.matches, own, research, found.warnings)


def read_paragraphs(
    paragraphs: Iterable[Paragraph], branch: Branch, own_names: Iterable[str] = ()
) -> tuple[Finding, ...]:
    """Ordnet alle Absätze ein. Gleiche Texte zählen einmal, Menüpunkte gar nicht."""
    if isinstance(own_names, str):
        raise TypeError("Eigene Namen als Liste übergeben.")
    names = tuple(sorted(set(own_names)))
    unique: dict[str, Paragraph] = {}
    for paragraph in sorted(paragraphs, key=lambda p: (p.url, p.text)):
        words = _words(paragraph.text)
        if words.count(" ") + 1 >= _MIN_WORDS:
            unique.setdefault(words, paragraph)
    return tuple(classify(paragraph, branch, names) for paragraph in unique.values())


def reference(finding: Finding, sentence: str) -> Reference:
    """Beleg mit höchstens 300 Zeichen des ausschlaggebenden Satzes."""
    note = f" (Ausschlussbegriff: {', '.join(finding.warnings)})" if finding.warnings else ""
    return Reference(finding.paragraph.url, ", ".join(finding.terms) + note, sentence[:300])


def _shortened(found: Iterable[Finding]) -> str:
    count = sum(len(finding.paragraph.text) > MAX_CHARS for finding in found)
    return f"{count} Absätze nur bis {MAX_CHARS} Zeichen gelesen" if count else ""


def website_note(website: str, found: tuple[Finding, ...]) -> str:
    """Grund für einen fehlenden Wert oder leer, wenn gelesene Absätze vorliegen."""
    if website not in WEBSITE_STATES or (website != "gelesen" and found):
        raise ValueError("Zustand der Webseite passt nicht zu den Absätzen.")
    if website != "gelesen":
        return WEBSITE_STATES[website]
    return "" if found else "Webseite ohne auswertbaren Text"


def activity_intensity(
    paragraphs: Iterable[Paragraph],
    branch: Branch,
    *,
    website: str = "gelesen",
    own_names: Iterable[str] = (),
) -> Measure:
    """Anteil der gelesenen Absätze, die eine eigene Tätigkeit im Fachgebiet beschreiben.

    ``website`` nennt den Zustand aus WEBSITE_STATES. Ohne gelesene Seite bleibt der Wert
    offen. ``own_names`` sind die Namen der Einrichtung, etwa Candidate.names.
    """
    key = "taetigkeitsintensitaet"
    found = read_paragraphs(paragraphs, branch, own_names)
    if note := website_note(website, found):
        open_parts = [(name, None) for name in (*CLASSES, "gelesene_seiten")]
        return measure(key, None, parts=open_parts, notes=[NOT_PROVEN, note])
    counts = Counter(finding.kind for finding in found)
    pages = len({finding.paragraph.url for finding in found})
    nothing = counts["ohne_bezug"] == len(found)
    return share(
        key,
        counts["eigene_taetigkeit"],
        len(found),
        evidence=[reference(f, f.sentence) for f in found if f.sentence],
        parts=[*((kind, counts[kind]) for kind in CLASSES), ("gelesene_seiten", pages)],
        notes=[READ_WITHOUT_RESULT if nothing else "", _shortened(found)],
    )
