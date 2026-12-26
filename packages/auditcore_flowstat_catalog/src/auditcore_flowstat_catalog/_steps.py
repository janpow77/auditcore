"""Art und Zustand eines protokollierten FlowStat-Schritts."""

from __future__ import annotations

from collections.abc import Sequence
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


def complete_trail(run_status: str | None, states: Sequence[str], node_count: int) -> bool:
    """Prüft Laufabschluss, Anzahl und Endstände der protokollierten Schritte."""
    return (
        run_status == "success"
        and bool(states)
        and len(states) == node_count
        and all(state in {"success", "uebernommen"} for state in states)
    )


_LABELS = {
    "queued": "In Warteschlange",
    "pending": "In Warteschlange",
    "running": "Läuft",
    "partial": "Teilweise",
    "warning": "Warnung",
    "success": "Erfolgreich",
    "error": "Fehler",
    "skipped": "Übersprungen",
    "paused": "Pausiert",
    "cancelled": "Abgebrochen",
    "not_reached": "Nicht erreicht",
    "uebernommen": "Übernommen",
}


def status_label(status: str) -> str:
    """Deutsche Bezeichnung des Lauf- oder Schrittstatus für Berichte."""
    return _LABELS.get(status, "Unbekannt")
