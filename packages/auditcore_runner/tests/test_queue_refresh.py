"""Freie Plätze stehen nicht still, wenn der Abgleich der Warteschlange hängt oder scheitert."""

from __future__ import annotations

import io
import json
import signal
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest

from auditcore_runner import _queue_refresh, cli, github, profile_io, routing, webhook
from auditcore_runner.hardware import HostFacts
from auditcore_runner.profile import Profile
from auditcore_runner.propose import propose

START = _queue_refresh.start  # conftest ersetzt den Prozessstart
REPOS = tuple(f"owner/repo{n}" for n in range(12))


@pytest.fixture
def profile(server_facts: HostFacts) -> Profile:
    base = propose(server_facts, REPOS[0])
    return replace(base, target=replace(base.target, watched_repos=REPOS[1:]))


def _job(repo: str, age: float = 3600) -> webhook.Job:
    return webhook.Job(repo, "cpu", time.time() - age, time.time() - age)


def _state(jobs: dict[int, webhook.Job], *, missed: int = 0, reconciled: float = 0.0) -> None:
    with webhook.locked_state() as state:
        state.last_event = time.time()
        state.jobs, state.missed, state.reconciled = jobs, missed, reconciled


def _fetch(profile: Profile, broken: dict[str, str], calls: list[str] | None = None) -> github.Fetch:
    """Je Repository ein wartender Job; ``broken`` nennt den Fehler eines Repositories."""

    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        repo = "/".join(url.split("/")[2:4])
        if calls is not None:
            calls.append(repo)
        if repo in broken:
            raise github.GitHubError(broken[repo])
        if "/jobs?" in url:
            labels = list(profile.classes["cpu"].labels)
            number = 100 + REPOS.index(repo)
            return 200, {}, json.dumps({"jobs": [{"id": number, "status": "queued", "labels": labels}]}).encode()
        return 200, {}, json.dumps({"workflow_runs": [{"id": 1, "status": "queued"}]}).encode()

    return fetch


def test_second_slot_gets_a_target_while_the_scan_hangs(
    profile: Profile, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """22.12.2026: Sperre belegt, letzter Abgleich mit Lücken, frische Zustellungen, kein Zwischenstand."""
    fcntl = pytest.importorskip("fcntl")
    _state({1: _job(REPOS[3]), 2: _job(REPOS[7])}, missed=8, reconciled=time.time() - 3600)
    saved = profile_io.save(profile, tmp_path / "profil.json")
    path = routing._cache_path(profile)
    path.parent.mkdir(parents=True)
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        targets = []
        for slot in ("cpu-1", "cpu-2"):
            assert cli.main(["--profil", str(saved), "ziel", "cpu", slot]) == 0
            targets.append(capsys.readouterr().out.strip())
    assert sorted(targets) == [f"repos/{REPOS[3]}", f"repos/{REPOS[7]}"]


def test_failed_scan_with_missed_jobs_keeps_slots_working(profile: Profile, refreshes: list[Profile]) -> None:
    _state({1: _job(REPOS[3])}, missed=8, reconciled=time.time() - 3600)
    calls: list[str] = []
    offline = _fetch(profile, dict.fromkeys(REPOS, "GitHub nicht erreichbar: gaierror"), calls)
    client = github.Client("t", offline)
    with pytest.raises(github.GitHubError, match="12 von 12 Repos nicht gelesen.*gaierror"):
        routing.refresh_queue(client, profile)
    # GitHub ist ganz weg: nicht jedes Repository einzeln ablaufen.
    assert len(calls) < len(REPOS)
    calls.clear()
    assert routing.cached_registration_base(client, profile, "cpu", "cpu-2") == f"repos/{REPOS[3]}"
    assert not calls and not refreshes  # Sperrfrist nach dem Fehlversuch


def test_partial_scan_adds_jobs_and_never_reads_silence_as_empty(profile: Profile) -> None:
    dead = REPOS[5]
    # 1 im ungelesenen Repo stand schon einmal vor dem Wegfall und bleibt trotzdem.
    _state({1: replace(_job(dead), misses=1)}, reconciled=5.0)
    client = github.Client("t", _fetch(profile, {dead: "GitHub nicht erreichbar: TimeoutError"}))
    with pytest.raises(github.GitHubError, match="1 von 12 Repos nicht gelesen"):
        routing.refresh_queue(client, profile)
    state = webhook.load_state()
    assert state is not None and state.reconciled == 5.0
    assert set(state.jobs) == {1, *(100 + n for n in range(12) if n != 5)} and state.jobs[1].misses == 1
    # Kein unvollständiger Zwischenstand für die reine Abfrage.
    assert not routing._cache_path(profile).exists()
    assert routing.cached_queued_by_repo(client, profile)[dead] == {"cpu": 1}


def test_single_dropout_is_retried(profile: Profile) -> None:
    broken = {REPOS[5]: "GitHub nicht erreichbar: TimeoutError"}
    inner = _fetch(profile, broken)

    def once(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        try:
            return inner(method, url, headers, body)
        except github.GitHubError:
            broken.clear()
            raise

    counts = routing.cached_queued_by_repo(github.Client("t", once), profile)
    assert counts == {repo: {"cpu": 1} for repo in REPOS}


def test_refusal_stops_the_scan(profile: Profile) -> None:
    calls: list[str] = []
    client = github.Client("t", _fetch(profile, dict.fromkeys(REPOS, "GET x: HTTP 403"), calls))
    unread: dict[str, github.GitHubError] = {}
    assert github.queued_jobs(client, profile, unread=unread) == []
    assert set(unread) == set(REPOS) and len(calls) <= 4


def test_hanging_request_ends_at_the_time_limit(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(github, "SCAN_SECONDS", 0.5)
    release = threading.Event()
    inner = _fetch(profile, {})

    def slow(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        if REPOS[2] + "/" in url:
            release.wait(30)
        return inner(method, url, headers, body)

    unread: dict[str, github.GitHubError] = {}
    begin = time.monotonic()
    try:
        jobs = github.queued_jobs(github.Client("t", slow), profile, unread=unread)
        assert time.monotonic() - begin < 10
    finally:
        release.set()
    assert set(unread) == {REPOS[2]} and "Zeitgrenze" in str(unread[REPOS[2]])
    assert {job.repo for job in jobs} == set(REPOS) - {REPOS[2]}


def test_unknown_queue_is_not_reported_as_empty(profile: Profile, refreshes: list[Profile]) -> None:
    _state({})
    client = github.Client("", token_source=lambda: pytest.fail("kein Scan im Vordergrund"))
    with pytest.raises(routing._ScanBusy):
        routing.cached_queued_by_repo(client, profile)
    assert refreshes == [profile]
    _state({}, reconciled=time.time())
    assert routing.cached_queued_by_repo(client, profile) == {repo: {} for repo in REPOS}


def test_delivered_job_is_never_counted_as_missed(profile: Profile) -> None:
    now = time.time()
    state = webhook.State(done={1: now - 300}, deliveries={"job:1:queued": now + 900})
    webhook.reconcile(state, {1: _job(REPOS[1]), 2: _job(REPOS[1])}, now)
    # 1 war gemeldet und erledigt (die REST-API hängt nach), nur 2 fehlte dem Webhook.
    assert state.missed == 1


def test_background_process_gets_the_profile_and_holds_no_output(
    profile: Profile, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    received = tmp_path / "empfangen"
    program = tmp_path / "python"
    program.write_text(f'#!/bin/sh\necho "$@" > {received}.args\ncat > {received}.tmp\nmv {received}.tmp {received}\n')
    program.chmod(0o755)
    monkeypatch.setattr(sys, "executable", str(program))
    START(profile)
    limit = time.monotonic() + 30
    while not received.exists() and time.monotonic() < limit:
        time.sleep(0.05)
    assert profile_io.from_json(json.loads(received.read_text())) == profile
    assert "-m auditcore_runner._queue_refresh" in Path(f"{received}.args").read_text()
    monkeypatch.setattr(sys, "executable", str(tmp_path / "fehlt"))
    START(profile)  # kein Prozess möglich: Der Platz arbeitet trotzdem weiter.


def test_background_main_scans_under_a_hard_time_limit(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    alarms: list[int] = []
    monkeypatch.setattr(signal, "alarm", alarms.append)
    monkeypatch.setattr(_queue_refresh, "resolve_token", lambda auth: "t")
    seen: list[tuple[str, Profile]] = []

    def refresh(client: github.Client, given: Profile) -> None:
        assert client.token_source is not None
        seen.append((client.token_source(), given))
        if len(seen) > 1:
            raise github.GitHubError("weg")

    monkeypatch.setattr(routing, "refresh_queue", refresh)
    for expected in (0, 1):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(profile_io.to_json(profile))))
        assert _queue_refresh.main() == expected
    assert seen == [("t", profile)] * 2 and alarms == [_queue_refresh.PROCESS_SECONDS] * 2
