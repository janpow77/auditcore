"""Synthetic tests for injected service boundaries."""

from __future__ import annotations

import requests

from auditcore_company_research.clients.natura import _NaturaClient
from auditcore_company_research.company_records import CompanyRecords
from auditcore_company_research.models import CompanyResult, HADNotice, TAMAward, TEDNotice


def test_public_result_models_keep_dataclass_behavior() -> None:
    result = CompanyResult(company_name="Example Ltd")
    award = TAMAward(beneficiary_name="Example Ltd")
    ted = TEDNotice(publication_number="2026/S-001")
    had = HADNotice(titel="Synthetic notice")

    assert result.company_name == "Example Ltd"
    assert result.tam_awards == []
    assert award.beneficiary_name == "Example Ltd"
    assert ted.publication_number == "2026/S-001"
    assert had.titel == "Synthetic notice"
    assert result.to_dict()["company_name"] == "Example Ltd"


def test_natura_client_uses_injected_geocoder_and_cache() -> None:
    calls: list[tuple[float, float, int]] = []

    def cache_lookup(
        latitude: float, longitude: float, buffer_meters: int
    ) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
        calls.append((latitude, longitude, buffer_meters))
        return ([{"code": "FFH-1"}], [{"code": "SPA-1"}])

    client = _NaturaClient(
        requests.Session(),
        buffer_meters=750,
        geocoder=lambda _location: (50.1, 8.6),
        cache_lookup=cache_lookup,
    )

    latitude, longitude, ffh, spa = client.check("Example City")

    assert (latitude, longitude) == (50.1, 8.6)
    assert ffh == [{"code": "FFH-1"}]
    assert spa == [{"code": "SPA-1"}]
    assert calls == [(50.1, 8.6, 750)]


def test_company_records_exposes_natura_callback_constructor() -> None:
    def cache_lookup(
        _latitude: float, _longitude: float, _buffer: int
    ) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
        return [], []

    records = CompanyRecords(
        enable_tam=False,
        enable_handelsregister=False,
        enable_kohesio=False,
        enable_ted=False,
        enable_had=False,
        enable_sanctions=False,
        enable_insolvency=False,
        enable_gleif=False,
        enable_lobbyregister=False,
        enable_eu_transparency=False,
        geocoder=lambda _location: (50.0, 8.0),
        natura_cache_lookup=cache_lookup,
    )

    assert records.natura is not None
    assert records.natura.cache_lookup is cache_lookup


def _records_without_external_sources() -> CompanyRecords:
    return CompanyRecords(
        enable_tam=False,
        enable_handelsregister=False,
        enable_natura=False,
        enable_kohesio=False,
        enable_ted=False,
        enable_had=False,
        enable_sanctions=False,
        enable_insolvency=False,
        enable_gleif=False,
        enable_lobbyregister=False,
        enable_eu_transparency=False,
    )


def test_query_dispatches_without_external_sources() -> None:
    result = _records_without_external_sources().query(
        {"name": "Example Ltd", "address": "1 Example Street"}
    )

    assert result.company_name == "Example Ltd"
    assert result.location == "1 Example Street"
    assert result.query_timestamp
    assert result.tam_status == "NICHT_GEPRÜFT"


def test_batch_query_preserves_input_order_without_external_sources() -> None:
    records = _records_without_external_sources()

    results = records.batch_query([{"name": "First Ltd"}, {"name": "Second Ltd"}], delay_between=0)

    assert [result.company_name for result in results] == ["First Ltd", "Second Ltd"]


def test_dispatcher_uses_injected_transparency_lookup() -> None:
    lookup_calls: list[str] = []

    def lookup(name: str) -> dict[str, object]:
        lookup_calls.append(name)
        return {
            "status": "TREFFER",
            "treffer": [{"name": name}],
            "datenstand": {"date": "2026-11-01"},
            "vorbehalte": [],
        }

    records = CompanyRecords(
        enable_tam=False,
        enable_handelsregister=False,
        enable_natura=False,
        enable_kohesio=False,
        enable_ted=False,
        enable_had=False,
        enable_sanctions=False,
        enable_insolvency=False,
        enable_gleif=False,
        enable_lobbyregister=False,
        eu_transparency_lookup=lookup,
    )

    result = records.query({"name": "Example Ltd"})

    assert lookup_calls == ["Example Ltd"]
    assert result.eu_transparency_status == "TREFFER"
    assert result.eu_transparency_data == [{"name": "Example Ltd"}]
