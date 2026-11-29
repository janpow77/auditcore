"""Structural interfaces shared by the company research mixins."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

from .clients.handelsregister import _HandelsregisterClient
from .clients.insolvency import _InsolvencyClient
from .clients.kohesio import _KohesioClient
from .clients.natura import _NaturaClient
from .clients.public_registers import _GLEIFClient, _LobbyregisterClient
from .clients.sanctions import _SanctionsClient
from .clients.tam import _TAMClient
from .clients.tenders import _HADClient, _TEDClient
from .models import CompanyResult

if TYPE_CHECKING:
    import pandas as pd


class CompanyResearchContext(Protocol):
    """State and methods required by the pipeline mixins."""

    country: str
    tam: _TAMClient | None
    hr: _HandelsregisterClient | None
    natura: _NaturaClient | None
    kohesio: _KohesioClient | None
    ted: _TEDClient | None
    had: _HADClient | None
    sanctions: _SanctionsClient | None
    insolvency: _InsolvencyClient | None
    gleif: _GLEIFClient | None
    lobby: _LobbyregisterClient | None
    eu_transparency: bool
    eu_transparency_lookup: Callable[[str], dict[str, object]] | None

    def query(
        self, project: dict[str, object], hr_features: dict[str, object] | None = None
    ) -> CompanyResult: ...

    def _collect_flags(self, results: list[CompanyResult]) -> list[dict[str, str]]: ...

    def generate_natura_map(
        self,
        results: list[CompanyResult],
        vorhaben_list: list[dict[str, object]] | None = None,
        buffer_meters: int | None = None,
        save_html: str | None = None,
    ) -> object | None: ...

    def to_summary_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame: ...

    def to_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame: ...

    def to_ted_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame: ...

    def to_had_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame: ...

    def to_directors_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame: ...

    def to_shareholders_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame: ...

    def to_financial_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame: ...

    def to_sanctions_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame: ...

    def to_insolvency_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame: ...

    def _search_screening_name(self, name: str, role: str) -> list[dict[str, object]]: ...

    def _log_sanctions_summary(
        self, matches: list[dict[str, object]], result: CompanyResult
    ) -> None: ...

    def _get_hr_details(
        self,
        name: str,
        found: dict[str, object],
        features: dict[str, object] | None,
    ) -> dict[str, object] | None: ...

    def _apply_hr_details(self, details: dict[str, object], result: CompanyResult) -> None: ...

    def _set_hr_registration(self, details: dict[str, object], result: CompanyResult) -> None: ...

    def _set_hr_people(self, details: dict[str, object], result: CompanyResult) -> None: ...

    def _set_hr_financials(self, details: dict[str, object], result: CompanyResult) -> None: ...

    def _normalize_shareholders(
        self, raw: object, result: CompanyResult
    ) -> list[dict[str, object]]: ...

    def _natura_locations(
        self, project: dict[str, object], result: CompanyResult
    ) -> list[tuple[str, str]]: ...

    def _format_hr_address(self, address: object) -> str: ...

    def _collect_natura_areas(
        self, locations: list[tuple[str, str]], result: CompanyResult
    ) -> tuple[list[dict[str, object]], list[dict[str, object]]]: ...

    def _append_natura_check(
        self,
        label: str,
        location: str,
        result: CompanyResult,
        ffh: list[dict[str, object]],
        spa: list[dict[str, object]],
        seen_ffh: set[object],
        seen_spa: set[object],
    ) -> None: ...

    def _extend_unique_areas(
        self,
        target: list[dict[str, object]],
        source: list[dict[str, object]],
        label: str,
        seen: set[object],
    ) -> None: ...
