"""Natura source client."""

from __future__ import annotations

import re
from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from typing import TypeAlias, cast

import requests

from .._shared import log

NaturaRecord: TypeAlias = dict[str, object]
NaturaCacheLookup: TypeAlias = Callable[
    [float, float, int], tuple[list[NaturaRecord], list[NaturaRecord]]
]


class _NaturaClient:
    """Abfrage von NATURA 2000-Schutzgebieten via BfN-WFS."""

    WFS_URL = "https://geodienste.bfn.de/ogc/wfs/schutzgebiet"

    def __init__(
        self,
        session: requests.Session,
        buffer_meters: int = 2000,
        geocoder: Callable[[str], tuple[float, float] | None] | None = None,
        cache_lookup: NaturaCacheLookup | None = None,
    ):
        self.session = session
        self.buffer_meters = buffer_meters
        self.geocoder = geocoder
        self.cache_lookup = cache_lookup
        # Load geocoding cache (avoids slow Nominatim rate-limiting)
        self._geocode_cache: dict[str, list[float]] = {}
        try:
            cache_path = Path(__file__).parent / "data" / "geocode_cache.json"
            if cache_path.exists():
                import json as _json

                self._geocode_cache = _json.loads(cache_path.read_text(encoding="utf-8"))
                log.info(f"Geocode cache loaded: {len(self._geocode_cache)} entries")
        except Exception:
            pass

    def geocode(self, location: str) -> tuple[float, float]:
        """Geocodiert einen Ortsnamen über Nominatim.

        Bei Misserfolg wird automatisch ein Fallback versucht:
        volle Adresse → PLZ + Stadt → nur Stadt.
        Nutzt lokalen Cache wenn vorhanden.
        """
        # Check local cache first
        if location in self._geocode_cache:
            lat, lng = self._geocode_cache[location]
            return lat, lng
        # Varianten: Originaladresse → PLZ+Stadt → nur Stadt
        variants = [location]
        # PLZ extrahieren (5-stellig) und Stadt danach
        plz_match = re.search(r"(\d{5})\s+(.+?)$", location)
        if plz_match:
            variants.append(f"{plz_match.group(1)} {plz_match.group(2)}")
            variants.append(plz_match.group(2))

        if self.geocoder is None:
            log.warning("Kein Geocoder konfiguriert; NATURA-Prüfung wird übersprungen")
            return 0.0, 0.0

        for loc in variants:
            try:
                treffer = self.geocoder(loc)
            except (RuntimeError, ValueError) as e:
                log.error(f"Geocoding-Fehler für '{loc}': {e}")
                continue
            if treffer:
                lat, lng = treffer
                if loc != location:
                    log.info(f"  Geocoding-Fallback: '{loc}' → ({lat:.5f}, {lng:.5f})")
                return lat, lng

        log.warning(f"Geocoding fehlgeschlagen für '{location}'")
        return 0.0, 0.0

    def query_wfs(self, lat: float, lng: float, type_name: str) -> list[dict[str, object]]:
        """Fragt den BfN-WFS nach Schutzgebieten im Umkreis ab."""
        areas: list[NaturaRecord] = []
        if lat == 0.0 and lng == 0.0:
            return areas

        # Buffer in Grad umrechnen (grob: 1° ≈ 111km)
        buf_deg = self.buffer_meters / 111000.0
        # WFS 2.0 + EPSG:4326: BBOX-Reihenfolge ist lat,lon (nicht lon,lat!)
        bbox = f"{lat - buf_deg},{lng - buf_deg},{lat + buf_deg},{lng + buf_deg}"

        try:
            params = {
                "service": "WFS",
                "version": "2.0.0",
                "request": "GetFeature",
                "typeName": type_name,
                "outputFormat": "GEOJSON",
                "srsName": "EPSG:4326",
                "bbox": f"{bbox},EPSG:4326",
                "count": "50",
            }
            resp = self.session.get(self.WFS_URL, params=params, timeout=30)
            if resp.status_code == 200:
                data = resp.json()
                for feat in data.get("features", []):
                    props = feat.get("properties", {})
                    geom = feat.get("geometry", {}) if isinstance(feat, dict) else {}
                    distance_m = self._distance_to_geometry_m(lat, lng, geom)
                    # BfN-WFS Property-Namen: Gebietsname, Gebietsnummer, FLAECHE
                    areas.append(
                        {
                            "name": props.get(
                                "Gebietsname", props.get("NAME", props.get("name", ""))
                            ),
                            "code": props.get(
                                "Gebietsnummer",
                                props.get("SITECODE", props.get("cdda_code", "")),
                            ),
                            "area_ha": props.get(
                                "FLAECHE", props.get("AREAHA", props.get("area_ha", ""))
                            ),
                            "type": type_name,
                            "entfernung_meter": distance_m,
                        }
                    )
        except Exception as e:
            log.error(f"WFS-Fehler für {type_name}: {e}")

        return areas

    @staticmethod
    def _distance_to_geometry_m(
        lat: float, lng: float, geometry: dict[str, object]
    ) -> float | None:
        """Abstand zum nächsten Rand der Fläche in Metern (auditcore_geo).

        Entscheidung D4 vom 23.09.2026: Kantenabstand statt Abstand zum
        nächsten Stützpunkt (GEO-C09) – gemeldete Abstände werden bei langen
        Kanten kleiner; 0,0 innerhalb der Fläche oder auf dem Rand. Eine
        unbrauchbare Geometrie ergibt ``None`` statt 0,0 („im Gebiet“,
        GEO-C06). Erdmodell 6 371 000 m wie bisher.
        """
        geo = import_module("auditcore_geo")
        sphere_radius_km = cast(float, geo.KUGEL_6371_KM)
        area_from_geojson = cast(
            Callable[[dict[str, object]], object | None],
            geo.flaeche_aus_geojson,
        )
        point_factory = cast(Callable[[float, float], object], geo.Punkt)
        edge_distance = cast(Callable[[object, object, float], float], geo.randabstand_m)

        try:
            area = area_from_geojson(geometry)
        except ValueError:
            area = None
        try:
            point = point_factory(float(lat), float(lng))
        except (TypeError, ValueError):
            return None
        if area is None:
            return None
        distance = edge_distance(point, area, sphere_radius_km)
        return round(float(distance), 1)

    def check(
        self, location: str
    ) -> tuple[float, float, list[dict[str, object]], list[dict[str, object]]]:
        """Prüft FFH- und Vogelschutzgebiete für einen Standort."""
        lat, lng = self.geocode(location)
        if lat == 0.0:
            return 0.0, 0.0, [], []

        # Use local cache if available (instant, no network)
        if self.cache_lookup is not None:
            ffh, spa = self.cache_lookup(lat, lng, self.buffer_meters)
            return lat, lng, ffh, spa

        # Fallback: BfN WFS (slow, network-dependent)
        ffh = self.query_wfs(lat, lng, "bfn_sch_Schutzgebiet:Fauna_Flora_Habitat_Gebiete")
        spa = self.query_wfs(lat, lng, "bfn_sch_Schutzgebiet:Vogelschutzgebiete")

        return lat, lng, ffh, spa
