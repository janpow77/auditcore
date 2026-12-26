"""Laufnachweis und Bericht verwenden dieselben Endstände."""

import pytest

from auditcore_flowstat_catalog import Step, describe_step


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
