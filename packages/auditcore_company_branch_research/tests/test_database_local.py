"""Lokale Datenbank: Neuanlage, Aktualisierung, Störungen und eigene Entscheidungen."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from errno import ENOSPC
from pathlib import Path

import pytest

from auditcore_company_branch_research import Hit
from auditcore_company_branch_research.database import (
    CompanyQuery,
    LocalDatabase,
    LocalDatabaseError,
    Proposal,
    ProposalEvidence,
    SourceState,
    file,
    schema,
)

QUERY = CompanyQuery("Enzyme")
STEP = ("ALTER TABLE search_run ADD COLUMN extra TEXT NOT NULL DEFAULT ''",)


def row(name: str = "Muster Enzyme GmbH", place: str = "Musterstadt", **more: object) -> dict:
    values = {
        "Name": name,
        "Ort": place,
        "NUTS": "DE712",
        "Quellsystem": "Testliste",
        "Fundstelle": "T-1",
        "Quelle": "https://example.org/t/1",
        "Projekt": "Erfundene Enzyme",
        "Treffer": (Hit("fachwort_titel", "Enzyme", "stark"),),
    }
    return {**values, **more}


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "neu" / "firmen.sqlite"


def _refused(path: Path) -> LocalDatabaseError:
    before = path.read_bytes()
    with pytest.raises(LocalDatabaseError) as caught:
        LocalDatabase(path, timeout=0.05)
    assert path.read_bytes() == before
    return caught.value


def test_created_on_first_use_and_kept(path: Path) -> None:
    first = LocalDatabase(path)
    assert first.file.created and path.stat().st_mode & 0o777 == 0o600
    first.save_rows([row()])
    again = LocalDatabase(path)
    assert not again.file.created and again.file.backup is None
    assert [hit.name for hit in again.search(QUERY).data] == ["Muster Enzyme GmbH"]
    # Nur eine Datei, ohne Nebendateien.
    assert [entry.name for entry in path.parent.iterdir()] == ["firmen.sqlite"]


def test_parallel_first_use_and_writes_lose_nothing(path: Path) -> None:
    def work(number: int) -> None:
        LocalDatabase(path).save_rows([row(f"Firma {number} GmbH", Fundstelle=f"T-{number}")])

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(work, range(12)))
    assert len(LocalDatabase(path).groups()) == 12


def test_upgrade_saves_a_copy_first(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    LocalDatabase(path).save_rows([row()])
    monkeypatch.setattr(schema, "STEPS", (*schema.STEPS, STEP))
    store = LocalDatabase(path)
    assert store.file.backup and store.file.backup.stat().st_mode & 0o777 == 0o600
    assert len(store.search(QUERY).data) == 1
    with closing(sqlite3.connect(path)) as link:
        assert link.execute("PRAGMA user_version").fetchone() == (len(schema.STEPS),)
    with closing(sqlite3.connect(store.file.backup)) as link:
        assert link.execute("PRAGMA user_version").fetchone() == (len(schema.STEPS) - 1,)
        assert link.execute("SELECT count(*) FROM finding").fetchone() == (1,)
    assert LocalDatabase(path).file.backup is None


def test_failed_upgrade_leaves_the_old_version(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    LocalDatabase(path).save_rows([row()])
    good = schema.STEPS
    monkeypatch.setattr(schema, "STEPS", (*good, (*STEP, "KEIN SQL")))
    with pytest.raises(LocalDatabaseError) as caught:
        LocalDatabase(path)
    assert caught.value.code == "fehler"
    monkeypatch.setattr(schema, "STEPS", good)
    assert len(LocalDatabase(path).search(QUERY).data) == 1


def test_no_upgrade_without_a_copy(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    LocalDatabase(path).save_rows([row()])
    monkeypatch.setattr(schema, "STEPS", (*schema.STEPS, STEP))

    def full(*args: object) -> None:
        raise OSError(ENOSPC, "voll")

    monkeypatch.setattr(file.os, "replace", full)
    error = _refused(path)
    assert error.code == "sicherung_fehlgeschlagen" and "Speicherplatz" in str(error.__cause__)
    assert len(list(path.parent.iterdir())) == 1


def test_unreadable_copy_stops_the_upgrade(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    LocalDatabase(path)
    monkeypatch.setattr(schema, "STEPS", (*schema.STEPS, STEP))
    connect = sqlite3.connect

    class Copy:
        def execute(self, text: str) -> "Copy":
            return self

        def fetchone(self) -> tuple[str]:
            return ("defekt",)

        def close(self) -> None: ...

    class Source:
        def __init__(self, link: sqlite3.Connection) -> None:
            self.link = link

        def backup(self, target: object) -> None: ...

        def __getattr__(self, name: str) -> object:
            return getattr(self.link, name)

    def fake(target: object, **options: object) -> object:
        return Source(connect(target, **options)) if options else Copy()

    monkeypatch.setattr(file.sqlite3, "connect", fake)
    assert _refused(path).code == "sicherung_fehlgeschlagen"


def test_newer_version_is_not_touched(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    good = schema.STEPS
    monkeypatch.setattr(schema, "STEPS", (*good, STEP))
    running = LocalDatabase(path)
    monkeypatch.setattr(schema, "STEPS", good)
    error = _refused(path)
    assert error.code == "neuere_fassung" and f"Fassung {len(good) + 1}" in error.text
    # Aktualisiert ein anderes Programm die Datei im Betrieb, schreibt dieses nicht weiter.
    with pytest.raises(LocalDatabaseError) as caught:
        running.save_rows([row()])
    assert caught.value.code == "fassung_gewechselt"


def test_damaged_and_foreign_files_are_not_replaced(path: Path) -> None:
    LocalDatabase(path).save_rows([row(f"Firma {n}", Fundstelle=f"T-{n}") for n in range(200)])
    content = bytearray(path.read_bytes())
    content[4096:20480] = b"\xaa" * 16384
    path.write_bytes(content)
    error = _refused(path)
    assert error.code == "beschaedigt" and "Keine Sicherungskopie" in error.text
    path.write_bytes(b"kein SQLite, aber lang genug" * 40)
    copy = path.with_name("firmen.sqlite.sicherung-v1-20260101T000000000000.sqlite")
    copy.write_bytes(b"x")
    assert str(copy) in _refused(path).text
    copy.unlink()
    path.unlink()
    with closing(sqlite3.connect(path)) as link:
        link.execute("CREATE TABLE anderes (id)")
    assert _refused(path).code == "fremde_datei"


@pytest.mark.parametrize("empty", [True, False])
def test_lost_file_is_reported_when_copies_exist(path: Path, empty: bool) -> None:
    path.parent.mkdir()
    for version, day in ((10, "20260101"), (9, "20250101")):
        path.with_name(f"{path.name}.sicherung-v{version}-{day}T000000.sqlite").write_bytes(b"x")
    if empty:
        path.touch()
    with pytest.raises(LocalDatabaseError) as caught:
        LocalDatabase(path)
    assert caught.value.code == "fehlt" and "sicherung-v10-20260101" in caught.value.text
    assert not path.exists() or path.stat().st_size == 0


def test_file_deleted_while_running_is_not_recreated(path: Path) -> None:
    store = LocalDatabase(path)
    path.unlink()
    with pytest.raises(LocalDatabaseError) as caught:
        store.save_rows([row()])
    assert caught.value.code == "nicht_lesbar" and not path.exists()


def test_locked_file(path: Path) -> None:
    store = LocalDatabase(path, timeout=0.05)
    with closing(sqlite3.connect(path, isolation_level=None)) as link:
        link.execute("BEGIN IMMEDIATE")
        with pytest.raises(LocalDatabaseError) as caught:
            store.save_rows([row()])
        assert caught.value.code == "gesperrt"
        # Lesen bleibt neben einem schreibenden Programm möglich.
        assert store.search(QUERY).data == ()
        link.execute("ROLLBACK")
    assert store.save_rows([row()])


def test_full_disk_keeps_earlier_data(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = LocalDatabase(path)
    store.save_rows([row()])
    connect = store.file._connect

    def small() -> sqlite3.Connection:
        link = connect()
        link.execute("PRAGMA max_page_count = 1")
        return link

    monkeypatch.setattr(store.file, "_connect", small)
    with pytest.raises(LocalDatabaseError) as caught:
        store.save_rows([row("Andere GmbH", Projekt="x" * 200_000, Fundstelle="T-2")])
    assert caught.value.code == "platte_voll" and "Speicherplatz" in caught.value.text
    monkeypatch.undo()
    assert [hit.name for hit in store.search(QUERY).data] == ["Muster Enzyme GmbH"]


def test_other_file_errors(path: Path, tmp_path: Path) -> None:
    with pytest.raises(LocalDatabaseError) as caught:
        LocalDatabase(tmp_path)
    assert caught.value.code == "nicht_lesbar"
    store = LocalDatabase(path)
    failure = sqlite3.OperationalError("x")
    for code, name in (
        (sqlite3.SQLITE_IOERR_WRITE, "schreibfehler"),
        (sqlite3.SQLITE_READONLY_DBMOVED, "nur_lesbar"),
        (sqlite3.SQLITE_ERROR, "fehler"),
    ):
        failure.sqlite_errorcode = code
        with pytest.raises(LocalDatabaseError) as caught, store.file.read():
            raise failure
        assert caught.value.code == name


def test_repeated_rows_are_confirmed_not_doubled(path: Path) -> None:
    store = LocalDatabase(path)
    states = [SourceState("t", "Testliste", "ok", "2026-01-01")]
    assert store.save_rows([row(), row()], states) == store.save_rows(
        [row(Datenstand="2026-02-01", Betrag=float("nan"))]
    )
    found = store.records(store.search(QUERY).data[0].key).data
    assert len(found) == 1 and found[0].data_as_of == "2026-02-01"
    assert (found[0].source, found[0].reference) == ("Testliste", "T-1")
    assert store.source_states().data == tuple(states)


def test_changed_row_replaces_the_shown_one_only(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(Satz_ID="S1")])
    store.save_rows([row(Satz_ID="S1", Projekt="Geänderte Enzyme")])
    key = store.search(QUERY).data[0].key
    assert [entry["Projekt"] for entry in store.rows(key)] == ["Geänderte Enzyme"]
    with closing(sqlite3.connect(path)) as link:
        assert link.execute("SELECT count(*) FROM finding").fetchone() == (len(schema.STEPS),)


def test_rows_with_dates_lists_and_unknown_types(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(Stichtag=date(2026, 1, 2), Codes=("C12", 3), Datenstand="unbekannt")])
    stored = store.rows(store.search(CompanyQuery("c12")).data[0].key)[0]
    assert stored["Stichtag"] == "2026-01-02" and stored["Codes"] == ["C12", 3]
    assert stored["Datenstand"] == "unbekannt"
    with pytest.raises(TypeError, match="Anhang: object"):
        store.save_rows([row(Anhang=object())])


def test_search_by_text_place_region_and_identifier(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows(
        [
            row(Organisations_ID="4711"),
            row(place="", NUTS=None, Fundstelle="T-2", Name="Ohne Ort AG"),
            row("Fern GmbH", "Beispielheim", NUTS="DEA", Fundstelle="T-3"),
            row("Grob GmbH", "Musterstadt", NUTS="DE", Fundstelle="T-4"),
        ]
    )

    def names(**query: str) -> dict[str, tuple[str, ...]]:
        found = store.search(CompanyQuery(**query)).data
        return {hit.name: tuple(n for n in hit.notes if "belegt" in n) for hit in found}

    everyone = {"Muster Enzyme GmbH", "Ohne Ort AG", "Fern GmbH", "Grob GmbH"}
    assert names(text="ENZYME").keys() == everyone
    assert names(place="Musterstadt") == {
        "Muster Enzyme GmbH": (),
        "Ohne Ort AG": ("Ort nicht belegt",),
        "Grob GmbH": (),
    }
    assert names(region="de7*") == {
        "Muster Enzyme GmbH": (),
        "Ohne Ort AG": ("Gebiet nicht belegt",),
        "Grob GmbH": ("Gebiet nicht belegt",),
    }
    assert names(identifier="4711").keys() == {"Muster Enzyme GmbH"}
    assert names(identifier="4711", identifier_kind="Testliste").keys() == {"Muster Enzyme GmbH"}
    assert names(identifier="4711", identifier_kind="Anderes") == {}
    limited = store.search(CompanyQuery("Enzyme", limit=1))
    assert len(limited.data) == 1 and not limited.complete


def test_same_reference_may_name_several_companies(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(), row("Partner Enzyme AG", "Beispielheim")])
    groups = {entry.candidate.name: entry.findings for entry in store.groups()}
    assert {name: len(found) for name, found in groups.items()} == {
        "Muster Enzyme GmbH": 1,
        "Partner Enzyme AG": 1,
    }


def test_values_follow_rank_then_date_and_show_conflicts(path: Path) -> None:
    rows = [
        row(Organisations_ID="1", Webseite="https://alt.example.org", Datenstand="2025-01-01"),
        row(
            "Muster Enzyme AG",
            Organisations_ID="1",
            Fundstelle="T-2",
            Webseite="https://neu.example.org",
            Datenstand="2026-01-01",
        ),
        row(Organisations_ID="1", Fundstelle="T-3", Ort="Neustadt", Datenstand="2026-01-01"),
    ]
    store = LocalDatabase(path)
    store.save_rows(rows)
    key = "id|Testliste|1"
    company = store.company(key).data
    assert company is not None and company.candidate_only
    fields = {entry.field: entry for entry in company.fields}
    assert fields["webseite"].value == "https://neu.example.org"
    assert fields["webseite"].others[0].value == "https://alt.example.org"
    # Gleicher Rang und Stand, verschiedene Namen: nichts gesichert, alles sichtbar.
    assert fields["firmenname"].value is None
    assert fields["firmenname"].result == "widerspruechlich"
    assert len(fields["firmenname"].others) == 3
    store.save_rows(
        [row(Quellsystem="Register", Organisations_ID="1", Datenstand="2020-01-01", NUTS="")]
    )
    ranked = LocalDatabase(path, ranking={"firmenname": ["Register", "Testliste"]})
    named = ranked.company("name|muster enzyme|musterstadt").data
    assert named is not None and named.fields[0].source == "Register"


def test_missing_values_and_unknown_company(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(NUTS="")])
    found = store.company(store.search(QUERY).data[0].key).data
    assert found is not None
    assert {f.field for f in found.fields if f.result == "nicht_gefunden"} == {
        "region",
        "webseite",
    }
    assert store.company("name|fremd|").data is None
    assert store.records("id|x|1").data == () and store.rows("id|x|1") == ()


def test_company_is_found_after_its_key_changed(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(place="", Satz_ID="S1")])
    old = store.search(QUERY).data[0].key
    store.save_rows([row(Satz_ID="S1")])
    found = store.company(old).data
    assert found is not None and found.key != old
    # Bei zwei gleichnamigen Firmen wird keine geraten.
    store.save_rows([row(place="Beispielheim", Fundstelle="T-2")])
    assert store.company(old).data is None


def test_decisions_are_kept_and_the_latest_counts(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row()])
    hit = store.search(QUERY).data[0]
    assert hit.status == "neu"
    store.decide(hit, "abgelehnt", decided_by="Test", reason="nur Handel")
    assert store.search(QUERY).data[0].status == "abgelehnt"
    store.save_rows([row(Fundstelle="T-2", Projekt="Neue Enzyme")])
    assert store.search(QUERY).data[0].status == "neuer_beleg"
    both = store.decide(store.search(QUERY).data[0], "zurueckgestellt")
    assert len(both.evidence) == 2
    assert store.search(QUERY).data[0].status == "zurueckgestellt"
    store.decide(hit, "aufgenommen")
    assert store.search(QUERY).data[0].status == "im_bestand"
    store.decide(hit, "offen")
    assert store.search(QUERY).data[0].status == "neu"
    assert len(store.decide(hit, "abgelehnt").evidence) == 1
    steps = store.checks(hit.key).data
    assert steps[0].result == "noch_nicht_gelaufen" and len(steps) == 6
    assert len(store.decisions()) == 1
    with pytest.raises(ValueError, match="Entscheidung ist"):
        store.decide(hit, "vielleicht")


def test_accepted_company_with_identifier_stays_in_stock(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(Organisations_ID="4711")])
    store.decide(store.search(QUERY).data[0], "aufgenommen")
    store.save_rows([row("Umbenannt Enzyme GmbH", Organisations_ID="4711", Fundstelle="T-9")])
    assert {hit.status for hit in store.search(QUERY).data} == {"im_bestand"}


def test_runs_make_companies_known(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row()])
    answer = store.search(QUERY)
    store.save_run(QUERY, "ohne", "0.0", answer)
    assert store.known_keys() == (answer.data[0].keys,)
    assert store.search(QUERY).data[0].status == "bekannt_offen"
    run = store.runs()[0]
    assert (run["hits"], run["complete"], run["query"]["text"]) == (1, True, "Enzyme")


def test_local_proposals_are_not_doubled(path: Path) -> None:
    store = LocalDatabase(path)
    evidence = (ProposalEvidence("Testliste", "https://example.org/1", "T-1", "2026-01-01"),)
    proposal = Proposal("k", "Muster GmbH", evidence, "Musterstadt", "DE7")
    assert store.propose([proposal]).data[0].result == "angenommen"
    assert store.propose([proposal]).data[0].result == "bekannt"
    assert len(store.groups()) == 1


def test_related_rows_are_read_in_portions(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(f"Firma {n} GmbH", Fundstelle=f"T-{n}") for n in range(1100)])
    assert len(store.search(CompanyQuery("Enzyme", limit=5000)).data) == 1100
