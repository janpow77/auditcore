"""Testserver mit erfundenen Daten. Er prüft den Vertrag auf der Gegenseite."""

import json
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from urllib.parse import parse_qs, unquote, urlsplit

from auditcore_company_branch_research.database import Connection, Secret, interface_contract
from auditcore_company_branch_research.database.contract import check

SECRET = "nur-fuer-tests-0815"
STAND = "2026-11-30"


def firm(number: int, name: str = "", place: str = "Musterstadt") -> dict[str, object]:
    return {
        "id": f"f{number}",
        "name": name or f"Beispiel Enzyme {number} GmbH",
        "ort": place,
        "region": "DE7",
        "art": "unternehmen",
        "nur_kandidat": False,
        "belegzahl": 2,
    }


COMPANY = {
    "id": "f1",
    "name": "Beispiel Enzyme 1 GmbH",
    "felder": [
        {
            "feld": "firmenname",
            "wert": "Beispiel Enzyme 1 GmbH",
            "ergebnis": "mehrfach_bestaetigt",
            "quelle": "Testregister",
            "datenstand": "2026-10-01",
            "unabhaengige_quellen": 2,
            "andere_werte": [
                {"wert": "Beispiel Enzyme", "quelle": "Testliste", "datenstand": "2025-01-01"}
            ],
        },
        {
            "feld": "webseite",
            "wert": None,
            "ergebnis": "widerspruechlich",
            "andere_werte": [
                {"wert": "https://a.example.org", "quelle": "Testregister"},
                {"wert": "https://b.example.org", "quelle": "Testliste"},
            ],
        },
    ],
}
RECORDS = [
    {
        "id": "b1",
        "quelle": "Testliste",
        "original_id": "T-1",
        "titel": "Erfundenes Vorhaben",
        "datum": "2025-05-01",
        "betrag": {"wert": "1200.50", "einheit": "EUR", "art": "zuwendung", "gemeinsam": True},
        "link": "https://example.org/t/1",
        "datenstand": "2026-10-01",
        "abgerufen": "2026-10-02T08:00:00Z",
        "nutzung": "erfundene Lizenz",
        "weitergabe": "mit_vermerk",
    },
    {"id": "b2", "quelle": "Testregister"},
]
STEPS = [
    {
        "feld": "Anschrift",
        "regel": "A6",
        "ergebnis": "bestanden",
        "entscheidung": "automatisch",
        "zeitpunkt": "2026-10-02T08:00:00Z",
        "rasterfassung": "2",
    }
]
BRANCHES = [
    {
        "id": "f1",
        "name": "Beispiel Enzyme 1 GmbH",
        "gruppe": "1",
        "gruppe_name": "1 Unternehmen",
        "ort": "Musterstadt",
        "stand": "vermutet",
        "herkunft": "a",
        "herkunft_name": "(a) Angabe der Quelle",
        "system": "WZ2025",
        "code": "72.1",
        "titel": "Erfundene Forschung",
        "stufe": "Gruppe",
        "begruendung": "Wirtschaftszweig laut Testregister",
        "textstelle": "Erfundene Enzyme",
        "quelle": "Testregister",
        "weitergabe": "mit_vermerk",
        "beleg_id": "b1",
        "original_id": "T-1",
        "link": "https://example.org/t",
        "link_art": "quellseite",
        "weitere_gruende": ["d Name"],
        "weitere_namen": ["Beispiel Enzyme Labor"],
        "weitere_ids": ["f2"],
    },
    {
        "id": "f3",
        "name": "Beispiel-Hochschule",
        "stelle": "Institut für Erfundenes",
        "gruppe": "3",
        "stand": "nur Hinweis",
        "herkunft": "d",
    },
]
SOURCES = [{"id": "q1", "name": "Testregister", "zustand": "ok", "datenstand": "2026-10-01"}]


class CompanyServer(ThreadingHTTPServer):
    """Hält Daten, Anfragen und eingestellte Störungen."""

    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.firms = [firm(1), firm(2), firm(3)]
        self.stock = "testbestand"
        self.version = "1.1"
        # Wie eine Gegenstelle mit Fassung 1.0: ohne Branchensuche und Abgleich.
        self.old = False
        self.branches = [dict(entry) for entry in BRANCHES]
        self.deleted: set[str] = set()
        self.accepts = True
        self.notes: list[dict[str, object]] = []
        self.requests: list[tuple[str, object]] = []
        self.proposals: dict[str, object] = {}
        self.errors: list[str] = []
        self.stop = Event()
        # Antwort je Anfragenummer ändern: Name, Seite und Umschlag; None trennt die Verbindung.
        self.change: Callable[[str, int, dict[str, object]], object] = lambda name, page, value: (
            value
        )
        self.raw: Callable[[_Handler], bool] = lambda handler: False

    def handle_error(self, request: object, client_address: object) -> None:
        """Abgebrochene Verbindungen gehören zu den Tests, Vertragsfehler nicht."""
        error = sys.exc_info()[1]
        if not isinstance(error, OSError):
            self.errors.append(repr(error))

    def connection(self, **options: object) -> Connection:
        values = {"secret": Secret(SECRET), "page_size": 2, **options}
        return Connection(f"http://127.0.0.1:{self.server_port}/api", **values)


class _Handler(BaseHTTPRequestHandler):
    server: CompanyServer
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:
        """Keine Ausgabe im Test."""

    def do_GET(self) -> None:
        self._answer(None)

    def do_POST(self) -> None:
        size = int(self.headers["Content-Length"])
        self._answer(json.loads(self.rfile.read(size)))

    def send_body(self, status: int, body: bytes, **headers: str) -> None:
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        for name, value in headers.items():
            self.send_header(name.replace("_", "-"), value)
        self.end_headers()
        self.wfile.write(body)

    def _answer(self, body: object) -> None:
        self.server.requests.append((self.path, body))
        if self.server.raw(self):
            return
        if self.headers["Authorization"] != f"Bearer {SECRET}":
            # Ein schlecht gebauter Server wiederholt das Geheimnis im Fehlertext.
            self.send_body(401, str(self.headers["Authorization"]).encode())
            return
        parts = urlsplit(self.path)
        if self.server.old and parts.path in ("/api/branchen/suche", "/api/abgleich"):
            self.send_body(404, b"")
            return
        name, data, page, following = self._route(parts.path, parse_qs(parts.query), body)
        value: dict[str, object] = {
            "schnittstelle": "firmendatenbank",
            "fassung": self.server.version,
            "bestand": self.server.stock,
            "datenstand": STAND,
            "hinweise": self.server.notes,
            "weiter": following,
            "daten": data,
        }
        target = interface_contract()["x-endpunkte"][name]
        assert target["methode"] == self.command
        check("huelle", {**value, "fassung": "1.1"})
        check(target["daten"].removeprefix("#/$defs/"), data)
        changed = self.server.change(name, page, value)
        if changed is None:
            self.close_connection = True
            return
        self.send_body(200, json.dumps(changed).encode())

    def _route(
        self, path: str, query: dict[str, list[str]], body: object
    ) -> tuple[str, object, int, str | None]:
        parts = [unquote(part) for part in path.split("/")[2:]]
        page = int(query.get("weiter", ["0"])[0])
        if parts == ["auskunft"]:
            info = {"name": "Testbestand", "vorschlag_erlaubt": self.server.accepts}
            return "auskunft", info, 0, None
        if parts == ["firmen", "suche"]:
            return ("suche", *self._search(body))
        if parts == ["branchen", "suche"]:
            check("branchensuche", body)
            assert isinstance(body, dict)
            start, size = int(body.get("weiter", 0)), body["limit"]
            found = self.server.branches
            following = str(start + size) if len(found) > start + size else None
            return "branchensuche", found[start : start + size], start // size, following
        if parts == ["abgleich"]:
            check("abgleich", body)
            assert isinstance(body, dict)
            left = {k: [n for n in v if n not in self.server.deleted] for k, v in body.items()}
            return "abgleich", left, 0, None
        if parts == ["quellen"]:
            return "quellen", SOURCES, page, None
        if parts == ["vorschlag"]:
            return "vorschlag", self._propose(body), 0, None
        if len(parts) == 2:
            return "firma", COMPANY if parts[1] == "f1" else None, 0, None
        if parts[2] == "belege":
            return "belege", RECORDS[page : page + 1], page, "1" if page == 0 else None
        return "laufkarte", STEPS, page, None

    def _search(self, body: object) -> tuple[object, int, str | None]:
        check("suche", body)
        assert isinstance(body, dict)
        start, size = int(body.get("weiter", 0)), body["limit"]
        words = body.get("text", "").casefold()
        found = [f for f in self.server.firms if words in str(f["name"]).casefold()]
        following = str(start + size) if len(found) > start + size else None
        return found[start : start + size], start // size, following

    def _propose(self, body: object) -> object:
        check("vorschlagsliste", body)
        assert isinstance(body, list)
        receipts = []
        for entry in body:
            known = entry["id"] in self.server.proposals
            self.server.proposals.setdefault(entry["id"], entry)
            receipts.append({"id": entry["id"], "ergebnis": "bekannt" if known else "angenommen"})
        return receipts


@contextmanager
def company_server() -> Iterator[CompanyServer]:
    server = CompanyServer()
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.stop.set()
        server.shutdown()
        server.server_close()
        thread.join()
    assert server.errors == []
