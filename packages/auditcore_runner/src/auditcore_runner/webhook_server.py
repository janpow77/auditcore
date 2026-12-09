"""HTTP receiver for GitHub App ``workflow_job`` webhooks (stdlib server, own process).

Deliberately separate from the local UI (:mod:`web`): the webhook endpoint is
reached through a public tunnel, the UI and its JSON API must stay local. The
receiver accepts exactly one route (``POST <pfad>``, plus ``GET <pfad>`` as a
health check without content) and rejects every request whose
``X-Hub-Signature-256`` does not match the secret file. The secret is re-read
per request, so rotating it needs no restart.
"""

from __future__ import annotations

import json
import re
import socket
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import profile_io, webhook
from .profile import Profile

# GitHub-Zustellungen für workflow_job sind wenige Kilobyte; die Obergrenze lässt Luft.
MAX_BODY = 256 * 1024
# Gesamtfrist je Verbindung (Kopfzeilen + Körper + Verarbeitung), nicht nur je recv().
DEADLINE_SECONDS = 20.0
# Gleichzeitige Verbindungen; darüber sofort 503 statt weiterer Threads.
MAX_CONNECTIONS = 32
CONTENT_LENGTH = re.compile(r"^[0-9]{1,8}$")
BUSY_RESPONSE = (
    b"HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json; charset=utf-8\r\n"
    b'Content-Length: 25\r\nConnection: close\r\n\r\n{"fehler": "ausgelastet"}'
)


@dataclass
class Receiver:
    """Everything a request needs; paths are injectable for tests."""

    profile_path: Path
    settings: webhook.Settings
    secret_file: Path | None = None
    state_file: Path | None = None
    trigger_file: Path | None = None
    log: Callable[[str], None] = lambda text: None

    def profile(self) -> Profile | None:
        """The current profile, or None if unreadable (logged, the delivery gets 503)."""
        try:
            return profile_io.load(self.profile_path)
        except (OSError, ValueError) as error:  # ValueError umfasst JSONDecodeError und ProfileFormatError
            self.log(f"Webhook nicht verarbeitet: Profil nicht lesbar ({type(error).__name__})")
            return None

    def handle(self, headers: dict[str, str], body: bytes) -> tuple[HTTPStatus, dict[str, object]]:
        """Verify and apply one delivery; header names are lower case."""
        try:
            secret = webhook.load_secret(self.secret_file)
        except webhook.WebhookError as error:
            self.log(f"Webhook abgewiesen: {error}")
            return HTTPStatus.SERVICE_UNAVAILABLE, {"fehler": "Empfänger nicht eingerichtet"}
        if not webhook.signature_valid(secret, body, headers.get("x-hub-signature-256")):
            self.log("Webhook abgewiesen: Signatur ungültig")
            return HTTPStatus.UNAUTHORIZED, {"fehler": "Signatur ungültig"}
        delivery = headers.get("x-github-delivery", "")
        if not webhook.DELIVERY_ID.match(delivery):
            return HTTPStatus.BAD_REQUEST, {"fehler": "X-GitHub-Delivery fehlt"}
        if not headers.get("content-type", "").startswith("application/json"):
            return HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"fehler": "nur application/json"}
        try:
            payload: object = json.loads(body)
        except ValueError:
            return HTTPStatus.BAD_REQUEST, {"fehler": "kein gültiges JSON"}
        event = headers.get("x-github-event", "")
        profile = self.profile()
        if profile is None:
            return HTTPStatus.SERVICE_UNAVAILABLE, {"fehler": "Profil nicht lesbar"}
        with webhook.locked_state(self.state_file) as state:
            outcome = webhook.apply_event(state, profile, event, delivery, payload)
        if outcome == "neu":
            webhook.touch_trigger(self.trigger_file)
        if outcome in ("neu", "erledigt"):
            self.log(f"workflow_job {outcome} ({delivery})")
        return HTTPStatus.OK, {"ergebnis": outcome}


class Handler(BaseHTTPRequestHandler):
    server_version = "auditcore-runner-webhook"
    receiver: Receiver
    # Langsame oder hängende Verbindungen nicht unbegrenzt offen halten: Zeitlimit je
    # Lesevorgang plus Gesamtfrist, nach der die Verbindung hart geschlossen wird.
    timeout = 10
    deadline_seconds = DEADLINE_SECONDS

    def setup(self) -> None:
        super().setup()
        watch = getattr(self.server, "watch", None)
        if watch is not None:
            watch(self.connection, self.deadline_seconds)

    def finish(self) -> None:
        unwatch = getattr(self.server, "unwatch", None)
        if unwatch is not None:
            unwatch(self.connection)
        # Nach Fristablauf ist der Socket schon zu; das Leeren des Puffers scheitert dann.
        try:
            super().finish()
        except OSError:
            return

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - stdlib signature
        return

    def _json(self, code: HTTPStatus, data: object) -> None:
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        try:
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            # Verbindung inzwischen geschlossen (Frist, Abbruch des Gegenübers): nichts mehr zu tun.
            self.close_connection = True

    def _route(self) -> bool:
        return self.path.split("?", 1)[0] == self.receiver.settings.path

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        if self._route():
            self._json(HTTPStatus.OK, {"bereit": True})
        else:
            self._json(HTTPStatus.NOT_FOUND, {"fehler": "nicht gefunden"})

    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        if not self._route():
            self._json(HTTPStatus.NOT_FOUND, {"fehler": "nicht gefunden"})
            return
        length_header = self.headers.get("Content-Length", "")
        # str.isdigit() akzeptiert auch „²“; nur ASCII-Ziffern sind eine Länge.
        if not CONTENT_LENGTH.match(length_header):
            self._json(HTTPStatus.LENGTH_REQUIRED, {"fehler": "Content-Length fehlt"})
            return
        length = int(length_header)
        if length > MAX_BODY:
            self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"fehler": "Anfrage zu groß"})
            return
        try:
            body = self.rfile.read(length)
        except OSError:
            self.close_connection = True
            return
        if len(body) < length:
            self.close_connection = True
            return
        headers = {key.lower(): value for key, value in self.headers.items()}
        try:
            code, data = self.receiver.handle(headers, body)
        except Exception as error:  # noqa: BLE001 - jede Ausnahme wird zur allgemeinen 500
            self.receiver.log(f"Webhook nicht verarbeitet: {type(error).__name__}")
            code, data = HTTPStatus.INTERNAL_SERVER_ERROR, {"fehler": "nicht verarbeitet"}
        self._json(code, data)


def make_handler(receiver: Receiver) -> type[BaseHTTPRequestHandler]:
    return type("BoundWebhookHandler", (Handler,), {"receiver": receiver})


class LimitedServer(ThreadingHTTPServer):
    """Threading server with a cap on concurrent connections (immediate 503 above it)."""

    daemon_threads = True
    max_connections = MAX_CONNECTIONS

    def server_activate(self) -> None:
        super().server_activate()
        self._slots = threading.BoundedSemaphore(self.max_connections)
        # Ein einziger Überwachungs-Thread für die Gesamtfrist aller Verbindungen
        # (statt eines Timers je Verbindung: hält die Thread-Zahl bei Verbindungen + 2).
        self._deadlines: dict[socket.socket, float] = {}
        self._deadline_lock = threading.Lock()
        self._closed = threading.Event()
        threading.Thread(target=self._watchdog, name="webhook-frist", daemon=True).start()

    def watch(self, connection: socket.socket, seconds: float) -> None:
        with self._deadline_lock:
            self._deadlines[connection] = time.monotonic() + seconds

    def unwatch(self, connection: socket.socket) -> None:
        with self._deadline_lock:
            self._deadlines.pop(connection, None)

    def _watchdog(self) -> None:
        while not self._closed.wait(0.25):
            now = time.monotonic()
            with self._deadline_lock:
                expired = [conn for conn, deadline in self._deadlines.items() if deadline <= now]
                for conn in expired:
                    del self._deadlines[conn]
            for conn in expired:
                # Gesamtfrist abgelaufen (z. B. tröpfelnde Kopfzeilen): Lesen und Schreiben beenden.
                try:
                    conn.shutdown(socket.SHUT_RDWR)
                except OSError:
                    continue

    def server_close(self) -> None:
        if hasattr(self, "_closed"):
            self._closed.set()
        super().server_close()

    def handle_error(self, request: object, client_address: object) -> None:
        # Keine Traceback-Flut im Journal (abgebrochene Verbindungen): nur der Typ.
        error = sys.exc_info()[1]
        print(f"Webhook-Verbindung abgebrochen: {type(error).__name__}", file=sys.stderr)

    def process_request(self, request: socket.socket, client_address: object) -> None:  # type: ignore[override]
        if not self._slots.acquire(blocking=False):
            try:
                request.settimeout(1)
                request.sendall(BUSY_RESPONSE)
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request: socket.socket, client_address: object) -> None:  # type: ignore[override]
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


def make_server(receiver: Receiver) -> LimitedServer:
    settings = receiver.settings
    return LimitedServer((settings.address, settings.port), make_handler(receiver))


def serve(receiver: Receiver) -> None:  # pragma: no cover - blocking
    make_server(receiver).serve_forever()
