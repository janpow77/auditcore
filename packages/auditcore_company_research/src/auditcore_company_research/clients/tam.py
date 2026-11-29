"""Tam source client."""

from __future__ import annotations

from typing import TYPE_CHECKING

import requests

from .._shared import _run_playwright, log
from ..models import TAMAward

if TYPE_CHECKING:
    from playwright.sync_api import Browser, Page


class _TAMClient:
    """Abfrage der EU-Beihilfetransparenzdatenbank (Art. 9 AGVO).

    Nutzt Playwright (Headless Chromium) da TAM eine JS-SPA ist,
    deren Suchergebnisse per AJAX geladen werden.
    """

    BASE_URL = "https://webgate.ec.europa.eu/competition/transparency/public/search"

    # Länderkürzel-Mapping: ISO-3166 → TAM CountryXXX
    _COUNTRY_MAP = {
        "DEU": "CountryDEU",
        "AUT": "CountryAUT",
        "FRA": "CountryFRA",
        "ITA": "CountryITA",
        "ESP": "CountryESP",
        "NLD": "CountryNLD",
        "BEL": "CountryBEL",
        "POL": "CountryPOL",
        "CZE": "CountryCZE",
    }

    def __init__(self, session: requests.Session):
        self.session = session

    def search(
        self, company_name: str, member_state: str = "DEU", vat_id: str | None = None
    ) -> list[TAMAward]:
        """Sucht nach Beihilfen via Playwright (Headless Chromium)."""
        country_val = self._COUNTRY_MAP.get(member_state, f"Country{member_state}")
        try:
            rows = _run_playwright(
                lambda browser: self._scrape_tam(browser, company_name, country_val)
            )
            if rows is None:
                return []
            awards = self._parse_award_rows(rows, company_name, member_state)
            log.info("TAM: %s Treffer für '%s'", len(awards), company_name)
            return awards

        except Exception as e:
            log.error(f"TAM-Fehler für '{company_name}': {e}")
            return []

    def _scrape_tam(self, browser: Browser, company_name: str, country: str) -> list[list[str]]:
        page = browser.new_page()
        page.goto(f"{self.BASE_URL}?lang=en", timeout=30_000)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(2_000)
        self._select_country(page, country)
        initial_search = page.query_selector("button.button-search")
        if initial_search is None:
            return []
        initial_search.click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(2_000)
        name_input = page.query_selector("#beneficiaryName")
        if not name_input:
            log.warning("TAM: beneficiaryName-Feld nicht gefunden")
            return []
        name_input.fill(company_name)
        self._submit_name_search(page)
        page.wait_for_timeout(5_000)
        rows = page.evaluate(_TAM_TABLE_SCRIPT)
        if not isinstance(rows, list):
            return []
        return [[str(cell) for cell in row] for row in rows if isinstance(row, list)]

    @staticmethod
    def _select_country(page: Page, country: str) -> None:
        checkbox = page.query_selector(f'input[value="{country}"]')
        if checkbox:
            checkbox.check()
        else:
            log.warning("TAM: Land-Checkbox '%s' nicht gefunden", country)

    @staticmethod
    def _submit_name_search(page: Page) -> None:
        for button in page.query_selector_all("button.button-search"):
            if button.is_visible():
                button.click()
                return

    @staticmethod
    def _parse_award_rows(
        rows: list[list[str]], company_name: str, member_state: str
    ) -> list[TAMAward]:
        return [_award_from_row(row, company_name, member_state) for row in rows if len(row) >= 14]

    @staticmethod
    def estimate_credits() -> int:
        return 0  # kostenlos


_TAM_TABLE_SCRIPT = """() => {
    const table = document.getElementById('resultsTable');
    if (!table) return [];
    const out = [];
    for (let i = 1; i < table.rows.length; i++) {
        const cells = [];
        for (const c of table.rows[i].cells)
            cells.push(c.textContent.trim().replace(/\\s+/g, ' '));
        out.push(cells);
    }
    return out;
}"""


def _award_from_row(row: list[str], company_name: str, member_state: str) -> TAMAward:
    return TAMAward(
        beneficiary_name=_column(row, 5) or company_name,
        national_id=_column(row, 4),
        sa_number=_column(row, 2),
        aid_instrument=_column(row, 9),
        aid_element=_column(row, 12),
        nominal_amount=_column(row, 11),
        currency="EUR",
        date_granted=_parse_date(_column(row, 13)),
        granting_authority=_column(row, 14),
        measure_title=_column(row, 1),
        member_state=_column(row, 0) or member_state,
        objective=_column(row, 10),
        sector=_column(row, 8),
        publication_date=_parse_date(_column(row, 17)),
    )


def _column(row: list[str], index: int) -> str:
    return row[index].strip() if index < len(row) else ""


def _parse_date(value: str) -> str:
    parts = value.split("/")
    return f"{parts[2]}-{parts[1]}-{parts[0]}" if len(parts) == 3 else value
