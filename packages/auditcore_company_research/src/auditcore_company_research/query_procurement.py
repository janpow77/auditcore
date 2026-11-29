"""Procurement source query operations."""

from __future__ import annotations

from ._protocols import CompanyResearchContext
from ._shared import log
from .models import CompanyResult


class _TEDQueryMixin:
    def _query_ted(
        self: CompanyResearchContext,
        name: str,
        vorhaben: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None = None,
    ) -> None:
        if self.ted:
            try:
                log.info(f"  [TED] Suche '{name}'...")
                notices = self.ted.search(name, self.country)
                result.ted_notices = notices
                result.ted_total = len(notices)
                result.ted_total_value = sum(
                    float(n.estimated_value)
                    for n in notices
                    if n.estimated_value
                    and n.estimated_value.replace(".", "").replace("-", "").isdigit()
                )
                result.ted_status = "TREFFER" if notices else "KEIN_TREFFER"
            except Exception as e:
                log.error(f"  [TED] Fehler: {e}")
                result.ted_status = "FEHLER"


class _HADQueryMixin:
    def _query_had(
        self: CompanyResearchContext,
        name: str,
        vorhaben: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None = None,
    ) -> None:
        if self.had:
            try:
                log.info(f"  [HAD] Suche '{name}'...")
                notices = self.had.search(name)
                result.had_notices = notices
                result.had_total = len(notices)
                result.had_status = "TREFFER" if notices else "KEIN_TREFFER"
            except Exception as e:
                log.error(f"  [HAD] Fehler: {e}")
                result.had_status = "FEHLER"
