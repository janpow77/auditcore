"""Webhook receiver: signature, replay protection, demand state, routing and fallback."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from importlib.resources import files
from pathlib import Path
from threading import Thread

import pytest

from auditcore_runner import (
    cli,
    commands_webhook,
    github,
    install,
    job_checks,
    profile_io,
    routing,
    webhook,
    webhook_server,
    webhook_state,
)
from auditcore_runner.profile import Auth, Profile

SECRET = b"0123456789abcdef0123456789abcdef"
LABELS = ["self-hosted", "linux", "x64", "auditcore", "cpu-gross"]


@pytest.fixture
def profile() -> Profile:
    text = files("auditcore_runner").joinpath("data", "beispiele", "workstation-2gpu.json").read_text(encoding="utf-8")
    base = profile_io.from_json(json.loads(text))
    target = replace(base.target, name="owner/flow-agent", watched_repos=("owner/audit_designer", "owner/office"))
    return replace(base, target=target, auth=Auth(kind="app", app_id=1, app_key_file="/nicht/da", installation_id=7))


def _payload(
    action: str,
    job_id: int,
    repo: str = "owner/audit_designer",
    labels: list[str] | None = None,
    created: datetime | None = None,
    installation: int = 7,
) -> dict[str, object]:
    stamp = (created or datetime.now(UTC)).isoformat().replace("+00:00", "Z")
    return {
        "action": action,
        "installation": {"id": installation},
        "repository": {"full_name": repo},
        "workflow_job": {"id": job_id, "labels": LABELS if labels is None else labels, "created_at": stamp},
    }


def _sign(body: bytes, secret: bytes = SECRET) -> str:
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


# --- Signatur und Secret ---------------------------------------------------------


def test_signature_accepts_only_the_exact_hmac() -> None:
    body = b'{"a":1}'
    assert webhook.signature_valid(SECRET, body, _sign(body))
    assert not webhook.signature_valid(SECRET, body + b" ", _sign(body))
    assert not webhook.signature_valid(b"x" * 32, body, _sign(body))
    assert not webhook.signature_valid(SECRET, body, _sign(body).removeprefix("sha256="))
    assert not webhook.signature_valid(SECRET, body, None)
    assert not webhook.signature_valid(SECRET, body, "sha1=" + hashlib.sha1(body).hexdigest())  # noqa: S324


def test_secret_is_created_once_with_mode_600_and_rotated_on_request(tmp_path: Path) -> None:
    path = tmp_path / "cfg" / "webhook-secret"
    assert webhook.create_secret(path)
    first = webhook.load_secret(path)
    assert path.stat().st_mode & 0o777 == 0o600 and len(first) == 64
    assert not webhook.create_secret(path)
    assert webhook.load_secret(path) == first
    assert webhook.create_secret(path, rotate=True)
    assert webhook.load_secret(path) != first


def test_secret_readable_by_others_or_missing_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "webhook-secret"
    with pytest.raises(webhook.WebhookError, match="fehlt"):
        webhook.load_secret(path)
    path.write_bytes(SECRET)
    path.chmod(0o644)
    with pytest.raises(webhook.WebhookError, match="lesbar") as error:
        webhook.load_secret(path)
    assert SECRET.decode() not in str(error.value)


# --- Zustand -------------------------------------------------------------------------


def test_queued_then_started_counts_up_and_down(profile: Profile) -> None:
    state = webhook.State()
    assert webhook.apply_event(state, profile, "workflow_job", "d1", _payload("queued", 1)) == "neu"
    assert webhook.apply_event(state, profile, "workflow_job", "d2", _payload("queued", 2)) == "neu"
    assert webhook.counts(state, profile)["owner/audit_designer"] == {"cpu-gross": 2}
    assert webhook.apply_event(state, profile, "workflow_job", "d3", _payload("in_progress", 1)) == "erledigt"
    assert webhook.apply_event(state, profile, "workflow_job", "d4", _payload("completed", 2)) == "erledigt"
    assert webhook.counts(state, profile) == {"owner/flow-agent": {}, "owner/audit_designer": {}, "owner/office": {}}


def test_replayed_delivery_and_late_queued_are_ignored(profile: Profile) -> None:
    state = webhook.State()
    webhook.apply_event(state, profile, "workflow_job", "d1", _payload("queued", 1))
    assert webhook.apply_event(state, profile, "workflow_job", "d1", _payload("queued", 1)) == "doppelt"
    webhook.apply_event(state, profile, "workflow_job", "d2", _payload("completed", 1))
    # Wiederholte Zustellung des alten „queued“ (neue ID) nach Abschluss: kein Phantom-Job.
    assert webhook.apply_event(state, profile, "workflow_job", "d3", _payload("queued", 1)) == "doppelt"
    # Abschluss vor „queued“ (Reihenfolge vertauscht) ebenso.
    webhook.apply_event(state, profile, "workflow_job", "d4", _payload("in_progress", 9))
    assert webhook.apply_event(state, profile, "workflow_job", "d5", _payload("queued", 9)) == "ignoriert"
    assert not state.jobs


@pytest.mark.parametrize(
    "payload",
    [
        _payload("queued", 5, repo="fremd/repo"),
        _payload("queued", 5, labels=["ubuntu-latest"]),
        _payload("queued", 5, labels=[]),
        _payload("queued", 5, created=datetime.now(UTC) - timedelta(hours=25)),
        _payload("queued", 5, installation=99),
    ],
    ids=["fremdes-repo", "gehostet", "ohne-labels", "zu-alt", "fremde-installation"],
)
def test_jobs_outside_the_profile_do_not_count(profile: Profile, payload: dict[str, object]) -> None:
    state = webhook.State()
    assert webhook.apply_event(state, profile, "workflow_job", "d", payload) == "ignoriert"
    assert not state.jobs


def test_any_workflow_job_delivery_keeps_the_webhook_fresh(profile: Profile) -> None:
    state = webhook.State()
    webhook.apply_event(state, profile, "workflow_job", "d", _payload("queued", 5, labels=["ubuntu-latest"]), 1000.0)
    settings = webhook.Settings(fresh_seconds=600)
    assert webhook.active(state, settings, 1500.0)
    assert not webhook.active(state, settings, 1700.0)
    assert not webhook.active(None, settings)
    assert webhook.apply_event(state, profile, "ping", "p", {"zen": "x"}, 2000.0) == "ignoriert"
    assert state.last_event == 1000.0


def test_repo_names_match_case_insensitively(profile: Profile) -> None:
    state = webhook.State()
    webhook.apply_event(state, profile, "workflow_job", "d", _payload("queued", 3, repo="Owner/Audit_Designer"))
    assert webhook.counts(state, profile)["owner/audit_designer"] == {"cpu-gross": 1}


def test_waiting_for_approval_is_no_demand_but_may_queue_again(profile: Profile) -> None:
    state = webhook.State()
    webhook.apply_event(state, profile, "workflow_job", "d1", _payload("queued", 4))
    webhook.apply_event(state, profile, "workflow_job", "d2", _payload("waiting", 4))
    assert not state.jobs
    assert webhook.apply_event(state, profile, "workflow_job", "d3", _payload("queued", 4)) == "neu"


def test_prune_expires_jobs_marks_and_deliveries() -> None:
    now = 10 * webhook.KEEP_SECONDS
    state = webhook.State(
        jobs={1: webhook.Job("r", "cpu", now - webhook.JOB_MAX_AGE - 1), 2: webhook.Job("r", "cpu", now)},
        done={3: now - webhook.KEEP_SECONDS - 1, 4: now},
        deliveries={"alt": now - 1, "neu": now + 10},  # Ablaufzeiten
    )
    webhook.prune(state, now)
    assert set(state.jobs) == {2} and set(state.done) == {4} and set(state.deliveries) == {"neu"}


def test_reconcile_corrects_drift_and_keeps_changes_during_the_scan() -> None:
    started = 1000.0
    state = webhook.State(
        jobs={
            1: webhook.Job("r", "cpu", 500.0, 500.0),  # Phantom: Abschluss-Meldung verloren
            2: webhook.Job("r", "cpu", 1005.0, 1005.0),  # kam während des Scans
        },
        done={3: 1010.0},  # wurde während des Scans gestartet
    )
    # 4: Meldung verpasst (lange vor dem Scan erstellt)
    scanned = {3: webhook.Job("r", "cpu", 400.0, started), 4: webhook.Job("r", "cpu", 400.0, started)}
    corrections = webhook.reconcile(state, scanned, started, now=1020.0)
    # Das Phantom fällt erst beim zweiten Abgleich ohne Treffer weg.
    assert set(state.jobs) == {1, 2, 4} and state.jobs[1].misses == 1
    assert corrections == 1 and state.corrections == 1 and state.missed == 1 and state.reconciled == 1020.0
    corrections = webhook.reconcile(state, {4: scanned[4]}, 2000.0, now=2010.0)
    # 1 fehlt zum zweiten Mal (weg, als erledigt vermerkt), 2 zum ersten Mal (bleibt vorerst).
    assert set(state.jobs) == {2, 4} and corrections == 1 and 1 in state.done
    assert state.missed == 0


def test_state_round_trip_and_garbage(tmp_path: Path, profile: Profile) -> None:
    path = tmp_path / "zustand.json"
    with webhook.locked_state(path) as state:
        webhook.apply_event(state, profile, "workflow_job", "d1", _payload("queued", 1))
    assert path.stat().st_mode & 0o777 == 0o600
    loaded = webhook.load_state(path)
    assert loaded is not None and set(loaded.jobs) == {1} and "d1" in loaded.deliveries
    path.write_text('{"schema": "anders"}', encoding="utf-8")
    assert webhook.load_state(path) == webhook.State()
    assert webhook.load_state(tmp_path / "fehlt.json") is None


def test_settings_defaults_and_invalid_values(tmp_path: Path) -> None:
    path = tmp_path / "webhook.json"
    assert webhook.load_settings(path) == webhook.Settings()
    path.write_text(json.dumps({"port": 9000, "pfad": "kein-slash", "abgleich_s": 5, "frisch_s": 3600}))
    settings = webhook.load_settings(path)
    assert (settings.port, settings.path, settings.scan_seconds, settings.fresh_seconds) == (
        9000,
        webhook.DEFAULT_PATH,
        900,
        3600,
    )


# --- Ziel-Auswahl ----------------------------------------------------------------


def _write_state(profile: Profile, jobs: dict[int, str], last_event: float, age: float = 0.0, misses: int = 0) -> None:
    stamp = time.time() - age
    state = webhook.State(
        last_event=last_event,
        jobs={k: webhook.Job(v, "cpu-gross", stamp, stamp, misses) for k, v in jobs.items()},
    )
    path = webhook.state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(webhook.state_to_json(state)), encoding="utf-8")


def _write_routing_cache(profile: Profile, counts: dict[str, dict[str, int]], age: float) -> Path:
    cache = routing._cache_path(profile)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(counts), encoding="utf-8")
    stamp = time.time() - age
    os.utime(cache, (stamp, stamp))
    os.utime(cache.parent, (stamp, stamp))
    full = cache.with_suffix(".voll")
    full.touch()
    return cache


def _no_github(*args: object) -> tuple[int, dict[str, str], bytes]:
    raise AssertionError("kein GitHub-Aufruf erwartet")


QUIET = {"owner/flow-agent": {}, "owner/audit_designer": {}, "owner/office": {"cpu-gross": 1}}


def test_fresh_webhook_state_wins_without_any_github_call(profile: Profile) -> None:
    _write_routing_cache(profile, QUIET, age=300)  # älter als die alte TTL (30 s), jünger als 15 min
    _write_state(profile, {11: "owner/audit_designer"}, last_event=time.time() - 60)
    client = github.Client("", _no_github, token_source=lambda: pytest.fail("Token nicht nötig"))

    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-1") == "repos/owner/audit_designer"


def test_without_recent_webhook_events_the_polling_snapshot_decides(profile: Profile) -> None:
    _write_routing_cache(profile, QUIET, age=1)
    _write_state(profile, {11: "owner/audit_designer"}, last_event=time.time() - 7 * 3600)
    client = github.Client("t", _no_github)

    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-1") == "repos/owner/office"


def _scan_fetch(calls: list[str]) -> github.Fetch:
    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        calls.append(url)
        if "/actions/runs?" in url:
            payload: dict[str, object] = {"total_count": 1, "workflow_runs": []}
            if "owner/office" in url:
                payload = {"total_count": 1, "workflow_runs": [{"id": 5, "status": "queued"}]}
        elif "/runs/5/jobs?" in url:
            payload = {"jobs": [{"id": 77, "status": "queued", "labels": LABELS}]}
        else:
            payload = {}
        return 200, {}, json.dumps(payload).encode()

    return fetch


def test_stale_scan_in_webhook_mode_runs_and_corrects_the_state(profile: Profile, refreshes: list[Profile]) -> None:
    _write_routing_cache(profile, QUIET, age=1000)  # älter als abgleich_s
    # 11 fehlte schon im letzten Abgleich und kam vor langer Zeit: jetzt Phantom.
    _write_state(profile, {11: "owner/audit_designer"}, last_event=time.time() - 60, age=3600, misses=1)
    calls: list[str] = []
    client = github.Client("", _scan_fetch(calls), token_source=lambda: "t")

    # Der Platz bekommt sein Ziel sofort, der Abgleich läuft getrennt davon.
    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-1") == "repos/owner/audit_designer"
    assert not calls and refreshes == [profile]
    routing.refresh_queue(client, profile)
    assert not routing._cache_path(profile).with_suffix(".fehler").exists()
    selected = routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-1")

    assert calls, "Abgleich hätte GitHub abfragen müssen"
    state = webhook.load_state()
    assert state is not None and set(state.jobs) == {77}
    assert state.corrections == 2
    assert selected == "repos/owner/office"


def test_failing_reconciliation_keeps_using_the_webhook_state(profile: Profile, refreshes: list[Profile]) -> None:
    _write_routing_cache(profile, QUIET, age=1000)
    _write_state(profile, {11: "owner/audit_designer"}, last_event=time.time() - 60)
    calls: list[str] = []

    def failing(
        method: str, url: str, headers: dict[str, str], body: bytes | None
    ) -> tuple[int, dict[str, str], bytes]:
        calls.append(url)
        return 502, {}, b""

    client = github.Client("t", failing)

    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-1") == "repos/owner/audit_designer"
    with pytest.raises(github.GitHubError, match="3 von 3 Repos nicht gelesen"):
        routing.refresh_queue(client, profile)
    assert len(calls) == 3
    # Kein erneuter Scan-Versuch bei jedem Aufruf, solange die Sperrfrist läuft.
    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-2") == "repos/owner/audit_designer"
    assert len(calls) == 3 and len(refreshes) == 1


def test_without_receiver_the_scan_never_writes_a_webhook_state(profile: Profile) -> None:
    calls: list[str] = []
    routing.cached_queued_by_repo(github.Client("t", _scan_fetch(calls)), profile)
    assert calls and not webhook.state_path().exists()


def test_slots_split_across_waiting_repos_and_overflow_round_robin(profile: Profile) -> None:
    counts = {"owner/flow-agent": {}, "owner/audit_designer": {"cpu-gross": 2}, "owner/office": {"cpu-gross": 1}}
    chosen = [routing._registration_base(profile.target, counts, "cpu-gross", f"cpu-gross-{n}") for n in (1, 2, 3, 4)]
    assert chosen == [
        "repos/owner/audit_designer",
        "repos/owner/audit_designer",
        "repos/owner/office",
        "repos/owner/audit_designer",
    ]


def test_free_registration_stays_put_without_demand(profile: Profile) -> None:
    empty: dict[str, dict[str, int]] = {}
    target = profile.target
    assert routing._registration_base(target, empty, "cpu-gross", "cpu-gross-1", "repos/owner/office") == (
        "repos/owner/office"
    )
    # Unbekannte Basis oder Nachfrage anderswo: wie bisher.
    spread = routing._registration_base(target, empty, "cpu-gross", "cpu-gross-1")
    assert routing._registration_base(target, empty, "cpu-gross", "cpu-gross-1", "repos/fremd/x") == spread
    waiting = {"owner/audit_designer": {"cpu-gross": 1}}
    assert routing._registration_base(target, waiting, "cpu-gross", "cpu-gross-1", "repos/owner/office") == (
        "repos/owner/audit_designer"
    )


def test_lazy_client_resolves_the_token_only_on_first_request() -> None:
    asked: list[int] = []

    def source() -> str:
        asked.append(1)
        return "t"

    client = github.Client("", lambda m, u, h, b: (200, {}, b"{}"), token_source=source)
    assert not asked
    client.get("x")
    client.get("y")
    assert asked == [1]


# --- Empfänger ---------------------------------------------------------------------


def _receiver(tmp_path: Path, profile: Profile, port: int = 0) -> webhook_server.Receiver:
    profile_path = profile_io.save(profile, tmp_path / "profil.json")
    secret = tmp_path / "secret"
    secret.write_bytes(SECRET)
    secret.chmod(0o600)
    return webhook_server.Receiver(
        profile_path,
        webhook.Settings(port=port),
        secret_file=secret,
        state_file=tmp_path / "state" / "zustand.json",
        trigger_file=tmp_path / "state" / "ausloeser",
    )


def _headers(body: bytes, delivery: str = "abc-1", signature: str | None = None) -> dict[str, str]:
    return {
        "x-hub-signature-256": signature if signature is not None else _sign(body),
        "x-github-delivery": delivery,
        "x-github-event": "workflow_job",
        "content-type": "application/json",
    }


def test_receiver_applies_signed_delivery_and_wakes_supervisors(tmp_path: Path, profile: Profile) -> None:
    receiver = _receiver(tmp_path, profile)
    body = json.dumps(_payload("queued", 1)).encode()

    code, data = receiver.handle(_headers(body), body)
    assert (code, data) == (HTTPStatus.OK, {"ergebnis": "neu"})
    first = receiver.trigger_file.read_text() if receiver.trigger_file else ""
    assert receiver.handle(_headers(body), body)[1] == {"ergebnis": "doppelt"}

    body2 = json.dumps(_payload("queued", 2)).encode()
    receiver.handle(_headers(body2, "abc-2"), body2)
    assert receiver.trigger_file is not None and receiver.trigger_file.read_text() != first


def test_receiver_rejects_bad_signature_and_bad_headers(tmp_path: Path, profile: Profile) -> None:
    receiver = _receiver(tmp_path, profile)
    body = json.dumps(_payload("queued", 1)).encode()
    assert receiver.handle(_headers(body, signature="sha256=00"), body)[0] == HTTPStatus.UNAUTHORIZED
    assert receiver.handle(_headers(body, delivery="../x"), body)[0] == HTTPStatus.BAD_REQUEST
    assert receiver.handle({**_headers(body), "content-type": "application/x-www-form-urlencoded"}, body)[0] == (
        HTTPStatus.UNSUPPORTED_MEDIA_TYPE
    )
    assert not (tmp_path / "state" / "zustand.json").exists()
    assert receiver.secret_file is not None
    receiver.secret_file.unlink()
    assert receiver.handle(_headers(body), body)[0] == HTTPStatus.SERVICE_UNAVAILABLE


def test_receiver_over_http(tmp_path: Path, profile: Profile) -> None:
    server = webhook_server.make_server(_receiver(tmp_path, profile))
    Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        body = json.dumps(_payload("queued", 1)).encode()
        request = urllib.request.Request(base + webhook.DEFAULT_PATH, body, _headers(body), method="POST")  # noqa: S310
        with urllib.request.urlopen(request, timeout=5) as response:  # noqa: S310 - lokaler Testserver
            assert json.loads(response.read()) == {"ergebnis": "neu"}
        with urllib.request.urlopen(base + webhook.DEFAULT_PATH, timeout=5) as response:  # noqa: S310
            assert json.loads(response.read()) == {"bereit": True}
        for path, method in (("/api/status", "GET"), ("/", "POST")):
            with pytest.raises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(urllib.request.Request(base + path, b"{}", method=method), timeout=5)  # noqa: S310
            assert error.value.code == 404
    finally:
        server.shutdown()
        server.server_close()


# --- Einrichtung und Installation ------------------------------------------------


class FakeApp:
    def __init__(self, events: list[str]) -> None:
        self.events = events
        self.calls: list[tuple[str, str, dict[str, object] | None]] = []

    def __call__(
        self, method: str, path: str, headers: dict[str, str], body: bytes | None
    ) -> tuple[int, dict[str, str], bytes]:
        self.calls.append((method, path, json.loads(body) if body else None))
        if path == "/app":
            data: dict[str, object] = {"slug": "pool", "events": self.events, "permissions": {"actions": "read"}}
        else:
            data = {"url": "https://example.invalid/github/webhook", "content_type": "json", "secret": "********"}
        return 200, {}, json.dumps(data).encode()


def _setup_args(tmp_path: Path, profile: Profile, *extra: str) -> object:
    path = profile_io.save(profile, tmp_path / "profil.json")
    return cli.build_parser().parse_args(
        ["--profil", str(path), "webhook", "einrichten", "--url", "https://hook.example.invalid/github/webhook", *extra]
    )


def test_setup_dry_run_changes_nothing(tmp_path: Path, profile: Profile, capsys: pytest.CaptureFixture[str]) -> None:
    fake = FakeApp([])
    assert commands_webhook.cmd_setup(_setup_args(tmp_path, profile), fetch=fake) == 0  # type: ignore[arg-type]
    assert not fake.calls and not webhook.secret_path().exists() and not webhook.settings_path().exists()
    assert "Trockenlauf" in capsys.readouterr().out


def test_setup_apply_is_idempotent_and_names_manual_steps(
    tmp_path: Path, profile: Profile, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(github, "app_jwt", lambda auth: "jwt")
    fake = FakeApp([])
    args = _setup_args(tmp_path, profile, "--anwenden")
    assert commands_webhook.cmd_setup(args, fetch=fake) == 0  # type: ignore[arg-type]
    secret = webhook.load_secret()
    patch = next(call for call in fake.calls if call[0] == "PATCH")
    assert patch[1] == "/app/hook/config" and patch[2] is not None
    assert patch[2]["secret"] == secret.decode() and patch[2]["content_type"] == "json"
    out = capsys.readouterr().out
    assert "Workflow job" in out and secret.decode() not in out

    assert commands_webhook.cmd_setup(args, fetch=fake) == 0  # type: ignore[arg-type]
    assert webhook.load_secret() == secret
    assert (
        "Workflow job"
        not in commands_webhook.manual_steps(
            commands_webhook.app_overview(profile.auth, FakeApp([commands_webhook.EVENT]))
        )[0]
    )


def test_setup_refuses_url_without_https_or_with_other_path(tmp_path: Path, profile: Profile) -> None:
    path = profile_io.save(profile, tmp_path / "profil.json")
    for url in ("http://hook.example.invalid/github/webhook", "https://hook.example.invalid/anders"):
        args = cli.build_parser().parse_args(["--profil", str(path), "webhook", "einrichten", "--url", url])
        assert commands_webhook.cmd_setup(args) == 2


def test_setup_needs_a_github_app(tmp_path: Path, profile: Profile) -> None:
    with pytest.raises(github.GitHubError, match="GitHub App"):
        commands_webhook.app_overview(Auth(kind="gh"))


def test_install_adds_the_receiver_unit_once_a_secret_exists(profile: Profile, tmp_path: Path) -> None:
    units = {change.path.name for change in install.plan(profile, tmp_path / "profil.json")}
    assert "auditcore-runner-webhook.service" not in units
    webhook.create_secret()
    changes = {change.path.name: change.new for change in install.plan(profile, tmp_path / "profil.json")}
    assert "webhook lauschen" in changes["auditcore-runner-webhook.service"]
    steps = [step.text() for step in install.instance_steps(profile)]
    assert any("enable --now auditcore-runner-webhook.service" in step for step in steps)


def test_supervisor_watcher_wakes_up_on_trigger(tmp_path: Path) -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    watcher = "watch_allowed() {" + script.split("\nwatch_allowed() {", 1)[1].split("\n}", 1)[0] + "\n}"
    harness = (
        watcher
        + r"""
GPU=""
TRIGGER_FILE=ausloeser
echo alt > ausloeser
sleep() { echo s >> schlaf; echo neu > ausloeser; }
docker() { if [[ "$1" == stop ]]; then touch stopped; fi; return 0; }
gh() { echo false; }
cfg() { echo repo; }
refresh_token() { :; }
registration_base() { echo repos/example/new; }
remove_registration() { [[ "$2" == repos/example/old ]]; }
log() { :; }
watch_allowed 42 runner repos/example/old "$$"
"""
    )
    subprocess.run(["bash", "-ec", harness], cwd=tmp_path, timeout=5, check=True)
    assert (tmp_path / "stopped").exists()
    assert (tmp_path / "schlaf").read_text().count("s") == 1


# --- Befunde der Gegenprüfung -------------------------------------------------------


def test_h1_webhook_job_created_before_the_scan_survives_api_lag(profile: Profile) -> None:
    """Erstellt vor Scanbeginn, kurz davor gemeldet, vom Scan noch nicht gesehen: bleibt."""
    started = time.time()
    state = webhook.State()
    created = datetime.fromtimestamp(started - 5, UTC)
    payload = _payload("queued", 42, created=created)
    assert webhook.apply_event(state, profile, "workflow_job", "d", payload, started - 2) == "neu"
    assert webhook.reconcile(state, {}, scan_started=started, now=started + 3) == 0
    assert set(state.jobs) == {42}
    # Auch nach Freigabe (waiting → queued) zählt der Eingang, nicht created_at von vor Stunden.
    old = datetime.fromtimestamp(started - 7200, UTC)
    webhook.apply_event(state, profile, "workflow_job", "w1", _payload("queued", 43, created=old), started - 7000)
    webhook.apply_event(state, profile, "workflow_job", "w2", _payload("waiting", 43, created=old), started - 6000)
    webhook.apply_event(state, profile, "workflow_job", "w3", _payload("queued", 43, created=old), started - 1)
    webhook.reconcile(state, {}, scan_started=started, now=started + 3)
    assert set(state.jobs) == {42, 43}
    # Ein einzelner Abgleich ohne Treffer entfernt auch alte Webhook-Jobs nicht sofort.
    webhook.reconcile(state, {}, scan_started=started + 1000, now=started + 1003)
    assert set(state.jobs) == {42, 43}
    webhook.reconcile(state, {}, scan_started=started + 2000, now=started + 2003)
    assert not state.jobs and {42, 43} <= set(state.done)


def test_m1_new_secret_is_stored_only_after_github_accepted_it(
    tmp_path: Path, profile: Profile, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(github, "app_jwt", lambda auth: "jwt")

    def refusing(
        method: str, path: str, headers: dict[str, str], body: bytes | None
    ) -> tuple[int, dict[str, str], bytes]:
        return 500, {}, b"{}"

    with pytest.raises(github.GitHubError):
        commands_webhook.cmd_setup(_setup_args(tmp_path, profile, "--anwenden"), fetch=refusing)  # type: ignore[arg-type]
    assert not webhook.secret_path().exists() and not webhook.settings_path().exists()
    webhook.create_secret()
    before = webhook.load_secret()
    with pytest.raises(github.GitHubError):
        commands_webhook.cmd_setup(
            _setup_args(tmp_path, profile, "--anwenden", "--neues-secret"),
            fetch=refusing,  # type: ignore[arg-type]
        )
    assert webhook.load_secret() == before


def _raw_request(port: int, data: bytes, timeout: float = 5) -> bytes:
    import socket

    with socket.create_connection(("127.0.0.1", port), timeout=timeout) as connection:
        connection.sendall(data)
        chunks = []
        while chunk := connection.recv(4096):
            chunks.append(chunk)
        return b"".join(chunks)


def test_m2_server_limits_body_connections_and_total_time(
    tmp_path: Path, profile: Profile, monkeypatch: pytest.MonkeyPatch
) -> None:
    import socket

    assert webhook_server.MAX_BODY == 256 * 1024
    server = webhook_server.make_server(_receiver(tmp_path, profile))
    server.RequestHandlerClass.deadline_seconds = 0.5  # type: ignore[attr-defined]
    Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    try:
        big = f"POST {webhook.DEFAULT_PATH} HTTP/1.1\r\nContent-Length: {300 * 1024}\r\n\r\n".encode()
        assert b" 413 " in _raw_request(port, big).split(b"\r\n", 1)[0]
        # Tröpfelnde Kopfzeilen: Nach der Gesamtfrist schließt der Server, obwohl jedes recv() Daten liefert.
        with socket.create_connection(("127.0.0.1", port), timeout=5) as slow:
            start = time.monotonic()
            slow.sendall(f"POST {webhook.DEFAULT_PATH} HTTP/1.1\r\n".encode())
            closed = False
            while time.monotonic() - start < 4:
                try:
                    slow.sendall(b"X-Langsam: 1\r\n")
                    if slow.recv(1, socket.MSG_DONTWAIT) == b"":
                        closed = True
                        break
                except BlockingIOError:
                    pass
                except OSError:
                    closed = True
                    break
                time.sleep(0.1)
            assert closed and time.monotonic() - start < 3
    finally:
        server.shutdown()
        server.server_close()
    # Alle Plätze belegt (hier einer, von einer stummen Verbindung): sofort 503.
    monkeypatch.setattr(webhook_server.LimitedServer, "max_connections", 1)
    server = webhook_server.make_server(_receiver(tmp_path, profile))
    server.RequestHandlerClass.deadline_seconds = 3  # type: ignore[attr-defined]
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with socket.create_connection(("127.0.0.1", server.server_address[1]), timeout=5):
            time.sleep(0.3)
            response = _raw_request(server.server_address[1], f"GET {webhook.DEFAULT_PATH} HTTP/1.1\r\n\r\n".encode())
        assert response.startswith(b"HTTP/1.1 503") and response.endswith(b'{"fehler": "ausgelastet"}')
    finally:
        server.shutdown()
        server.server_close()
    unit = files("auditcore_runner").joinpath("data", "templates", "webhook.service").read_text(encoding="utf-8")
    assert all(limit in unit for limit in ("LimitNOFILE=", "MemoryMax=", "TasksMax="))


def test_m3_short_freshness_and_missed_jobs_shorten_the_interval(profile: Profile) -> None:
    settings = webhook.Settings()
    assert settings.fresh_seconds == 1800
    state = webhook.State(last_event=1000.0)
    assert webhook.active(state, settings, 1000.0 + 1700) and not webhook.active(state, settings, 1000.0 + 1900)
    # Der Abgleich findet einen Job, den der Webhook längst hätte melden müssen.
    webhook.reconcile(state, {9: webhook.Job("owner/office", "cpu-gross", 100.0, 1000.0)}, 1000.0, now=1001.0)
    assert state.missed == 1 and webhook.active(state, settings, 1002.0)
    with webhook.locked_state() as stored:
        stored.last_event, stored.missed = time.time(), state.missed
    assert routing._scan_interval(profile) == 30
    # Nächster Abgleich ohne Lücke: wieder der lange Abstand.
    webhook.reconcile(state, {9: webhook.Job("owner/office", "cpu-gross", 100.0, 1100.0)}, 1100.0, now=1101.0)
    with webhook.locked_state() as stored:
        stored.missed = state.missed
    assert state.missed == 0 and routing._scan_interval(profile) == settings.scan_seconds


def test_m4_free_slots_with_demand_do_not_swap_repositories(profile: Profile) -> None:
    target = profile.target
    counts = {"owner/audit_designer": {"cpu-gross": 1}, "owner/office": {"cpu-gross": 1}}
    # Slot 1 wartet bei office, Slot 2 bei audit_designer: die reine Verteilung würde tauschen.
    placements = {"cpu-gross-1": "repos/owner/office", "cpu-gross-2": "repos/owner/audit_designer"}
    for slot, base in placements.items():
        assert routing._registration_base(target, counts, "cpu-gross", slot, base, placements) == base
    # Zwei freie Plätze bei office, dort nur ein Job: nur der überzählige zieht zum anderen Stau.
    crowded = {"cpu-gross-1": "repos/owner/office", "cpu-gross-2": "repos/owner/office"}
    chosen = {
        slot: routing._registration_base(target, counts, "cpu-gross", slot, base, crowded)
        for slot, base in crowded.items()
    }
    assert chosen == {"cpu-gross-1": "repos/owner/office", "cpu-gross-2": "repos/owner/audit_designer"}


def test_m4_placements_are_recorded_and_shared_between_slots(profile: Profile) -> None:
    _write_state(profile, {1: "owner/office", 2: "owner/audit_designer"}, last_event=time.time() - 10)
    _write_routing_cache(profile, QUIET, age=0)
    client = github.Client("", _no_github, token_source=lambda: "t")
    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-1", "repos/owner/office") == (
        "repos/owner/office"
    )
    # Slot 2 sitzt ebenfalls bei office: er sieht Slot 1 dort und nimmt den anderen Job.
    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-2", "repos/owner/office") == (
        "repos/owner/audit_designer"
    )


def test_n1_non_ascii_headers_and_unexpected_errors(tmp_path: Path, profile: Profile) -> None:
    assert not webhook.signature_valid(SECRET, b"{}", "sha256=\xe4")
    receiver = _receiver(tmp_path, profile)
    logged: list[str] = []
    receiver.log = logged.append

    def broken(headers: dict[str, str], body: bytes) -> tuple[HTTPStatus, dict[str, object]]:
        raise KeyError("geheim")

    server = webhook_server.make_server(receiver)
    Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    try:
        weird = f"POST {webhook.DEFAULT_PATH} HTTP/1.1\r\nContent-Length: ²\r\n\r\n".encode()
        assert b" 411 " in _raw_request(port, weird).split(b"\r\n", 1)[0]
        receiver.handle = broken  # type: ignore[method-assign]
        body = b"{}"
        request = f"POST {webhook.DEFAULT_PATH} HTTP/1.1\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body
        response = _raw_request(port, request)
        assert b" 500 " in response.split(b"\r\n", 1)[0] and b"geheim" not in response
        assert logged == ["Webhook nicht verarbeitet: KeyError"]
    finally:
        server.shutdown()
        server.server_close()


def test_n2_same_job_action_counts_once_and_deliveries_are_capped(
    profile: Profile, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = webhook.State()
    assert webhook.apply_event(state, profile, "workflow_job", "a", _payload("queued", 1)) == "neu"
    assert webhook.apply_event(state, profile, "workflow_job", "b", _payload("in_progress", 1)) == "erledigt"
    # Neu zugestelltes „in_progress“ unter anderer ID: kein zweiter Effekt.
    assert webhook.apply_event(state, profile, "workflow_job", "c", _payload("in_progress", 1)) == "doppelt"
    monkeypatch.setattr(webhook_state, "MAX_DELIVERIES", 10)
    for number in range(30):
        webhook.apply_event(state, profile, "ping", f"p{number}", {}, 1000.0 + number)
    webhook.prune(state, 1100.0)
    assert len(state.deliveries) <= 10


def test_n3_unreadable_profile_answers_503(tmp_path: Path, profile: Profile) -> None:
    receiver = _receiver(tmp_path, profile)
    receiver.profile_path.write_text("{kaputt", encoding="utf-8")
    body = json.dumps(_payload("queued", 1)).encode()
    status, data = receiver.handle({k.lower(): v for k, v in _headers(body).items()}, body)
    assert status == HTTPStatus.SERVICE_UNAVAILABLE and data == {"fehler": "Profil nicht lesbar"}


def test_n4_ignored_deliveries_are_kept_shorter(profile: Profile) -> None:
    state = webhook.State()
    webhook.apply_event(state, profile, "workflow_job", "fremd", _payload("queued", 5, repo="fremd/x"), 1000.0)
    webhook.apply_event(state, profile, "workflow_job", "eigen", _payload("queued", 6), 1000.0)
    assert state.deliveries["fremd"] == 1000.0 + webhook.IGNORED_KEEP_SECONDS
    assert state.deliveries["eigen"] == 1000.0 + webhook.KEEP_SECONDS
    # Für fremde Repositories wird keine Job-Aktion gemerkt.
    assert "job:5:queued" not in state.deliveries


def test_n5_failed_reconciliation_does_not_scan_twice(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_state(profile, {}, last_event=0.0)
    calls: list[str] = []

    def boom(*args: object) -> None:
        raise OSError("voll")

    monkeypatch.setattr(routing, "_reconcile_webhook", boom)
    counts = routing.cached_queued_by_repo(github.Client("t", _scan_fetch(calls)), profile)
    first = len(calls)
    assert counts["owner/office"] == {"cpu-gross": 1}
    assert first and len([url for url in calls if "/runs/5/jobs?" in url]) == 1


# --- Zweiter Prüfdurchgang ----------------------------------------------------------


def test_m4_busy_slot_with_fresh_file_no_longer_covers_demand(profile: Profile) -> None:
    """Belegter Slot mit frischer Platzierungsdatei: nach ``ziel --belegt`` zählt er nicht mehr."""
    assert routing.PLACEMENT_FRESH <= 25
    _write_routing_cache(profile, QUIET, age=0)
    client = github.Client("", _no_github, token_source=lambda: "t")
    _write_state(profile, {1: "owner/office"}, last_event=time.time() - 10)
    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-1", "repos/owner/office") == (
        "repos/owner/office"
    )
    # Slot 1 nimmt den Job; ein zweiter Job wartet in office, Slot 2 sitzt bei audit_designer.
    path = profile_io.save(profile, profile_io.default_profile_path())
    args = cli.build_parser().parse_args(["--profil", str(path), "ziel", "cpu-gross", "cpu-gross-1", "--belegt"])
    assert args.func(args) == 0
    _write_state(profile, {2: "owner/office"}, last_event=time.time() - 5)
    assert routing.cached_registration_base(
        client, profile, "cpu-gross", "cpu-gross-2", "repos/owner/audit_designer"
    ) == ("repos/owner/office")


def test_m4_supervisor_releases_its_placement_when_busy_or_switch_fails(tmp_path: Path) -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    watcher = "watch_allowed() {" + script.split("\nwatch_allowed() {", 1)[1].split("\n}", 1)[0] + "\n}"
    release = "release_placement() {" + script.split("\nrelease_placement() {", 1)[1].split("\n}", 1)[0] + "\n}\n"
    common = r"""
GPU=""
TRIGGER_FILE=ausloeser
cfg() { echo repo; }
refresh_token() { :; }
log() { :; }
allowed() { return 0; }
program() { echo "$*" >> program; }
PROGRAM=program
CLASS=cpu
SLOT=cpu-1
"""
    # Belegt: genau einmal abmelden, auch über mehrere Runden.
    busy = r"""
sleep() { :; }
docker() { :; }
gh() { echo r >> runden; [[ "$(wc -l < runden)" -lt 4 ]] || touch fertig; echo true; }
kill() { [[ ! -e fertig ]]; }
registration_base() { echo repos/example/new; }
remove_registration() { return 1; }
watch_allowed 42 runner repos/example/old 1
"""
    subprocess.run(["bash", "-ec", release + watcher + common + busy], cwd=tmp_path, timeout=10, check=True)
    assert (tmp_path / "program").read_text().splitlines() == ["ziel cpu cpu-1 --belegt"]
    (tmp_path / "program").unlink()
    (tmp_path / "fertig").unlink()
    # Frei, Wechsel gewünscht, Abmeldung scheitert (inzwischen belegt): Platz abmelden.
    failed = r"""
sleep() { :; }
docker() { :; }
gh() { touch fertig; echo false; }
kill() { [[ ! -e fertig ]]; }
registration_base() { echo repos/example/new; }
remove_registration() { return 1; }
watch_allowed 42 runner repos/example/old 1
"""
    subprocess.run(["bash", "-ec", release + watcher + common + failed], cwd=tmp_path, timeout=10, check=True)
    assert (tmp_path / "program").read_text().splitlines() == ["ziel cpu cpu-1 --belegt"]


def test_n_neu_1_one_watchdog_thread_and_tasks_limit(tmp_path: Path, profile: Profile) -> None:
    import socket
    import threading

    server = webhook_server.make_server(_receiver(tmp_path, profile))
    Thread(target=server.serve_forever, daemon=True).start()
    before = threading.active_count()
    connections = [socket.create_connection(("127.0.0.1", server.server_address[1]), timeout=5) for _ in range(5)]
    try:
        time.sleep(0.3)
        # Je Verbindung genau ein Thread (kein zusätzlicher Timer).
        assert threading.active_count() - before <= 5
        assert not [thread for thread in threading.enumerate() if isinstance(thread, threading.Timer)]
    finally:
        for connection in connections:
            connection.close()
        server.shutdown()
        server.server_close()
    unit = files("auditcore_runner").joinpath("data", "templates", "webhook.service").read_text(encoding="utf-8")
    tasks = int(unit.split("TasksMax=", 1)[1].split()[0])
    assert tasks >= webhook_server.MAX_CONNECTIONS + 4


def test_n_neu_2_aborted_connections_log_only_the_type(
    tmp_path: Path, profile: Profile, capfd: pytest.CaptureFixture[str]
) -> None:
    import socket

    server = webhook_server.make_server(_receiver(tmp_path, profile))
    server.RequestHandlerClass.deadline_seconds = 0.3  # type: ignore[attr-defined]
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with socket.create_connection(("127.0.0.1", server.server_address[1]), timeout=5) as connection:
            # Kopf vollständig, Körper fehlt: Frist läuft ab, während der Server liest.
            connection.sendall(f"POST {webhook.DEFAULT_PATH} HTTP/1.1\r\nContent-Length: 100\r\n\r\n".encode())
            time.sleep(1.0)
        try:
            raise BrokenPipeError("intern")
        except BrokenPipeError:
            server.handle_error(None, ("127.0.0.1", 1))
    finally:
        server.shutdown()
        server.server_close()
    err = capfd.readouterr().err
    assert "Traceback" not in err and "intern" not in err
    assert "Webhook-Verbindung abgebrochen: BrokenPipeError" in err


def test_n_neu_3_temporary_files_are_no_placements(profile: Profile) -> None:
    directory = routing._placement_dir(profile) / "cpu-gross"
    directory.mkdir(parents=True)
    (directory / "cpu-gross-1").write_text("repos/owner/office\n", encoding="utf-8")
    (directory / ".cpu-gross-2.x8k2").write_text("repos/owner/office\n", encoding="utf-8")
    assert routing._free_placements(profile, "cpu-gross") == {"cpu-gross-1": "repos/owner/office"}


def test_surplus_movers_stay_when_other_movers_cover_the_demand(profile: Profile) -> None:
    target = profile.target
    counts = {"owner/office": {"cpu-gross": 1}}
    placements = {"cpu-gross-1": "repos/owner/audit_designer", "cpu-gross-2": "repos/owner/flow-agent"}
    chosen = [
        routing._registration_base(target, counts, "cpu-gross", slot, base, placements)
        for slot, base in placements.items()
    ]
    assert chosen == ["repos/owner/office", "repos/owner/flow-agent"]


def test_old_single_job_precedes_backlog_even_on_second_slot(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    now = time.time()
    jobs = [github.QueuedJob(i, "owner/audit_designer", "cpu-gross", now - 1000) for i in range(1, 7)]
    jobs.append(github.QueuedJob(9, "owner/office", "cpu-gross", now - 14400))
    monkeypatch.setattr(routing, "queued_jobs", lambda *a, **kw: jobs)
    client = github.Client("t", _no_github)
    routing.cached_queued_by_repo(client, profile)
    monkeypatch.setattr(routing, "queued_jobs", _no_github)
    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-2") == "repos/owner/office"
    assert routing.cached_registration_base(client, profile, "cpu-gross", "cpu-gross-1") == "repos/owner/audit_designer"


def test_young_foreign_and_other_class_jobs_do_not_change_order(profile: Profile) -> None:
    now = time.time()
    arrivals = [
        (now - 800, "owner/office", "cpu-gross"),
        (now - 2000, "owner/office", "gpu"),
        (now - 2000, "other/repo", "cpu-gross"),
    ]
    counts = {"owner/office": {"cpu-gross": 1}, "owner/audit_designer": {"cpu-gross": 4}}
    assert (
        routing._registration_base(profile.target, counts, "cpu-gross", "cpu-gross-1", arrivals=arrivals)
        == "repos/owner/audit_designer"
    )


def test_other_scan_never_blocks_current_webhook(profile: Profile) -> None:
    fcntl = pytest.importorskip("fcntl")
    _write_state(profile, {18: "owner/office"}, last_event=time.time())
    cache = routing._cache_path(profile)
    cache.parent.mkdir(parents=True, exist_ok=True)
    with cache.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        client = github.Client("", _no_github, token_source=_no_github)
        assert routing.cached_registration_base(client, profile, "cpu-gross", "slot") == "repos/owner/office"


def test_other_scan_uses_only_complete_recent_cache(profile: Profile) -> None:
    fcntl = pytest.importorskip("fcntl")
    snapshot = {**QUIET, "owner/office": {"cpu-gross": 1}}
    cache = _write_routing_cache(profile, snapshot, age=50)
    stamp = time.time() - 1500
    cache.with_suffix(".zeiten").write_text(
        json.dumps([cache.stat().st_mtime_ns, [[stamp, "owner/office", "cpu-gross"]]])
    )
    with cache.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        client = github.Client("t", _no_github)
        arrivals: list[routing.Arrival] = []
        assert routing.cached_queued_by_repo(client, profile, arrivals) == snapshot
        assert arrivals == [(stamp, "owner/office", "cpu-gross")]
        for counts, age in [(snapshot, 400), (snapshot, -20), ({}, 0), ({**QUIET, "owner/office": {"cpu": -1}}, 0)]:
            _write_routing_cache(profile, counts, age)
            with pytest.raises(github.GitHubError, match="Zwischenstand"):
                routing.cached_queued_by_repo(client, profile)


# --- Verlorene Fertigmeldungen (22.12.2026) -----------------------------------------


def test_lost_completion_is_dropped_at_the_first_scan(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fertige Jobs ohne Zustellung zogen als „älteste“ freie Runner stundenlang an."""
    started = time.time()
    asked: list[str] = []
    answers: dict[str, object] = {
        "repos/owner/office/actions/jobs/1": {"status": "completed"},
        "repos/owner/office/actions/jobs/2": {"status": "in_progress"},
        "repos/owner/office/actions/jobs/3": {"status": "queued"},
    }

    def get(self: github.Client, path: str) -> object:
        asked.append(path)
        if path not in answers:
            raise github.GitHubError("HTTP 404")
        return answers[path]

    monkeypatch.setattr(github.Client, "get", get)
    old = started - 7200
    with webhook.locked_state() as state:
        state.jobs = {n: webhook.Job("owner/office", "cpu-gross", old, old) for n in (1, 2, 3, 4)}
        state.jobs[5] = webhook.Job("owner/office", "cpu-gross", old, started - 5)
        state.jobs[6] = webhook.Job("owner/office", "cpu-gross", old, old)
    routing._reconcile_webhook(github.Client("t"), [github.QueuedJob(6, "owner/office", "cpu-gross", old)], started)
    after = webhook.load_state()
    assert after is not None
    # 1 und 2 sind bestätigt weg; 3 wartet noch, 4 ist unklar, 5 ist zu frisch, 6 stand im Scan.
    assert set(after.jobs) == {3, 4, 5, 6} and {1, 2} <= set(after.done)
    assert not any(path.endswith(("/5", "/6")) for path in asked)


def test_job_checks_per_scan_are_bounded(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    started = time.time()
    asked: list[str] = []

    def get(self: github.Client, path: str) -> object:
        asked.append(path)
        return {"status": "completed"}

    monkeypatch.setattr(github.Client, "get", get)
    with webhook.locked_state() as state:
        state.jobs = {n: webhook.Job("owner/office", "cpu-gross", started - 9000 + n, 1.0) for n in range(1, 80)}
    gone, _ = job_checks.check_jobs(github.Client("t"), set(), started)
    # Die ältesten zuerst: Sie haben beim Verteilen Vorrang.
    assert len(asked) == job_checks.MAX_JOB_CHECKS and gone == set(range(1, job_checks.MAX_JOB_CHECKS + 1))


@pytest.mark.parametrize(
    ("error", "asked"), [("HTTP 404", 9), ("HTTP 403", 1), ("GitHub nicht erreichbar: TimeoutError", 1)]
)
def test_job_checks_stop_when_github_fails(
    profile: Profile, monkeypatch: pytest.MonkeyPatch, error: str, asked: int
) -> None:
    calls: list[str] = []

    def get(self: github.Client, path: str) -> object:
        calls.append(path)
        raise github.GitHubError(f"GET {path}: {error}")

    monkeypatch.setattr(github.Client, "get", get)
    with webhook.locked_state() as state:
        state.jobs = {n: webhook.Job("owner/office", "cpu-gross", 1.0, 1.0) for n in range(1, 10)}
    assert job_checks.check_jobs(github.Client("t"), set(), time.time()) == (set(), set())
    assert len(calls) == asked


def test_job_checks_respect_the_time_budget(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(job_checks, "JOB_CHECK_SECONDS", 0.0)
    monkeypatch.setattr(github.Client, "get", lambda self, path: pytest.fail("Budget verbraucht"))
    with webhook.locked_state() as state:
        state.jobs = {1: webhook.Job("owner/office", "cpu-gross", 1.0, 1.0)}
    assert job_checks.check_jobs(github.Client("t"), set(), time.time()) == (set(), set())


def test_confirmed_waiting_and_redelivered_jobs_survive(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    started = time.time()
    old = started - 7200

    def get(self: github.Client, path: str) -> object:
        if path.endswith("/1"):
            return {"status": "queued"}
        # Während der Abfrage trifft für Job 2 eine neue Zustellung ein.
        with webhook.locked_state() as state:
            state.jobs[2] = webhook.Job("owner/office", "cpu-gross", old, time.time())
        return {"status": "completed"}

    monkeypatch.setattr(github.Client, "get", get)
    with webhook.locked_state() as state:
        state.jobs = {n: webhook.Job("owner/office", "cpu-gross", old, old) for n in (1, 2)}
    for _ in range(webhook.MISSES_TO_DROP + 1):
        routing._reconcile_webhook(github.Client("t"), [], started)
    after = webhook.load_state()
    assert after is not None and set(after.jobs) == {1, 2}


def test_truncated_answer_becomes_a_github_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import http.client

    def broken(self: http.client.HTTPSConnection, *args: object, **kwargs: object) -> None:
        raise http.client.IncompleteRead(b"")

    monkeypatch.setattr(http.client.HTTPSConnection, "request", broken)
    with pytest.raises(github.GitHubError, match="IncompleteRead"):
        github._https("GET", "/x", {}, None)
