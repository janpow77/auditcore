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
    for name in ("../boese", "uv-gemeinsam"):
        invalid = replace(base, classes={**base.classes, "cpu": replace(cpu, npm_cache_volume=name)})
        assert any(p.field == "klassen.cpu.npm_cache_volume" for p in validate(invalid, server_facts))


@pytest.mark.skipif(shutil.which("bash") is None or shutil.which("flock") is None, reason="Bash oder flock fehlt")
def test_supervisor_args(tmp_path: Path) -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text()
    assert "\n  npm_cache_args\n" in script
    function = script.split("\nnpm_cache_args() {", 1)[1].split("\n}\n", 1)[0]
    docker = tmp_path / "docker"
    docker.write_text(
        """#!/bin/bash
echo "$*" >>"$PROTOKOLL"
case "$1 $2" in
  "volume inspect") [[ -e "$VORRAT" ]] ;;
  "volume rm") rm -f "$VORRAT" ;;
  "run --rm") touch "$VORRAT"; [[ -z "${SCHEITERT:-}" ]] ;;
esac
"""
    )
    docker.chmod(0o755)
    harness = tmp_path / "harness.sh"
    harness.write_text(
        "npm_cache_args() {"
        + function
        + """
}
set -euo pipefail
args=()
cfg() { if [[ "$1" == .image ]]; then echo abbild; else echo "$configured"; fi; }
log() { echo "LOG $*"; }
npm_cache_args
echo "${args[*]}"
"""
    )
    protocol, volume = tmp_path / "protokoll", tmp_path / "vorrat"

    def run(configured: str = "npm-gemeinsam", fails: str = "") -> tuple[str, str]:
        protocol.write_text("")
        env = {
            "PATH": f"{tmp_path}:/usr/bin:/bin",
            "SECRET_DIR": str(tmp_path),
            "PROTOKOLL": str(protocol),
            "VORRAT": str(volume),
            "SCHEITERT": fails,
            "configured": configured,
        }
        result = subprocess.run(["bash", str(harness)], env=env, capture_output=True, text=True, timeout=10, check=True)
        return result.stdout.strip(), protocol.read_text()

    assert run(configured="") == ("", "")
    output, calls = run(fails="1")
    assert "nicht verfügbar" in output and MOUNT not in output
    assert "volume rm npm-gemeinsam" in calls and not volume.exists()
    output, calls = run()
    assert output == MOUNT
    assert "chown abbild runner:runner /vorrat" in calls and "--network none" in calls
    output, calls = run()
    assert output == MOUNT and "run" not in calls
