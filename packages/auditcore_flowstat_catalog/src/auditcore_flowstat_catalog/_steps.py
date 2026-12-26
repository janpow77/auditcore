"""Art und Zustand eines protokollierten FlowStat-Schritts."""

from __future__ import annotations

from typing import NamedTuple


class Step(NamedTuple):
    """Gespeicherte Art, Status und druckbarer Marker."""

    kind: str
    status: str
    marker: str


_MARKERS = {
    "error": "[FEHLER]",
    "skipped": "[UEBERSPRUNGEN]",
    "paused": "[PAUSIERT]",
    "cancelled": "[ABGEBROCHEN]",
    "not_reached": "[NICHT ERREICHT]",
    "uebernommen": "[ÜBERNOMMEN]",
}


def describe_step(step_type: str) -> Step:
    """Nur bekannte Statuszusätze abtrennen. Eigene Arten enthalten selbst einen Doppelpunkt."""
    kind, separator, suffix = step_type.rpartition(":")
    if separator and kind != "custom" and suffix in _MARKERS:
        return Step(kind, suffix, _MARKERS[suffix])
    if not step_type.strip():
        return Step("", "unknown", "[UNBEKANNT]")
    return Step(step_type, "success", "[OK]")
