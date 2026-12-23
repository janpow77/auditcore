"""Übertragung eigener Funde: nur auf Aufruf, mit Vorschau, ohne Doppel und Projektdaten."""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from company_database_server import CompanyServer, company_server
from test_database_local import row

from auditcore_company_branch_research import Hit
from auditcore_company_branch_research.database import (
    CompanyQuery,
    LocalDatabase,
    RemoteDatabase,
    SourceError,
    preview,
    send,
    transfer,
)


@pytest.fixture
def server() -> Iterator[CompanyServer]:
    with company_server() as running:
        yield running


@pytest.fixture
def store(tmp_path: Path) -> LocalDatabase:
    return LocalDatabase(tmp_path / "firmen.sqlite")


def test_preview_sends_nothing_and_send_sends_exactly_that(
    server: CompanyServer, store: LocalDatabase
) -> None:
    store.save_rows([row(Datenstand="2026-01-01"), row("Zwei GmbH", Fundstelle="T-2")])
    remote = RemoteDatabase(server.connection())
    shown = preview(store, remote)
    assert [path for path, _ in server.requests] == ["/api/auskunft"]
    assert shown.summary() == (
        "2 Firmen mit 2 Belegen an „Testbestand“ vorschlagen. Lokal bleiben: keine Belege."
    )
    assert {receipt.result for receipt in send(store, remote, shown)} == {"angenommen"}
    assert server.proposals.keys() == {item.proposal.key for item in shown.items}


def test_repetition_creates_no_doubles(server: CompanyServer, store: LocalDatabase) -> None:
    store.save_rows([row()])
    remote = RemoteDatabase(server.connection())
    shown = preview(store, remote)
    # Der Server nimmt an, aber die Quittung geht verloren.
    server.change = lambda name, page, value: None if name == "vorschlag" else value
    with pytest.raises(SourceError):
        send(store, remote, shown)
    assert len(server.proposals) == 1 and store.transferred("testbestand") == set()
    server.change = lambda name, page, value: value
    assert [r.result for r in send(store, remote, preview(store, remote))] == ["bekannt"]
    assert len(server.proposals) == 1
    assert send(store, remote, shown) == ()
    again = preview(store, remote)
    assert again.items == () and again.kept == (("schon übertragen", 1),)
    # Nur der neue Beleg geht beim nächsten Mal mit.
    store.save_rows([row(Fundstelle="T-2")])
    later = preview(store, remote, record_sources={"Testliste"})
    assert [e.reference for item in later.items for e in item.proposal.evidence] == ["T-2"]


def test_search_terms_and_project_data_stay_local(
    server: CompanyServer, store: LocalDatabase
) -> None:
    store.save_rows(
        [
            row(
                Quelle="https://name:wort@example.org/liste?suche=GEHEIMBEGRIFF#GEHEIMBEGRIFF",
                Fundstelle="https://example.org/t/1?q=GEHEIMBEGRIFF",
                Projekt="GEHEIMBEGRIFF",
                Suchtext="GEHEIMBEGRIFF",
                Projektnummer="GEHEIMBEGRIFF",
                Treffer=(Hit("fachwort_titel", "GEHEIMBEGRIFF", "stark"),),
            )
        ]
    )
    query = CompanyQuery("GEHEIMBEGRIFF")
    store.save_run(query, "ohne", "0.0", store.search(query))
    remote = RemoteDatabase(server.connection())
    send(store, remote, preview(store, remote, record_sources={"Testliste"}))
    sent = json.dumps(server.requests)
    assert "GEHEIMBEGRIFF" not in sent and "wort" not in sent
    assert server.requests[-1][1][0]["belege"] == [
        {
            "quelle": "Testliste",
            "original_id": "https://example.org/t/1",
            "link": "https://example.org/liste",
        }
    ]


def test_what_stays_local_is_counted(server: CompanyServer, store: LocalDatabase) -> None:
    store.save_rows(
        [
            row(),
            row("Abgelehnt GmbH", Fundstelle="T-2"),
            row("Eigene Tabelle GmbH", Fundstelle="Zeile 3", Quelle=""),
            row("Andere Quelle GmbH", Fundstelle="T-4", Quellsystem="Zweitliste"),
            row("N" * 301, Fundstelle="T-5"),
        ]
    )
    rejected = store.search(CompanyQuery("Abgelehnt")).data[0]
    store.decide(rejected, "abgelehnt")
    remote = RemoteDatabase(server.connection())
    shown = preview(store, remote, sources={"Testliste"})
    assert shown.sources == (("Testliste", 1),)
    assert dict(shown.kept) == {
        "abgelehnt oder zurückgestellt": 1,
        "ohne öffentlichen Link": 1,
        "Quelle nicht ausgewählt": 1,
        "passt nicht zum Vertrag": 1,
    }
    assert "1 ohne öffentlichen Link" in shown.summary()


def test_target_must_match_and_accept(server: CompanyServer, store: LocalDatabase) -> None:
    store.save_rows([row()])
    remote = RemoteDatabase(server.connection())
    shown = preview(store, remote)
    server.accepts = False
    with pytest.raises(SourceError) as caught:
        send(store, remote, shown)
    assert caught.value.code == "vorschlag_gesperrt"
    server.accepts, server.stock = True, "anderer"
    with pytest.raises(SourceError) as caught:
        send(store, remote, shown)
    assert caught.value.code == "andere_firmendatenbank"
    assert server.proposals == {}


def test_many_proposals_travel_in_portions(server: CompanyServer, store: LocalDatabase) -> None:
    store.save_rows([row(f"Firma {n} GmbH", Fundstelle=f"T-{n}") for n in range(150)])
    remote = RemoteDatabase(server.connection())
    calls = 0

    def second_fails(name: str, page: int, value: dict[str, object]) -> object:
        nonlocal calls
        calls += name == "vorschlag"
        return None if name == "vorschlag" and calls == 2 else value

    shown = preview(store, remote)
    server.change = second_fails
    with pytest.raises(SourceError):
        send(store, remote, shown)
    assert len(store.transferred("testbestand")) == 100
    assert len(send(store, remote, shown)) == 50
    assert len(server.proposals) == 150


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("https://example.org:8443/a?b#c", "https://example.org:8443/a"),
        ("http://192.0.2.1/a", ""),
        ("https://rechner.lan/a", ""),
        ("https://rechner/a", ""),
        ("file:///home/a", ""),
        ("https://example.org:x/", ""),
        ("Eingangstabelle", ""),
    ],
)
def test_public_link(text: str, expected: str) -> None:
    assert transfer.public_link(text) == expected
