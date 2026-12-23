"""Abruf bei der Firmendatenbank: Seiten, Grenzen, Fassung, Anmeldung und Störungen."""

import logging
import pickle
import shutil
import ssl
import subprocess
import traceback
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path

import pytest
from company_database_server import SECRET, CompanyServer, company_server, firm

from auditcore_company_branch_research.database import (
    CompanyQuery,
    Connection,
    Proposal,
    ProposalEvidence,
    RemoteDatabase,
    Secret,
    SourceError,
    transport,
)

QUERY = CompanyQuery("Enzyme")


@pytest.fixture
def server() -> Iterator[CompanyServer]:
    with company_server() as running:
        yield running


def _code(server: CompanyServer, **options: object) -> str:
    with pytest.raises(SourceError) as caught:
        RemoteDatabase(server.connection(**options)).search(QUERY)
    assert SECRET not in str(caught.value) + repr(caught.value)
    return caught.value.code


def test_search_reads_all_pages_with_origin_and_version(server: CompanyServer) -> None:
    server.notes = [{"text": "Testliste ist veraltet", "mindert": False}]
    answer = RemoteDatabase(server.connection()).search(QUERY)
    assert [hit.key for hit in answer.data] == [f"db|testbestand|f{n}" for n in (1, 2, 3)]
    assert answer.complete and answer.interface_version == "1.0"
    assert [entry.text for entry in answer.limitations] == [
        "Hinweis des Betreibers: „Testliste ist veraltet“"
    ]
    assert answer.data[0].origin.label() == "Firmendatenbank, Stand 2026-11-30"
    assert len(server.requests) == 2


def test_search_terms_travel_in_the_body_only(server: CompanyServer) -> None:
    query = CompanyQuery("Enzyme", " Musterstadt ", "DE7", "123", "LEI")
    RemoteDatabase(server.connection()).search(query)
    path, body = server.requests[0]
    assert path == "/api/firmen/suche"
    assert body == {
        "text": "Enzyme",
        "ort": "Musterstadt",
        "region": "DE7",
        "kennung": "123",
        "kennung_art": "LEI",
        "limit": 2,
    }


def test_company_records_checks_and_sources(server: CompanyServer) -> None:
    remote = RemoteDatabase(server.connection())
    found = remote.company("db|testbestand|f1").data
    assert found is not None
    name, website = found.fields
    assert (name.value, name.result, name.independent_sources) == (
        "Beispiel Enzyme 1 GmbH",
        "mehrfach_bestaetigt",
        2,
    )
    assert name.others[0].value == "Beispiel Enzyme"
    assert website.value is None and len(website.others) == 2
    records = remote.records("db|testbestand|f1").data
    assert records[0].amount and records[0].amount.value == Decimal("1200.50")
    assert records[0].amount.shared and records[1].amount is None
    assert remote.checks("db|testbestand|f1").data[0].result == "bestanden"
    assert remote.source_states().data[0].name == "Testregister"
    missing = remote.company("db|testbestand|f9")
    assert missing.data is None and missing.complete


def test_key_must_belong_to_this_database(server: CompanyServer) -> None:
    remote = RemoteDatabase(server.connection())
    with pytest.raises(ValueError, match="Kein Schlüssel"):
        remote.company("name|muster|")
    for call in (remote.company, remote.records):
        with pytest.raises(SourceError) as caught:
            call("db|andere|f1")
        assert caught.value.code == "andere_firmendatenbank"


def test_other_company_or_value_despite_conflict_is_refused(server: CompanyServer) -> None:
    def other(name: str, page: int, value: dict[str, object]) -> object:
        return {**value, "daten": {**value["daten"], "id": "f2"}}

    server.change = other
    remote = RemoteDatabase(server.connection())
    with pytest.raises(SourceError, match="andere Firma"):
        remote.company("db|testbestand|f1")

    def conflict(name: str, page: int, value: dict[str, object]) -> object:
        field = {"feld": "sitz", "ergebnis": "widerspruechlich", "wert": "Musterstadt"}
        return {**value, "daten": {**value["daten"], "felder": [field]}}

    server.change = conflict
    with pytest.raises(SourceError, match="widersprüchlich"):
        remote.company("db|testbestand|f1")


def test_failure_on_a_later_page_keeps_what_was_read(server: CompanyServer) -> None:
    server.change = lambda name, page, value: value if page == 0 else None
    answer = RemoteDatabase(server.connection()).search(QUERY)
    assert len(answer.data) == 2 and not answer.complete
    assert answer.limitations[0].code == "abbruch"
    assert answer.summary().startswith("2 gefunden. Unvollständig: ")


def test_stock_date_and_repeated_page_between_pages(server: CompanyServer) -> None:
    remote = RemoteDatabase(server.connection())
    server.change = lambda name, page, value: value if page == 0 else {**value, "bestand": "x"}
    assert remote.search(QUERY).limitations[0].code == "antwort_ungueltig"
    server.change = lambda name, page, value: (
        value if page == 0 else {**value, "datenstand": "2026-12-01"}
    )
    changed = remote.search(QUERY)
    assert len(changed.data) == 3
    assert [entry.code for entry in changed.limitations] == ["datenstand_gewechselt"]
    # Verschiebt sich der Bestand, kommt eine Firma doppelt; dieselbe Marke wäre endlos.
    server.change = lambda name, page, value: {**value, "daten": [firm(1)], "weiter": "2"}
    repeated = remote.search(QUERY)
    assert len(repeated.data) == 1 and "mehrfach" in repeated.limitations[0].text


def test_limits_are_named(server: CompanyServer) -> None:
    few = RemoteDatabase(server.connection()).search(CompanyQuery("Enzyme", limit=2))
    assert len(few.data) == 2 and few.limitations[0].code == "treffer_begrenzt"
    page = RemoteDatabase(server.connection(max_pages=1)).search(QUERY)
    assert len(page.data) == 2 and not page.complete


@pytest.mark.parametrize("version", ["2.0", "0.9", "9.\u202e1"])
def test_other_version_is_a_clear_message(server: CompanyServer, version: str) -> None:
    server.version = version
    with pytest.raises(SourceError) as caught:
        RemoteDatabase(server.connection()).search(QUERY)
    assert caught.value.code == "fassung_unpassend"
    assert "Baustein 1.0" in caught.value.text and "\u202e" not in caught.value.text


def test_newer_minor_version_with_unknown_fields_is_fine(server: CompanyServer) -> None:
    server.version = "1.7"
    server.change = lambda name, page, value: {**value, "neu": 1}
    assert RemoteDatabase(server.connection()).search(QUERY).complete


def test_wrong_login(server: CompanyServer) -> None:
    assert _code(server, secret=Secret("falsches-geheimnis")) == "anmeldung_abgelehnt"
    assert _code(server, secret=None) == "anmeldung_abgelehnt"


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (302, "weiterleitung"),
        (403, "anmeldung_abgelehnt"),
        (404, "falsche_adresse"),
        (429, "ausgelastet"),
        (500, "serverfehler"),
    ],
)
def test_status_codes(server: CompanyServer, status: int, code: str) -> None:
    server.raw = lambda handler: handler.send_body(status, b"x", Location="/") or True
    assert _code(server) == code
    assert len(server.requests) == 1


@pytest.mark.parametrize(
    "body",
    [
        b"kein json",
        b"\xff\xfe",
        b"[NaN]",
        b"[" * 100_000,
        b"[]",
        b'{"schnittstelle": "firmendatenbank"}',
        b'{"schnittstelle": "firmendatenbank", "fassung": "1.0"}',
    ],
    ids=["text", "bytes", "nan", "tief", "liste", "ohne-fassung", "ohne-daten"],
)
def test_malformed_answers(server: CompanyServer, body: bytes) -> None:
    server.raw = lambda handler: handler.send_body(200, body) or True
    assert _code(server) == "antwort_ungueltig"


def test_packed_answer_and_echoed_secret(server: CompanyServer) -> None:
    server.raw = lambda handler: handler.send_body(200, b"{}", Content_Encoding="gzip") or True
    assert _code(server) == "antwort_ungueltig"
    server.raw = lambda handler: False
    server.notes = [{"text": f"Anmeldung mit {SECRET}"}]
    assert _code(server) == "antwort_ungueltig"


def test_oversized_answers_stop_early(server: CompanyServer) -> None:
    assert _code(server, max_bytes=100) == "antwort_zu_gross"

    def endless(handler: object) -> bool:
        handler.send_response(200)
        handler.end_headers()
        while not server.stop.is_set():
            handler.wfile.write(b" " * 65536)
        return True

    server.raw = endless
    assert _code(server, max_bytes=200_000) == "antwort_zu_gross"


def test_short_answer_is_an_abort(server: CompanyServer) -> None:
    def short(handler: object) -> bool:
        handler.send_response(200)
        handler.send_header("Content-Length", "500")
        handler.end_headers()
        handler.wfile.write(b"{}")
        handler.close_connection = True
        return True

    server.raw = short
    assert _code(server) == "abbruch"


def test_silent_and_dripping_servers_hit_the_time_limit(server: CompanyServer) -> None:
    server.raw = lambda handler: server.stop.wait(5) or True
    assert _code(server, read_timeout=0.1) == "zeitgrenze"
    # Kopf und Rumpf kommen tröpfelnd: Nur die Gesamtgrenze beendet das.
    for head in (b"", b"HTTP/1.1 200 OK\r\n\r\n"):

        def drip(handler: object, head: bytes = head) -> bool:
            handler.wfile.write(head)
            while not server.stop.wait(0.02):
                handler.wfile.write(b"x")
            return True

        server.raw = drip
        assert _code(server, total=0.3) == "zeitgrenze"


def test_time_limit_covers_all_pages(server: CompanyServer) -> None:
    server.change = lambda name, page, value: server.stop.wait(0.2) or value
    answer = RemoteDatabase(server.connection(total=0.3, page_size=1)).search(QUERY)
    assert 0 < len(answer.data) < 3 and answer.limitations[-1].code == "zeitgrenze"
    assert transport.Transport(server.connection()) is not None
    with pytest.raises(SourceError, match="rechtzeitig"):
        transport.Transport(server.connection()).request("GET", "/auskunft", None, 0.0)


def test_unreachable() -> None:
    with company_server() as server:
        connection = server.connection()
    with pytest.raises(SourceError) as caught:
        RemoteDatabase(connection).info()
    assert caught.value.code == "nicht_erreichbar"


@pytest.mark.parametrize(
    "address",
    [
        "http://firmen.example.org",
        "http://localhost.example.org",
        "ftp://localhost",
        "https://name:geheimwort@firmen.example.org",
        "https://firmen.example.org/?token=geheimwort",
        "https://firmen.example.org:99999",
        "https://firmen.example.org/a b",
        "https://",
        "firmen.example.org",
    ],
)
def test_unsafe_addresses_are_refused(address: str) -> None:
    with pytest.raises(ValueError) as caught:
        Connection(address, Secret(SECRET))
    assert "geheimwort" not in str(caught.value)


def test_connection_rules(tmp_path: Path) -> None:
    for address in ("http://localhost:1", "http://127.0.0.2:1", "http://[::1]:1/api"):
        assert Connection(address).local
    with pytest.raises(ValueError, match="braucht ein Geheimnis"):
        Connection("https://firmen.example.org")
    for options in ({"total": 0}, {"read_timeout": float("inf")}, {"max_pages": 0}):
        with pytest.raises(ValueError, match="Grenzen|grenzen"):
            Connection("http://localhost", **options)
    with pytest.raises(ValueError, match="Seitengröße"):
        Connection("http://localhost", page_size=0)
    broken = Connection("https://localhost", ca_file=tmp_path / "fehlt.pem")
    with pytest.raises(ValueError, match="Zertifizierungsstelle"):
        RemoteDatabase(broken)


def test_secret_never_shows(server: CompanyServer, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    secret = Secret(SECRET)
    connection = server.connection(secret=secret)
    assert SECRET not in f"{secret} {secret!r} {connection!r} {RemoteDatabase(connection)!r}"
    with pytest.raises(TypeError, match="nicht gespeichert"):
        pickle.dumps(connection)
    server.raw = lambda handler: handler.send_body(500, SECRET.encode()) or True
    try:
        RemoteDatabase(connection).search(QUERY)
    except SourceError:
        assert SECRET not in traceback.format_exc()
    assert SECRET not in caplog.text
    for value in ("kurz", "mit leerzeichen", "zeile\r\nX: 1234", "umlaut-äöü-1234"):
        with pytest.raises(ValueError) as caught:
            Secret(value)
        assert value not in str(caught.value)


def test_receipts_must_match(server: CompanyServer) -> None:
    proposal = Proposal("k1", "Muster GmbH", (ProposalEvidence("T", "https://example.org/1"),))
    remote = RemoteDatabase(server.connection())
    assert remote.propose([proposal]).data[0].result == "angenommen"
    assert remote.propose([proposal]).data[0].result == "bekannt"
    server.change = lambda name, page, value: {**value, "daten": []}
    with pytest.raises(SourceError, match="Quittungen"):
        remote.propose([proposal])


@pytest.mark.skipif(shutil.which("openssl") is None, reason="openssl fehlt")
def test_certificate_is_checked(server: CompanyServer, tmp_path: Path) -> None:
    key, certificate = tmp_path / "k.pem", tmp_path / "z.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2"]
        + ["-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"]
        + ["-keyout", str(key), "-out", str(certificate)],
        check=True,
        capture_output=True,
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    address = f"https://localhost:{server.server_port}/api"
    trusted = Connection(address, Secret(SECRET), certificate)
    assert RemoteDatabase(trusted).info().name == "Testbestand"
    with pytest.raises(SourceError) as caught:
        RemoteDatabase(Connection(address, Secret(SECRET))).info()
    assert caught.value.code == "zertifikat_ungueltig"
    # Der Name im Zertifikat muss zur Adresse passen.
    other = Connection(address.replace("localhost", "127.0.0.1"), Secret(SECRET), certificate)
    with pytest.raises(SourceError) as caught:
        RemoteDatabase(other).info()
    assert caught.value.code == "zertifikat_ungueltig"
