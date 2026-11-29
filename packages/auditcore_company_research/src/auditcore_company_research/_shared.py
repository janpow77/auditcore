"""Shared HTTP and company-name helpers."""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable
from typing import TYPE_CHECKING, TypeVar

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger("company_records")

if TYPE_CHECKING:
    from playwright.sync_api import Browser

PlaywrightResult = TypeVar("PlaywrightResult")


def _make_session(retries: int = 3, backoff: float = 1.0) -> requests.Session:
    s = requests.Session()
    retry = Retry(
        total=retries,
        backoff_factor=backoff,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST", "HEAD"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    s.headers.update(
        {
            "User-Agent": "auditcore-company-research/0.1",
            "Accept": "application/json",
        }
    )
    return s


def _run_playwright(
    callback: Callable[[Browser], PlaywrightResult], *, enabled: bool | None = None
) -> PlaywrightResult | None:
    """Führt eine Playwright-Funktion aus, kompatibel mit Jupyter (nest_asyncio).

    *callback* erhält ein gestartetes Browser-Objekt und gibt das Ergebnis zurück.
    Beispiel::

        rows = _run_playwright(lambda browser: _scrape_tam(browser, name))

    Behandelt:
      - Import-Fehler (playwright nicht installiert)
      - Async-Event-Loop in Jupyter (Thread-Fallback)
    """
    if enabled is None:
        enabled = os.getenv("AUDITCORE_COMPANY_RESEARCH_PLAYWRIGHT", "false").lower() in {
            "1",
            "true",
            "yes",
        }
    if not enabled:
        log.debug(
            "playwright deaktiviert (FEATURE_LOCAL_PLAYWRIGHT_SCRAPING=false)"
            " - überspringe Playwright-Abfrage"
        )
        return None

    try:
        from playwright.sync_api import sync_playwright  # noqa: F401
    except ImportError:
        log.warning("playwright nicht installiert – überspringe Playwright-Abfrage")
        return None

    # Prüfe ob wir in einem laufenden Event-Loop sind (Jupyter)
    import asyncio

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is not None:
        # Playwright Sync-API kann nicht innerhalb einer asyncio-Loop laufen.
        # Lösung: In separatem Thread ausführen (der hat keine Event-Loop).
        import concurrent.futures

        log.debug("Playwright: asyncio-Loop erkannt, nutze Thread-Fallback")
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(_run_playwright_sync, callback)
            return future.result(timeout=120)
    else:
        return _run_playwright_sync(callback)


def _run_playwright_sync(callback: Callable[[Browser], PlaywrightResult]) -> PlaywrightResult:
    """Synchrone Playwright-Ausführung (kein Event-Loop-Konflikt)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            return callback(browser)
        finally:
            browser.close()


def _strip_legal(name: str) -> str:
    """Entfernt Rechtsform-Suffixe und nachlaufende Sonderzeichen."""
    cleaned = _LEGAL_RE.sub("", name).strip()
    # Verbleibende "& Co.", "&" etc. am Ende entfernen
    cleaned = re.sub(r"\s*&\s*(Co\.?)?\s*$", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = cleaned.rstrip("-–—,;. ")
    return cleaned


def _is_relevant_tam_match(beneficiary_name: str, original_name: str) -> bool:
    """Prüft ob ein TAM-Beneficiary zum gesuchten Unternehmen gehört.

    Verwendet Wort-Grenzen-Matching um False Positives zu vermeiden,
    z.B. 'ChemnitzerHof' matcht NICHT auf Suche nach 'Hof'.
    """
    # Bei "/" → Teilnamen getrennt prüfen (OR-Logik)
    if "/" in original_name:
        parts = [_strip_legal(p.strip()) for p in original_name.split("/") if p.strip()]
        return any(_words_match(part, beneficiary_name) for part in parts if part)

    clean = _strip_legal(original_name)
    return _words_match(clean, beneficiary_name)


def _word_present(word: str, text: str) -> bool:
    """Prüft ob ein Wort (als ganzes Wort) im Text vorkommt.

    Für lange Wörter (>=6 Zeichen) wird auch ein Präfix-Match
    akzeptiert, da TAM Beneficiary-Namen in der Tabelle abschneidet
    (z.B. 'Verwaltungs' → 'Verwaltu...').
    """
    # Exakter Wort-Match
    if re.search(r"\b" + re.escape(word) + r"\b", text, re.IGNORECASE):
        return True
    # Präfix-Match für lange Wörter (TAM-Trunkierung)
    if len(word) >= 6:
        prefix = word[:6]
        if re.search(r"\b" + re.escape(prefix), text, re.IGNORECASE):
            return True
    return False


def _words_match(clean_name: str, beneficiary_name: str) -> bool:
    """Prüft ob ALLE signifikanten Wörter als ganze Wörter vorkommen."""
    words = [w for w in clean_name.split() if len(w) >= 3 and w.lower() not in _STOP_WORDS]
    if not words:
        return True
    return all(_word_present(w, beneficiary_name) for w in words)


def _generate_name_variants(name: str) -> list[str]:
    """Erzeugt bereinigte Namensvarianten für robustere Suche.

    Gibt eine Liste einzigartiger Varianten zurück (ohne das Original),
    geordnet von spezifisch nach allgemein.

    Beispiele:
        "Hof Verwaltungs-GmbH & Co. KG"
          → ["Hof Verwaltungs", "Hof"]  (kurz, aber zu wenig)
          → tatsächlich: ["Hof Verwaltungs-GmbH", "Hof Verwaltungs"]

        "Franz Hof GmbH / Hof Verwaltungs-GmbH & Co. KG"
          → ["Franz Hof GmbH", "Hof Verwaltungs-GmbH & Co. KG",
              "Franz Hof", "Hof Verwaltungs"]
    """
    cleaned = _strip_legal(name)
    variants = _split_name_variants(name)
    variants.extend(_legal_name_variants(name, cleaned, variants))
    variants.extend(_short_name_variants(name, cleaned))
    return _unique_name_variants(name, variants)


def _split_name_variants(name: str) -> list[str]:
    if "/" not in name:
        return []
    return [part.strip() for part in name.split("/") if len(part.strip()) >= 4]


def _legal_name_variants(name: str, cleaned: str, variants: list[str]) -> list[str]:
    result = [cleaned] if cleaned and cleaned != name and len(cleaned) >= 4 else []
    result.extend(
        value
        for variant in variants
        if (value := _strip_legal(variant)) and value not in {variant, name} and len(value) >= 4
    )
    return result


def _short_name_variants(name: str, cleaned: str) -> list[str]:
    base = cleaned or name
    if "/" in base:
        return []
    words = base.split()
    return [
        " ".join(words[:count])
        for count in (3, 2)
        if len(words) >= count + (count == 3) and len(" ".join(words[:count])) >= 4
    ]


def _unique_name_variants(name: str, variants: list[str]) -> list[str]:
    seen = {name}
    unique: list[str] = []
    for variant in variants:
        if variant not in seen:
            seen.add(variant)
            unique.append(variant)
    return unique


_LEGAL_SUFFIXES = [
    r"GmbH\s*&\s*Co\.?\s*KGaA",
    r"GmbH\s*&\s*Co\.?\s*KG",
    r"GmbH\s*&\s*Co\.?\s*OHG",
    r"AG\s*&\s*Co\.?\s*KG",
    r"AG\s*&\s*Co\.?\s*KGaA",
    r"gGmbH",
    r"GmbH",
    r"KGaA",
    r"KG",
    r"OHG",
    r"UG\s*\(haftungsbeschränkt\)",
    r"UG",
    r"AG",
    r"SE",
    r"GbR",
    r"e\.?\s*V\.?",
    r"e\.?\s*G\.?",
    r"mbH",
    r"Inc\.?",
    r"Ltd\.?",
    r"S\.?A\.?",
]

_LEGAL_RE = re.compile(
    r"\b(?:" + "|".join(_LEGAL_SUFFIXES) + r")\s*$",
    re.IGNORECASE,
)

_STOP_WORDS = frozenset(
    {
        "und",
        "der",
        "die",
        "das",
        "für",
        "von",
        "den",
        "dem",
        "des",
        "am",
        "im",
        "an",
        "zu",
        "zur",
        "zum",
        "bei",
        "mit",
        "main",
    }
)
