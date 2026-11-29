"""Sanctions and insolvency query operations."""

from __future__ import annotations

from datetime import datetime

from ._protocols import CompanyResearchContext
from ._shared import log
from .models import CompanyResult


class _SanctionsQueryMixin:
    def _query_sanctions(
        self: CompanyResearchContext,
        name: str,
        vorhaben: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None = None,
    ) -> None:
        sanctions = self.sanctions
        if sanctions is None:
            return
        try:
            matches = self._search_screening_name(name, "Firma")
            for director in result.hr_directors:
                director_name = director.get("name")
                if isinstance(director_name, str):
                    matches.extend(self._search_screening_name(director_name, "Geschäftsführer"))
            for shareholder in result.hr_shareholders:
                shareholder_name = shareholder.get("name")
                if isinstance(shareholder_name, str):
                    matches.extend(self._search_screening_name(shareholder_name, "Gesellschafter"))
            result.sanctions_matches = matches
            result.sanctions_checked_at = sanctions.loaded_at
            result.sanctions_status = "TREFFER" if matches else "KEIN_TREFFER"
            self._log_sanctions_summary(matches, result)
        except Exception as exc:
            log.error("  [SANCTIONS] Fehler: %s", exc)
            result.sanctions_status = "FEHLER"

    def _search_screening_name(
        self: CompanyResearchContext, name: str, role: str
    ) -> list[dict[str, object]]:
        if not name or len(name) <= 3:
            return []
        sanctions = self.sanctions
        if sanctions is None:
            return []
        log.info("  [SANCTIONS] Prüfe %s '%s'...", role, name)
        matches = sanctions.search(name)
        for match in matches:
            match["geprüft_als"] = role
            match["suchbegriff"] = name
        return matches

    @staticmethod
    def _log_sanctions_summary(matches: list[dict[str, object]], result: CompanyResult) -> None:
        check_count = 1 + len(result.hr_directors) + len(result.hr_shareholders)
        if matches:
            log.warning(
                "  [SANCTIONS] ⚠ %s potenzielle Treffer (%s Namen geprüft)!",
                len(matches),
                check_count,
            )
        else:
            log.info("  [SANCTIONS] Keine Treffer (%s Namen geprüft)", check_count)


class _InsolvencyQueryMixin:
    def _query_insolvency(
        self: CompanyResearchContext,
        name: str,
        vorhaben: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None = None,
    ) -> None:
        if self.insolvency:
            try:
                log.info(f"  [INSOLVENZ] Prüfe '{name}'...")
                matches = self.insolvency.search(name)
                result.insolvency_matches = matches
                result.insolvency_checked_at = datetime.now().strftime("%Y-%m-%d %H:%M")
                result.insolvency_status = "TREFFER" if matches else "KEIN_TREFFER"
                if matches:
                    log.warning(f"  [INSOLVENZ] ⚠ {len(matches)} Treffer!")
                else:
                    log.info("  [INSOLVENZ] Keine Treffer")
            except Exception as e:
                log.error(f"  [INSOLVENZ] Fehler: {e}")
                result.insolvency_status = "FEHLER"
