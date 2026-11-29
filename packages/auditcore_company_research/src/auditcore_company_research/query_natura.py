"""NATURA 2000 query result mapping."""

from __future__ import annotations

from ._protocols import CompanyResearchContext
from ._shared import log
from .models import CompanyResult


class _NaturaQueryMixin:
    def _query_natura(
        self: CompanyResearchContext, project: dict[str, object], result: CompanyResult
    ) -> None:
        natura = self.natura
        if natura is None:
            return
        try:
            locations = self._natura_locations(project, result)
            if not locations:
                result.natura_status = "KEIN_ORT"
                return
            ffh, spa = self._collect_natura_areas(locations, result)
            result.natura_ffh_nearby = ffh
            result.natura_spa_nearby = spa
            result.natura_in_protected_area = bool(ffh or spa)
            result.natura_status = "TREFFER" if ffh or spa else "KEIN_TREFFER"
        except Exception as exc:
            log.error("  [NATURA] Fehler: %s", exc)
            result.natura_status = "FEHLER"

    def _natura_locations(
        self: CompanyResearchContext, project: dict[str, object], result: CompanyResult
    ) -> list[tuple[str, str]]:
        locations: list[tuple[str, str]] = []
        hr_address = (
            self._format_hr_address(result.hr_address) if result.hr_status == "TREFFER" else ""
        )
        project_address = str(project.get("address", "") or "")
        work_location = str(project.get("location", "") or "")
        if hr_address:
            locations.append(("Firmenadresse (HR)", hr_address))
            if project_address and project_address.lower() not in hr_address.lower():
                locations.append(("Vorhaben-Adresse", project_address))
        elif project_address:
            locations.append(("Firmenadresse", project_address))
        if work_location and all(
            work_location.lower() not in item[1].lower() for item in locations
        ):
            locations.append(("Durchführungsort", work_location))
        return locations

    @staticmethod
    def _format_hr_address(address: object) -> str:
        if isinstance(address, dict):
            fields = [
                address.get("street", ""),
                address.get("zipCode", address.get("plz", "")),
                address.get("city", address.get("ort", "")),
            ]
            return " ".join(str(value) for value in fields if value).strip()
        return str(address or "").strip()

    def _collect_natura_areas(
        self: CompanyResearchContext,
        locations: list[tuple[str, str]],
        result: CompanyResult,
    ) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
        ffh: list[dict[str, object]] = []
        spa: list[dict[str, object]] = []
        seen_ffh: set[object] = set()
        seen_spa: set[object] = set()
        for label, location in locations:
            self._append_natura_check(label, location, result, ffh, spa, seen_ffh, seen_spa)
        return ffh, spa

    def _append_natura_check(
        self: CompanyResearchContext,
        label: str,
        location: str,
        result: CompanyResult,
        ffh: list[dict[str, object]],
        spa: list[dict[str, object]],
        seen_ffh: set[object],
        seen_spa: set[object],
    ) -> None:
        log.info("  [NATURA] Prüfe %s: '%s'...", label, location)
        natura = self.natura
        if natura is None:
            return
        latitude, longitude, found_ffh, found_spa = natura.check(location)
        result.natura_checks.append(
            {
                "label": label,
                "location_text": location,
                "lat": latitude,
                "lng": longitude,
                "ffh": found_ffh,
                "spa": found_spa,
            }
        )
        if latitude and not result.natura_lat:
            result.natura_lat, result.natura_lng = latitude, longitude
        self._extend_unique_areas(ffh, found_ffh, label, seen_ffh)
        self._extend_unique_areas(spa, found_spa, label, seen_spa)

    @staticmethod
    def _extend_unique_areas(
        target: list[dict[str, object]],
        source: list[dict[str, object]],
        label: str,
        seen: set[object],
    ) -> None:
        for area in source:
            code = area.get("code", "")
            if code not in seen:
                seen.add(code)
                enriched = dict(area)
                enriched["geprüft_für"] = label
                target.append(enriched)
