"""Public company research facade and backwards-compatible client exports."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from ._batch import _BatchQueryMixin
from ._dataframes import _DataframeMixin
from ._excel import _ExcelMixin
from ._exports import _ExportMixin
from ._flags import _FlagMixin
from ._natura_map import _NaturaMapMixin
from ._shared import _make_session, log
from .clients.handelsregister import _HandelsregisterClient
from .clients.insolvency import _InsolvencyClient
from .clients.kohesio import _KohesioClient
from .clients.natura import _NaturaClient
from .clients.public_registers import _GLEIFClient, _LobbyregisterClient
from .clients.sanctions import _SanctionsClient
from .clients.tam import _TAMClient
from .clients.tenders import _HADClient, _TEDClient
from .models import CompanyResult, HADNotice, TAMAward, TEDNotice  # noqa: F401
from .query_awards import _KohesioQueryMixin, _TAMQueryMixin
from .query_hr import _HRQueryMixin
from .query_natura import _NaturaQueryMixin
from .query_procurement import _HADQueryMixin, _TEDQueryMixin
from .query_registers import _GLEIFQueryMixin, _LobbyQueryMixin, _TransparencyQueryMixin
from .query_screening import _InsolvencyQueryMixin, _SanctionsQueryMixin


class CompanyRecords(
    _TAMQueryMixin,
    _HRQueryMixin,
    _NaturaQueryMixin,
    _KohesioQueryMixin,
    _TEDQueryMixin,
    _HADQueryMixin,
    _SanctionsQueryMixin,
    _InsolvencyQueryMixin,
    _GLEIFQueryMixin,
    _LobbyQueryMixin,
    _TransparencyQueryMixin,
    _BatchQueryMixin,
    _DataframeMixin,
    _ExcelMixin,
    _ExportMixin,
    _NaturaMapMixin,
    _FlagMixin,
):
    """Orchestrates public sources without depending on an application."""

    def __init__(
        self,
        country: str = "DE",
        region: str | None = None,
        handelsregister_api_key: str | None = None,
        enable_tam: bool = True,
        enable_handelsregister: bool = True,
        enable_natura: bool = True,
        enable_kohesio: bool = True,
        enable_ted: bool = True,
        enable_had: bool = True,
        enable_sanctions: bool = True,
        enable_insolvency: bool = True,
        enable_gleif: bool = True,
        enable_lobbyregister: bool = True,
        enable_eu_transparency: bool = True,
        natura_buffer_meters: int = 2000,
        hr_cache_dir: str | None = None,
        sanctions_cache_dir: str = ".sanctions_cache",
        geocoder: Callable[[str], tuple[float, float] | None] | None = None,
        natura_cache_lookup: Callable[
            [float, float, int], tuple[list[dict[str, object]], list[dict[str, object]]]
        ]
        | None = None,
        eu_transparency_lookup: Callable[[str], dict[str, object]] | None = None,
    ) -> None:
        self.country = country
        self.region = region
        self.session = _make_session()
        self._initialize_funding_clients(enable_tam, enable_kohesio)
        self._initialize_registry_clients(
            handelsregister_api_key,
            enable_handelsregister,
            hr_cache_dir,
            enable_natura,
            natura_buffer_meters,
            geocoder,
            natura_cache_lookup,
        )
        self._initialize_screening_clients(
            enable_ted,
            enable_had,
            enable_sanctions,
            sanctions_cache_dir,
            enable_insolvency,
            enable_gleif,
            enable_lobbyregister,
        )
        self.eu_transparency = enable_eu_transparency
        self.eu_transparency_lookup = eu_transparency_lookup
        self._log_enabled_sources()

    def _initialize_funding_clients(self, enable_tam: bool, enable_kohesio: bool) -> None:
        self.tam = _TAMClient(self.session) if enable_tam else None
        self.kohesio = _KohesioClient(self.session) if enable_kohesio else None

    def _initialize_registry_clients(
        self,
        api_key: str | None,
        enable_hr: bool,
        cache_dir: str | None,
        enable_natura: bool,
        buffer_meters: int,
        geocoder: Callable[[str], tuple[float, float] | None] | None,
        cache_lookup: Callable[
            [float, float, int], tuple[list[dict[str, object]], list[dict[str, object]]]
        ]
        | None,
    ) -> None:
        self.hr = (
            _HandelsregisterClient(api_key, _make_session(), cache_dir=cache_dir or "")
            if enable_hr and api_key
            else None
        )
        self.natura = (
            _NaturaClient(self.session, buffer_meters, geocoder, cache_lookup)
            if enable_natura
            else None
        )

    def _initialize_screening_clients(
        self,
        enable_ted: bool,
        enable_had: bool,
        enable_sanctions: bool,
        sanctions_cache_dir: str,
        enable_insolvency: bool,
        enable_gleif: bool,
        enable_lobby: bool,
    ) -> None:
        self.ted = _TEDClient(self.session) if enable_ted else None
        self.had = _HADClient(self.session) if enable_had else None
        self.sanctions = (
            _SanctionsClient(self.session, sanctions_cache_dir) if enable_sanctions else None
        )
        self.insolvency = _InsolvencyClient(self.session) if enable_insolvency else None
        self.gleif = _GLEIFClient(self.session) if enable_gleif else None
        self.lobby = _LobbyregisterClient(self.session) if enable_lobby else None

    def _log_enabled_sources(self) -> None:
        enabled = [
            f"TAM={bool(self.tam)}",
            f"HR={bool(self.hr)}",
            f"NATURA={bool(self.natura)}",
            f"Kohesio={bool(self.kohesio)}",
            f"TED={bool(self.ted)}",
            f"HAD={bool(self.had)}",
            f"SANK={bool(self.sanctions)}",
            f"INSO={bool(self.insolvency)}",
            f"GLEIF={bool(self.gleif)}",
            f"LOBBY={bool(self.lobby)}",
            f"EU-TR={self.eu_transparency}",
        ]
        log.info("CompanyRecords initialisiert: %s", " ".join(enabled))

    def research(self, name: str, address: str = "") -> CompanyResult:
        """Alias für query() zur Abwärtskompatibilität mit Notebooks."""
        return self.query({"name": name, "address": address})

    def query(
        self, project: dict[str, object], hr_features: dict[str, object] | None = None
    ) -> CompanyResult:
        """Queries every enabled source for one project."""
        name = str(project.get("name", ""))
        result = CompanyResult(
            company_name=name,
            location=str(project.get("location", project.get("address", ""))),
            query_timestamp=datetime.now().isoformat(),
        )
        self._query_funding_sources(name, project, result, hr_features)
        self._query_register_sources(name, project, result, hr_features)
        self._query_screening_sources(name, project, result, hr_features)
        return result

    def _query_funding_sources(
        self,
        name: str,
        project: dict[str, object],
        result: CompanyResult,
        features: dict[str, object] | None,
    ) -> None:
        self._query_tam(name, project, result, features)
        self._query_kohesio(name, project, result, features)

    def _query_register_sources(
        self,
        name: str,
        project: dict[str, object],
        result: CompanyResult,
        features: dict[str, object] | None,
    ) -> None:
        self._query_hr(name, project, result, features)
        self._query_natura(project, result)

    def _query_screening_sources(
        self,
        name: str,
        project: dict[str, object],
        result: CompanyResult,
        features: dict[str, object] | None,
    ) -> None:
        self._query_ted(name, project, result, features)
        self._query_had(name, project, result, features)
        self._query_sanctions(name, project, result, features)
        self._query_insolvency(name, project, result, features)
        self._query_gleif(name, project, result, features)
        self._query_lobby(name, project, result, features)
        self._query_eu_transparency(name, project, result, features)
