"""Letzter Stand: was gespeichert wird, wann abgeglichen wird und was danach übrig bleibt."""

import json
import sqlite3
from pathlib import Path
from threading import Thread
from time import monotonic

import pytest
from company_database_server import company_server, firm
from test_database_branches import BRANCH, content, shift
from test_database_local import row
from test_database_search import QUERY, codes, linked

from auditcore_company_branch_research.database import (
    BranchQuery,
    CompanyQuery,
    CompanySearch,
    DirectResult,
    LocalDatabase,
    Settings,
    SourceState,
    Withheld,
    reconcile,
    remote,
    transport,
)

F1 = "db|testbestand|f1"
OTHER = CompanyQuery("GmbH")


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "firmen.sqlite"


def asked(server) -> int:
    return [name for name, _ in server.requests].count("/api/abgleich")


def names(answer) -> list[str]:
    return [hit.name for hit in answer.data]


def moving_clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Uhr, die um den ersten Wert der Liste vorgeht."""
    ahead = [0.0]
    for module in (reconcile, remote, transport):
        monkeypatch.setattr(module, "monotonic", lambda: monotonic() + ahead[0])
    return ahead


def test_search_runs_keep_only_keys_of_shared_companies(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        none = Settings(path, settings.mode, settings.connection, last_state_days=0)
        assert len(CompanySearch(none).search(QUERY).data) == 3
        assert b"Beispiel Enzyme" not in content(path)
        CompanySearch(settings).search(QUERY)
        assert b"Beispiel Enzyme" in content(path)
        shift(path, 91)
    CompanySearch(settings).search(QUERY)
    assert b"Beispiel Enzyme" not in content(path)
    store = LocalDatabase(path)
    assert store.runs()[-1]["hits"] == 3 and (F1,) in store.known_keys()


@pytest.mark.parametrize("call", ["company", "records", "checks", "source_states", "branches"])
def test_every_kind_of_contact_reconciles(path: Path, call: str) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.deleted = {"f3"}
        given = {"source_states": (), "branches": (BRANCH,)}.get(call, (F1,))
        getattr(CompanySearch(settings), call)(*given)
    assert b"Beispiel Enzyme 3" not in content(path) and b"Beispiel Enzyme 2" in content(path)


def test_partial_answer_is_not_completed_with_deleted_companies(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.deleted, server.firms = {"f3"}, [firm(1), firm(2), firm(4)]
        server.change = lambda name, page, value: value if page == 0 else None
        answer = CompanySearch(settings).search(QUERY)
    assert names(answer) == ["Beispiel Enzyme 1 GmbH", "Beispiel Enzyme 2 GmbH"]


def test_reconciling_repeats_after_an_hour_and_after_a_failure(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = moving_clock(monkeypatch)
    with company_server() as server:
        search = CompanySearch(linked(path, server))
        search.search(QUERY)
        before = asked(server)
        server.deleted, server.firms = {"f3"}, server.firms[:2]
        search.search(OTHER)
        assert asked(server) == before and b"Beispiel Enzyme 3" in content(path)
        clock[0] += reconcile.INTERVAL
        server.raw = lambda handler: (
            "abgleich" in handler.path and (handler.send_body(500, b"") or True)
        )
        answer = search.search(OTHER)
        note = next(n for n in answer.limitations if n.code == "abgleich_fehlt")
        assert "serverfehler" in note.text and not note.reduces
        server.raw = lambda handler: False
        # Bis zum nächsten Versuch fragt niemand erneut, der Hinweis bleibt aber stehen.
        before = asked(server)
        clock[0] += 270
        assert note in search.search(OTHER).limitations and asked(server) == before
        clock[0] += 30
        answer = search.search(OTHER)
    assert "abgleich_fehlt" not in [n.code for n in answer.limitations]
    assert b"Beispiel Enzyme 3" not in content(path)


def test_older_database_is_not_asked_again_at_once(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = moving_clock(monkeypatch)
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.old = True
        search = CompanySearch(settings)
        for _ in range(3):
            search.search(QUERY)
        clock[0] += 3500
        search.search(QUERY)
        assert asked(server) == 1
        clock[0] += 100
        search.search(QUERY)
        assert asked(server) == 2


def test_all_deleted_counts_only_when_confirmed(path: Path) -> None:
    with company_server() as server:
        server.firms = [firm(number) for number in range(1, 13)]
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        CompanySearch(settings).records(F1)
        first = asked(server)

        def empty_first(name, page, value):
            if name == "abgleich" and asked(server) == first + 1:
                return {**value, "daten": {"firmen": [], "belege": []}}
            return value

        server.change = empty_first
        CompanySearch(settings).search(OTHER)
        assert asked(server) == first + 2 and b"Beispiel Enzyme 12" in content(path)
        # Sind wirklich alle gelöscht, sagt das auch die zweite Antwort.
        server.change = lambda name, page, value: value
        server.deleted = {f"f{number}" for number in range(1, 13)}
        server.firms = []
        CompanySearch(settings).search(OTHER)
        assert asked(server) == first + 4
    assert b"Beispiel Enzyme" not in content(path)


def test_all_records_deleted_needs_confirmation_too(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        CompanySearch(settings).records(F1)
        first = asked(server)

        def empty_first(name, page, value):
            if name == "abgleich" and asked(server) == first + 1:
                return {**value, "daten": {**value["daten"], "belege": []}}
            return value

        server.change = empty_first
        CompanySearch(settings).search(OTHER)
        assert asked(server) == first + 2
    assert len(CompanySearch(settings).records(F1).data) == 2


def test_more_than_a_thousand_numbers_are_reconciled(path: Path) -> None:
    with company_server() as server:
        server.firms = [firm(number) for number in range(1, 2502)]
        settings = Settings(path, "lokal", server.connection(page_size=1000))
        CompanySearch(settings).search(CompanyQuery("Beispiel", limit=5000))
        server.deleted = {"f7", "f2500", "f999"}
        server.requests.clear()
        CompanySearch(settings).source_states()
        sent = [body for name, body in server.requests if name == "/api/abgleich"]
    assert [len(body["firmen"]) for body in sent] == [1000, 1000, 501]
    for number in (7, 999, 2500):
        assert f"Beispiel Enzyme {number} GmbH".encode() not in content(path)
    assert b"Beispiel Enzyme 2501 GmbH" in content(path)


def test_reconciling_touches_only_the_answering_stock(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        # Dieselbe Adresse, aber ein anderer Bestand mit eigenen Nummern.
        server.stock, server.deleted, server.firms = "anderer", {"f3"}, [firm(1)]
        server.requests.clear()
        CompanySearch(settings).search(OTHER)
        sent = [body for name, body in server.requests if name == "/api/abgleich"]
    assert all("f3" not in body["firmen"] for body in sent)
    assert b"Beispiel Enzyme 3" in content(path)


def test_reconciling_answer_of_another_stock_deletes_nothing(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.deleted = {"f3"}
        server.change = lambda name, page, value: (
            {**value, "bestand": "anderer"} if name == "abgleich" else value
        )
        answer = CompanySearch(settings).search(OTHER)
    note = next(n for n in answer.limitations if n.code == "abgleich_fehlt")
    assert "andere_firmendatenbank" in note.text and b"Beispiel Enzyme 3" in content(path)


def note(text: str, **more: object) -> dict[str, object]:
    return {"text": text, "mindert": True, **more}


def test_reduced_answer_does_not_replace_the_last_state(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        search = CompanySearch(settings)
        search.search(QUERY)
        search.branches(BRANCH)
        server.notes, server.firms, server.branches = [note("Quelle wird neu geladen")], [], []
        assert search.search(QUERY).data == () and search.branches(BRANCH).data == ()
    search = CompanySearch(settings)
    assert len(search.search(QUERY).data) == 3 and len(search.branches(BRANCH).data) == 2


@pytest.mark.parametrize("code", ["personen_ausgenommen", "weitergabe_ungeklaert"])
def test_standing_rule_is_named_but_does_not_prevent_saving(path: Path, code: str) -> None:
    called: list[CompanyQuery] = []
    with company_server() as server:
        server.notes = [note("Personen fehlen immer", code=code)]
        settings = linked(path, server)
        search = CompanySearch(settings, lambda query: called.append(query) or DirectResult([]))
        answer = search.search(QUERY)
        assert codes(answer) == [code] and not answer.complete and not called
        search.company(F1)
    search = CompanySearch(settings)
    answer = search.search(QUERY)
    assert len(answer.data) == 3 and code in codes(answer) and search.company(F1).data


def test_unknown_code_counts_as_an_ordinary_note(path: Path) -> None:
    with company_server() as server:
        server.notes = [note("Anderes", code="bundesland_fehlt")]
        settings = linked(path, server)
        assert codes(CompanySearch(settings).search(QUERY)) == ["hinweis_firmendatenbank"]
    # Ohne früheren Stand ist auch eine geminderte Antwort besser als keine.
    answer = CompanySearch(settings).search(QUERY)
    assert len(answer.data) == 3 and "hinweis_firmendatenbank" in codes(answer)


def saving(answer) -> list[str]:
    return [n.text for n in answer.limitations if n.code == "letzter_stand_nicht_gespeichert"]


def test_standing_note_without_code_still_leaves_a_last_state(path: Path) -> None:
    with company_server() as server:
        server.old, server.version = True, "1.0"
        server.notes = [{"text": "Testliste ist veraltet"}]
        settings = linked(path, server)
        assert saving(CompanySearch(settings).search(QUERY)) == []
        # Derselbe Hinweis mindert nicht stärker als vorher: Der neuere Stand gilt.
        server.firms = server.firms[:2]
        assert saving(CompanySearch(settings).search(QUERY)) == []
        assert saving(CompanySearch(settings).company(F1)) == []
    search = CompanySearch(settings)
    answer = search.search(QUERY)
    assert len(answer.data) == 2 and codes(answer)[:2] == [
        "letzter_stand",
        "hinweis_firmendatenbank",
    ]
    assert "Testliste ist veraltet" in answer.summary()
    assert search.company(F1).data


@pytest.mark.parametrize("call", ["search", "branches", "company", "records"])
def test_answer_that_is_not_saved_says_so(path: Path, call: str) -> None:
    given = {"search": QUERY, "branches": BRANCH}.get(call, F1)
    with company_server() as server:
        settings = linked(path, server)
        assert saving(getattr(CompanySearch(settings), call)(given)) == []
        server.notes = [note("Quelle wird neu geladen")]
        (text,) = saving(getattr(CompanySearch(settings), call)(given))
        assert "der Stand vom 30.11.2026 bleibt" in text
        server.notes = []
        assert saving(getattr(CompanySearch(settings), call)(given)) == []


def test_changed_date_between_pages_is_kept_with_the_state(path: Path) -> None:
    def moved(name, page, value):
        return value if page == 0 else {**value, "datenstand": "2026-12-05"}

    with company_server() as server:
        settings = linked(path, server)
        server.change = moved
        assert saving(CompanySearch(settings).search(QUERY)) == []
        CompanySearch(settings).records(F1)
        server.change = lambda name, page, value: value
        CompanySearch(settings).records(F1)
        server.change = moved
        # Ein einheitlicher Stand weicht keinem gemischten.
        assert len(saving(CompanySearch(settings).records(F1))) == 1
    search = CompanySearch(settings)
    answer = search.search(QUERY)
    assert len(answer.data) == 3 and "datenstand_gewechselt" in codes(answer)
    assert "datenstand_gewechselt" not in codes(search.records(F1))


def test_wrong_company_does_not_replace_the_last_state(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        search = CompanySearch(settings)
        search.company(F1)
        server.change = lambda name, page, value: {**value, "daten": {**value["daten"], "id": "f2"}}
        assert codes(search.company(F1)) == ["antwort_ungueltig"]
    assert CompanySearch(settings).company(F1).data.name == "Beispiel Enzyme 1 GmbH"


def test_decision_about_an_own_find_survives_the_deletion(path: Path) -> None:
    with company_server() as server:
        server.firms = [firm(1, "Muster Enzyme GmbH"), firm(2)]
        settings = linked(path, server)
        LocalDatabase(path).save_rows([row()])
        search = CompanySearch(settings)
        hits = {hit.name: hit for hit in search.search(QUERY).data}
        assert len(hits["Muster Enzyme GmbH"].keys) > 1
        for hit in hits.values():
            search.decide(hit, "aufgenommen")
        server.firms, server.deleted = [], {"f1", "f2"}
        (own,) = CompanySearch(settings).search(QUERY).data
    assert (own.name, own.status) == ("Muster Enzyme GmbH", "im_bestand")
    decided = LocalDatabase(path).decisions()
    assert decided[F1].names == ("Muster Enzyme GmbH",) and decided[F1].places
    assert decided["db|testbestand|f2"].names == ("gelöscht",)


def test_other_names_of_a_deleted_company_do_not_stay_in_a_decision(path: Path) -> None:
    with company_server() as server:
        server.firms = [{**firm(1, "Muster Enzyme GmbH"), "weitere_namen": ["Früher Anders AG"]}]
        settings = linked(path, server)
        LocalDatabase(path).save_rows([row()])
        search = CompanySearch(settings)
        search.decide(search.search(QUERY).data[0], "aufgenommen")
        assert "Früher Anders".encode() in content(path)
        server.firms, server.deleted = [], {"f1"}
        CompanySearch(settings).search(OTHER)
    assert "Früher Anders".encode() not in content(path)


def test_state_query_names_the_missing_direct_fetch(path: Path) -> None:
    called: list[CompanyQuery] = []
    with company_server() as server:
        settings = linked(path, server)
        live = CompanySearch(settings).branches(BRANCH)
        assert live.complete
    search = CompanySearch(settings, lambda query: called.append(query) or DirectResult([]))
    answer = search.branches(BRANCH)
    assert "direkter_abruf_fehlt" in codes(answer) and not called
    assert "ruft nicht direkt" in answer.summary()


def test_branch_query_has_no_silent_state(path: Path) -> None:
    with pytest.raises(TypeError):
        BranchQuery("Biotechnologie")
    with company_server() as server:
        CompanySearch(linked(path, server)).branches(BranchQuery("Biotechnologie", ""))
        assert server.requests[0][1] == {"suche": "Biotechnologie", "limit": 2}


@pytest.mark.parametrize("address", ["javascript:alert(1)", "www.example.org"])
def test_website_without_valid_spelling_is_left_empty(path: Path, address: str) -> None:
    with company_server() as server:
        server.branches[0]["webadresse"] = "https://enzyme.example.org/"
        search = CompanySearch(linked(path, server))
        assert search.branches(BRANCH).data[0].website == "https://enzyme.example.org/"
        server.change = lambda name, page, value: (
            {
                **value,
                "daten": [
                    {**value["daten"][0], "webadresse": address},
                    {**value["daten"][1], "webadresse": "https://zwei.example.org/"},
                ],
            }
            if name == "branchensuche"
            else value
        )
        answer = search.branches(BRANCH)
        first, second = answer.data
        assert (first.website, second.website) == ("", "https://zwei.example.org/")
        assert first.reason and answer.complete
        (hint,) = [n for n in answer.limitations if n.code == "webadresse_ungueltig"]
        assert not hint.reduces and "Betreiber" not in hint.text
    # Auch der gespeicherte Stand enthält den Wert nicht, der Hinweis bleibt.
    assert address.encode() not in content(path)
    assert hint in CompanySearch(linked(path, server)).branches(BRANCH).limitations


def test_note_about_saving_ends_with_the_obstacle(path: Path) -> None:
    missing = "letzter_stand_nicht_gespeichert"
    with company_server() as server:
        search = CompanySearch(linked(path, server))
        search.search(QUERY)
        search.local().file._timeout = 0.05
        other = sqlite3.connect(path, isolation_level=None)
        other.execute("BEGIN IMMEDIATE")
        assert missing in [n.code for n in search.search(QUERY).limitations]
        assert missing in [n.code for n in search.branches(BRANCH).limitations]
        other.execute("ROLLBACK")
        other.close()
        # Auch nach einer geminderten Antwort steht dort nur noch der jetzige Grund.
        server.notes = [note("Quelle wird neu geladen")]
        assert ["bleibt" in text for text in saving(search.search(QUERY))] == [True]
        server.notes = []
        assert missing not in [n.code for n in search.search(QUERY).limitations]


def test_long_lived_instance_removes_expired_states(path: Path) -> None:
    with company_server() as server:
        search = CompanySearch(linked(path, server))
        search.branches(BRANCH)
        shift(path, 91)
        search.search(QUERY)
    assert b"Beispiel-Hochschule" not in content(path)


def test_damaged_state_counts_as_missing(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        with LocalDatabase(path).file.write() as link:
            link.execute("UPDATE last_state SET pages = '[{'")
        # Auch der Abgleich kommt daran vorbei.
        assert len(CompanySearch(settings).search(OTHER).data) == 3
    assert CompanySearch(settings).search(QUERY).data == ()


def test_existing_file_is_closed_to_other_users(path: Path) -> None:
    LocalDatabase(path)
    path.chmod(0o644)
    LocalDatabase(path)
    assert path.stat().st_mode & 0o777 == 0o600
    foreign = path.with_name("fremd.sqlite")
    foreign.write_bytes(b"keine Datenbank" * 100)
    foreign.chmod(0o644)
    CompanySearch(Settings(foreign)).search(QUERY)
    assert foreign.stat().st_mode & 0o777 == 0o644


def test_used_up_time_does_not_count_as_an_outage(path: Path) -> None:
    with company_server() as server:
        server.change = lambda name, page, value: server.stop.wait(0.2) or value
        search = CompanySearch(Settings(path, "lokal", server.connection(total=0.3, page_size=1)))
        assert "zeitgrenze" in codes(search.search(QUERY))
        server.change = lambda name, page, value: value
        assert search.company(F1).data


def test_outage_is_asked_again_after_a_minute(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clock = [1000.0]
    monkeypatch.setattr(remote, "monotonic", lambda: clock[0])
    monkeypatch.setattr(transport, "monotonic", lambda: clock[0])
    with company_server() as server:
        settings = linked(path, server)
        search = CompanySearch(settings)
        request = search.remote._transport.request

        def broken(*_: object) -> object:
            raise transport._failure(ConnectionRefusedError())

        search.remote._transport.request = broken
        assert "nicht_erreichbar" in codes(search.company(F1))
        search.remote._transport.request = request
        clock[0] += 59
        assert "nicht_erreichbar" in codes(search.company(F1)) and not server.requests
        clock[0] += 2
        assert search.company(F1).data


def test_connections_need_at_least_tls_1_2(path: Path) -> None:
    made = []
    original = transport.ssl.create_default_context

    def loose(**options: object):
        context = original(**options)
        context.minimum_version = transport.ssl.TLSVersion.MINIMUM_SUPPORTED
        made.append(context)
        return context

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(transport.ssl, "create_default_context", loose)
        secret = transport.Secret("nur-fuer-tests-0815")
        transport.Transport(transport.Connection("https://firmen.example.org", secret))
    assert made[0].minimum_version == transport.ssl.TLSVersion.TLSv1_2


def test_one_instance_in_several_threads_reports_no_false_gaps(path: Path) -> None:
    count = iter(range(10_000))

    def fetch(query: CompanyQuery) -> DirectResult:
        run = next(count)
        rows = [row(Fundstelle=f"{run}-{n}", Projekt=f"P{run}-{n}") for n in range(20)]
        return DirectResult(rows, [SourceState("t", "Testliste", "ok", "2026-11-01")])

    search, seen = CompanySearch(Settings(path), fetch), []

    def work() -> None:
        for _ in range(4):
            seen.extend(codes(search.search(QUERY)))

    threads = [Thread(target=work) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert seen == [] and len(LocalDatabase(path).runs()) == 16


def test_snapshot_of_an_own_find_stays_complete(path: Path) -> None:
    CompanySearch(Settings(path), lambda query: DirectResult([row()])).search(QUERY)
    with LocalDatabase(path).file.read() as link:
        (snapshot,) = link.execute("SELECT snapshot FROM run_hit").fetchone()
    assert json.loads(snapshot)["name"] == "Muster Enzyme GmbH"


def test_record_names_whether_it_may_be_shared(path: Path) -> None:
    with company_server() as server:
        records = CompanySearch(linked(path, server)).records(F1).data
    assert [record.sharing for record in records] == ["mit_vermerk", ""]


def test_deleted_companies_leave_the_search_runs(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.deleted = {"f3"}
        CompanySearch(settings).source_states()
    keys = {key for entry in LocalDatabase(path).known_keys() for key in entry}
    assert keys == {F1, "db|testbestand|f2"}


def test_deleted_company_stays_until_the_next_contact_or_the_expiry(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clock = moving_clock(monkeypatch)
    with company_server() as server:
        settings = linked(path, server)
        search = CompanySearch(settings)
        search.search(QUERY)
        server.deleted, server.firms = {"f3"}, server.firms[:2]
        clock[0] += 3570
        search.search(OTHER)
        assert b"Beispiel Enzyme 3" in content(path)
        kept = path.read_bytes()
        clock[0] += 30
        search.search(OTHER)
        assert b"Beispiel Enzyme 3" not in content(path)
    # Beginnt der Ausfall vorher, hilft auch die abgelaufene Stunde nicht.
    path.write_bytes(kept)
    clock[0] += 10 * 3600
    assert "Beispiel Enzyme 3 GmbH" in names(CompanySearch(settings).search(QUERY))
    shift(path, 91)
    assert names(CompanySearch(settings).search(QUERY)) == []


def test_hanging_reconciliation_is_no_outage(path: Path) -> None:
    def hanging(handler) -> bool:
        return "abgleich" in handler.path and (server.stop.wait(1.0) or True)

    with company_server() as server:
        settings = Settings(path, "lokal", server.connection(total=2.0, read_timeout=1.5))
        CompanySearch(settings).search(QUERY)
        server.raw = hanging
        before, search = asked(server), CompanySearch(settings)
        started = monotonic()
        answer = search.search(QUERY)
        assert monotonic() - started < 1.0
        assert len(answer.data) == 3 and codes(answer) == []
        assert "abgleich_fehlt" in [n.code for n in answer.limitations]
        assert search.company(F1).data and codes(search.search(QUERY)) == []
        assert asked(server) == before + 1


def test_refused_reconciliation_is_no_outage(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        search = CompanySearch(settings)
        request = search.remote._transport.request

        def refused(method: str, target: str, *rest: object) -> object:
            if "abgleich" in target:
                raise transport._failure(ConnectionRefusedError())
            return request(method, target, *rest)

        search.remote._transport.request = refused
        answer = search.search(QUERY)
        assert len(answer.data) == 3 and codes(answer) == []
        assert codes(search.company(F1)) == []


def test_all_parts_of_a_reconciliation_share_one_limit(path: Path) -> None:
    with company_server() as server:
        server.firms = [firm(number) for number in range(1, 3502)]
        settings = Settings(path, "lokal", server.connection(page_size=1000, total=4.0))
        CompanySearch(settings).search(CompanyQuery("Beispiel", limit=5000))
        server.deleted = {"f7"}
        server.requests.clear()
        server.change = lambda name, page, value: (
            server.stop.wait(0.4) and value or value if name == "abgleich" else value
        )
        answer = CompanySearch(settings).source_states()
        assert 1 < asked(server) < 4 and answer.data
    note = next(n for n in answer.limitations if n.code == "abgleich_fehlt")
    assert "zeitgrenze" in note.text and b"Beispiel Enzyme 7 GmbH" in content(path)


def place(number: int, **more: object) -> dict[str, object]:
    return {
        "id": f"n{number}",
        "name": f"Haus {number}",
        "gruppe": "2",
        "stand": "x",
        "herkunft": "d",
        "beleg_id": f"r{number}",
        "begruendung": f"Grund {number}.",
        "textstelle": f"Stelle {number}.",
        "code": f"C{number}.",
        "quelle": f"Liste {number}.",
        **more,
    }


def test_deleted_record_removes_only_its_hits(path: Path) -> None:
    with company_server() as server:
        server.branches = [place(number) for number in range(10, 60)]
        settings = linked(path, server)
        CompanySearch(settings).branches(BRANCH)
        server.deleted = {"r17"}
        CompanySearch(settings).search(QUERY)
    for part in (b"Haus 17", b"Grund 17.", b"Stelle 17.", b"C17.", b"Liste 17.", b"r17"):
        assert part not in content(path)
    answer = CompanySearch(settings).branches(BRANCH)
    assert len(answer.data) == 49 and "stand_gekuerzt" in codes(answer)
    assert "nicht mehr ausgibt" in answer.summary() and "Betreiber" not in answer.summary()


def test_nothing_of_a_deleted_record_stays_with_other_hits(path: Path) -> None:
    grounds = {"weitere_gruende": ["Grund aus r10"]}
    with company_server() as server:
        server.branches = [
            place(10, weitere_ids=["n13"]),
            place(10, beleg_id="r11", begruendung="Eigener Grund", **grounds),
            place(10, beleg_id=None, begruendung="Ohne Beleg", **grounds),
            place(12, weitere_ids=["n10"], **grounds),
            place(13, **grounds),
            place(14, weitere_gruende=["Fremder Grund"]),
        ]
        settings = linked(path, server)
        CompanySearch(settings).branches(BRANCH)
        server.deleted = {"r10"}
        CompanySearch(settings).source_states()
    assert b"Grund aus r10" not in content(path) and b"Ohne Beleg" not in content(path)
    hits = CompanySearch(settings).branches(BRANCH).data
    assert [hit.record for hit in hits] == ["r11", "r12", "r13", "r14"]
    assert hits[-1].more_reasons == ("Fremder Grund",) and hits[0].reason == "Eigener Grund"


def test_deleted_record_leaves_the_other_records(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        search = CompanySearch(settings)
        search.records(F1), search.company(F1), search.checks(F1)
        server.deleted = {"b1"}
        CompanySearch(settings).search(QUERY)
    search = CompanySearch(settings)
    records = search.records(F1)
    assert [r.key for r in records.data] == ["b2"] and "stand_gekuerzt" in codes(records)
    # Maßgebliche Werte und Laufkarte nennen ihren Beleg nicht und entfallen ganz.
    assert search.company(F1).data is None and search.checks(F1).data == ()


def test_unknown_sharing_keeps_the_list_and_forbidden_never_appears(path: Path) -> None:
    def change(name, page, value):
        if name not in ("belege", "branchensuche"):
            return value
        kind = "untersagt" if page == 1 else "neuer_wert"
        return {**value, "daten": [{**e, "weitergabe": kind} for e in value["daten"]]}

    with company_server() as server:
        server.branches = [place(number) for number in range(10, 14)]
        server.change = change
        settings = linked(path, server)
        search = CompanySearch(settings)
        live = [search.records(F1), search.branches(BRANCH)]
    saved = CompanySearch(settings)
    for answer in (*live, saved.records(F1), saved.branches(BRANCH)):
        assert {entry.sharing for entry in answer.data} == {"ungeklaert"}
        assert "weitergabe_unbekannt" in [n.code for n in answer.limitations]
        assert "weitergabe_ungeklaert" in codes(answer) and "untersagt" in answer.summary()
    assert [len(answer.data) for answer in live] == [1, 2]
    assert b"Haus 12" not in content(path)


@pytest.mark.parametrize("notes", ["x", [note(str(n)) for n in range(50)]])
def test_own_notes_keep_the_answer_within_the_contract(path: Path, notes: object) -> None:
    with company_server() as server:
        server.change = lambda name, page, value: {
            **value,
            "hinweise": notes,
            "daten": [{**entry, "webadresse": "x"} for entry in value["daten"]],
        }
        answer = CompanySearch(linked(path, server)).branches(BRANCH)
    assert ("antwort_ungueltig" in codes(answer)) == (notes == "x")
    assert bool(answer.data) == (notes != "x")


def test_deleted_company_takes_its_records_along(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).records("db|testbestand|f3")
        server.deleted = {"f3"}
        CompanySearch(settings).source_states()
    assert b"Erfundenes Vorhaben" not in content(path)


def test_forbidden_entries_are_named_without_names_or_texts(path: Path) -> None:
    def change(name, page, value):
        kind = {"weitergabe": "untersagt"} if server.forbidden and page == 1 else {}
        return {**value, "daten": [{**e, **kind} for e in value["daten"]]} if kind else value

    with company_server() as server:
        server.branches = [place(number, original_id=f"o{number}") for number in range(10, 14)]
        server.branches[3].update(beleg_id=None, original_id=None)
        server.change, server.forbidden = change, False
        settings = linked(path, server)
        search = CompanySearch(settings)
        assert search.branches(BRANCH).withheld == search.records(F1).withheld == ()
        assert search.search(QUERY).withheld == ()
        search.branches(BranchQuery("andere Suche", "Hessen"))
        server.forbidden = True
        hits, records = search.branches(BRANCH), search.records(F1)
        # Auch die frühere Antwort auf eine andere Frage enthält den Beleg nicht mehr.
        assert content(path).count(b"Haus 12") == 0
    assert hits.withheld == (
        Withheld("db|testbestand|n12", "Liste 12.", "r12", "o12"),
        Withheld("db|testbestand|n13", "Liste 13."),
    )
    assert hits.withheld[0].references == ("o12", "r12") and hits.withheld[1].references == ()
    (record,) = records.withheld
    assert (record.key, record.record) == (F1, "b2") and record.source
    assert CompanySearch(settings).branches(BRANCH).withheld == ()


def test_forbidden_entry_does_not_return_from_the_last_state(path: Path) -> None:
    def change(name, page, value):
        if name != "branchensuche":
            return value
        if page == 1:
            return None
        return {**value, "daten": [{**e, "weitergabe": "untersagt"} for e in value["daten"]]}

    with company_server() as server:
        server.branches = [place(number) for number in range(10, 14)]
        settings = linked(path, server)
        CompanySearch(settings).branches(BRANCH)
        server.change = change
        answer = CompanySearch(settings).branches(BRANCH)
    assert [hit.record for hit in answer.data] == ["r12", "r13"]
    assert [entry.record for entry in answer.withheld] == ["r10", "r11"]


@pytest.mark.parametrize("call", ["search", "branches", "records", "company", "source_states"])
def test_deleted_entries_are_named_until_the_next_reconciliation(
    path: Path, monkeypatch: pytest.MonkeyPatch, call: str
) -> None:
    ahead = moving_clock(monkeypatch)
    given = {"source_states": (), "branches": (BRANCH,), "search": (QUERY,)}.get(call, (F1,))
    with company_server() as server:
        server.branches = [place(number, original_id=f"o{number}") for number in (10, 11)]
        settings = linked(path, server)
        first = CompanySearch(settings)
        first.search(QUERY), first.branches(BRANCH), first.records(F1)
        server.deleted = {"f3", "r10", "b1"}
        marks = ("id", "beleg_id")
        server.change = lambda name, page, value: (
            {
                **value,
                "daten": [
                    entry
                    for entry in value["daten"]
                    if server.deleted.isdisjoint(entry.get(mark) for mark in marks)
                ],
            }
            if isinstance(value["daten"], list)
            else value
        )
        search = CompanySearch(settings)
        answers = [getattr(search, call)(*given).withheld for _ in range(2)]
        ahead[0] = 3601.0
        later = getattr(search, call)(*given).withheld
    assert answers[0] == answers[1] and later == ()
    firm_gone, hit, record = sorted(answers[0], key=lambda e: (bool(e.source), e.record != "r10"))
    assert firm_gone == Withheld("db|testbestand|f3")
    assert hit == Withheld("db|testbestand|n10", "Liste 10.", "r10", "o10")
    assert (record.key, record.record) == (F1, "b1")
    assert "Beispiel" not in repr(answers) and "Grund" not in repr(answers)


def test_older_database_and_outage_name_nothing_withheld(path: Path) -> None:
    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.old = True
        assert CompanySearch(settings).search(QUERY).withheld == ()
    assert CompanySearch(settings).search(QUERY).withheld == ()
    assert CompanySearch(settings).records(F1).withheld == ()


@pytest.mark.parametrize("wrong", [7, None, ["x"], "x" * 301])
def test_forbidden_entry_without_readable_marks_never_means_a_whole_company(
    path: Path, wrong: object
) -> None:
    broken = [
        {"weitergabe": "untersagt", "id": number, "quelle": wrong, "original_id": wrong}
        for number in (wrong, "n10")
    ]
    with company_server() as server:
        server.branches = [place(10)]
        server.change = lambda name, page, value: (
            {**value, "daten": broken} if name == "branchensuche" else value
        )
        answer = CompanySearch(linked(path, server)).branches(BRANCH)
    assert answer.data == () and answer.withheld == ()
