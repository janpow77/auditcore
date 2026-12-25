"""Was die Firmendatenbank noch ausgibt: eigene Abfrage, interner Abgleich, Untersagtes."""

import sqlite3
from pathlib import Path

import pytest
from company_database_server import company_server, firm
from test_database_branches import BRANCH, content
from test_database_search import QUERY, codes, linked
from test_database_sync import F1, moving_clock, note, place

from auditcore_company_branch_research.database import (
    GONE,
    PRESENT,
    UNCHECKED,
    BranchQuery,
    CompanyQuery,
    CompanySearch,
    LocalDatabase,
    RemoteDatabase,
    Settings,
)

PREFIX = "db|testbestand|"
ALL = CompanyQuery("Beispiel", limit=5000)
OTHER = BranchQuery("andere Suche", "Hessen")


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "firmen.sqlite"


def keys(numbers) -> list[str]:
    return [f"{PREFIX}f{number}" for number in numbers]


def sent(server) -> list[dict[str, list[str]]]:
    return [body for name, body in server.requests if name == "/api/abgleich"]


def states(answer) -> list[str]:
    return [*answer.data.companies.values(), *answer.data.records.values()]


def later(path: Path, hours: float) -> None:
    """Macht die gemerkten fraglichen Löschungen älter."""
    link = sqlite3.connect(path)
    with link:
        link.execute(
            "UPDATE pending_deletion SET noted_at = strftime('%Y-%m-%dT%H:%M:%f000+00:00', "
            "noted_at, ?)",
            (f"-{hours} hours",),
        )
    link.close()


def test_every_given_number_gets_its_state(path: Path) -> None:
    firms, records = keys([1, 2]), [(F1, "b1"), (F1, "b2")]
    with company_server() as server:
        server.deleted = {"f2", "b1"}
        answer = CompanySearch(linked(path, server)).still_there(firms, records)
        # Kein letzter Stand nötig, und er entsteht auch nicht.
        assert not path.exists()
        direct = RemoteDatabase(server.connection()).still_there(iter(firms), iter(records))
    assert answer.data.companies == {firms[0]: PRESENT, firms[1]: GONE}
    assert answer.data.records == {records[0]: GONE, records[1]: PRESENT}
    assert answer.complete and answer.data == direct.data


def test_result_depends_on_no_instance_expiry_or_overwritten_state(path: Path) -> None:
    """Abbruch nach Erhalt, anderer Prozess, erneute Abfrage, überschriebener Stand."""
    with company_server() as server:
        server.branches = [place(10), place(11)]
        settings = linked(path, server)
        CompanySearch(settings).branches(BRANCH)
        kept = [(f"{PREFIX}n{number}", f"r{number}") for number in (10, 11)]
        server.branches, server.deleted = [place(10)], {"r11", "n11"}
        CompanySearch(settings).branches(BRANCH)
        for days in (90, 90, 0):
            other = Settings(path, settings.mode, settings.connection, last_state_days=days)
            search = CompanySearch(other)
            for _ in range(2):
                found = search.still_there([key for key, _ in kept], kept)
                assert states(found) == [PRESENT, GONE, PRESENT, GONE]
        # Kehrt ein Beleg zurück, gilt wieder die Gegenwart.
        server.deleted = set()
        assert states(search.still_there(records=kept)) == [PRESENT, PRESENT]


@pytest.mark.parametrize("trouble", ["alt", "fehler", "weg", "verboten", "unlesbar", "bestand"])
def test_trouble_never_means_gone(path: Path, trouble: str) -> None:
    def change(name, page, value):
        if name != "abgleich":
            return value
        empty = {"firmen": [], "belege": []}
        if trouble == "bestand":
            return {**value, "bestand": "anderer", "daten": empty}
        return {**value, "daten": {}}

    def raw(handler) -> bool:
        if trouble == "verboten":
            return handler.send_body(401, b"") or True
        return "abgleich" in handler.path and (handler.send_body(500, b"") or True)

    with company_server() as server:
        search = CompanySearch(linked(path, server))
        server.old = trouble == "alt"
        if trouble in ("fehler", "verboten"):
            server.raw = raw
        if trouble in ("unlesbar", "bestand"):
            server.change = change
        if trouble != "weg":
            answer = search.still_there([F1], [(F1, "b1")])
    if trouble == "weg":
        answer = search.still_there([F1], [(F1, "b1")])
    assert states(answer) == [UNCHECKED] * 2 and not answer.complete
    assert ("abgleich_fehlt" in codes(answer)) == (trouble == "alt")


def test_without_a_database_nothing_is_checked(path: Path) -> None:
    answer = CompanySearch(Settings(path)).still_there([F1], [(F1, "b1")])
    assert states(answer) == [UNCHECKED] * 2 and codes(answer) == ["nicht_verknuepft"]


def test_foreign_and_malformed_numbers_stay_at_home(path: Path) -> None:
    firms = ["db|anderer|f1", "eigen|x", "f9", f"{PREFIX}Erika Mustermann", PREFIX, F1]
    records = [("db|anderer|f1", "b7"), (F1, "Mustermann, Erika"), (F1, "")]
    with company_server() as server:
        search = CompanySearch(linked(path, server))
        assert states(search.still_there()) == [] and not server.requests
        answer = search.still_there(firms, records)
        assert sent(server) == [{"firmen": ["f1"], "belege": []}]
    assert states(answer) == [UNCHECKED] * 5 + [PRESENT] + [UNCHECKED] * 3
    assert codes(answer) == ["kennung_unpassend"] and "Erika" not in answer.summary()


@pytest.mark.parametrize("extra", [{}, {"code": "liste_gekuerzt"}, {"code": "treffer_begrenzt"}])
def test_reduced_reconciliation_does_not_count(path: Path, extra: dict[str, str]) -> None:
    def change(name, page, value):
        if name != "abgleich":
            return value
        notes = [note("Bestand wird neu geladen", **extra)]
        return {**value, "hinweise": notes, "daten": {"firmen": ["f1"], "belege": []}}

    with company_server() as server:
        settings = linked(path, server)
        CompanySearch(settings).search(QUERY)
        server.change = change
        answer = CompanySearch(settings).still_there(keys([1, 2]))
        assert states(answer) == [UNCHECKED] * 2 and codes(answer) == ["abgleich_unvollstaendig"]
        server.firms = []
        inside = CompanySearch(settings).search(CompanyQuery("anderes"))
    assert "abgleich_fehlt" in [n.code for n in inside.limitations]
    assert b"Beispiel Enzyme 2" in content(path)


@pytest.mark.parametrize("code", ["personen_ausgenommen", "weitergabe_ungeklaert"])
def test_standing_rules_do_not_spoil_the_reconciliation(path: Path, code: str) -> None:
    with company_server() as server:
        server.notes, server.deleted = [note("gilt immer", code=code)], {"f2"}
        answer = CompanySearch(linked(path, server)).still_there(keys([1, 2]))
    assert states(answer) == [PRESENT, GONE]


def test_each_empty_package_is_confirmed_on_its_own(path: Path) -> None:
    """Das zweite von zwei Paketen kommt einmal leer zurück."""
    with company_server() as server:
        server.firms = [firm(number) for number in range(1, 1502)]
        settings = Settings(path, "lokal", server.connection(page_size=1000))
        CompanySearch(settings).search(ALL)
        empty = {"firmen": [], "belege": []}
        for call in ("still_there", "search"):
            start = len(sent(server))
            server.change = lambda name, page, value, start=start: (
                {**value, "daten": empty}
                if name == "abgleich" and len(sent(server)) == start + 2
                else value
            )
            answer = getattr(CompanySearch(settings), call)(
                keys(range(1, 1502)) if call == "still_there" else ALL
            )
            assert [len(b["firmen"]) for b in sent(server)[start:]] == [1000, 501, 501]
            if call == "still_there":
                assert set(states(answer)) == {PRESENT} and answer.complete
    assert content(path).count(b"Beispiel Enzyme 1501 GmbH") >= 1


def test_failure_in_between_keeps_what_was_settled(path: Path) -> None:
    with company_server() as server:
        server.deleted = {"f1"}
        server.raw = lambda handler: (
            "abgleich" in handler.path
            and len(sent(server)) == 2
            and (handler.send_body(500, b"") or True)
        )
        wanted = keys(range(1, 1502))
        answer = CompanySearch(linked(path, server)).still_there(wanted)
    counted = [states(answer).count(state) for state in (PRESENT, GONE, UNCHECKED)]
    assert counted == [999, 1, 501] and not answer.complete


@pytest.mark.parametrize(
    "asked, gone, plain",
    [(50, 10, GONE), (54, 11, UNCHECKED), (55, 11, GONE), (10, 10, GONE), (11, 11, UNCHECKED)],
)
def test_strikingly_many_need_a_second_run(path: Path, asked: int, gone: int, plain: str) -> None:
    wanted = keys(range(1, asked + 1))
    with company_server() as server:
        server.deleted = {f"f{number}" for number in range(1, gone + 1)}
        search = CompanySearch(linked(path, server))
        first = search.still_there(wanted, [(F1, "b1")])
        second = search.still_there(wanted, [(F1, "b1")], accept_many=True)
    assert states(first).count(plain) == gone and first.data.records == {(F1, "b1"): PRESENT}
    assert ("auffaellig_viele" in codes(first)) == (plain == UNCHECKED)
    assert states(second).count(GONE) == gone and second.complete


def test_reconciling_deletes_strikingly_many_only_after_an_hour(path: Path) -> None:
    def codes_of(answer) -> list[str]:
        return [entry.code for entry in answer.limitations]

    def stored() -> int:
        return sum(f"Beispiel Enzyme {n} GmbH".encode() in content(path) for n in range(1, 21))

    with company_server() as server:
        server.firms = [firm(number) for number in range(1, 21)]
        settings = linked(path, server)
        CompanySearch(settings).search(ALL)
        server.deleted, server.firms = {f"f{number}" for number in range(1, 13)}, []
        # Jede Instanz fragt neu; innerhalb der Stunde löscht keine.
        for _ in range(3):
            assert "abgleich_auffaellig" in codes_of(CompanySearch(settings).source_states())
        assert stored() == 20
        later(path, 1.1)
        # Inzwischen sind einige zurück und eine neue fehlt: Nur Bestätigtes geht.
        server.deleted = {f"f{number}" for number in range(2, 14)}
        assert "abgleich_auffaellig" in codes_of(CompanySearch(settings).source_states())
        text = content(path)
        assert b"Beispiel Enzyme 1 GmbH" in text and b"Beispiel Enzyme 13 GmbH" in text
        assert b"Beispiel Enzyme 2 GmbH" not in text and b"Beispiel Enzyme 12 GmbH" not in text
        # Der Rest ist nicht mehr auffällig und die Merkliste danach leer.
        assert "abgleich_auffaellig" not in codes_of(CompanySearch(settings).source_states())
    assert b"Beispiel Enzyme 13 GmbH" not in content(path)
    with LocalDatabase(path).file.read() as link:
        assert link.execute("SELECT count(*) FROM pending_deletion").fetchone() == (0,)


def test_nothing_the_same_answer_shows_is_deleted(path: Path) -> None:
    """Auch Treffer späterer Seiten zählen."""
    with company_server() as server:
        settings = linked(path, server)
        search = CompanySearch(settings)
        search.search(QUERY)
        for number in (1, 2, 3):
            search.company(f"{PREFIX}f{number}")
        (hit,) = [h for h in search.search(QUERY).data if h.key == f"{PREFIX}f3"]
        search.decide(hit, "abgelehnt")
        server.deleted = {"f3"}
        answer = CompanySearch(settings).search(QUERY)
    assert f"{PREFIX}f3" in [entry.key for entry in answer.data]
    (decision,) = LocalDatabase(path).decisions().values()
    assert "Beispiel Enzyme 3 GmbH" in decision.names


def forbid(name, page, value):
    if name not in ("branchensuche", "belege"):
        return value
    return {**value, "daten": [{**entry, "weitergabe": "untersagt"} for entry in value["daten"]]}


def test_forbidden_hits_leave_earlier_answers_too(path: Path) -> None:
    """Mit Belegkennung über diese, sonst über Firma und Quelle."""
    with company_server() as server:
        server.branches = [
            place(10, beleg_id=None),
            place(11),
            place(12, id="n10", quelle="Andere Liste"),
        ]
        settings = linked(path, server)
        CompanySearch(settings).branches(OTHER)
        server.branches, server.change = server.branches[:2], forbid
        assert CompanySearch(settings).branches(BRANCH).data == ()
    text = content(path)
    assert b"Liste 10." not in text and b"r11" not in text and b"Andere Liste" in text
    assert [hit.record for hit in CompanySearch(settings).branches(OTHER).data] == ["r12"]


def test_forbidden_records_leave_the_search_answers(path: Path) -> None:
    with company_server() as server:
        server.branches = [place(10, id="f1", beleg_id="b1"), place(11)]
        settings = linked(path, server)
        CompanySearch(settings).branches(BRANCH)
        server.change = forbid
        assert CompanySearch(settings).records(F1).data == ()
    assert [hit.record for hit in CompanySearch(settings).branches(BRANCH).data] == ["r11"]


def test_hit_shown_by_the_same_answer_outweighs_a_forbidden_twin(path: Path) -> None:
    def twin(name, page, value):
        if name != "branchensuche":
            return value
        shown = value["daten"][0]
        return {**value, "daten": [shown, {**shown, "weitergabe": "untersagt"}]}

    with company_server() as server:
        server.branches = [place(10)]
        settings = linked(path, server)
        CompanySearch(settings).branches(OTHER)
        server.change = twin
        CompanySearch(settings).branches(BRANCH)
    assert [hit.record for hit in CompanySearch(settings).branches(OTHER).data] == ["r10"]


@pytest.mark.parametrize("wrong", [7, ["x"], "Erika Mustermann, geb. 1.1.1970", "x" * 201])
def test_forbidden_entry_with_a_name_as_number_leaks_and_deletes_nothing(
    path: Path, wrong: object
) -> None:
    broken = {"weitergabe": "untersagt", "id": wrong, "beleg_id": wrong, "quelle": wrong}
    with company_server() as server:
        server.branches = [place(10)]
        settings = linked(path, server)
        CompanySearch(settings).branches(OTHER)
        server.change = lambda name, page, value: (
            {**value, "daten": [broken]} if name == "branchensuche" else value
        )
        answer = CompanySearch(settings).branches(BRANCH)
    assert answer.data == () and "Erika" not in repr(answer)
    assert b"Erika" not in content(path) and b"Haus 10" in content(path)


def test_changing_text_of_a_standing_note_still_leaves_a_newer_state(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    moving_clock(monkeypatch)
    with company_server() as server:
        settings = linked(path, server)
        for age in range(3):
            server.notes = [{"text": f"Liste ist {age} Tage alt"}]
            answer = CompanySearch(settings).search(QUERY)
            assert "letzter_stand_nicht_gespeichert" not in [n.code for n in answer.limitations]
        # Ein zweiter Hinweis mindert stärker als einer.
        server.notes = [{"text": "Liste ist alt"}, {"text": "Quelle fehlt"}]
        answer = CompanySearch(settings).search(QUERY)
    assert "letzter_stand_nicht_gespeichert" in [n.code for n in answer.limitations]


def test_allowed_twin_with_a_number_does_not_save_the_forbidden_one(path: Path) -> None:
    """Dieselbe Firma und Quelle: erlaubt mit Kennung, untersagt ohne."""
    with company_server() as server:
        named, bare = place(10), place(10, beleg_id=None, begruendung="Ohne Kennung")
        server.branches = [named, bare]
        settings = linked(path, server)
        CompanySearch(settings).branches(OTHER)
        server.branches = [named, {**bare, "weitergabe": "untersagt"}]
        CompanySearch(settings).branches(BRANCH)
    assert [hit.record for hit in CompanySearch(settings).branches(OTHER).data] == ["r10"]
    assert b"Ohne Kennung" not in content(path)


@pytest.mark.parametrize("code, state", [("", UNCHECKED), ("personen_ausgenommen", PRESENT)])
def test_reduced_information_counts_like_a_reduced_reconciliation(
    path: Path, code: str, state: str
) -> None:
    extra = {"code": code} if code else {}
    with company_server() as server:
        server.change = lambda name, page, value: (
            {**value, "hinweise": [note("Bestand wird neu geladen", **extra)]}
            if name == "auskunft"
            else value
        )
        answer = CompanySearch(linked(path, server)).still_there([F1])
        assert len(sent(server)) == (state == PRESENT)
    assert states(answer) == [state]
    assert codes(answer) == ([] if code else ["abgleich_unvollstaendig"])


def test_slow_reconciliation_starts_no_pause_but_respects_one(path: Path) -> None:
    with company_server() as server:
        connection = server.connection(total=0.5)
        search = CompanySearch(Settings(path, "lokal", connection, last_state_days=0))
        server.raw = lambda handler: "abgleich" in handler.path and server.stop.wait(1.0)
        answer = search.still_there([F1])
        assert states(answer) == [UNCHECKED] and codes(answer) == ["zeitgrenze"]
        server.raw = lambda handler: False
        assert len(search.branches(BRANCH).data) == 2
        # Ein Ausfall der Suche gilt dagegen auch für diese Abfrage.
        server.raw = lambda handler: server.stop.wait(1.0)
        search.branches(BRANCH)
        before = len(server.requests)
        assert states(search.still_there([F1])) == [UNCHECKED]
        assert len(server.requests) == before


def test_second_run_removes_only_what_the_first_left_open(path: Path) -> None:
    """Der vorgeschriebene Weg eines Verbrauchers."""
    wanted = keys(range(1, 21))
    with company_server() as server:
        search = CompanySearch(linked(path, server))
        server.deleted = {f"f{number}" for number in range(1, 13)}
        first = search.still_there(wanted).data.companies
        server.deleted = {f"f{number}" for number in range(2, 14)}
        second = search.still_there(wanted, accept_many=True).data.companies
    remove = [key for key in wanted if first[key] == UNCHECKED and second[key] == GONE]
    assert remove == keys(range(2, 13)) and second[wanted[12]] == GONE
