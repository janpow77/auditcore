"""Gemeinsamer npm-Vorrat: Profil, Prüfung und Argumente des Supervisors."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import replace
from importlib.resources import files
from pathlib import Path

import pytest

from auditcore_runner import profile_io
from auditcore_runner.hardware import HostFacts
from auditcore_runner.propose import propose
from auditcore_runner.validation import validate

MOUNT = "--volume npm-gemeinsam:/home/runner/.npm/_cacache"


def test_profile_and_validation(server_facts: HostFacts) -> None:
    base = propose(server_facts, "owner/repo")
    assert "npm_cache_volume" not in json.dumps(profile_io.to_json(base))
    cpu = replace(base.classes["cpu"], npm_cache_volume="npm-gemeinsam", uv_cache_volume="uv-gemeinsam")
    profile = replace(base, classes={**base.classes, "cpu": cpu})
    assert profile_io.from_json(profile_io.to_json(profile)) == profile
    assert validate(profile, server_facts) == []
    for name in ("../boese", "uv-gemeinsam", "auditcore-runner-uv", "auditcore-runner-npm-cpu-1"):
        invalid = replace(base, classes={**base.classes, "cpu": replace(cpu, npm_cache_volume=name)})
        assert any(p.field == "klassen.cpu.npm_cache_volume" for p in validate(invalid, server_facts))


@pytest.mark.skipif(shutil.which("bash") is None, reason="Bash fehlt")
def test_supervisor_args(tmp_path: Path) -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text()
    assert "\n  npm_cache_args\n" in script
    function = script.split("\nnpm_cache_args() {", 1)[1].split("\n}\n", 1)[0]
    docker = tmp_path / "docker"
    docker.write_text('#!/bin/bash\necho "$*" >>"$PROTOKOLL"\nexit "$ENDE"\n')
    docker.chmod(0o755)
    harness = tmp_path / "harness.sh"
    harness.write_text(
        "npm_cache_args() {"
        + function
        + """
}
set -euo pipefail
args=() CLASS=cpu INSTANCE=1
cfg() { if [[ "$1" == .image ]]; then echo abbild; else echo "$configured"; fi; }
log() { echo "LOG $*"; }
npm_cache_args
echo "${args[*]}"
"""
    )
    protocol = tmp_path / "protokoll"

    def run(configured: str = "npm-gemeinsam", code: str = "0") -> tuple[str, str]:
        protocol.write_text("")
        env = {"PATH": f"{tmp_path}:/usr/bin:/bin", "PROTOKOLL": str(protocol), "ENDE": code}
        result = subprocess.run(
            ["bash", str(harness)],
            env=env | {"configured": configured},
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        return result.stdout.strip(), protocol.read_text()

    assert run(configured="") == ("", "")
    output, calls = run(code="1")
    assert "nicht verfügbar" in output and MOUNT not in output
    output, calls = run()
    assert output == MOUNT
    # Jeder Auftrag stellt die Rechte beider Seiten her, statt einem vorhandenen Volume zu trauen.
    assert "--volume auditcore-runner-npm-cpu-1:/home/runner/.npm " in calls
    assert "--volume npm-gemeinsam:/vorrat:nocopy" in calls and "--network none" in calls
    assert "chown -h runner:runner" in calls and "volume rm" not in calls


def test_mount_point_script(tmp_path: Path) -> None:
    """Der Befehl des Hilfscontainers: Modus herstellen, Verknüpfung ablehnen."""
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text()
    command = script.split("    -c '", 1)[1].split("' _ /home/runner", 1)[0]
    shared = tmp_path / "vorrat"
    shared.mkdir(mode=0o000)
    command = command.replace("chown -h runner:runner", "true").replace("/vorrat", str(shared))

    def run(target: Path) -> int:
        return subprocess.run(["sh", "-c", command, "_", str(target)], timeout=5, check=False).returncode

    own = tmp_path / "eigen"
    assert run(own) == 0
    assert own.stat().st_mode & 0o777 == shared.stat().st_mode & 0o777 == 0o755
    link = tmp_path / "verknuepfung"
    link.symlink_to(own)
    assert run(link) != 0
