"""Kohesio beneficiary directory client."""

from __future__ import annotations

import re
import urllib.parse
from typing import TYPE_CHECKING

import requests

from .._shared import _run_playwright, log

if TYPE_CHECKING:
    from playwright.sync_api import Browser, ElementHandle, Page


class _KohesioClient:
    """Fetches projects from the Kohesio beneficiary pages."""

    BASE_URL = "https://kohesio.ec.europa.eu"

    def __init__(self, session: requests.Session):
        self.session = session

    def search(self, company_name: str, country: str = "DE") -> list[dict[str, object]]:
        """Find EU-funded projects for a beneficiary name."""
        try:
            result = _run_playwright(lambda browser: self._scrape_kohesio(browser, company_name))
        except Exception as exc:
            log.error("Kohesio-Fehler für '%s': %s", company_name, exc)
            return []
        projects = result or []
        self._log_search_result(company_name, projects)
        return projects

    def _scrape_kohesio(self, browser: Browser, company_name: str) -> list[dict[str, object]]:
        page = browser.new_page()
        encoded = urllib.parse.quote(company_name)
        page.goto(f"{self.BASE_URL}/en/search?keywords={encoded}", timeout=30_000)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(3_000)
        beneficiary = _select_beneficiary(page, company_name)
        if not beneficiary:
            log.info("Kohesio: Kein Beneficiary für '%s'", company_name)
            return []
        link, beneficiary_name = beneficiary
        log.info("Kohesio: Beneficiary gefunden: %s", beneficiary_name)
        link.click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(3_000)
        return self._parse_projects(page, beneficiary_name)

    def _parse_projects(self, page: Page, beneficiary: str) -> list[dict[str, object]]:
        text = page.inner_text("body")
        start = _date_match(text, "Start date")
        end = _date_match(text, "End date")
        rows = page.evaluate(_KOHESIO_TABLE_SCRIPT)
        if rows:
            return [_project_from_row(row, beneficiary, start, end, page.url) for row in rows]
        return _projects_from_text(text, beneficiary, start, end, page.url)

    @staticmethod
    def _log_search_result(company_name: str, projects: list[dict[str, object]]) -> None:
        if projects:
            log.info("Kohesio: %s Projekte für '%s'", len(projects), company_name)
        else:
            log.info("Kohesio: Keine Projekte für '%s'", company_name)


_KOHESIO_TABLE_SCRIPT = """() => {
    const tables = document.querySelectorAll('table');
    if (tables.length === 0) return [];
    const table = tables[tables.length - 1];
    const out = [];
    for (let i = 1; i < table.rows.length; i++) {
        const cells = [];
        for (const c of table.rows[i].cells)
            cells.push(c.textContent.trim().replace(/\\s+/g, ' '));
        out.push(cells);
    }
    return out;
}"""


def _select_beneficiary(page: Page, company_name: str) -> tuple[ElementHandle, str] | None:
    fallback: tuple[ElementHandle, str] | None = None
    for link in page.query_selector_all("a"):
        text = link.inner_text().strip()
        href = link.get_attribute("href") or ""
        if "/beneficiaries/" not in href:
            continue
        if text.lower() == company_name.lower():
            return link, text
        if company_name.lower() in text.lower() and fallback is None:
            fallback = link, text
    return fallback


def _date_match(text: str, label: str) -> str:
    match = re.search(rf"{label}:\s*([\d\w\s]+?)(?:\n|$)", text)
    return match.group(1).strip() if match else ""


def _project_from_row(
    row: list[str], beneficiary: str, start: str, end: str, url: str
) -> dict[str, object]:
    values = [row[index] if len(row) > index else "" for index in range(4)]
    return _project_record(values[0], beneficiary, values[1], values[2], values[3], start, end, url)


def _projects_from_text(
    text: str, beneficiary: str, start: str, end: str, url: str
) -> list[dict[str, object]]:
    records = re.findall(
        r"^(.+?)\n([\d\s,.]+\s*€)\n([\w/\s]*€|n/a)\n(\w+)$",
        text,
        re.MULTILINE,
    )
    return [
        _project_record(record[0], beneficiary, record[1], record[2], record[3], start, end, url)
        for record in records
    ]


def _project_record(
    title: str,
    beneficiary: str,
    budget: str,
    contribution: str,
    fund: str,
    start: str,
    end: str,
    url: str,
) -> dict[str, object]:
    return {
        "title": title.strip(),
        "beneficiary": beneficiary,
        "total_budget": budget.strip(),
        "eu_contribution": contribution.strip(),
        "fund": fund.strip(),
        "start_date": start,
        "end_date": end,
        "region": "",
        "uri": url,
    }
