"""Eigene Tätigkeit auf Webseiten von Erwähnung, Vertrieb und Stellenanzeige trennen."""

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlsplit

from .core import Branch, Evidence, _words, assess
from .methods import Measure, Reference, share

CLASSES = ("eigene_taetigkeit", "vertrieb", "stellenanzeige", "erwaehnung", "ohne_bezug")
_MIN_WORDS = 5
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_JOB_PAGE = re.compile(r"karriere|stellenangebot|stellenanzeige|career|vacanc|(?:^|/)jobs?(?:/|$)")
_JOB = re.compile(
    r"\b(?:m w d|w m d|m f d|wir suchen|ihre aufgaben|ihr profil|bewerbung\w*|bewerben sie|"
    r"stellenanzeige|we are hiring|we are looking for|your profile|your responsibilities|"
    r"apply now)\b"
)
_ACTOR = r"\b(?:wir|unsere?[mnrs]?|we|our|(?:das|unser) unternehmen|the company)\b"
_ENDING = r"(?:en|n|t|te|ten)\b"
_RESEARCH = (
    rf"\b(?:(?:er)?forsch|(?:weiter)?entwickel){_ENDING}|"
    r"\b(?:develop|research)(?:s|es|ed|ing)\b|\bdevelop\b"
)
_MAKING = (
    r"\b(?:produzier|fertig|zuecht|sequenzier|synthetisier|kultivier|fermentier|isolier|"
    rf"charakterisier|analysier){_ENDING}|\bherstell(?:en|t)\b|\bhergestellt\b|"
    r"\bstellen\b.*\bher\b|"
    r"\b(?:manufactur|produc|sequenc|synthesi[sz]|cultivat|characteri[sz]|analy[sz])"
    r"(?:e|es|ed|ing)\b"
)
# Hauptwörter zählen nur mit „unsere“ oder „eigene“ unmittelbar davor.
_NOUN = r"\b(?:unsere[mnrs]?|eigene[mnrs]?|our|our own|in house)(?: \w+){0,2} "
_RESEARCH_NOUN = rf"{_NOUN}(?:forschung|entwicklung|research|development)\b"
_MAKING_NOUN = rf"{_NOUN}(?:produktion|herstellung|fertigung|production|manufacturing)\b"


def _own_pattern(verbs: str, nouns: str) -> re.Pattern[str]:
    """„Wir entwickeln …“, „Seit 1990 entwickeln wir …“ oder „unsere eigene Forschung“."""
    return re.compile(
        rf"{_ACTOR}(?P<between>.*?)(?:{verbs})|(?:{verbs}) wir\b|\bwe research\b|{nouns}"
    )


_DEVELOPS = _own_pattern(_RESEARCH, _RESEARCH_NOUN)
_OWN = _own_pattern(f"{_RESEARCH}|{_MAKING}", f"{_RESEARCH_NOUN}|{_MAKING_NOUN}")
# Steht einer davon zwischen „wir“ oder „unsere“ und der Tätigkeit, handelt jemand anderes.
_OTHER = re.compile(
    r"\b(?:kund\w*|partner\w*|lieferant\w*|hersteller\w*|customers?|clients?|suppliers?|"
    r"manufacturers?)\b"
)
_NOT = re.compile(r"\b(?:nicht|kein\w*|weder|not|no|never)\b")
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
    develops: bool = False
    warnings: tuple[str, ...] = ()


def _found(branch: Branch, url: str, text: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    result = assess(branch, "webseite", [Evidence(url, "Webseite", text)])
    return result.matches, result.warnings


def _own(words: str) -> bool:
    """Handelt die Einrichtung selbst? Verneinung und fremde Handelnde schließen das aus."""
    match = _OWN.search(words)
    if match is None or _NOT.search(words):
        return False
    return not _OTHER.search(match["between"] or "")


def _is_job(paragraph: Paragraph, words: str) -> bool:
    path = urlsplit(paragraph.url).path.casefold()
    return bool(_JOB_PAGE.search(path) or _JOB.search(words))


def classify(paragraph: Paragraph, branch: Branch) -> Finding:
    """Ordnet einen Absatz genau einer Gruppe zu. Ein Vorschlag nach festen Regeln."""
    terms, warnings = _found(branch, paragraph.url, paragraph.text)
    if not terms:
        return Finding(paragraph, "ohne_bezug")
    words = _words(paragraph.text)
    if _is_job(paragraph, words):
        return Finding(paragraph, "stellenanzeige", terms, warnings=warnings)
    for raw in _SENTENCE.split(paragraph.text):
        sentence = _words(raw)
        if _own(sentence) and _found(branch, paragraph.url, raw)[0]:
            develops = bool(_DEVELOPS.search(sentence))
            return Finding(paragraph, "eigene_taetigkeit", terms, raw.strip(), develops, warnings)
    kind = "vertrieb" if _TRADE.search(words) else "erwaehnung"
    return Finding(paragraph, kind, terms, warnings=warnings)


def read_paragraphs(paragraphs: Iterable[Paragraph], branch: Branch) -> tuple[Finding, ...]:
    """Ordnet alle Absätze ein. Gleiche Texte zählen einmal, Menüpunkte gar nicht."""
    unique: dict[str, Paragraph] = {}
    for paragraph in sorted(paragraphs, key=lambda p: (p.url, p.text)):
        words = _words(paragraph.text)
        if words.count(" ") + 1 >= _MIN_WORDS:
            unique.setdefault(words, paragraph)
    return tuple(classify(paragraph, branch) for paragraph in unique.values())


def reference(finding: Finding) -> Reference:
    """Beleg mit höchstens 300 Zeichen des ausschlaggebenden Satzes."""
    note = f" (Ausschlussbegriff: {', '.join(finding.warnings)})" if finding.warnings else ""
    return Reference(finding.paragraph.url, ", ".join(finding.terms) + note, finding.sentence[:300])


def activity_intensity(paragraphs: Iterable[Paragraph], branch: Branch) -> Measure:
    """Anteil der gelesenen Absätze, die eine eigene Tätigkeit im Fachgebiet beschreiben."""
    found = read_paragraphs(paragraphs, branch)
    counts = Counter(finding.kind for finding in found)
    pages = len({finding.paragraph.url for finding in found})
    return share(
        "taetigkeitsintensitaet",
        counts["eigene_taetigkeit"],
        len(found),
        evidence=[reference(f) for f in found if f.kind == "eigene_taetigkeit"],
        parts=[*((kind, counts[kind]) for kind in CLASSES), ("gelesene_seiten", pages)],
    )
