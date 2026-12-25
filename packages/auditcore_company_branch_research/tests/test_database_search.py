"""Alle Betriebsarten, Ausfälle und ihre sichtbaren Folgen."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest
from company_database_server import SECRET, CompanyServer, company_server, firm
from test_database_local import row

from auditcore_company_branch_research.database import (
    Answer,
    CompanyQuery,
    CompanySearch,
    Connection,
    DirectResult,
    Limitation,
    LocalDatabase,
    LocalDatabaseError,
    Origin,
    Proposal,
    ProposalEvidence,
    Secret,
    Settings,
    SourceState,
)

QUERY = CompanyQuery("Enzyme")
OK = (SourceState("t", "Testliste", "ok", "2026-11-01", "2026-12-01T08:00:00Z"),)


@pytest.fixture
def server() -> Iterator[CompanyServer]:
    with company_server() as running:
        yield running


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "firmen.sqlite"


def direct(*rows: dict, sources: tuple[SourceState, ...] = OK):
    return lambda query: DirectResult(rows, sources)


def linked(path: Path, server: CompanyServer) -> Settings:
    return Settings(path, "lokal", server.connection())


def codes(answer: Answer[object]) -> list[str]:
    return [entry.code for entry in answer.limitations if entry.reduces]


def test_without_database_a_local_one_appears(path: Path) -> None:
    search = CompanySearch(Settings(path), direct(row()))
    answer = search.search(QUERY)
    assert answer.complete and path.exists()
    assert "lokale_datenbank_angelegt" in [entry.code for entry in answer.limitations]
    assert answer.data[0].status == "neu"
    assert "Direkter Abruf, Testliste, Stand 2026-11-01, abgerufen 2026-12-01" in [
        origin.label() for origin in answer.origins
    ]
    again = search.search(QUERY)
    assert again.data[0].status == "bekannt_offen"
    assert "lokale_datenbank_angelegt" not in [entry.code for entry in again.limitations]
    assert len(search.local().runs()) == 2


def test_direct_hits_stay_even_if_the_text_does_not_contain_the_term(path: Path) -> None:
    found = row("Muster Bio GmbH", Projekt="Fermentation", Treffer=())
    answer = CompanySearch(Settings(path), direct(found)).search(QUERY)
    assert [hit.name for hit in answer.data] == ["Muster Bio GmbH"]


def test_empty_only_means_none_after_a_complete_search(path: Path) -> None:
    complete = CompanySearch(Settings(path), direct()).search(QUERY)
    assert complete.complete and complete.summary() == "Nichts gefunden."

    def failing(query: CompanyQuery) -> DirectResult:
        raise ConnectionError("https://name:geheimwort@example.org")

    late = (SourceState("t", "Testliste", "fehler", note="Zeitgrenze"),)
    cases = {
        "direkter_abruf_fehlt": None,
        "direkter_abruf_fehlgeschlagen": failing,
        "quelle_unvollstaendig": direct(sources=late),
        "quellenstand_fehlt": direct(sources=()),
        "zeilen_unlesbar": direct({"Name": ""}, {"Name": "A", "x": object()}),
    }
    for code, fetch in cases.items():
        answer = CompanySearch(Settings(path), fetch).search(QUERY)
        assert codes(answer) == [code]
        assert answer.summary().startswith("Keine Aussage möglich: ")
        assert "geheimwort" not in answer.summary()


def test_database_on_this_machine_answers_alone(path: Path, server: CompanyServer) -> None:
    called = []
    search = CompanySearch(linked(path, server), lambda query: called.append(query))
    answer = search.search(QUERY)
    assert answer.complete and len(answer.data) == 3 and not called
    assert {hit.status for hit in answer.data} == {"in_firmendatenbank"}
    # Eigene Suchen stehen lokal, der Bestand der Firmendatenbank nicht.
    assert search.local().runs()[0]["hits"] == 3 and search.local().groups() == []


def test_database_in_the_network_needs_encryption_and_login(path: Path) -> None:
    connection = Connection("https://firmen.example.org", Secret(SECRET))
    assert CompanySearch(Settings(path, "netz", connection)).remote is not None
    with pytest.raises(ValueError, match="Unverschlüsselt"):
        Connection("http://firmen.example.org", Secret(SECRET))


def test_outage_falls_back_visibly(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
    search = CompanySearch(settings, direct(row()))
    answer = search.search(QUERY)
    assert [hit.name for hit in answer.data] == ["Muster Enzyme GmbH"]
    assert codes(answer) == ["nicht_erreichbar"] and not answer.complete
    assert "Gesucht wurde ohne Firmendatenbank." in answer.summary()
    nothing = CompanySearch(settings, direct()).search(CompanyQuery("Unbekanntes"))
    assert nothing.data == () and nothing.summary().startswith("Keine Aussage möglich")


def test_outage_in_the_middle_keeps_both(path: Path, server: CompanyServer) -> None:
    server.change = lambda name, page, value: value if page == 0 else None
    answer = CompanySearch(linked(path, server), direct(row())).search(QUERY)
    assert len(answer.data) == 3 and codes(answer) == ["abbruch"]
    assert [hit.origin.kind for hit in answer.data] == ["firmendatenbank"] * 2 + [
        "lokale_datenbank"
    ]


def test_wrong_version_and_login_fall_back_visibly(path: Path, server: CompanyServer) -> None:
    server.version = "2.0"
    assert codes(CompanySearch(linked(path, server), direct()).search(QUERY)) == [
        "fassung_unpassend"
    ]
    settings = Settings(path, "lokal", server.connection(secret=Secret("falsches-geheimnis")))
    answer = CompanySearch(settings, direct()).search(QUERY)
    assert codes(answer) == ["anmeldung_abgelehnt"]
    assert b"falsches-geheimnis" not in path.read_bytes()


def test_hint_of_the_operator_is_no_outage(path: Path, server: CompanyServer) -> None:
    server.notes = [{"text": "Testliste fehlt"}]
    answer = CompanySearch(linked(path, server)).search(QUERY)
    assert codes(answer) == ["hinweis_firmendatenbank"]


def test_own_finding_joins_only_a_unique_counterpart(path: Path, server: CompanyServer) -> None:
    server.firms = [firm(1, "Muster Enzyme GmbH"), firm(2, "Doppel Enzyme AG")]
    LocalDatabase(path).save_rows(
        [
            row(),
            row("Doppel Enzyme GmbH", Fundstelle="T-2"),
            row("Muster Enzyme GmbH", "Beispielheim", Fundstelle="T-3"),
            row("Muster Enzyme GmbH", "", Fundstelle="T-4"),
        ]
    )
    answer = CompanySearch(linked(path, server)).search(QUERY)
    joined = [hit for hit in answer.data if "Auch in eigenen Funden" in hit.notes]
    assert [hit.key for hit in joined] == ["db|testbestand|f1"]
    # Andere Rechtsform, anderer oder fehlender Ort: im Zweifel getrennt.
    assert len(answer.data) == 5


def test_own_decision_shows_on_database_hits(path: Path, server: CompanyServer) -> None:
    search = CompanySearch(linked(path, server))
    first = search.search(QUERY).data[0]
    search.decide(first, "abgelehnt", reason="kein Bezug")
    assert search.search(QUERY).data[0].status == "abgelehnt"
    search.decide(first, "offen")
    assert search.search(QUERY).data[0].status == "in_firmendatenbank"


def test_details_come_from_the_right_source(path: Path, server: CompanyServer) -> None:
    search = CompanySearch(linked(path, server))
    search.local().save_rows([row()], OK)
    shared, own = "db|testbestand|f1", "name|muster enzyme|musterstadt"
    for key, kind in ((shared, "firmendatenbank"), (own, "lokale_datenbank")):
        assert search.company(key).data and search.company(key).origins[0].kind == kind
        assert search.records(key).data and search.checks(key).data
    assert [state.key for state in search.source_states().data] == ["q1", "t"]
    alone = CompanySearch(Settings(path))
    assert [state.key for state in alone.source_states().data] == ["t"]
    missing = alone.company(shared)
    assert missing.data is None and codes(missing) == ["nicht_verknuepft"]


def test_proposals_stay_local(path: Path, server: CompanyServer) -> None:
    search = CompanySearch(linked(path, server))
    evidence = (ProposalEvidence("Testliste", "https://example.org/1"),)
    assert search.propose([Proposal("k", "Muster GmbH", evidence)]).data[0].result == "angenommen"
    assert server.requests == []


def test_broken_local_file_does_not_stop_the_search(path: Path, server: CompanyServer) -> None:
    path.write_bytes(b"kein SQLite, aber lang genug" * 40)
    before = path.read_bytes()
    alone = CompanySearch(Settings(path), direct(row(), row())).search(QUERY)
    assert codes(alone) == ["beschaedigt", "nicht_gespeichert"]
    assert [hit.origin.kind for hit in alone.data] == ["direkter_abruf"]
    search = CompanySearch(linked(path, server))
    assert len(search.search(QUERY).data) == 3
    with pytest.raises(LocalDatabaseError):
        search.decide(alone.data[0], "abgelehnt")
    assert path.read_bytes() == before


def test_unsaved_run_is_reported(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    search = CompanySearch(Settings(path), direct(row()))
    search.local()
    with closing(sqlite3.connect(path)) as link:
        link.execute(
            "CREATE TRIGGER voll BEFORE INSERT ON search_run BEGIN SELECT RAISE(ABORT, 'x'); END"
        )
    answer = search.search(QUERY)
    assert len(answer.data) == 1 and answer.limitations[-1].code == "nicht_gespeichert"


def test_upgrade_is_reported_once(path: Path) -> None:
    search = CompanySearch(Settings(path), direct())
    search.local().file.backup = Path("kopie.sqlite")
    codes_of = [[e.code for e in search.search(QUERY).limitations] for _ in range(2)]
    assert ["lokale_datenbank_aktualisiert" in found for found in codes_of] == [True, False]


def test_limit_applies_to_all_sources_together(path: Path, server: CompanyServer) -> None:
    LocalDatabase(path).save_rows([row()])
    answer = CompanySearch(linked(path, server)).search(CompanyQuery("Enzyme", limit=3))
    assert len(answer.data) == 3 and codes(answer) == ["treffer_begrenzt"]


def test_settings_from_configuration(tmp_path: Path) -> None:
    values = {
        "lokale_datenbank": str(tmp_path / "a.sqlite"),
        "betriebsart": "netz",
        "firmendatenbank": {"adresse": "https://firmen.example.org", "zeitgrenze_gesamt": 30},
        "rangfolge": {"firmenname": ["Register"]},
    }
    settings = Settings.read(values, Secret(SECRET))
    assert settings.connection and settings.connection.total == 30
    assert SECRET not in repr(settings)
    assert Settings.read({"lokale_datenbank": "a.sqlite"}).mode == "ohne"
    ca_file = {"adresse": "https://localhost", "zertifizierungsstelle": "ca.pem"}
    own = Settings.read({**values, "betriebsart": "lokal", "firmendatenbank": ca_file})
    assert own.connection and own.connection.ca_file == Path("ca.pem")


@pytest.mark.parametrize(
    ("change", "text"),
    [
        ({"betriebsart": "wolke"}, "Betriebsart"),
        ({"betriebsart": "netz"}, "Verbindung"),
        ({"firmendatenbank": {"adresse": "http://localhost"}}, "Verbindung"),
        ({"betriebsart": "netz", "firmendatenbank": {"adresse": "http://localhost"}}, "passt"),
        ({"firmendatenbank": "x"}, "Zuordnungen"),
        ({"firmendatenbank": {"zeitgrenze_lesen": 1}}, "adresse"),
        ({"firmendatenbank": {"adresse": "http://localhost", "seitengroesse": "9"}}, "ganze"),
        ({"firmendatenbank": {"geheimnis": SECRET}}, "geheimnis"),
        ({"lokale_datenbank": ""}, "Pfad"),
    ],
)
def test_wrong_settings(change: dict[str, object], text: str) -> None:
    with pytest.raises(ValueError, match=text) as caught:
        Settings.read({"lokale_datenbank": "a.sqlite", **change})
    assert SECRET not in str(caught.value)


@pytest.mark.parametrize("values", [{}, {"text": " "}, {"text": "x" * 201}, {"text": 1}])
def test_wrong_queries(values: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        CompanyQuery(**values)
    with pytest.raises(ValueError, match="Höchstzahl"):
        CompanyQuery("x", limit=0)


def test_labels_and_summary_of_single_answers() -> None:
    assert Origin("firmendatenbank").label() == "Firmendatenbank, Stand unbekannt"
    assert Origin("lokale_datenbank").label() == "Eigene Funde"
    assert Answer(None, ()).summary() == "Nichts gefunden."
    assert Answer(object(), (), (Limitation("x", "Grund."),)).summary() == (
        "1 gefunden. Unvollständig: Grund."
    )
