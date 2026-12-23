"""Befunde der unabhängigen Gegenprüfung: Belege, Geheimnis, Adressen, Zeichen, Vorschläge."""

import json
from collections.abc import Iterator
from http.client import InvalidURL
from pathlib import Path
from urllib.parse import quote

import pytest
from company_database_server import CompanyServer, company_server
from test_database_local import row

from auditcore_company_branch_research import Hit
from auditcore_company_branch_research.database import (
    CompanyQuery,
    CompanySearch,
    Connection,
    DirectResult,
    LocalDatabase,
    RemoteDatabase,
    Secret,
    Settings,
    SourceError,
    SourceState,
    preview,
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


# M4: Suchbegriffe in Fundstellen bleiben lokal.
@pytest.mark.parametrize(
    ("reference", "sent"),
    [
        ("www.example.org/suche?q=GEHEIMWORT", ""),
        ("example.org/suche/GEHEIMWORT", ""),
        ("//example.org/search/GEHEIMWORT", ""),
        ("https://example.org/%73uche/GEHEIMWORT", ""),
        ("https://example.org/t/GEHEIMWORT", ""),
        ("GEHEIMWORT-2024", ""),
        ("q=GEHEIMWORT", ""),
        ("Zeile 3", ""),
        ("Freier Text", ""),
        ("", ""),
        ("/find/Xy1", ""),
        ("AB.12-3", "AB.12-3"),
        ("https://example.org/research/17", "https://example.org/research/17"),
        ("T-1", "T-1"),
        ("01 KX 1234", "01 KX 1234"),
        ("2023/S 123-4567", "2023/S 123-4567"),
        ("www.example.org/t/17?x=GEHEIMWORT", "https://www.example.org/t/17"),
        ("https://example.org/t/17", "https://example.org/t/17"),
    ],
)
def test_search_terms_in_references(
    server: CompanyServer, path: Path, reference: str, sent: str
) -> None:
    store = LocalDatabase(path)
    query = CompanyQuery("Geheimwort")
    store.save_run(query, "ohne", "0.0", store.search(query))
    store.save_rows([row(Fundstelle=reference, Quelle="https://example.org/recherche/GEHEIMWORT")])
    remote = RemoteDatabase(server.connection())
    send(store, remote, preview(store, remote))
    evidence = server.requests[-1][1][0]["belege"][0]
    assert evidence.get("original_id", "") == sent
    assert (evidence["link"], evidence["quelle"]) == ("https://example.org/", "Testliste")
    assert "geheimwort" not in json.dumps(server.requests).casefold()


def test_hit_terms_and_source_names_are_checked_too(server: CompanyServer, path: Path) -> None:
    store = LocalDatabase(path)
    hits = (Hit("wortstamm", "Zellkultur", "schwach"),)
    store.save_rows(
        [row(Quelle="https://example.org/zellkultur", Quellsystem="Zellkultur-Liste", Treffer=hits)]
    )
    evidence = preview(store, RemoteDatabase(server.connection())).items[0].proposal.evidence[0]
    assert (evidence.source, evidence.url) == ("example.org", "https://example.org/")


@pytest.mark.parametrize(
    "link",
    ["https://a.localdomain/x", "https://a.fritz.box/x", "https://fritz.box/x", "https://0x7f.1/a"]
    + ["https://a.home.arpa/x", "https://a..example/x", "https://127.1/x", "https://2130706433/"],
)
def test_more_private_hosts(link: str) -> None:
    assert transfer.public_link(link) == ""


def test_international_host_is_public() -> None:
    assert transfer.public_link("https://müller.example/a") == "https://xn--mller-kva.example/a"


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
