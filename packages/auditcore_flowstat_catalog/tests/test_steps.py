"""Laufnachweis und Bericht verwenden dieselben Endstände."""

import pytest

from auditcore_flowstat_catalog import Step, complete_trail, describe_step, status_label


@pytest.mark.parametrize("kind", ["filter", "custom:abc", ""])
@pytest.mark.parametrize(
    ("status", "marker"),
    [
        ("cancelled", "[ABGEBROCHEN]"),
        ("not_reached", "[NICHT ERREICHT]"),
        ("paused", "[PAUSIERT]"),
        ("error", "[FEHLER]"),
        ("skipped", "[UEBERSPRUNGEN]"),
        ("uebernommen", "[ÜBERNOMMEN]"),
    ],
)
def test_step(kind: str, status: str, marker: str) -> None:
    assert describe_step(f"{kind}:{status}") == Step(kind, status, marker)


@pytest.mark.parametrize("kind", ["upload", "custom:abc", "custom:error"])
def test_plain_kind(kind: str) -> None:
    assert describe_step(kind) == Step(kind, "success", "[OK]")


def test_missing_kind() -> None:
    assert describe_step("  ").status == "unknown"
    assert describe_step("") == Step("", "unknown", "[UNBEKANNT]")


@pytest.mark.parametrize("run", ["cancelled", "paused", "running", "partial", "error", None])
def test_unfinished(run: str | None) -> None:
    assert not complete_trail(run, ["success"], 1)


def test_complete_trail() -> None:
    assert complete_trail("success", ["success", "uebernommen"], 2)
    assert not complete_trail("success", ["success"], 0)
    assert not complete_trail("success", [], 0)
    assert not complete_trail("success", ["skipped"], 1)
    assert not complete_trail("success", ["unknown"], 1)
    assert status_label("not_reached") == "Nicht erreicht"
    assert status_label("uebernommen") == "Übernommen"
    assert status_label("other") == "Unbekannt"
