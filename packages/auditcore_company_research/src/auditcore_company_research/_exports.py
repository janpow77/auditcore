"""_ExportMixin helper methods."""

from __future__ import annotations

import json

from ._protocols import CompanyResearchContext
from ._shared import log
from .models import CompanyResult


class _ExportMixin:
    def export_csv(self: CompanyResearchContext, results: list[CompanyResult], path: str) -> str:
        df = self.to_summary_dataframe(results)
        df.to_csv(path, index=False, encoding="utf-8-sig", sep=";")
        log.info(f"CSV exportiert: {path}")
        return path

    def export_json(self, results: list[CompanyResult], path: str) -> str:
        data = [r.to_dict() for r in results]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        log.info(f"JSON exportiert: {path}")
        return path
