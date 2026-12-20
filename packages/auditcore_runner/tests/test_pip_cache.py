from __future__ import annotations

import json
import os
import shutil
import socket
import socketserver
import subprocess
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler
from importlib.resources import files
from pathlib import Path

import pytest

from auditcore_runner import pip_relay, profile_io
from auditcore_runner.hardware import HostFacts
from auditcore_runner.propose import propose
from auditcore_runner.validation import validate


def test_pip_cache_profile(server_facts: HostFacts) -> None:
    base = propose(server_facts, "owner/repo")
    assert "pip_lan_cache" not in json.dumps(profile_io.to_json(base))
    cpu = replace(base.classes["cpu"], pip_lan_cache=True)
    profile = replace(base, classes={**base.classes, "cpu": cpu})
    assert profile_io.from_json(profile_io.to_json(profile)) == profile
    assert validate(profile, server_facts) == []
    invalid = replace(profile, backend="scaleset")
    assert any(p.field == "klassen.cpu.pip_lan_cache" for p in validate(invalid, server_facts))


@pytest.mark.skipif(shutil.which("bash") is None, reason="Bash fehlt")
def test_pip_cache_args(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text()
    assert "\n  pip_cache_args\n" in script
    function = script.split("\npip_cache_args() {", 1)[1].split("\n}", 1)[0]
    monkeypatch.chdir(tmp_path)
    run = Path(".local/share/flow-agent/pypi/run")
    run.mkdir(parents=True)
    (tmp_path / "pip_relay.py").touch()
    data = tmp_path / "data"
    data.mkdir()
    harness = data / "supervisor.sh"
    harness.write_text(
        "pip_cache_args() {"
        + function
        + """
}
set -euo pipefail
HOME=$PWD BACKEND=jit current_base="$1" configured="$2"
args=()
cfg() { echo "$configured"; }
log() { :; }
pip_cache_args
echo "${args[*]} ${entry_args[*]}"
"""
    )

    def args(target: str = "repos/owner/repo", enabled: str = "true") -> str:
        result = subprocess.run(
            ["bash", str(harness), target, enabled], cwd=tmp_path, capture_output=True, text=True, timeout=5, check=True
        )
        return result.stdout.strip()

    assert not args()
    with socket.socket(socket.AF_UNIX) as proxy:
        proxy.bind(str(run / "proxy.sock"))
        assert not args(enabled="false")
        assert not args(target="orgs/owner")
        result = args()
        assert "dst=/run/auditcore/pypi,readonly" in result
        assert "--entrypoint /usr/bin/python3 -I -B /run/auditcore/pip_relay.py" in result


@pytest.mark.parametrize("status", [200, 503])
def test_health_through_relay(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, status: int) -> None:
    class Health(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response_only(status if self.path == "/health" else 404)
            self.end_headers()

    monkeypatch.chdir(tmp_path)
    path = "proxy.sock"
    monkeypatch.setattr(pip_relay, "SOCKET", path)
    with (
        socketserver.UnixStreamServer(path, Health) as unix,
        socketserver.ThreadingTCPServer(("127.0.0.1", 0), pip_relay.Relay) as tcp,
    ):
        threads = [threading.Thread(target=server.handle_request, daemon=True) for server in (tcp, unix)]
        for thread in threads:
            thread.start()
        assert pip_relay.healthy(tcp.server_address) == (status == 200)
        for thread in threads:
            thread.join(timeout=3)


@pytest.mark.parametrize("ready", [True, False])
def test_pip_env_only_when_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ready: bool) -> None:
    monkeypatch.setattr(pip_relay.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(pip_relay, "ADDRESS", ("127.0.0.1", 0))
    monkeypatch.setattr(pip_relay, "healthy", lambda _: ready)
    monkeypatch.setattr(os, "fork", lambda: 100)
    monkeypatch.setattr(os, "kill", lambda *_: None)
    monkeypatch.setattr(os, "waitpid", lambda *_: None)
    monkeypatch.setenv("PIP_INDEX_URL", "default")
    monkeypatch.setenv("PIP_CACHE_DIR", "default")
    if ready:
        pip_relay.enable_cache()
        assert os.environ["PIP_INDEX_URL"].endswith("/root/pypi/+simple/")
        cache = Path(os.environ["PIP_CACHE_DIR"])
        assert cache.parent == tmp_path and cache.name.startswith("pip-cache-")
        assert cache.stat().st_mode & 0o777 == 0o700
    else:
        with pytest.raises(OSError):
            pip_relay.enable_cache()
        assert os.environ["PIP_INDEX_URL"] == os.environ["PIP_CACHE_DIR"] == "default"
