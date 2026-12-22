"""Public-file ingestion without network access or implied collaboration."""

from hashlib import sha256
from pathlib import Path

import pytest

from auditcore_company_branch_research.funding import harvest_funding

_SOURCE = "https://example.invalid/efre.csv"
_FILE = b"Firma;Titel;Ausgaben;Kennung\nBeispiel GmbH;Pilot;123,45;A-1\n"


@pytest.fixture
def funding_packages(monkeypatch: pytest.MonkeyPatch) -> None:
    packages = Path(__file__).resolve().parents[2]
    for name in ("auditcore_common", "auditcore_harvest", "auditcore_funding_sources"):
        src = packages / name / "src"
        if src.is_dir():
            monkeypatch.syspath_prepend(str(src))
        pytest.importorskip(name)


def _import(content: bytes, source: str = _SOURCE) -> list[dict[str, object]]:
    return harvest_funding(
        content,
        source=source,
        source_key="test_efre",
        file_name="test.csv",
        fund="EFRE",
        period="2021-2027",
        region="DE7",
        amount_kind="Gesamtkosten",
        field_mapping={
            "name": "Firma",
            "projekt": "Titel",
            "kosten": "Ausgaben",
            "aktenzeichen": "Kennung",
        },
    )


def test_local_source(funding_packages: None) -> None:
    rows = _import(_FILE)
    assert rows == _import(_FILE)
    (row,) = rows
    assert row["Name"] == "Beispiel GmbH"
    assert row["Projekt_ID"] == "A-1"
    assert row["Quelle"] == _SOURCE
    assert row["Einlesestatus"] == "complete"
    assert row["Dateihash"] == sha256(_FILE).hexdigest()
    assert row["Gebietsbezug"] == "Fördergebiet"
    assert row["Projekt_NUTS"] is None
    assert row["Betrag"] == "123.45"
    assert row["Betragsart"] == "Gesamtkosten"
    assert "Verbund" not in row and "Freigabe" not in row


def test_duplicates_are_reported(funding_packages: None) -> None:
    (row,) = _import(_FILE + _FILE.splitlines(keepends=True)[1])
    assert row["Einlesestatus"] == "partial"
    assert row["Einlesehinweise"] == 1


def test_invalid_file(funding_packages: None) -> None:
    with pytest.raises(ValueError):
        _import(b"xxx")


@pytest.mark.parametrize("source", ["file:///tmp/x", "http://example.org", "https://a@b.de/"])
def test_invalid_source(source: str) -> None:
    with pytest.raises(ValueError, match="HTTPS"):
        _import(_FILE, source)


def test_filter_is_not_evidence_of_fund(funding_packages: None) -> None:
    (row,) = _import(b"Firma;Titel;Ausgaben;Kennung;Fonds\nBeispiel GmbH;Pilot;123,45;A-1;ESF\n")
    assert row["Fondsfilter"] == "EFRE"
    assert "Fonds" not in row
