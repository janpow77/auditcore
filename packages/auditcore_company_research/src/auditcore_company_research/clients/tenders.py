"""Tenders source client."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import requests

from .._shared import log
from ..models import HADNotice, TEDNotice

if TYPE_CHECKING:
    from lxml.etree import _Element


class _TEDClient:
    """Abfrage von TED – Vergabebekanntmachungen der EU.

    API v3: https://api.ted.europa.eu/v3/notices/search (POST)
    Doku: https://docs.ted.europa.eu/api/latest/search.html
    """

    SEARCH_URL = "https://api.ted.europa.eu/v3/notices/search"
    # ISO 3166-1 alpha-3 Ländercodes (TED v3 nutzt 3-Buchstaben-Codes)
    COUNTRY_MAP = {
        "DE": "DEU",
        "AT": "AUT",
        "FR": "FRA",
        "IT": "ITA",
        "ES": "ESP",
        "PL": "POL",
        "NL": "NLD",
        "BE": "BEL",
    }

    def __init__(self, session: requests.Session) -> None:
        self.session = session

    @staticmethod
    def _extract_title(ti_field: object) -> str:
        """Extrahiert Titel aus TED v3 multilingualem TI-Feld."""
        if isinstance(ti_field, str):
            return ti_field[:200]
        if isinstance(ti_field, dict):
            # Bevorzugt: deutsch → englisch → erster verfügbarer
            title = (
                ti_field.get("deu", "")
                or ti_field.get("eng", "")
                or next(iter(ti_field.values()), "")
            )
            return title[:200] if isinstance(title, str) else str(title)[:200]
        return ""

    def search(self, company_name: str, country: str = "DE") -> list[TEDNotice]:
        """Sucht nach Vergabebekanntmachungen, in denen das Unternehmen vorkommt."""
        notices = []
        cy = self.COUNTRY_MAP.get(country.upper(), country.upper())

        escaped = company_name.replace('"', "")
        query = f'FT="{escaped}" AND CY={cy}'

        try:
            resp = self.session.post(
                self.SEARCH_URL,
                json={
                    "query": query,
                    "fields": ["ND", "PD", "TI", "OL", "NC", "PR", "TV"],
                },
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                },
                timeout=30,
            )

            if resp.status_code == 200:
                data = resp.json()
                results = data.get("notices", data.get("results", []))
                if isinstance(results, list):
                    for item in results:
                        content = item if isinstance(item, dict) else {}
                        nd = content.get("ND", content.get("publication-number", ""))
                        notice = TEDNotice(
                            publication_number=str(nd),
                            publication_date=content.get("PD", ""),
                            notice_title=self._extract_title(content.get("TI", "")),
                            buyer_name=content.get("OL", ""),
                            buyer_country=cy,
                            contract_type=content.get("NC", ""),
                            procedure_type=content.get("PR", ""),
                            estimated_value=str(content.get("TV", "")),
                            notice_type=content.get("TD", ""),
                            url=f"https://ted.europa.eu/en/notice/{nd}" if nd else "",
                        )
                        notices.append(notice)
            elif resp.status_code == 404:
                log.debug(f"TED: Kein Ergebnis für '{company_name}'")
            else:
                log.warning(f"TED HTTP {resp.status_code} für '{company_name}': {resp.text[:200]}")

        except Exception as e:
            log.error(f"TED-Fehler für '{company_name}': {e}")

        return notices


class _HADClient:
    """Abfrage der Hessischen Ausschreibungsdatenbank (Web-Scraping)."""

    SEARCH_URL = "https://www.had.de/onlinesuche_erweitert.html"

    def __init__(self, session: requests.Session):
        self.session = session

    def search(self, company_name: str, include_archived: bool = True) -> list[HADNotice]:
        """Search the Hessian procurement database."""
        try:
            response = self.session.get(
                self.SEARCH_URL,
                params={"q": company_name, "archiv": "1" if include_archived else "0"},
                headers={
                    "Accept": "text/html,application/xhtml+xml",
                    "User-Agent": "auditcore-company-research/0.1",
                },
                timeout=20,
            )
            if response.status_code == 200:
                return self._parse_had_results(response.content)
            self._log_had_status(response.status_code, company_name)
        except Exception as exc:
            log.error("HAD-Fehler für '%s': %s", company_name, exc)
        return []

    @staticmethod
    def _parse_had_results(content: bytes) -> list[HADNotice]:
        from lxml import html as lxml_html

        tree = lxml_html.fromstring(content)
        rows = (
            tree.xpath('//table[contains(@class,"result")]//tr')
            or tree.xpath('//div[contains(@class,"search-result")]')
            or tree.xpath('//div[contains(@class,"ausschreibung")]')
        )
        notices = []
        for row in rows:
            try:
                notice = _notice_from_had_row(row)
                if notice:
                    notices.append(notice)
            except Exception:
                continue
        return notices

    @staticmethod
    def _log_had_status(status: int, company_name: str) -> None:
        if status == 404:
            log.info("HAD: HTTP 404 für '%s' – kein Treffer", company_name)
        elif status == 403:
            log.warning("HAD: Zugriff verweigert (möglicherweise Rate-Limit)")
        else:
            log.warning("HAD HTTP %s für '%s'", status, company_name)


def _notice_from_had_row(row: _Element) -> HADNotice | None:
    texts = [value.strip() for value in row.itertext() if value.strip()]
    if len(texts) < 2:
        return None
    notice = HADNotice(
        titel=texts[0],
        vergabestelle=texts[1],
        vergabeart=texts[2] if len(texts) > 2 else "",
        leistungsart=texts[3] if len(texts) > 3 else "",
        ort=texts[4] if len(texts) > 4 else "",
        datum=texts[-1],
    )
    links = row.xpath(".//a/@href")
    if links:
        notice.url = links[0] if links[0].startswith("http") else f"https://www.had.de/{links[0]}"
        match = re.search(r"id=(\d+)", links[0])
        if match:
            notice.bekanntmachung_id = match.group(1)
    return notice
