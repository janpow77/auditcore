"""Einrichtungsart je Treffer. Ein Vorschlag nach festen Regeln, keine Freigabe."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache

from .core import _words

RULE_VERSION = "1.1"
KINDS = ("unternehmen", "forschung", "hochschule", "behoerde", "verband", "klaerung")
_Row = Mapping[str, object]
# Einrichtungsarten der EU-Forschungsdatenbank CORDIS; OTH bleibt der Namensregel überlassen.
_CORDIS = {"PRC": "unternehmen", "REC": "forschung", "HES": "hochschule", "PUB": "behoerde"}
_PATTERNS = (
    ("verband", r"^(freunde|foerderverein|verein der freunde)\b"),
    (
        "behoerde",
        r"\b(bundesinstitut|bundesamt|bundesanstalt|\w*ministerium|regierungspraesidium|"
        r"landesamt|landesbetrieb|\w*landeslabor|robert koch institut|universitaetsstadt|"
        r"landeshauptstadt|magistrat|landkreis)\b|^(stadt|gemeinde)\b",
    ),
    ("hochschule", r"\b(\w*universit\w+|\w*hochschule\w*)\b"),
    (
        "forschung",
        r"\b(max planck|fraunhofer|leibniz institut|helmholtz\w*|senckenberg|"
        r"forschungsinstitut|forschungszentrum)\b",
    ),
    ("unternehmen", r"\b(gmbh|ggmbh|gag|mbh|kg|kgaa|se|ug|ohg|mit beschraenkter haftung)\b"),
    ("unternehmen", r"\b(aktiengesellschaft|kommanditgesellschaft)\b"),
    # „AG“ kann in Instituten auch Arbeitsgruppe heißen.
    ("unternehmen", r"^(?!.*\b(institut|abteilung|fachbereich|zentrum)\b).*\bag\b"),
    ("verband", r"\b(e v|ev|\w*verband|verein|\w*stiftung)\b"),
)
_KNOWN = {
    "Paul-Ehrlich-Institut": (
        "behoerde",
        (
            "Bundesinstitut für Impfstoffe und biomedizinische Arzneimittel",
            "Bundesamt für Sera und Impfstoffe",
        ),
    ),
    "Georg-Speyer-Haus": (
        "forschung",
        ("Chemotherapeutisches Forschungsinstitut Georg-Speyer-Haus",),
    ),
    "Max-Planck-Institut für Biophysik": (
        "forschung",
        ("MPI für Biophysik", "Max Planck Institute of Biophysics"),
    ),
    "Max-Planck-Institut für Herz- und Lungenforschung": (
        "forschung",
        ("MPI für Herz- und Lungenforschung", "Max Planck Institute for Heart and Lung Research"),
    ),
    "Max-Planck-Institut für terrestrische Mikrobiologie": (
        "forschung",
        (
            "MPI für terrestrische Mikrobiologie",
            "Max Planck Institute for Terrestrial Microbiology",
        ),
    ),
}
# Nur diese Zusätze gehören noch zur selben Einrichtung, nicht etwa „Service GmbH“.
_SUFFIX = re.compile(
    r" (pei|gsh|abteilung|abt|fachgebiet|bundesinstitut|bundesamt|w g kerckhoff|"
    r"kerckhoff|frankfurt|langen|marburg|bad nauheim)\b"
)
# Ein anderer Träger, auch wenn der Name der Einrichtung vorangestellt ist.
_OTHER = re.compile(
    r"\b(g?gmbh|mbh|ug|kg|kgaa|ohg|gbr|ag|se|e k|e v|ev|verein|\w*gesellschaft|service\w*|freunde|"
    r"stiftung(?! des offentlichen rechts))\b"
)
_LEGAL = re.compile(r"\b(g?gmbh|mbh|ug|kg|kgaa|ohg|gbr|ag|se|e k|e v|ev|verein|stiftung)\b")
# Private Rechtsform: Eine „Stadt … GmbH“ ist keine Behörde.
_PRIVATE = re.compile(r"\b(g?gmbh|mbh|ug|kg|kgaa|ohg|gbr)\b|\b(ag|se|e k)$")


@dataclass(frozen=True)
class Organisation:
    """Vorgeschlagene Einrichtungsart mit angewandter Regel."""

    name: str
    place: str
    kind: str
    rule: str


@lru_cache(maxsize=4096)
def _key(text: str) -> str:
    """Vergleichsform, in der ü, ue und u gleich sind. Nur für ganze Namen geeignet."""
    return re.sub(r"([aou])e", r"\1", _words(text))


def _same(name: str, other: str) -> bool:
    left, right = _key(name), _key(other)
    if not right or left == right:
        return bool(right)
    rest = left.removeprefix(right)
    return rest != left and bool(_SUFFIX.match(rest)) and not _LEGAL.search(rest)


@lru_cache(maxsize=1)
def _aliases() -> tuple[tuple[str, str], ...]:
    """Vergleichsform aller bekannten Schreibweisen mit dem Namen der Einrichtung."""
    return tuple(
        (_key(v), short) for short, (_, others) in _KNOWN.items() for v in (short, *others)
    )


def field_text(row: _Row, *keys: str) -> str:
    """Erster nicht leerer Text. NaN und andere Fehlwerte aus Tabellen zählen als leer."""
    for key in keys:
        value = row.get(key)
        if isinstance(value, str) and (text := value.strip()):
            return text
    return ""


@lru_cache(maxsize=65536)
def _display(name: str) -> str:
    """Bekannte Einrichtung auch mit Abteilung, Übersetzung oder vorangestelltem Träger."""
    key = _key(name).removeprefix("bundesrepublik deutschland ")
    for alias, short in _aliases():
        rest = key.removeprefix(alias)
        if rest != key and (not rest or rest[0] == " " and not _OTHER.search(rest)):
            return short
    return name


@lru_cache(maxsize=65536)
def _by_pattern(name: str) -> tuple[str, str]:
    """Art nach dem Namen mit der angewandten Regel."""
    text = _words(name)
    for kind, pattern in _PATTERNS:
        if kind == "behoerde" and _PRIVATE.search(text):
            continue
        if re.search(pattern, text):
            return kind, "Namensmuster"
    return "klaerung", "Keine Regel"


def organisation(row: _Row) -> Organisation:
    """Ordnet eine Zeile genau einer Art zu; die ausführende Stelle geht dem Empfänger vor."""
    recipient = field_text(row, "Name")
    body = field_text(row, "Ausführende_Stelle")
    original = body or recipient
    separate = bool(body) and _key(body) != _key(recipient)
    # Der Ort des Empfängers darf nicht als Ort einer anderen Stelle erscheinen.
    place = field_text(row, "Ausführender_Ort", *(() if separate else ("Ort",)))
    name = _display(original)
    if name in _KNOWN:
        return Organisation(name, place, _KNOWN[name][0], "Bekannter Name")
    code = field_text(row, "Typ").upper()
    # Der Quellcode gilt für den Empfänger, nicht für eine abweichende ausführende Stelle.
    if code in _CORDIS and not separate:
        return Organisation(name, place, _CORDIS[code], f"Quellcode {code}")
    return Organisation(name, place, *_by_pattern(original))


def missing(rows: Iterable[_Row], expected: Iterable[str]) -> list[str]:
    """Kontrollliste: erwartete Einrichtungen, die in keiner Zeile vorkommen."""
    if isinstance(expected, str):
        raise TypeError("Erwartete Einrichtungen als Liste übergeben.")
    present = {organisation(r).name for r in rows}
    return [e for e in expected if not any(_same(p, _display(e)) for p in present)]
