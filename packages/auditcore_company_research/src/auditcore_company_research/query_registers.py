"""Company registry query operations."""

from __future__ import annotations

from ._protocols import CompanyResearchContext
from ._shared import log
from .models import CompanyResult


class _GLEIFQueryMixin:
    def _query_gleif(
        self: CompanyResearchContext,
        name: str,
        vorhaben: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None = None,
    ) -> None:
        if self.gleif:
            try:
                log.info(f"  [GLEIF] Suche '{name}'...")
                matches = self.gleif.search(name)
                result.lei_data = matches
                result.gleif_status = "TREFFER" if matches else "KEIN_TREFFER"
            except Exception as e:
                log.error(f"  [GLEIF] Fehler: {e}")
                result.gleif_status = "FEHLER"


class _LobbyQueryMixin:
    def _query_lobby(
        self: CompanyResearchContext,
        name: str,
        vorhaben: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None = None,
    ) -> None:
        if self.lobby:
            try:
                log.info(f"  [LOBBY] Suche '{name}'...")
                matches = self.lobby.search(name)
                result.lobby_data = matches
                result.lobby_status = "TREFFER" if matches else "KEIN_TREFFER"
            except Exception as e:
                log.error(f"  [LOBBY] Fehler: {e}")
                result.lobby_status = "FEHLER"


class _TransparencyQueryMixin:
    def _query_eu_transparency(
        self: CompanyResearchContext,
        name: str,
        vorhaben: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None = None,
    ) -> None:
        if self.eu_transparency and self.eu_transparency_lookup:
            try:
                log.info(f"  [EU-TR] Suche '{name}' im Bestand...")
                status = self.eu_transparency_lookup(name)
                result.eu_transparency_status = str(status.get("status", "FEHLER"))
                result.eu_transparency_data = _record_list(status.get("treffer", []))
                result.eu_transparency_stand = _record(status.get("datenstand", {}))
                result.eu_transparency_vorbehalte = _string_list(status.get("vorbehalte", []))
            except Exception as e:
                log.error(f"  [EU-TR] Fehler: {e}")
                result.eu_transparency_status = "FEHLER"
        elif self.eu_transparency:
            result.eu_transparency_status = "NICHT_KONFIGURIERT"


def _record(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        return {}
    return {str(key): item for key, item in value.items()}


def _record_list(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    return [_record(item) for item in value]


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]
