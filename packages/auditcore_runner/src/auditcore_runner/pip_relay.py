"""Entrypoint for the optional, container-local FlowAgent pip relay."""

from __future__ import annotations

import contextlib
import http.client
import os
import select
import signal
import socket
import socketserver
import sys
import tempfile
from pathlib import Path

ADDRESS = ("127.0.0.1", 13141)
SOCKET = "/run/auditcore/pypi/proxy.sock"


class Relay(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        with socket.socket(socket.AF_UNIX) as upstream, contextlib.suppress(OSError):
            upstream.settimeout(120)
            upstream.connect(SOCKET)
            self.request.settimeout(120)
            while ready := select.select([self.request, upstream], [], [], 120)[0]:
                for source in ready:
                    data = source.recv(65536)
                    if not data:
                        return
                    (upstream if source is self.request else self.request).sendall(data)


def healthy(address: tuple[str, int]) -> bool:
    with contextlib.closing(http.client.HTTPConnection(*address, timeout=5)) as client:
        client.request("GET", "/health")
        return client.getresponse().status == 200


def enable_cache() -> None:
    with socketserver.ThreadingTCPServer(ADDRESS, Relay) as server:
        pid = os.fork()
        if pid == 0:
            try:
                server.serve_forever()
            finally:
                os._exit(1)
    try:
        if not healthy(ADDRESS):
            raise OSError("GET /health nicht erfolgreich")
        cache = tempfile.mkdtemp(prefix="pip-cache-")
    except (OSError, http.client.HTTPException):
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, signal.SIGTERM)
        os.waitpid(pid, 0)
        raise
    os.environ["PIP_INDEX_URL"] = f"http://{ADDRESS[0]}:{ADDRESS[1]}/root/pypi/+simple/"
    os.environ["PIP_CACHE_DIR"] = cache
    print("FlowAgent-Paketserver für pip aktiv", flush=True)


def main() -> None:
    try:
        enable_cache()
    except (OSError, http.client.HTTPException) as error:
        print(f"FlowAgent-Paketserver nicht bereit ({error}), verwende den pip-Standard", file=sys.stderr)
    jit = Path("/run/auditcore/jit").read_text().strip()
    run = "/home/runner/run.sh"
    os.execv(run, [run, "--jitconfig", jit])  # noqa: S606 - fixed runner entrypoint


if __name__ == "__main__":
    main()
