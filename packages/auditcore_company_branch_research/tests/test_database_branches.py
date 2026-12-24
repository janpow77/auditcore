"""Branchensuche, ältere Gegenstellen, kurze Begriffe und Löschungen im letzten Stand."""

from pathlib import Path

import pytest
from company_database_server import company_server
from test_database_local import row
from test_database_search import QUERY, codes, linked

from auditcore_company_branch_research.database import (
    BranchQuery,
    CompanyQuery,
    CompanySearch,
    LocalDatabase,
    Settings,
)

BRANCH = BranchQuery("Biotechnologie")


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "firmen.sqlite"


def shift(path: Path, days: int) -> None:
    """Datiert alle gespeicherten Stände zurück."""
    with LocalDatabase(path).file.write() as link:
        link.execute(
            "UPDATE last_state SET saved_at = strftime('%Y-%m-%dT%H:%M:%f000+00:00', saved_at, ?)",
            (f"-{days} days",),
        )


def content(path: Path) -> bytes:
    return path.read_bytes()


def test_branch_hit_carries_every_field(path: Path) -> None:
    with company_server() as server:
        answer = CompanySearch(linked(path, server)).branches(BRANCH)
        assert server.requests[0] == (
            "/api/branchen/suche",
            {"suche": "Biotechnologie", "bundesland": "Hessen", "limit": 2},
        )
    assert answer.complete
    firm, college = answer.data
    assert (firm.group, firm.group_name, firm.certainty) == (1, "1 Unternehmen", "vermutet")
    assert (firm.basis, firm.system, firm.code, firm.level) == ("a", "WZ2025", "72.1", "Gruppe")
    assert firm.reason == "Wirtschaftszweig laut Testregister" and firm.sharing == "mit_vermerk"
    assert (firm.reference, firm.url_kind) == ("T-1", "quellseite")
    assert firm.keys == ("db|testbestand|f1", "db|testbestand|f2")
    assert college.unit == "Institut für Erfundenes" and college.basis == "d" and not college.url


def test_outage_uses_the_last_branch_search(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).branches(BRANCH)
    answer = CompanySearch(settings).branches(BRANCH)
    assert codes(answer) == ["letzter_stand"] and "vom 30.11.2026" in answer.summary()
    assert {hit.origin.kind for hit in answer.data} == {"letzter_stand"}
    other = CompanySearch(settings).branches(BranchQuery("Wasser"))
    assert other.data == () and codes(other) == ["nicht_erreichbar"]
    assert "nicht gespeichert" in other.summary()


def test_older_database_keeps_working_without_branch_search(path: Path) -> None:
    with company_server() as server:
        server.old, server.version = True, "1.0"
        settings = linked(path, server)
        search = CompanySearch(settings)
        answer = search.branches(BRANCH)
        assert answer.data == () and codes(answer) == ["branchensuche_fehlt"]
        search.search(QUERY)
        found = CompanySearch(settings).search(QUERY)
        records = search.records("db|testbestand|f1")
    assert len(found.data) == 3 and records.data[0].url_kind == ""
    # Ohne Abgleich begrenzt der Verfall, wie lange Gelöschtes liegen bleibt.
    note = next(n for n in found.limitations if n.code == "abgleich_fehlt")
    assert not note.reduces and "verfällt 90 Tage" in note.text


def test_unlinked_search_says_so(path: Path) -> None:
    assert codes(CompanySearch(Settings(path)).branches(BRANCH)) == ["nicht_verknuepft"]


@pytest.mark.parametrize(
    "values", [{"text": " "}, {"text": "x", "minimum": "sicher"}, {"text": "x", "limit": 0}]
)
def test_branch_query_is_checked(values: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        BranchQuery(**values)


def test_short_words_match_only_as_whole_words(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows(
        [
            row(Name="Muster Dienstleistungsgesellschaft mbH", Fundstelle="1", Projekt="Reinigung"),
            row(Name="Beispiel NGS GmbH", Fundstelle="2", Projekt="Reinigung"),
            row(Name="Labor Muster GmbH", Fundstelle="3", Projekt="Diagnostik (NGS)"),
        ]
    )
    names = {hit.name for hit in store.search(CompanyQuery("NGS")).data}
    assert names == {"Beispiel NGS GmbH", "Labor Muster GmbH"}
    # Längere Begriffe treffen weiter auch Wortteile.
    assert len(store.search(CompanyQuery("dienstleistung")).data) == 1


def test_deleted_entries_vanish_with_the_next_contact(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        first = CompanySearch(settings)
        first.branches(BRANCH)
        hits = {hit.key: hit for hit in first.search(QUERY).data}
        first.records("db|testbestand|f1")
        first.company("db|testbestand|f1")
        first.records("db|testbestand|f3")
        first.decide(hits["db|testbestand|f3"], "abgelehnt")
        server.deleted = {"f2", "f3", "b1"}
        server.firms = server.firms[:1]
        assert b"Beispiel Enzyme 3" in content(path) and b"Beispiel-Hochschule" in content(path)
        # Eine andere Suche genügt als Kontakt.
        CompanySearch(settings).search(CompanyQuery("GmbH"))
        sent = [body for name, body in server.requests if name == "/api/abgleich"]
    assert sent[-1] == {"firmen": ["f1", "f2", "f3"], "belege": ["b1", "b2"]}
    for gone in (b"Beispiel Enzyme 3", b"Beispiel Enzyme 2", b"Beispiel-Hochschule", b"T-1"):
        assert gone not in content(path)
    search = CompanySearch(settings)
    assert [hit.name for hit in search.search(QUERY).data] == ["Beispiel Enzyme 1 GmbH"]
    (firm,) = search.branches(BRANCH).data
    assert firm.keys == ("db|testbestand|f1",) and firm.names == ("Beispiel Enzyme 1 GmbH",)
    assert not firm.url and not firm.excerpt and firm.reason
    assert [r.key for r in search.records("db|testbestand|f1").data] == ["b2"]
    assert search.company("db|testbestand|f1").data
    decision = LocalDatabase(path).decisions()["db|testbestand|f3"]
    assert (decision.status, decision.names, decision.places) == ("abgelehnt", ("gelöscht",), ())


def test_reconciling_happens_once_and_a_broken_answer_deletes_nothing(path: Path) -> None:
    with company_server() as server:
        server.branches = [
            {"id": f"n{n}", "name": f"Haus {n}", "gruppe": "2", "stand": "x", "herkunft": "d"}
            for n in range(12)
        ]
        settings = linked(path, server)
        CompanySearch(settings).branches(BRANCH)
        server.deleted = {f"n{n}" for n in range(12)}
        search = CompanySearch(settings)
        notes = [[n.code for n in search.search(QUERY).limitations] for _ in range(2)]
        assert [name for name, _ in server.requests].count("/api/abgleich") == 1
    assert "abgleich_fehlt" in notes[0] and "abgleich_fehlt" not in notes[1]
    assert len(CompanySearch(settings).branches(BRANCH).data) == 12


def test_state_expires_after_the_configured_days(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).branches(BRANCH)
    shift(path, 89)
    assert len(CompanySearch(settings).branches(BRANCH).data) == 2
    shift(path, 2)
    answer = CompanySearch(settings).branches(BRANCH)
    assert answer.data == () and "ist nach 90 Tagen verfallen" in answer.summary()
    assert b"Beispiel-Hochschule" not in content(path)


def test_zero_days_store_nothing(path: Path) -> None:
    with company_server() as server:
        linked_ = linked(path, server)
        settings = Settings(path, linked_.mode, linked_.connection, last_state_days=0)
        assert len(CompanySearch(settings).branches(BRANCH).data) == 2
    assert CompanySearch(settings).branches(BRANCH).data == ()
    assert b"Beispiel-Hochschule" not in content(path)


@pytest.mark.parametrize("days", [-1, 3651, "90", True])
def test_days_are_checked(path: Path, days: object) -> None:
    with pytest.raises(ValueError):
        Settings.read({"lokale_datenbank": str(path), "letzter_stand_tage": days})


def test_days_come_from_the_configuration(path: Path) -> None:
    values = {"lokale_datenbank": str(path), "letzter_stand_tage": 7}
    assert Settings.read(values).last_state_days == 7
