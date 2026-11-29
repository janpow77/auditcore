"""Insolvency source client."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import requests

from .._shared import _run_playwright, log

if TYPE_CHECKING:
    from playwright.sync_api import Browser, Locator, Page


class _InsolvencyClient:
    """Prüft Unternehmen gegen das Insolvenzportal der Justiz."""

    SEARCH_URL = "https://neu.insolvenzbekanntmachungen.de/ap/suche.jsf"

    def __init__(self, session: requests.Session):
        self.session = session

    def search(self, company_name: str) -> list[dict[str, object]]:
        """Sucht nach Insolvenzbekanntmachungen für ein Unternehmen."""
        results = _run_playwright(lambda browser: self._scrape(browser, company_name))
        if results is None:
            log.warning(
                "  [INSOLVENZ] Playwright nicht verfügbar – manuelle Prüfung auf Portal empfohlen"
            )
            return []
        self._log_results(company_name, results)
        return results

    def _scrape(self, browser: Browser, company_name: str) -> list[dict[str, object]]:
        page = browser.new_page()
        try:
            page.goto(self.SEARCH_URL, timeout=15000)
            page.wait_for_load_state("networkidle", timeout=10000)
            self._submit_search(page, company_name)
            page.wait_for_load_state("networkidle", timeout=15000)
            body = page.inner_text("body")
            if _has_no_results(body):
                return []
            rows = page.locator(
                'table.result tr, div.searchResult, li.result, div[class*="ergebnis"]'
            ).all()
            return self._parse_rows(rows, body, company_name)
        finally:
            page.close()

    @staticmethod
    def _submit_search(page: Page, company_name: str) -> None:
        name_input = page.locator('input[id*="Name"], input[id*="name"]').first
        if name_input.count() == 0:
            name_input = page.locator('input[type="text"]').first
        name_input.fill(company_name)
        submit = page.locator(
            'input[type="submit"]:visible, button:visible:has-text("Suche"), '
            'a:visible:has-text("Suche starten")'
        ).first
        submit.click(timeout=10000)

    def _parse_rows(
        self, rows: list[Locator], body: str, company_name: str
    ) -> list[dict[str, object]]:
        if rows:
            return [
                self._parse_row(row, company_name) for row in rows[:10] if row.inner_text().strip()
            ]
        return self._parse_count(body, company_name)

    def _parse_row(self, row: Locator, company_name: str) -> dict[str, object]:
        parts = [part.strip() for part in row.inner_text().strip().split("\n") if part.strip()]
        return {
            "name": parts[0] if parts else company_name,
            "gericht": parts[1] if len(parts) > 1 else "",
            "aktenzeichen": parts[2] if len(parts) > 2 else "",
            "art": parts[3] if len(parts) > 3 else "",
            "datum": parts[4] if len(parts) > 4 else "",
            "url": self.SEARCH_URL,
        }

    def _parse_count(self, body: str, company_name: str) -> list[dict[str, object]]:
        match = re.search(r"(\d+)\s*(?:Treffer|Ergebnis)", body)
        count = int(match.group(1)) if match else 0
        if count <= 0:
            return []
        return [
            {
                "name": company_name,
                "gericht": "",
                "aktenzeichen": "",
                "art": f"{count} Treffer (Details auf Portal)",
                "datum": "",
                "treffer_anzahl": count,
                "url": self.SEARCH_URL,
            }
        ]

    @staticmethod
    def _log_results(company_name: str, results: list[dict[str, object]]) -> None:
        if results:
            log.info("  [INSOLVENZ] %s Treffer für '%s'", len(results), company_name)
        else:
            log.info("  [INSOLVENZ] Keine Treffer für '%s'", company_name)


def _has_no_results(body: str) -> bool:
    content = body.lower()
    return any(text in content for text in ("keine treffer", "0 ergebnis", "keine ergebnis"))
