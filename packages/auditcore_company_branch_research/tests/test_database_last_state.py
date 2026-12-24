"""Letzter Stand der Firmendatenbank: gespeichert, bei Ausfall genutzt, immer gekennzeichnet."""

from pathlib import Path

import pytest
from company_database_server import company_server, firm
from test_database_local import row
from test_database_search import QUERY, codes, direct, linked

from auditcore_company_branch_research.database import (
    CompanyQuery,
    CompanySearch,
    LocalDatabase,
    SourceError,
)


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "firmen.sqlite"


def kinds(answer) -> dict[str, str]:
    return {hit.name: hit.origin.kind for hit in answer.data}


def test_outage_uses_the_last_state_and_fetches_directly(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        search = CompanySearch(settings)
        live = search.search(QUERY)
        search.company("db|testbestand|f1")
        search.records("db|testbestand|f1")
    assert set(kinds(live).values()) == {"firmendatenbank"}
    # Ein neuer Prozess, die Firmendatenbank ist weg, der direkte Abruf läuft.
    search = CompanySearch(settings, direct(row()))
    answer = search.search(QUERY)
    assert (
        kinds(answer)
        == {
            **{hit.name: "letzter_stand" for hit in live.data},
            "Muster Enzyme GmbH": "lokale_datenbank",
        }
        or kinds(answer)["Muster Enzyme GmbH"] == "lokale_datenbank"
    )
    assert codes(answer) == ["letzter_stand"] and not answer.complete
    assert "nicht erreichbar" in answer.summary() and "vom 30.11.2026" in answer.summary()
    label = answer.data[0].origin.label()
    assert label.startswith("Letzter Stand der Firmendatenbank, testbestand, Stand 2026-11-30")
    company = search.company("db|testbestand|f1")
    assert company.data and codes(company) == ["letzter_stand"]
    records = search.records("db|testbestand|f1")
    assert len(records.data) == 2 and codes(records) == ["letzter_stand"]


def test_same_company_from_both_ways_appears_once(path: Path) -> None:
    with company_server() as server:
        server.firms = [firm(1, "Muster Enzyme GmbH")]
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
    answer = CompanySearch(settings, direct(row())).search(QUERY)
    assert len(answer.data) == 1
    assert "Auch in eigenen Funden" in answer.data[0].notes and len(answer.data[0].keys) > 1
    assert {origin.kind for origin in answer.origins} >= {"letzter_stand", "direkter_abruf"}


def test_without_a_last_state_hint_and_direct_fetch_remain(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
    # Gespeichert ist der Stand je Anfrage, eine andere Suche hat keinen.
    answer = CompanySearch(settings, direct(row())).search(CompanyQuery("Muster"))
    assert set(kinds(answer).values()) <= {"direkter_abruf", "lokale_datenbank"}
    assert codes(answer) == ["nicht_erreichbar"]
    assert "Ein früherer Stand ist nicht gespeichert." in answer.summary()


def test_refused_login_does_not_open_the_last_state(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.raw = lambda handler: handler.send_body(403, b"") or True
        answer = CompanySearch(settings).search(QUERY)
    assert answer.data == () and "anmeldung_abgelehnt" in codes(answer)


def test_only_the_latest_complete_state_is_kept(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.firms = [firm(2)]
        CompanySearch(settings).search(QUERY)
    assert list(kinds(CompanySearch(settings).search(QUERY))) == ["Beispiel Enzyme 2 GmbH"]


def test_broken_off_answer_is_completed_from_the_last_state(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.change = lambda name, page, value: value if page == 0 else None
        answer = CompanySearch(settings).search(QUERY)
    assert sorted(kinds(answer).values()) == ["firmendatenbank", "firmendatenbank", "letzter_stand"]
    assert codes(answer) == ["abbruch", "letzter_stand", "direkter_abruf_fehlt"]


def test_down_database_is_asked_only_once(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with company_server() as server:
        settings = linked(path, server)
    search, asked = CompanySearch(settings), []
    assert search.remote is not None
    transport = search.remote._transport
    request = transport.request
    monkeypatch.setattr(transport, "request", lambda *a: asked.append(a) or request(*a))
    for _ in range(3):
        search.search(QUERY)
    assert len(asked) == 1


def test_unusable_local_file_does_not_stop_the_search(path: Path) -> None:
    path.write_bytes(b"keine Datenbank, sondern etwas ganz anderes" * 50)
    with company_server() as server:
        settings = linked(path, server)
        live = CompanySearch(settings).search(QUERY)
    assert len(live.data) == 3
    assert "letzter_stand_nicht_gespeichert" in [entry.code for entry in live.limitations]
    assert CompanySearch(settings).search(QUERY).data == ()


def test_unreadable_state_counts_as_missing(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        CompanySearch(settings).company("db|testbestand|f1")
    with LocalDatabase(path).file.write() as link:
        link.execute("UPDATE last_state SET pages = '[{}]'")
    search = CompanySearch(settings)
    assert search.search(QUERY).data == ()
    with pytest.raises(SourceError):
        search.remote.company("db|testbestand|f1")
