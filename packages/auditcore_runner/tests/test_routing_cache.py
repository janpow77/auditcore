from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import replace
from importlib.resources import files
from pathlib import Path

import pytest

from auditcore_runner import cli, github, profile_io, routing
from auditcore_runner.hardware import HostFacts
from auditcore_runner.profile import Profile
from auditcore_runner.propose import propose


@pytest.fixture
def profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, server_facts: HostFacts) -> Profile:
    monkeypatch.setattr(routing, "state_dir", lambda: tmp_path)
    base = propose(server_facts, "owner/repo")
    return replace(base, target=replace(base.target, watched_repos=("owner/second",)))


def test_resource_changes_preserve_queue_identity_only(profile: Profile) -> None:
    cpu = profile.classes["cpu"]
    scaled = replace(
        profile,
        classes={**profile.classes, "cpu": replace(cpu, cpus=cpu.cpus + 1)},
        scaling=replace(profile.scaling, gpu_shared_services=("docker:voice",)),
        version=profile.version + 1,
    )
    assert profile_io.content_hash(profile) != profile_io.content_hash(scaled)
    assert routing._cache_path(profile) == routing._cache_path(scaled)
    for changed in (
        replace(profile, host="other"),
        replace(profile, target=replace(profile.target, watched_repos=("owner/third",))),
        replace(profile, auth=replace(profile.auth, installation_id=1234)),
        replace(profile, backend="scaleset"),
        replace(profile, scale_set=replace(profile.scale_set, name_prefix="different")),
        replace(profile, classes={**profile.classes, "cpu": replace(cpu, labels=(*cpu.labels, "other"))}),
        replace(profile, classes={**profile.classes, "cpu": replace(cpu, enabled=False)}),
        replace(profile, classes={**profile.classes, "cpu": replace(cpu, kind="gpu")}),
        replace(profile, classes={"other": cpu}),
    ):
        assert routing._cache_path(profile) != routing._cache_path(changed)


def _legacy(profile: Profile, age: int) -> Path:
    path = routing._cache_path(profile).with_name(profile_io.content_hash(profile) + ".json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"owner/repo": {}, "owner/second": {"cpu": 1}}))
    when = time.time() - age
    os.utime(path, (when, when))
    path.with_suffix(".zeiten").write_text(json.dumps([path.stat().st_mtime_ns, [[123, "owner/second", "cpu"]]]))
    return path


def test_upgrade_preserves_age_and_arrival_without_network(profile: Profile) -> None:
    old = _legacy(profile, 9)
    arrivals: list[routing.Arrival] = []
    client = github.Client("", token_source=lambda: pytest.fail("unexpected scan"))
    counts = routing._cached_scan(client, profile, 20, arrivals)
    assert counts["owner/second"] == {"cpu": 1}
    assert arrivals == [(123, "owner/second", "cpu")]
    assert routing._cache_path(profile).stat().st_mtime_ns == old.stat().st_mtime_ns
    changed = replace(profile, scaling=replace(profile.scaling, gpu_shared_services=("docker:voice",)))
    assert routing._cached_scan(client, changed, 20) == counts


@pytest.mark.parametrize("foreign", [True, False])
def test_old_or_unrelated_snapshot_never_becomes_fresh(
    profile: Profile, foreign: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    _legacy(replace(profile, host="different") if foreign else profile, 0 if foreign else 45)
    calls = []

    def scan(*args: object, **kwargs: object) -> list[github.QueuedJob]:
        calls.append(True)
        return []

    monkeypatch.setattr(routing, "queued_jobs", scan)
    counts = routing._cached_scan(github.Client("t"), profile, 20)
    assert calls == [True] and counts["owner/second"] == {}


def test_old_scan_lock_prevents_second_scan(
    profile: Profile, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fcntl = pytest.importorskip("fcntl")
    old = _legacy(profile, 400)
    saved = profile_io.save(profile, tmp_path / "profile.json")
    with old.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert cli.main(["--profil", str(saved), "ziel", "cpu", "cpu-1"]) == 75
        assert "Zwischenstand" in capsys.readouterr().err
    assert not routing._cache_path(profile).exists()


@pytest.mark.skipif(not shutil.which("bash"), reason="Bash fehlt")
@pytest.mark.parametrize(("exitcode", "delay"), [(75, 5), (2, 60)])
def test_retry_delay_only_shortened_for_busy_scan(tmp_path: Path, exitcode: int, delay: int) -> None:
    supervisor = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text()
    functions, loop = supervisor.rsplit("\nwhile true; do", 1)
    harness = (
        functions
        + """
wait_for_prerequisites() { :; }
wait_until_allowed() { :; }
registration_base() { return "$CODE"; }
refresh_token() { :; }
cleanup() { echo cleanup; }
sleep() { echo "delay $1"; exit 0; }
while true; do"""
        + loop
    )
    result = subprocess.run(
        ["bash", "-c", harness, "supervisor", "cpu", "1"],
        env={"PATH": "/usr/bin:/bin", "AUDITCORE_RUNNER_PROFILE": "profile", "CODE": str(exitcode)},
        cwd=tmp_path,
        timeout=5,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "cleanup" in result.stdout and f"delay {delay}" in result.stdout
