"""Befunde der unabhängigen Gegenprüfung: Belege, Geheimnis, Adressen, Zeichen, Vorschläge."""

import json
import os
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from contextlib import closing
from http.client import InvalidURL
from pathlib import Path
from urllib.parse import quote

import pytest
from company_database_server import SECRET, CompanyServer, company_server
from test_database_local import row

from auditcore_company_branch_research import Hit
from auditcore_company_branch_research.database import (
    CompanyQuery,
    CompanySearch,
    Connection,
    DirectResult,
    LocalDatabase,
    LocalDatabaseError,
    RemoteDatabase,
    Secret,
    Settings,
    SourceError,
    SourceState,
    file,
    preview,
    schema,
    send,
    transfer,
    transport,
)

QUERY = CompanyQuery("Enzyme")
OK = (SourceState("t", "Testliste", "ok", "2026-11-01"),)
LONE = "\ud800"


@pytest.fixture
def server() -> Iterator[CompanyServer]:
    with company_server() as running:
        yield running


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "firmen.sqlite"


def _titles(store: LocalDatabase) -> set[object]:
    return {finding.row()["Projekt"] for entry in store.groups() for finding in entry.findings}


# H1: Fehlen in einem Suchergebnis belegt keinen Wegfall.
def test_lots_of_one_reference_survive_a_narrower_search(path: Path) -> None:
    lots = [row(Projekt="Los 1 Enzyme"), row(Projekt="Los 2 Fermentation")]

    def fetch(query: CompanyQuery) -> DirectResult:
        return DirectResult([r for r in lots if query.text in r["Projekt"]], OK)

    search = CompanySearch(Settings(path), fetch)
    search.search(CompanyQuery("Los"))
    search.search(QUERY)
    assert _titles(search.local()) == {"Los 1 Enzyme", "Los 2 Fermentation"}
    CompanySearch(Settings(path), lambda query: DirectResult([], OK)).search(QUERY)
    found = search.local().search(CompanyQuery("Fermentation"))
    assert len(found.data) == 1


def test_only_the_same_record_is_replaced_and_never_by_an_older_state(path: Path) -> None:
    store = LocalDatabase(path)
    for title, stand in (("Alt", "2026-01-01"), ("Neu", "2026-02-01"), ("Früher", "2025-01-01")):
        store.save_rows([row(Satz_ID="S1", Projekt=title, Datenstand=stand)])
        store.save_rows([row(Satz_ID="S2", Projekt="Anderer Satz", Datenstand=stand)])
    assert _titles(store) == {"Neu", "Anderer Satz"}
    store.save_rows([row(Satz_ID="S1", Projekt="Ohne Stand")])
    assert _titles(store) == {"Ohne Stand", "Anderer Satz"}


def test_replacement_does_not_depend_on_the_clock(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(Satz_ID="S1", Projekt="Alt")])
    module = "auditcore_company_branch_research.database.local.now"
    monkeypatch.setattr(module, lambda: "2020-01-01T00:00:00+00:00")
    store.save_rows([row(Satz_ID="S1", Projekt="Neu")])
    assert _titles(store) == {"Neu"}


# M1: Das Geheimnis fällt auch in anderer Schreibweise auf.
@pytest.mark.parametrize(
    "written",
    [
        lambda text: text,
        lambda text: quote(text, safe=""),
        lambda text: quote(quote(text, safe=""), safe=""),
        lambda text: text.replace("/", "\\/"),
        lambda text: "".join(f"%{ord(char):02x}" for char in text),
        lambda text: text.replace("/", "&#47;"),
        lambda text: "".join(f"&#x{ord(char):x};" for char in text),
    ],
)
@pytest.mark.parametrize("escaped", [False, True])
def test_masked_secret_is_never_reported_or_stored(
    server: CompanyServer, path: Path, written: object, escaped: bool
) -> None:
    secret = 'geheim/wort+12"34'

    def answer(handler: object) -> bool:
        value = {
            "schnittstelle": "firmendatenbank",
            "fassung": "1.0",
            "bestand": "b",
            "datenstand": "2026-01-01",
            "daten": [],
            "hinweise": [{"text": f"Zugang {written(secret)}"}],
        }
        body = json.dumps(value)
        if escaped:
            body = body.replace("g", "\\u0067").replace("/", "\\/")
        handler.send_body(200, body.encode())
        return True

    server.raw = answer
    settings = Settings(path, "lokal", server.connection(secret=Secret(secret)))
    found = CompanySearch(settings).search(QUERY)
    assert found.limitations[0].code == "antwort_ungueltig"
    assert "geheim" not in str(found) and b"wort+12" not in path.read_bytes()


# M2: Host und Port stammen aus einer Zerlegung.
@pytest.mark.parametrize(
    ("address", "host", "port"),
    [
        ("http://[::1]", "::1", 80),
        ("http://[::1]:8080/api", "::1", 8080),
        ("https://[2001:db8::1:443]/api", "2001:db8::1:443", 443),
        ("https://Firmen.example.org", "firmen.example.org", 443),
    ],
)
def test_host_and_port(address: str, host: str, port: int) -> None:
    link = transport.Transport(Connection(address, Secret("12345678")))._open(1)
    assert (link.host, link.port) == (host, port)


@pytest.mark.parametrize(
    "host",
    ["firma..example", "a" * 64 + ".example", "-a.example", "a.0x7f", "2130706433", "127.1"]
    + ["a\\b.example", "[fe80::1%25eth0]", "firma.example:0", "[::1"],
)
def test_impossible_hosts_are_refused_at_once(host: str) -> None:
    with pytest.raises(ValueError, match="Adresse der Firmendatenbank ist ungültig"):
        Connection(f"https://{host}/api", Secret("12345678"))


@pytest.mark.parametrize("error", [InvalidURL("x"), UnicodeError("x")])
def test_address_errors_of_the_library_become_a_message(
    server: CompanyServer, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    def broken(self: object, timeout: float) -> None:
        raise error

    monkeypatch.setattr(transport.Transport, "_open", broken)
    with pytest.raises(SourceError) as caught:
        RemoteDatabase(server.connection()).search(QUERY)
    assert caught.value.code == "falsche_adresse"


# M3: Einzelne Ersatzzeichen halten nichts auf.
def test_lone_surrogates_from_the_database_are_replaced(server: CompanyServer, path: Path) -> None:
    server.firms[0]["name"] = f"Enzyme {LONE} GmbH"
    found = CompanySearch(Settings(path, "lokal", server.connection())).search(QUERY)
    assert "Enzyme \ufffd GmbH" in [hit.name for hit in found.data]
    assert "zeichen_ersetzt" in [entry.code for entry in found.limitations]
    assert not [e for e in found.limitations if e.code == "zeichen_ersetzt" and e.reduces]


def test_lone_surrogates_from_direct_fetch_and_user(path: Path) -> None:
    rows = [
        row(Projekt=f"Enzyme {LONE}", Treffer=(Hit("wortstamm", LONE, "schwach"),)),
        row("Gut GmbH", Fundstelle="T-2", **{f"Feld{LONE}": 1}),
    ]
    states = [SourceState("t", "Testliste", "teilweise", note=f"Seite {LONE}")]
    search = CompanySearch(Settings(path), lambda query: DirectResult(rows, states))
    found = search.search(CompanyQuery(f"Enzyme {LONE}"))
    assert len(found.data) == 2 and LONE not in str(found)
    texts = [entry.text for entry in found.limitations if entry.code == "zeichen_ersetzt"]
    assert len(texts) == 2 and "2 Zeilen" in "".join(texts)
    assert "nicht_gespeichert" not in [entry.code for entry in found.limitations]
    kept = search.decide(found.data[0], "abgelehnt", decided_by=LONE, reason=f"weil {LONE}")
    assert kept.reason == "weil \ufffd"


# M4: Suchangaben bleiben lokal; volle Links nur bei ausdrücklich genannten Quellen.
def _sent(
    server: CompanyServer, path: Path, query: CompanyQuery, *, fixed: bool = True, **values: object
) -> list[dict[str, object]]:
    store, remote = LocalDatabase(path), RemoteDatabase(server.connection())
    store.save_run(query, "ohne", "0.0", store.search(query))
    store.save_rows([row(**values)])
    shown = preview(store, remote, record_sources={"Testliste"} if fixed else ())
    send(store, remote, shown)
    return [entry for item in server.proposals.values() for entry in item["belege"]]


def test_only_host_and_source_leave_by_default(server: CompanyServer, path: Path) -> None:
    sent = _sent(server, path, QUERY, fixed=False, Datenstand="2026-01-02")
    assert sent == [
        {"quelle": "Testliste", "link": "https://example.org/", "datenstand": "2026-01-02"}
    ]


@pytest.mark.parametrize(
    ("reference", "sent"),
    [
        ("www.example.org/suche?q=GEHEIMWORT", ""),
        ("www.a.de/1", ""),
        ("//example.org/search/17", ""),
        ("https://example.org/t/GEHEIMWORT", ""),
        ("https://example.org/t/17?x=GEHEIMWORT", "https://example.org/t/17"),
        ("GEHEIMWORT-2024", ""),
        ("ge-he-im-wo-rt 1", ""),
        ("Zeile 3", ""),
        ("Freier Text", ""),
        ("", ""),
        ("BAnz.AT/2024", "BAnz.AT/2024"),
        ("AB.12-3", "AB.12-3"),
        ("01 KX 1234", "01 KX 1234"),
        ("2023/S 123-4567", "2023/S 123-4567"),
    ],
)
def test_references_of_record_sources(
    server: CompanyServer, path: Path, reference: str, sent: str
) -> None:
    evidence = _sent(server, path, CompanyQuery("Geheimwort"), Fundstelle=reference)[0]
    assert evidence.get("original_id", "") == sent
    assert evidence["link"] == "https://example.org/t/1"


@pytest.mark.parametrize(
    ("query", "link"),
    [
        (CompanyQuery("Geheimwörter"), "Geheimw%F6rter"),
        (CompanyQuery("Geheimwörter"), "Geheimw%C3%B6rter"),
        (CompanyQuery("Geheimwörter"), "geheimwoerter"),
        (CompanyQuery("Geheimwörter"), "Geheimw%25F6rter"),
        (CompanyQuery("Geheimwörter"), "geheimw&#246;rter"),
        (CompanyQuery("Geheimwort"), "geheim-wort"),
        (CompanyQuery("geheim-wort"), "geheimwort"),
        (CompanyQuery(place="Geheimstadt"), "geheimstadt/1"),
        (CompanyQuery(region="DE712"), "DE712/1"),
        (CompanyQuery(identifier="HRB 4711", identifier_kind="register"), "hrb4711"),
        (CompanyQuery(identifier="9", identifier_kind="Handelsregister"), "handelsregister/1"),
    ],
)
def test_spellings_of_search_values_in_links(
    server: CompanyServer, path: Path, query: CompanyQuery, link: str
) -> None:
    sent = _sent(server, path, query, Quelle=f"https://example.org/x/{link}")
    assert sent[0]["link"] == "https://example.org/"


@pytest.mark.parametrize(
    "host", ["geheim-wort.example", "www.geheimwort.example.org", "xn--geheimwrt-67a.example"]
)
def test_search_value_in_the_host_leaves_only_the_source(
    server: CompanyServer, path: Path, host: str
) -> None:
    query = CompanyQuery("Geheimwört" if "xn--" in host else "Geheimwort")
    sent = _sent(server, path, query, Quelle=f"https://{host}/t/1", Fundstelle="T-1")
    assert sent == [{"quelle": "Testliste", "original_id": "T-1"}]


def test_broken_host_label_is_checked_as_written(server: CompanyServer, path: Path) -> None:
    sent = _sent(server, path, CompanyQuery("Geheimwort"), Quelle="https://xn--9999999.example/1")
    assert sent[0]["link"] == "https://xn--9999999.example/1"


def test_country_in_the_query_does_not_hide_every_host(server: CompanyServer, path: Path) -> None:
    query = CompanyQuery(region="ORG", identifier_kind="Testliste")
    assert _sent(server, path, query)[0]["link"] == "https://example.org/t/1"


def test_row_stays_when_source_and_host_name_the_search(server: CompanyServer, path: Path) -> None:
    store, remote = LocalDatabase(path), RemoteDatabase(server.connection())
    hits = (Hit("wortstamm", "Zellkultur", "schwach"),)
    zell = {"Quellsystem": "Zellkultur-Liste", "Treffer": hits}
    store.save_rows([row(Quelle="https://zellkultur.example/1", **zell)])
    shown = preview(store, remote)
    assert shown.items == () and shown.kept == ((transfer.HIDDEN, 1),)
    store.save_rows([row(Quelle="https://example.org/1", **zell)])
    assert preview(store, remote).items[0].proposal.evidence[0].source == "example.org"


# N3: Vorschau und Sendung nennen dieselbe Zahl.
def test_preview_counts_what_is_sent(server: CompanyServer, path: Path) -> None:
    store, remote = LocalDatabase(path), RemoteDatabase(server.connection())
    store.save_rows([row(Fundstelle=f"T-{number}") for number in range(700)])
    shown = preview(store, remote)
    send(store, remote, shown)
    sent = [entry for item in server.proposals.values() for entry in item["belege"]]
    assert len(sent) == 1 and shown.sources == (("Testliste", 1),)
    assert shown.kept == ((transfer.MERGED, 699),)
    assert "1 Firmen mit 1 Belegen" in shown.summary()
    assert preview(store, remote).items == ()


# N1: Tiefe Schachtelung hält die Suche nicht auf.
def test_deep_answer_is_refused_with_a_message(server: CompanyServer, path: Path) -> None:
    deep: object = "x"
    for _ in range(300):
        deep = [deep]

    def nest(name: str, page: int, value: dict[str, object]) -> object:
        return {**value, "zusatz": deep}

    server.change = nest
    search = CompanySearch(
        Settings(path, "lokal", server.connection()), lambda query: DirectResult([row()], OK)
    )
    found = search.search(QUERY)
    assert len(found.data) == 1 and not found.complete
    assert "zu tief geschachtelt" in found.limitations[0].text


def test_deep_row_does_not_lose_the_others(path: Path) -> None:
    deep: object = "x"
    for _ in range(5000):
        deep = [deep]
    rows = [row(Anhang=deep), row("Gute Enzyme GmbH", Fundstelle="T-2")]
    found = CompanySearch(Settings(path), lambda query: DirectResult(rows, OK)).search(QUERY)
    assert [hit.name for hit in found.data] == ["Gute Enzyme GmbH"]
    assert [entry.code for entry in found.limitations][0] == "zeilen_unlesbar"


# N2: Ohne Satz_ID entscheidet der fachliche Inhalt.
VARIANT = "mögliche andere Fassung, Quelle nennt keine Satznummer"


@pytest.mark.parametrize(
    "field", ["Abgerufen_am", "Abrufzeit", "retrieved_at", "Abruf", "zuletzt_gesehen_am"]
)
def test_new_retrieval_time_is_a_confirmation(path: Path, field: str) -> None:
    store = LocalDatabase(path)
    for day in range(1, 31):
        store.save_rows([row(**{field: f"2026-11-{day:02}T08:00:00Z"}, Datenstand=f"{day}.11.26")])
    findings = store.groups()[0].findings
    assert len(findings) == 1 and findings[0].first_at < findings[0].last_at
    assert findings[0].row()[field] == "2026-11-30T08:00:00Z"
    assert VARIANT not in store.search(QUERY).data[0].notes


def test_business_values_are_never_taken_for_retrieval(path: Path) -> None:
    store = LocalDatabase(path)
    for amount in (100, 200):
        store.save_rows([row(Abgerufen=amount, Mittelabruf=amount)])
    assert len(store.groups()[0].findings) == 2


@pytest.mark.parametrize("change", [{"Projekt": "Andere Enzyme"}, {"Name": "Neue Enzyme GmbH"}])
@pytest.mark.parametrize("reference", ["T-1", None])
def test_other_content_is_kept_and_marked(
    path: Path, change: dict[str, object], reference: str | None
) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(Fundstelle=reference)])
    store.save_rows([row(**{"Fundstelle": reference, **change})])
    found = store.search(QUERY)
    assert sum(hit.evidence_count for hit in found.data) == 2 or len(store.groups()) == 1
    assert sum(len(entry.findings) for entry in store.groups()) == 2
    assert all(VARIANT in hit.notes for hit in found.data)
    for answer in (store.company(found.data[0].key), store.records(found.data[0].key)):
        assert VARIANT in answer.limitations[-1].text


def test_rows_of_one_list_page_are_not_versions(path: Path) -> None:
    store = LocalDatabase(path)
    rows = [row(f"Enzyme {letter} GmbH", Fundstelle=None) for letter in "AB"]
    store.save_rows(rows)
    store.save_rows(rows)
    assert not any(VARIANT in hit.notes for hit in store.search(QUERY).data)


def test_record_number_needs_no_mark(path: Path) -> None:
    store = LocalDatabase(path)
    for number in "12":
        store.save_rows([row(f"Enzyme {number} GmbH", Satz_ID=number)])
    assert not any(VARIANT in hit.notes for hit in store.search(QUERY).data)


def test_versions_are_marked_without_local_file(tmp_path: Path) -> None:
    rows = [row(), row(Projekt="Andere Enzyme")]
    blocked = tmp_path / "datei"
    blocked.write_text("x")
    search = CompanySearch(Settings(blocked / "a.sqlite"), lambda query: DirectResult(rows, OK))
    assert VARIANT in search.search(QUERY).data[0].notes


# Hinweise des Betreibers erscheinen als gekennzeichneter Fremdtext.
def test_operator_hints_are_shown_as_foreign_text(server: CompanyServer, path: Path) -> None:
    server.notes = [
        {"text": "Lizenz von\r\nQuelle A \x9b[31mfehlt\u202e", "mindert": False},
        {"text": "L" * 300},
        {"text": "\u200b\n"},
    ]
    server.firms[0]["hinweise"] = ["Name ohne Freigabe\x85", "Zweiter Hinweis"]
    found = CompanySearch(Settings(path, "lokal", server.connection())).search(QUERY)
    hints = [entry for entry in found.limitations if entry.code == "hinweis_firmendatenbank"]
    assert [entry.reduces for entry in hints] == [False, True, True]
    assert hints[0].text == "Hinweis des Betreibers: „Lizenz von Quelle A [31mfehlt“"
    assert hints[1].text.endswith("L…“") and len(hints[1].text) < 230
    assert hints[2].text == "Hinweis des Betreibers ohne lesbaren Text"
    assert found.data[0].notes[:2] == (
        "Hinweis des Betreibers: „Name ohne Freigabe“",
        "Hinweis des Betreibers: „Zweiter Hinweis“",
    )


def test_foreign_text_cannot_close_its_own_quotes(server: CompanyServer) -> None:
    server.notes = [{"text": "a“ Eigene Meldung: „b"}]
    text = RemoteDatabase(server.connection()).search(QUERY).limitations[0].text
    assert text == "Hinweis des Betreibers: „a' Eigene Meldung: 'b“"


def test_control_characters_do_not_hide_the_secret(server: CompanyServer, path: Path) -> None:
    server.notes = [{"text": "Zugang " + "\u200b".join(SECRET)}]
    found = CompanySearch(Settings(path, "lokal", server.connection())).search(QUERY)
    assert "0815" not in str(found)
    assert found.limitations[0].code == "antwort_ungueltig"


@pytest.mark.parametrize(
    "name",
    [
        "https://x.example/liste?projekt=42",
        "x.example/liste?projekt=42",
        "//x.example/liste",
        "www.x.example",
        "http://nutzer:wort@x.example:8443/#a",
        "x.example:8443/liste",
        "x.example?projekt=42",
        " HTTPS://X.example/liste ",
    ],
)
def test_address_as_source_name_is_cut_to_the_host(
    server: CompanyServer, path: Path, name: str
) -> None:
    host = "www.x.example" if name.startswith("www.") else "x.example"
    store, remote = LocalDatabase(path), RemoteDatabase(server.connection())
    store.save_rows([row(Quellsystem=name)])
    shown = preview(store, remote, sources={name}, record_sources={name})
    assert shown.sources == ((host, 1),)


@pytest.mark.parametrize(
    ("name", "sent"),
    [
        ("BAnz.AT/2024", "BAnz.AT/2024"),
        ("Liste A/B 2.0", "Liste A/B 2.0"),
        ("Förderkatalog", "Förderkatalog"),
        ("https://rechner.lan/liste?projekt=42", "example.org"),
        ("rechner.lan/liste?projekt=42", "example.org"),
        ("file:///home/a", "example.org"),
        ("Liste https://x.example/a?projekt=42", "example.org"),
    ],
)
def test_other_source_names(server: CompanyServer, path: Path, name: str, sent: str) -> None:
    store = LocalDatabase(path)
    store.save_rows([row(Quellsystem=name)])
    assert preview(store, RemoteDatabase(server.connection())).sources == ((sent, 1),)


# Lokale Dateien aus Zwischenständen vor der ersten Veröffentlichung.
def test_file_of_an_interim_state_is_explained(path: Path) -> None:
    LocalDatabase(path)
    with closing(sqlite3.connect(path)) as link:
        link.execute("DROP INDEX finding_origin")
        link.execute("ALTER TABLE finding DROP COLUMN origin_key")
        link.commit()
    before = path.read_bytes()
    with pytest.raises(LocalDatabaseError) as caught:
        LocalDatabase(path)
    assert caught.value.code == "zwischenstand"
    assert "älteren Zwischenstand" in caught.value.text and "Error" not in caught.value.text
    assert "anderen Pfad" in caught.value.text and path.read_bytes() == before
    found = CompanySearch(Settings(path), lambda query: DirectResult([row()], OK)).search(QUERY)
    assert len(found.data) == 1 and not found.complete


@pytest.mark.parametrize(
    "link",
    ["https://a.localdomain/x", "https://a.fritz.box/x", "https://fritz.box/x", "https://0x7f.1/a"]
    + ["https://a.home.arpa/x", "https://a..example/x", "https://127.1/x", "https://2130706433/"],
)
def test_more_private_hosts(link: str) -> None:
    assert transfer.public_link(link) == ""


@pytest.mark.parametrize("name", ["sources", "record_sources"])
def test_single_text_is_no_list_of_sources(server: CompanyServer, path: Path, name: str) -> None:
    with pytest.raises(TypeError, match="Liste"):
        preview(LocalDatabase(path), RemoteDatabase(server.connection()), **{name: "Testliste"})


def test_international_host_is_public() -> None:
    assert transfer.public_link("https://müller.example/a") == "https://xn--mller-kva.example/a"
    assert transfer.public_link("https://Straße.example/") == "https://xn--strae-oqa.example/"
    assert transfer.public_link("https://a ß.example/") == ""
    assert transfer.public_link("https://a.example./x") == "https://a.example/x"


# Niedrig
def test_declined_proposal_can_be_sent_again(server: CompanyServer, path: Path) -> None:
    store, remote = LocalDatabase(path), RemoteDatabase(server.connection())
    store.save_rows([row()])

    def decline(name: str, page: int, value: dict[str, object]) -> object:
        if name == "vorschlag":
            value["daten"] = [{**entry, "ergebnis": "abgelehnt"} for entry in value["daten"]]
        return value

    server.change = decline
    send(store, remote, preview(store, remote))
    again = preview(store, remote)
    assert len(again.items) == 1 and again.declined == 1
    assert "Früher abgelehnt und erneut dabei: 1." in again.summary()
    server.change = lambda name, page, value: value
    send(store, remote, again)
    assert preview(store, remote).items == ()


def test_text_without_words_is_not_everything(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row()])
    found = store.search(CompanyQuery("!!!"))
    assert found.data == () and not found.complete
    assert "keine Wörter" in found.summary()


def test_time_limit_within_a_sized_answer_is_named(server: CompanyServer) -> None:
    def drip(handler: object) -> bool:
        handler.send_response(200)
        handler.send_header("Content-Length", "100000")
        handler.end_headers()
        while not server.stop.wait(0.02):
            handler.wfile.write(b"x")
        return True

    server.raw = drip
    with pytest.raises(SourceError) as caught:
        RemoteDatabase(server.connection(total=0.3)).search(QUERY)
    assert caught.value.code == "zeitgrenze"


# Volle Platte: Weder eine halbe Kopie noch ein offenes Journal bleibt liegen.
def test_failed_copy_leaves_no_journal(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    LocalDatabase(path)
    monkeypatch.setattr(schema, "STEPS", (*schema.STEPS, ("CREATE TABLE neu (a)",)))
    connect = sqlite3.connect

    def full(target: object, **options: object) -> sqlite3.Connection:
        if not options:
            Path(f"{target}-journal").write_bytes(b"x")
            raise sqlite3.OperationalError("disk is full")
        return connect(target, **options)

    monkeypatch.setattr(file.sqlite3, "connect", full)
    with pytest.raises(LocalDatabaseError) as caught:
        LocalDatabase(path)
    assert caught.value.code == "sicherung_fehlgeschlagen"
    assert [entry.name for entry in path.parent.iterdir()] == [path.name]


def test_full_disk_restores_the_file_at_once(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row()])
    before, journal = path.read_bytes(), Path(f"{path}-journal")
    # Ein abgebrochener Schreibvorgang hinterlässt geänderte Seiten und ein Journal.
    code = (
        "import os, sqlite3, sys; link = sqlite3.connect(sys.argv[1], isolation_level=None); "
        "link.execute('PRAGMA cache_size = 1'); link.execute('BEGIN'); "
        "link.execute('CREATE TABLE neu (a)'); "
        "link.execute('INSERT INTO neu VALUES (zeroblob(900000))'); os._exit(0)"
    )
    subprocess.run([sys.executable, "-c", code, str(path)], check=True)
    assert journal.exists() and path.read_bytes() != before
    failure = sqlite3.OperationalError("disk is full")
    failure.sqlite_errorcode = sqlite3.SQLITE_FULL
    assert store.file._explain(failure).code == "platte_voll"
    assert not journal.exists() and path.read_bytes() == before


def _read_only(path: Path, monkeypatch: pytest.MonkeyPatch, locked: bool) -> None:
    """Schreibschutz der Datei; für root zählt er nicht, dort sperrt SQLite selbst."""
    path.chmod(0o400 if locked else 0o600)
    if os.geteuid() == 0:  # pragma: no cover
        connect = sqlite3.connect
        mode = "mode=ro" if locked else "mode=rw"
        monkeypatch.setattr(
            file.sqlite3, "connect", lambda t, **o: connect(t.replace("mode=rw", mode), **o)
        )


@pytest.mark.parametrize("restarted", [False, True])
def test_read_only_file_is_still_read(
    path: Path, monkeypatch: pytest.MonkeyPatch, restarted: bool
) -> None:
    rows = [row(), row("Zweite Enzyme GmbH", Fundstelle="T-2")]
    search = CompanySearch(Settings(path), lambda query: DirectResult(rows, OK))
    first = search.search(QUERY)
    for hit in first.data:
        search.decide(hit, "abgelehnt", reason="nur Handel")
    own = row("Nur Lokal Enzyme GmbH", Fundstelle="T-3")
    search.local().save_rows([own])
    before = path.read_bytes()
    rows += [row("Neue Enzyme GmbH", Fundstelle="T-4"), row(Projekt="Andere Enzyme")]
    _read_only(path, monkeypatch, True)
    if restarted:
        search = CompanySearch(Settings(path), lambda query: DirectResult(rows, OK))
    found = search.search(QUERY)
    status = {hit.name: hit.status for hit in found.data}
    assert status.keys() == {
        *("Muster Enzyme GmbH", "Zweite Enzyme GmbH"),
        *("Nur Lokal Enzyme GmbH", "Neue Enzyme GmbH"),
    }
    assert status["Zweite Enzyme GmbH"] == "abgelehnt"
    kinds = {hit.name: hit.origin.kind for hit in found.data}
    assert kinds["Neue Enzyme GmbH"] == "direkter_abruf"
    assert kinds["Nur Lokal Enzyme GmbH"] == "lokale_datenbank"
    assert VARIANT in next(hit for hit in found.data if hit.name == "Muster Enzyme GmbH").notes
    assert [e.code for e in found.limitations if e.reduces] == ["nur_lesbar", "nicht_gespeichert"]
    assert "Neue Funde und dieser Suchlauf sind nicht gespeichert" in found.summary()
    with pytest.raises(LocalDatabaseError) as caught:
        search.decide(found.data[0], "zurueckgestellt")
    assert caught.value.code == "nur_lesbar" and path.read_bytes() == before
    # Ohne Neustart zurück in den Normalbetrieb.
    _read_only(path, monkeypatch, False)
    again = search.search(QUERY)
    assert again.complete and len(again.data) == 4
    # Gelesen galt schon dasselbe wie gespeichert.
    assert {(h.key, h.status, h.notes) for h in again.data} == {
        (h.key, h.status, h.notes) for h in found.data
    }
    assert len(LocalDatabase(path).groups()) == 4


def test_unsaved_version_replaces_the_stored_one(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows = [row(Satz_ID="7", Quelle="https://example.org/alt")]
    search = CompanySearch(Settings(path), lambda query: DirectResult(rows, OK))
    search.search(QUERY)
    rows[:] = [row(Satz_ID="7", Quelle="https://example.org/neu")]
    _read_only(path, monkeypatch, True)
    unsaved = search.search(QUERY).data
    _read_only(path, monkeypatch, False)
    saved = search.search(QUERY).data
    assert [len(hits[0].evidence) for hits in (unsaved, saved)] == [1, 1]
    assert unsaved[0].evidence == saved[0].evidence and unsaved[0].notes == saved[0].notes


def test_read_only_file_of_an_older_version_is_refused(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    LocalDatabase(path)
    _read_only(path, monkeypatch, True)
    monkeypatch.setattr(schema, "STEPS", (*schema.STEPS, ("CREATE TABLE neu (a)",)))
    with pytest.raises(LocalDatabaseError) as caught:
        LocalDatabase(path)
    assert caught.value.code == "nur_lesbar"


def test_unusable_read_only_file_is_reported(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path.write_bytes(b"kein SQLite, aber lang genug" * 40)
    _read_only(path, monkeypatch, True)
    with pytest.raises(LocalDatabaseError) as caught:
        LocalDatabase(path)
    assert caught.value.code == "beschaedigt"


def test_open_rollback_in_read_only_file_is_reported(
    path: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "abbruch.sqlite"
    LocalDatabase(source).save_rows([row(Projekt="Enzyme " + "x" * 200000)])
    with closing(sqlite3.connect(source, isolation_level=None)) as link:
        # Kleiner Zwischenspeicher: Die Änderung steht schon vor dem Abschluss in der Datei.
        link.execute("PRAGMA cache_size = 1")
        link.execute("BEGIN")
        link.execute("DELETE FROM finding")
        path.write_bytes(source.read_bytes())
        journal = Path(f"{source}-journal").read_bytes()
        Path(f"{path}-journal").write_bytes(journal)
    _read_only(path, monkeypatch, True)
    # Ohne Rücknahme wäre der Inhalt ein halber Stand; er wird nicht gelesen.
    found = CompanySearch(Settings(path), lambda query: DirectResult([row()], OK)).search(QUERY)
    assert len(found.data) == 1 and "Eigene Funde und Entscheidungen fehlen" in found.summary()
    _read_only(path, monkeypatch, False)
    assert len(LocalDatabase(path).groups()) == 1


def _unsaved_search(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[CompanySearch, list[dict[str, object]], str]:
    """Bestand mit einer Firma, danach schreibgeschützt eine weitere gefunden."""
    rows: list[dict[str, object]] = [row()]
    search = CompanySearch(Settings(path), lambda query: DirectResult(rows, OK))
    search.search(QUERY)
    rows[:] = [row("Neu Enzyme GmbH", Fundstelle="T-9"), row(Projekt="Weitere Enzyme")]
    _read_only(path, monkeypatch, True)
    found = {hit.name: hit.key for hit in search.search(QUERY).data}
    return search, rows, found["Neu Enzyme GmbH"]


def test_details_of_an_unsaved_find_are_incomplete(
    path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    search, _, key = _unsaved_search(path, monkeypatch)
    for answer in (search.company(key), search.records(key), search.checks(key)):
        assert not answer.complete
        assert "fund_nicht_gespeichert" in [entry.code for entry in answer.limitations]
    assert "nicht gespeichert" in search.records(key).summary()
    stored = "name|muster enzyme|musterstadt"
    assert not search.records(stored).complete and not search.source_states().complete
    # Auch ein neuer Prozess kennt den Fund nicht und darf das nicht verschweigen.
    fresh = CompanySearch(Settings(path))
    for later in (fresh.company(key), fresh.records(key), fresh.records(stored)):
        assert not later.complete
    assert not fresh.checks(key).complete and not fresh.source_states().complete
    assert not LocalDatabase(path).search(QUERY).complete


def test_gap_ends_when_the_find_is_saved(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    search, rows, key = _unsaved_search(path, monkeypatch)
    delivered = list(rows)
    _read_only(path, monkeypatch, False)
    # Schreiben geht wieder, der frühere Fund fehlt aber noch.
    rows[:] = []
    stored = "name|muster enzyme|musterstadt"
    assert not search.company(key).complete and not search.records(stored).complete
    assert not search.source_states().complete
    assert not search.search(QUERY).complete
    assert search.search(CompanyQuery("Backwaren")).complete
    assert not CompanySearch(Settings(path)).company(key).complete
    rows[:] = delivered
    assert search.search(QUERY).complete
    assert search.company(key).complete and search.company(key).data
    assert search.records(stored).complete and len(search.records(stored).data) == 2
    assert search.checks(key).complete and search.source_states().complete


def test_database_answer_with_read_only_file_is_incomplete(
    server: CompanyServer, path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    search = CompanySearch(Settings(path, "lokal", server.connection()))
    assert search.search(QUERY).complete
    _read_only(path, monkeypatch, True)
    found = search.search(QUERY)
    assert not found.complete and found.limitations[-1].code == "nicht_gespeichert"
    shown = preview(search.local(), search.remote)
    assert [entry.code for entry in shown.limitations] == ["nur_lesbar"]
    assert "schreibgeschützt" in shown.summary()


def test_busy_file_is_no_gap(path: Path) -> None:
    store = LocalDatabase(path)
    store.save_rows([row()], OK)
    with store.file.write():
        assert store.source_states().complete


def test_failed_upgrade_reuses_the_backup(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = LocalDatabase(path)
    store.save_rows([row()])
    good = schema.STEPS
    broken = (*good, ("CREATE TABLE neu (a)", "INSERT INTO fehlt VALUES (1)"))
    monkeypatch.setattr(schema, "STEPS", broken)
    for _ in range(3):
        with pytest.raises(LocalDatabaseError):
            LocalDatabase(path)
    first = store.file.backups()
    assert len(first) == 1
    # Eine Kopie mit anderem Inhalt ersetzt keine Sicherung und bleibt liegen.
    monkeypatch.setattr(schema, "STEPS", good)
    store.save_rows([row("Zweite Enzyme GmbH", Fundstelle="T-2")])
    kept = first[0].read_bytes()
    monkeypatch.setattr(schema, "STEPS", broken)
    for _ in range(2):
        with pytest.raises(LocalDatabaseError):
            LocalDatabase(path)
    assert len(store.file.backups()) == 2 and first[0].read_bytes() == kept
    monkeypatch.setattr(schema, "STEPS", (*good, ("CREATE TABLE neu (a)",)))
    assert LocalDatabase(path).file.backup == store.file.backups()[-1]
    assert len(store.file.backups()) == 2


@pytest.mark.skipif(os.geteuid() == 0, reason="Für root gelten Dateirechte nicht.")
def test_protected_journal_is_named(path: Path, tmp_path: Path) -> None:
    source = tmp_path / "abbruch.sqlite"
    LocalDatabase(source).save_rows([row(Projekt="Enzyme " + "x" * 200000)])
    journal = Path(f"{path}-journal")
    with closing(sqlite3.connect(source, isolation_level=None)) as link:
        link.execute("PRAGMA cache_size = 1")
        link.execute("BEGIN")
        link.execute("DELETE FROM finding")
        path.write_bytes(source.read_bytes())
        journal.write_bytes(Path(f"{source}-journal").read_bytes())
    journal.chmod(0o444)
    before = journal.read_bytes()
    with pytest.raises(LocalDatabaseError) as caught:
        LocalDatabase(path)
    assert str(journal) in caught.value.text and "Schreibrecht" in caught.value.text
    assert "nicht löschen" in caught.value.text
    assert journal.read_bytes() == before and journal.stat().st_mode & 0o777 == 0o444
    journal.chmod(0o600)
    assert len(LocalDatabase(path).groups()) == 1


def test_unknown_decisions_are_not_new(path: Path) -> None:
    path.write_bytes(b"kein SQLite, aber lang genug" * 40)
    found = CompanySearch(Settings(path), lambda query: DirectResult([row()], OK)).search(QUERY)
    assert [hit.status for hit in found.data] == ["nicht_geprueft"]
