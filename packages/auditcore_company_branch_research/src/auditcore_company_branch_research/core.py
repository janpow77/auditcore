"""Regeln für die fachliche Sichtung. Ein Treffer ist keine Aufnahmeentscheidung."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from unicodedata import normalize
from urllib.parse import urlsplit

_TOKEN = re.compile(r"(?:[^\W_][\u0300-\u036f]*)+")
_PLAIN = re.compile(r"[a-z0-9]+")
_UMLAUT = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"})
_FORM = re.compile(r"\b(?:gmbh|ag|kg|se|gbr|ug|kgaa|ohg|ltd|inc|llc|mbh|sarl)\b")


def _word(value: str) -> str:
    # Einzelne Zeichen zerfallen beim Normalisieren in mehrere Wörter, das Token bleibt eines.
    text = normalize("NFKC", value).casefold().translate(_UMLAUT)
    return "".join(text.split())


def _words(value: str) -> str:
    if value.isascii():
        # Gleiches Ergebnis ohne die Umformung je Wort, die nur andere Zeichen brauchen.
        return " ".join(_PLAIN.findall(value.lower()))
    return " ".join(_word(m.group()) for m in _TOKEN.finditer(value))


@lru_cache(maxsize=4096)
def _term_key(term: str) -> str:
    """Vergleichsform eines Suchbegriffs. Begriffe wiederholen sich je Zeile, Texte nicht."""
    return _words(term)


def matches_term(term: str, text: str) -> bool:
    """Prüft eine vollständige Wortfolge mit denselben Grenzen wie assess."""
    key = _words(term)
    return bool(key) and f" {key} " in f" {_words(text)} "


@dataclass(frozen=True)
class Evidence:
    """Ein Text mit Quelle und Verfahrensangabe, etwa HTML oder Browser."""

    url: str
    method: str
    text: str

    def __post_init__(self) -> None:
        parsed = urlsplit(self.url)
        if parsed.scheme != "https" or not parsed.hostname or not self.method.strip():
            raise ValueError("HTTPS-Quelle und Ausleseverfahren erforderlich.")

    @property
    def digest(self) -> str:
        """Hash des vorgelegten Textes, nicht der HTTP-Rohdaten."""
        return sha256(self.text.encode()).hexdigest()


@dataclass(frozen=True)
class Identity:
    """Nur Vergleich des Namens und Orts, keine rechtliche Identitätsfeststellung."""

    name: bool
    place: bool

    ambiguous: bool = False


def identity(name: str, place: str, evidence: Evidence) -> Identity:
    """Lokaler Wortfolgenvergleich auf bereits extrahiertem Impressumstext."""
    text = evidence.text
    has_name = matches_term(name, text)
    has_place = matches_term(place, text)
    if not (has_name and has_place):
        return Identity(has_name, has_place)
    # A paragraph is a clue, never evidence of legal identity.
    blocks = re.split(r"\n\s*\n|[;|]", text)
    together = any(matches_term(name, b) and matches_term(place, b) for b in blocks)
    forms = _FORM.findall(_words(text))
    expected = _FORM.findall(_words(name))
    ambiguous = not together or forms != expected or not expected
    return Identity(True, True, ambiguous)


def _sequence(value: object) -> list[object]:
    return value if isinstance(value, list) else [value]


def _entities(data: object, depth: int = 0) -> Iterable[dict[str, object]]:
    if depth > 12:
        return
    for node in _sequence(data):
        if isinstance(node, dict):
            yield node
            for key in ("mainEntity", "@graph"):
                if key in node:
                    yield from _entities(node[key], depth + 1)


def _fields(item: dict[str, object]) -> tuple[set[str], set[str]]:
    names = {_words(t) for t in (item.get("legalName"), item.get("name")) if isinstance(t, str)}
    cities = {
        _words(a["addressLocality"])
        for a in _sequence(item.get("address"))
        if isinstance(a, dict) and isinstance(a.get("addressLocality"), str)
    }
    return names - {""}, cities - {""}


def structured_identity(name: str, place: str, data: object) -> Identity | None:
    """Vergleicht nur Felder derselben JSON-LD-Entität. Fehlende Felder bleiben offen."""
    results = []
    for item in _entities(data):
        names, cities = _fields(item)
        if names and cities:
            results.append(Identity(_words(name) in names, _words(place) in cities))
    if not results:
        return None
    best = max(results, key=lambda v: (v.name, v.place))
    ambiguous = best.name and any(v.name and v.place != best.place for v in results)
    return Identity(best.name, best.place, ambiguous)


def _region(value: str) -> str:
    key = value.strip().upper()
    if key and not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{0,3}\*?", key):
        raise ValueError("Ungültiges NUTS-Präfix.")
    return key.removesuffix("*")


def _version(value: str) -> str:
    key = value.strip().upper().removeprefix("WZ").strip()
    if key and key not in {"2008", "2025"}:
        raise ValueError("WZ-Fassung muss 2008 oder 2025 sein.")
    return "WZ " + key if key else ""


@dataclass(frozen=True)
class Branch:
    """Suchprofil mit optionalen WZ-Codes aus einer einzelnen Fassung."""

    terms: tuple[str, ...]
    exclusions: tuple[str, ...] = ()
    region: str = ""
    version: str = ""
    codes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for key in ("terms", "exclusions", "codes"):
            raw = getattr(self, key)
            if not isinstance(raw, (tuple, list)) or not all(isinstance(v, str) for v in raw):
                raise TypeError(f"{key} erfordert eine Liste oder ein Tupel von Zeichenketten.")
            object.__setattr__(self, key, tuple(raw))
        object.__setattr__(self, "region", _region(self.region))
        object.__setattr__(self, "version", _version(self.version))
        if self.codes and not self.version:
            raise ValueError("WZ-Fassung fehlt.")
        if not (self.terms or self.codes):
            raise ValueError("Suchbegriff oder WZ-Code erforderlich.")
        if any(not _words(key) for key in (*self.terms, *self.exclusions)):
            raise ValueError("Leere Suchbegriffe sind unzulässig.")
        if any(not _code(code) for code in self.codes):
            raise ValueError("Ungültige Codes im Suchprofil.")


def _code(value: str) -> str:
    value = value.strip().upper()
    if re.fullmatch(r"[A-Z]|[0-9]{2,5}|[0-9]{2}\.[0-9](?:[0-9](?:\.[0-9])?)?", value):
        return value.replace(".", "")
    return ""


@dataclass(frozen=True)
class Assessment:
    """Ein Prüfergebnis pro Eingabe, auch ohne Treffer."""

    profile_id: str
    region_match: bool | None
    code_match: bool | None
    matches: tuple[str, ...]
    warnings: tuple[str, ...]
    passages: tuple[tuple[str, str, str, str], ...]

    code_status: str = "not_requested"


def _excerpt(body: str, tokens: list[re.Match[str]], words: str, term: str) -> str | None:
    key = _term_key(term)
    start = words.find(" " + key + " ")
    if start < 0:
        return None
    index = words.count(" ", 0, start)
    left = tokens[index].start()
    right = tokens[index + key.count(" ")].end()
    return body[max(0, left - 200) : right + 200]


def _hierarchy(
    code: str, prefixes: tuple[str, ...], sections: Mapping[str, tuple[str, ...]]
) -> bool | None:
    if code.startswith(prefixes):
        return True
    letters = [key for key in prefixes if key.isalpha()]
    if code.isalpha() or not letters:
        return False
    if any(code.startswith(sections[key]) for key in letters if key in sections):
        return True
    return None if any(key not in sections for key in letters) else False


def _classification(
    branch: Branch,
    code: str,
    version: str,
    catalogue: frozenset[str],
    sections: Mapping[str, tuple[str, ...]] | None,
) -> tuple[bool | None, str]:
    if not branch.codes:
        return None, "not_requested"
    if not catalogue:
        return None, "missing_catalogue"
    prefixes = tuple(_code(key) for key in branch.codes)
    if not set(prefixes).issubset(catalogue):
        raise ValueError("Suchprofil und WZ-Katalog passen nicht zusammen.")
    if not version.strip():
        return None, "missing_version"
    if _version(version) != branch.version:
        return None, "different_version"
    if not code.strip():
        return None, "missing_code"
    raw = _code(code)
    if not raw:
        return None, "invalid_code"
    if raw not in catalogue:
        return None, "unknown_code"
    result = _hierarchy(raw, prefixes, sections or {})
    return result, "missing_section" if result is None else "compared"


def assess(
    branch: Branch,
    profile_id: str,
    sources: Iterable[Evidence],
    *,
    region: str = "",
    code: str = "",
    version: str = "",
    catalogue: frozenset[str] = frozenset(),
    sections: Mapping[str, tuple[str, ...]] | None = None,
) -> Assessment:
    """Sichtet auch ausgeschlossene Profile. Der Katalog enthält kompakte Codes einer Fassung."""
    if not profile_id.strip():
        raise ValueError("Profilkennung fehlt.")
    area = _region(region)
    region_match = area.startswith(branch.region) if branch.region and area else None
    code_match, status = _classification(branch, code, version, catalogue, sections)
    found: dict[str, None] = {}
    passages = []
    keys = tuple(dict.fromkeys((*branch.terms, *branch.exclusions)))
    for source in sources:
        tokens = list(_TOKEN.finditer(source.text))
        words = " " + " ".join(_word(m.group()) for m in tokens) + " "
        for term in keys:
            snippet = _excerpt(source.text, tokens, words, term)
            if snippet is not None:
                found[term] = None
                passages.append((term, source.url, source.method, snippet))
    return Assessment(
        profile_id,
        region_match,
        code_match,
        tuple(k for k in found if k in branch.terms),
        tuple(k for k in found if k in branch.exclusions),
        tuple(passages),
        status,
    )
