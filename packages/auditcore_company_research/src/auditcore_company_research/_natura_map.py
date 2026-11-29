"""Interactive NATURA map export."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, cast

from ._shared import log
from .clients.natura import _NaturaClient
from .models import CompanyResult


class _NaturaMapContext(Protocol):
    natura: _NaturaClient | None

    def _map_buffer(self, requested: int | None) -> int: ...

    def _map_coordinates(self, results: list[CompanyResult]) -> list[tuple[float, float]]: ...

    def _create_map(
        self, folium: _FoliumApi, coordinates: list[tuple[float, float]]
    ) -> _MapObject: ...

    def _create_feature_groups(self, folium: _FoliumApi, radius: int) -> dict[str, _MapGroup]: ...

    def _add_base_layers(self, folium: _FoliumApi, map_object: _MapObject) -> None: ...

    def _add_wms_layers(self, folium: _FoliumApi, map_object: _MapObject) -> None: ...

    def _add_result_markers(
        self,
        folium: _FoliumApi,
        results: list[CompanyResult],
        projects: list[dict[str, object]] | None,
        radius: int,
        groups: dict[str, _MapGroup],
    ) -> None: ...

    def _add_legend(self, folium: _FoliumApi, map_object: _MapObject, radius: int) -> None: ...


class _MapLayer(Protocol):
    def add_to(self, parent: object) -> _MapLayer: ...


class _MapGroup(_MapLayer, Protocol):
    def add_child(self, child: object) -> _MapGroup: ...


class _MapHtml(Protocol):
    def add_child(self, child: object) -> _MapHtml: ...


class _MapRoot(Protocol):
    html: _MapHtml


class _MapObject(_MapLayer, Protocol):
    def fit_bounds(
        self, bounds: list[tuple[float, float]], padding: tuple[int, int]
    ) -> _MapObject: ...

    def save(self, path: str) -> None: ...

    def get_root(self) -> _MapRoot: ...


class _FoliumApi(Protocol):
    Map: Callable[..., _MapObject]
    FeatureGroup: Callable[..., _MapGroup]
    LayerControl: Callable[..., _MapLayer]
    TileLayer: Callable[..., _MapLayer]
    WmsTileLayer: Callable[..., _MapLayer]
    Marker: Callable[..., _MapLayer]
    Circle: Callable[..., _MapLayer]
    Popup: Callable[..., object]
    Icon: Callable[..., object]
    Element: Callable[..., object]


class _NaturaMapMixin:
    def generate_natura_map(
        self: _NaturaMapContext,
        results: list[CompanyResult],
        vorhaben_list: list[dict[str, object]] | None = None,
        buffer_meters: int | None = None,
        save_html: str | None = None,
    ) -> object | None:
        """Create an interactive map of checked NATURA 2000 sites."""
        import folium

        folium_api = cast(_FoliumApi, folium)
        radius = self._map_buffer(buffer_meters)
        coordinates = self._map_coordinates(results)
        if not coordinates:
            log.warning("Keine geocodierten Standorte für Kartenanzeige.")
            return None
        map_object = self._create_map(folium_api, coordinates)
        groups = self._create_feature_groups(folium_api, radius)
        self._add_base_layers(folium_api, map_object)
        self._add_wms_layers(folium_api, map_object)
        self._add_result_markers(folium_api, results, vorhaben_list, radius, groups)
        for group in groups.values():
            group.add_to(map_object)
        folium_api.LayerControl(position="topright", collapsed=False).add_to(map_object)
        self._add_legend(folium_api, map_object, radius)
        if len(coordinates) > 1:
            map_object.fit_bounds(coordinates, padding=(30, 30))
        if save_html:
            map_object.save(save_html)
            log.info("Karte gespeichert: %s", save_html)
        return map_object

    def _map_buffer(self: _NaturaMapContext, requested: int | None) -> int:
        if requested:
            return requested
        configured = getattr(self, "_natura_buffer_meters", None)
        if isinstance(configured, int) and configured > 0:
            return configured
        natura = self.natura
        return natura.buffer_meters if natura else 5000

    @staticmethod
    def _map_coordinates(results: list[CompanyResult]) -> list[tuple[float, float]]:
        coordinates: list[tuple[float, float]] = []
        for result in results:
            for check in result.natura_checks:
                latitude, longitude = check.get("lat"), check.get("lng")
                if (
                    isinstance(latitude, (int, float))
                    and isinstance(longitude, (int, float))
                    and latitude != 0.0
                ):
                    coordinates.append((float(latitude), float(longitude)))
        return coordinates

    @staticmethod
    def _create_map(folium: _FoliumApi, coordinates: list[tuple[float, float]]) -> _MapObject:
        latitude = sum(point[0] for point in coordinates) / len(coordinates)
        longitude = sum(point[1] for point in coordinates) / len(coordinates)
        zoom = int(_zoom_for_coordinates(coordinates))
        return folium.Map(
            location=[latitude, longitude],
            zoom_start=zoom,
            tiles="OpenStreetMap",
            control_scale=True,
        )

    @staticmethod
    def _create_feature_groups(folium: _FoliumApi, radius: int) -> dict[str, _MapGroup]:
        return {
            "address": folium.FeatureGroup(name="📍 Firmenadresse (HR)", show=True),
            "project": folium.FeatureGroup(name="📍 Vorhaben-Adresse", show=True),
            "location": folium.FeatureGroup(name="📍 Durchführungsort", show=True),
            "buffer": folium.FeatureGroup(name=f"⭕ Puffer ({radius} m)", show=True),
        }

    @staticmethod
    def _add_base_layers(folium: _FoliumApi, map_object: _MapObject) -> None:
        folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            attr="Esri World Imagery",
            name="Satellit (Esri)",
            control=True,
        ).add_to(map_object)
        folium.TileLayer(
            tiles="https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
            attr="OpenTopoMap",
            name="Topographisch",
            control=True,
        ).add_to(map_object)

    @staticmethod
    def _add_wms_layers(folium: _FoliumApi, map_object: _MapObject) -> None:
        url = "https://geodienste.bfn.de/ogc/wms/schutzgebiet"
        layers = [
            ("Fauna_Flora_Habitat_Gebiete", "🟢 FFH-Gebiete (RL 92/43/EWG)", 0.55, True),
            ("Vogelschutzgebiete", "🔵 Vogelschutzgebiete (RL 2009/147/EG)", 0.55, True),
            ("Naturschutzgebiete", "🟤 Naturschutzgebiete", 0.45, False),
            ("Nationalparke", "🟡 Nationalparke", 0.45, False),
        ]
        for layer, name, opacity, visible in layers:
            folium.WmsTileLayer(
                url=url,
                layers=layer,
                name=name,
                fmt="image/png",
                transparent=True,
                version="1.3.0",
                overlay=True,
                control=True,
                show=visible,
                opacity=opacity,
            ).add_to(map_object)

    def _add_result_markers(
        self,
        folium: _FoliumApi,
        results: list[CompanyResult],
        projects: list[dict[str, object]] | None,
        radius: int,
        groups: dict[str, _MapGroup],
    ) -> None:
        for index, result in enumerate(results):
            project = projects[index] if projects and index < len(projects) else {}
            for check in result.natura_checks:
                if check["lat"]:
                    self._add_check_marker(folium, result, check, project, radius, groups)

    def _add_check_marker(
        self,
        folium: _FoliumApi,
        result: CompanyResult,
        check: dict[str, object],
        project: dict[str, object],
        radius: int,
        groups: dict[str, _MapGroup],
    ) -> None:
        label_value = check.get("label", "")
        label = label_value if isinstance(label_value, str) else ""
        ffh = check.get("ffh", [])
        spa = check.get("spa", [])
        areas = (ffh if isinstance(ffh, list) else []) + (spa if isinstance(spa, list) else [])
        colors = _marker_colors().get(label, _marker_colors()["Firmenadresse"])
        popup = _marker_popup(result, check, project, radius)
        marker = folium.Marker(
            location=[check["lat"], check["lng"]],
            popup=folium.Popup(popup, max_width=350),
            tooltip=f"{result.company_name} ({label})",
            icon=folium.Icon(
                color="red" if areas else colors["marker"],
                icon=colors["icon"],
                prefix="fa",
            ),
        )
        _marker_group(label, groups).add_child(marker)
        folium.Circle(
            location=[check["lat"], check["lng"]],
            radius=radius,
            color="#ff0000" if areas else colors["circle"],
            weight=2,
            fill=True,
            fill_color=colors["fill"],
            fill_opacity=0.08,
            dash_array="5,8" if not areas else None,
            tooltip=f"{label}: {radius}m Puffer",
        ).add_to(groups["buffer"])

    @staticmethod
    def _add_legend(folium: _FoliumApi, map_object: _MapObject, radius: int) -> None:
        html = _legend_html(radius)
        map_object.get_root().html.add_child(folium.Element(html))


def _zoom_for_coordinates(coordinates: list[tuple[float, float]]) -> int:
    if len(coordinates) == 1:
        return 13
    latitudes = [point[0] for point in coordinates]
    longitudes = [point[1] for point in coordinates]
    span = max(max(latitudes) - min(latitudes), max(longitudes) - min(longitudes))
    for threshold, zoom in ((0.05, 13), (0.2, 11), (1.0, 9), (3.0, 7)):
        if span < threshold:
            return zoom
    return 6


def _marker_colors() -> dict[str, dict[str, str]]:
    return {
        "Firmenadresse": {"marker": "blue", "icon": "home", "circle": "#3388ff", "fill": "#3388ff"},
        "Firmenadresse (HR)": {
            "marker": "darkblue",
            "icon": "building",
            "circle": "#2255cc",
            "fill": "#2255cc",
        },
        "Vorhaben-Adresse": {
            "marker": "cadetblue",
            "icon": "map-marker",
            "circle": "#5f9ea0",
            "fill": "#5f9ea0",
        },
        "Durchführungsort": {
            "marker": "red",
            "icon": "industry",
            "circle": "#ff4444",
            "fill": "#ff4444",
        },
    }


def _marker_group(label: str, groups: dict[str, _MapGroup]) -> _MapGroup:
    if label in ("Firmenadresse", "Firmenadresse (HR)"):
        return groups["address"]
    if label == "Vorhaben-Adresse":
        return groups["project"]
    return groups["location"]


def _marker_popup(
    result: CompanyResult, check: dict[str, object], project: dict[str, object], radius: int
) -> str:
    label_value = check.get("label", "")
    label = label_value if isinstance(label_value, str) else ""
    ffh = check.get("ffh", [])
    spa = check.get("spa", [])
    areas_ffh = (
        [item for item in ffh[:5] if isinstance(item, dict)] if isinstance(ffh, list) else []
    )
    areas_spa = (
        [item for item in spa[:5] if isinstance(item, dict)] if isinstance(spa, list) else []
    )
    lines = [
        "<div style='font-family:Arial;min-width:250px'>",
        f"<b style='font-size:13px'>{result.company_name}</b><br>",
        f"<i style='color:#666'>{label}</i><br>",
        f"<code>{check['location_text']}</code><br>",
        f"<b>Koordinaten:</b> {_float_value(check.get('lat')):.5f}, "
        f"{_float_value(check.get('lng')):.5f}<br>",
    ]
    _append_project_title(lines, project)
    _append_area_details(lines, areas_ffh, areas_spa, radius)
    lines.append("</div>")
    return "\n".join(lines)


def _append_project_title(lines: list[str], project: dict[str, object]) -> None:
    if project.get("project_title"):
        lines.append(f"<b>Vorhaben:</b> {project['project_title']}<br>")


def _append_area_details(
    lines: list[str], ffh: list[dict[str, object]], spa: list[dict[str, object]], radius: int
) -> None:
    if ffh or spa:
        lines.extend(
            [
                "<hr style='margin:4px 0'>",
                f"<b style='color:red'>⚠ NATURA 2000 – {len(ffh)} FFH, {len(spa)} SPA</b><br>",
            ]
        )
        lines.extend(f"🟢 FFH: {area['name']} ({area.get('code', '')})<br>" for area in ffh)
        lines.extend(f"🔵 SPA: {area['name']} ({area.get('code', '')})<br>" for area in spa)
    else:
        lines.append(
            f"<span style='color:green'>✓ Keine Schutzgebiete im {radius}m-Umkreis</span><br>"
        )


def _legend_html(radius: int) -> str:
    return f"""
    <div style="position:fixed; bottom:30px; left:10px; z-index:1000;
         background:white; padding:10px 14px; border-radius:6px;
         border:2px solid #999; font-family:Arial; font-size:12px;
         box-shadow:2px 2px 6px rgba(0,0,0,0.3); max-width:260px;">
    <b style="font-size:13px">NATURA 2000-Prüfung</b><br>
    <hr style="margin:4px 0"><b style="font-size:11px">Standorte</b><br>
    <span style="color:#2255cc">●</span> Firmenadresse (Handelsregister)<br>
    <span style="color:#3388ff">●</span> Firmenadresse (Vorhaben)<br>
    <span style="color:#5f9ea0">●</span> Vorhaben-Adresse<br>
    <span style="color:#ff4444">●</span> Durchführungsort<br>
    <span style="color:#ff0000">●</span> Im Schutzgebiet<br>
    <hr style="margin:4px 0"><b>Schutzgebiete (BfN-WMS)</b><br>
    FFH-Gebiete (RL 92/43/EWG)<br>Vogelschutzgebiete (RL 2009/147/EG)<br>
    <hr style="margin:4px 0">Puffer: {radius} m<br>
    Quelle: BfN-WMS (geodienste.bfn.de)<br>Adressen: Handelsregister.ai → Nominatim
    </div>"""


def _float_value(value: object) -> float:
    return float(value) if isinstance(value, (float, int)) else 0.0
