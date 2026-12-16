"""Regeln für die fachliche Sichtung. Ein Treffer ist keine Aufnahmeentscheidung."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from unicodedata import normalize
from urllib.parse import urlsplit


def _words(value: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", normalize("NFKC", value).casefold()))


def _contains(phrase: str, words: str) -> bool:
    key = _words(phrase)
    return bool(key) and f" {key} " in f" {words} "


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


def identity(name: str, place: str, evidence: Evidence) -> Identity:
    """Lokaler Wortfolgenvergleich auf bereits extrahiertem Impressumstext."""
    words = _words(evidence.text)
    return Identity(_contains(name, words), _contains(place, words))


def structured_identity(name: str, place: str, data: object) -> Identity | None:
    """Vergleicht nur Felder derselben JSON-LD-Entität. Fehlende Felder bleiben offen."""
    if not isinstance(data, dict):
        return None
    item = data.get("mainEntity", data)
    if not isinstance(item, dict):
        return None
    address = item.get("address")
    if not isinstance(address, dict):
        return None
    title = item.get("legalName") or item.get("name")
    city = address.get("addressLocality")
    if not isinstance(title, str) or not isinstance(city, str):
        return None
    if not _words(title) or not _words(city):
        return None
    return Identity(_words(name) == _words(title), _words(place) == _words(city))


@dataclass(frozen=True)
class Branch:
    """Suchprofil mit optionalen WZ-Codes aus einer einzelnen Fassung."""

    terms: tuple[str, ...]
    exclusions: tuple[str, ...] = ()
    region: str = ""
    version: str = ""
    codes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.codes and not self.version.strip():
            raise ValueError("WZ-Fassung fehlt.")
        if not (self.terms or self.codes):
            raise ValueError("Suchbegriff oder WZ-Code erforderlich.")
        if any(not _words(key) for key in (*self.terms, *self.exclusions)):
            raise ValueError("Leere Suchbegriffe sind unzulässig.")
        if any(not _code(code) for code in self.codes):
            raise ValueError("Ungültige Codes im Suchprofil.")


def _code(value: str) -> str:
    if re.fullmatch(r"[A-Z]|[0-9]{2,5}|[0-9]{2}\.[0-9]{1,2}(?:\.[0-9])?", value):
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


@lru_cache(maxsize=256)
def _matcher(term: str) -> re.Pattern[str]:
    pattern = r"[^\w]+".join(map(re.escape, _words(term).split()))
    return re.compile(r"(?<!\w)" + pattern + r"(?!\w)")


def _excerpt(body: str, term: str) -> str | None:
    hit = _matcher(term).search(body)
    if hit is None:
        return None
    return body[max(0, hit.start() - 200) : hit.end() + 200]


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
    region_match = region.startswith(branch.region) if branch.region and region else None
    code_match = None
    raw = _code(code)
    if branch.codes and version == branch.version and raw and raw in catalogue:
        prefixes = tuple(_code(key) for key in branch.codes)
        if not set(prefixes).issubset(catalogue):
            raise ValueError("Suchprofil und WZ-Katalog passen nicht zusammen.")
        code_match = _hierarchy(raw, prefixes, sections or {})
    found: dict[str, None] = {}
    passages = []
    keys = tuple(dict.fromkeys((*branch.terms, *branch.exclusions)))
    for source in sources:
        body = normalize("NFKC", source.text).casefold()
        for term in keys:
            snippet = _excerpt(body, term)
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
    )
