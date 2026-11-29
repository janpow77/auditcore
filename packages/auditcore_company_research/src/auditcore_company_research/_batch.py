"""_BatchQueryMixin methods."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Protocol

from ._shared import log
from .models import CompanyResult


class _BatchQueryContext(Protocol):
    def query(
        self, project: dict[str, object], hr_features: dict[str, object] | None = None
    ) -> CompanyResult: ...


class _BatchQueryMixin:
    def batch_query(
        self: _BatchQueryContext,
        vorhaben_list: list[dict[str, object]],
        delay_between: float = 2.0,
        hr_features: dict[str, object] | None = None,
    ) -> list[CompanyResult]:
        """Fragt alle Quellen für eine Liste von Vorhaben ab."""
        results = []
        total = len(vorhaben_list)

        log.info(f"Starte Batch-Abfrage für {total} Vorhaben...")
        for i, v in enumerate(vorhaben_list, 1):
            log.info(f"\n{'=' * 60}")
            log.info(f"[{i}/{total}] {v.get('name', '???')}")
            log.info(f"{'=' * 60}")

            try:
                r = self.query(v, hr_features)
                results.append(r)

                log.info("  → %s", " | ".join(_result_status_parts(r)))

            except Exception as e:
                log.error(f"  FATAL: {e}")
                results.append(
                    CompanyResult(
                        company_name=(name if isinstance((name := v.get("name")), str) else "???"),
                        query_timestamp=datetime.now().isoformat(),
                    )
                )

            # Rate-Limiting
            if i < total:
                time.sleep(delay_between)

        log.info(f"\nBatch abgeschlossen: {len(results)}/{total} Ergebnisse")
        return results


def _result_status_parts(result: CompanyResult) -> list[str]:
    natura_count = len(result.natura_ffh_nearby) + len(result.natura_spa_nearby)
    entries = [
        (result.tam_status, f"TAM:{result.tam_total}"),
        (result.hr_status, f"HR:{result.hr_status[:3]}"),
        (result.natura_status, f"NAT:{natura_count}"),
        (result.kohesio_status, f"KOH:{result.kohesio_total}"),
        (result.ted_status, f"TED:{result.ted_total}"),
        (result.had_status, f"HAD:{result.had_total}"),
        (result.sanctions_status, f"SANK:{len(result.sanctions_matches)}"),
        (result.insolvency_status, f"INSO:{len(result.insolvency_matches)}"),
    ]
    return [label for status, label in entries if status != "NICHT_GEPRÜFT"]
