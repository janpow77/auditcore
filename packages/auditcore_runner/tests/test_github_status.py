from __future__ import annotations

import json
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from importlib.resources import files
from pathlib import Path

import pytest

from auditcore_runner import app_token, github, profile_io, status
from auditcore_runner.hardware import HostFacts
from auditcore_runner.profile import Auth, Profile

RUNNERS = {
    "runners": [
        {
            "id": 1,
            "name": "workstation-host1-cpu-gross-1-1",
            "status": "online",
            "busy": True,
            "labels": [{"name": n} for n in ("self-hosted", "linux", "x64", "auditcore", "cpu-gross")],
        },
        {
            "id": 2,
            "name": "server-host2-cpu-3-17904",
            "status": "online",
            "busy": False,
            "labels": [{"name": n} for n in ("self-hosted", "linux", "x64", "auditcore", "cpu")],
        },
        {"id": 3, "name": "fremder-runner", "status": "online", "busy": False, "labels": [{"name": "self-hosted"}]},
    ]
}
RUNS = {"workflow_runs": [{"id": 77}]}
JOBS = {
    "jobs": [
        {"status": "queued", "labels": ["self-hosted", "auditcore", "cpu-gross"]},
        {"status": "in_progress", "labels": ["self-hosted", "auditcore"]},
        {"status": "queued", "labels": ["ubuntu-latest"]},
    ]
}


class FakeGitHub:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str | None]] = []

    def __call__(
        self, method: str, url: str, headers: dict[str, str], body: bytes | None
    ) -> tuple[int, dict[str, str], bytes]:
        etag = headers.get("If-None-Match")
        self.calls.append((url, etag))
        if etag == '"v1"':
            return 304, {}, b""
        for key, body in (("runners", RUNNERS), ("jobs", JOBS), ("runs?", RUNS)):
            if key in url:
                return 200, {"ETag": '"v1"', "X-RateLimit-Remaining": "4999"}, json.dumps(body).encode()
        return 404, {}, b"{}"


@pytest.fixture
def workstation() -> Profile:
    text = files("auditcore_runner").joinpath("data", "beispiele", "workstation-2gpu.json").read_text(encoding="utf-8")
    return profile_io.from_json(json.loads(text))


def test_etag_cache_and_rate_limit(workstation: Profile) -> None:
    fake = FakeGitHub()
    client = github.Client("t", fake)
    first = github.list_runners(client, workstation.target)
    second = github.list_runners(client, workstation.target)
    assert first == second and fake.calls[1][1] == '"v1"' and client.remaining == 4999


def test_queue_and_busy_by_class(workstation: Profile) -> None:
    client = github.Client("t", FakeGitHub())
    assert github.queued_by_class(client, workstation) == {"cpu-gross": 1}
    runners = github.list_runners(client, workstation.target)
    assert github.busy_by_class(runners, workstation, workstation.runner_prefix()) == {"cpu-gross": 1}


def test_waiting_job_on_second_page_of_running_workflow(workstation: Profile) -> None:
    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        if "status=queued" in url:
            data = {"workflow_runs": [{"id": 11}]}
        elif "status=in_progress" in url:
            data = {"workflow_runs": [{"id": 11}, {"id": 22}]}
        elif "/11/jobs" in url or "page=2" in url:
            data = {"jobs": [{"status": "queued", "labels": ["cpu-gross"]}]}
        else:
            data = {"jobs": [{"status": "completed"}] * 100}
        return 200, {}, json.dumps(data).encode()

    totals = github.queued_by_repo(github.Client("t", fetch), workstation)
    assert totals and all(values == {"cpu-gross": 2} for values in totals.values())


def test_active_run_missing_from_filtered_index_is_counted_once(workstation: Profile) -> None:
    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        if "status=" in url:
            data = {"workflow_runs": [{"id": 10}]}
        elif "/jobs?" in url:
            assert "/99/" not in url
            data = {"jobs": [{"status": "queued", "labels": ["cpu-gross"]}]}
        else:
            data = {
                "workflow_runs": [
                    {"id": 10, "status": "in_progress"},
                    {"id": 11, "status": "queued"},
                    {"id": 99, "status": "completed"},
                ]
            }
        return 200, {}, json.dumps(data).encode()

    counts = github.queued_by_repo(github.Client("t", fetch), workstation)
    assert counts and all(values == {"cpu-gross": 2} for values in counts.values())


def test_repo_pool_routes_toward_the_larger_matching_queue(workstation: Profile) -> None:
    target = replace(
        workstation.target,
        name="owner/auditcore",
        watched_repos=("owner/flow-agent",),
    )
    profile = replace(workstation, target=target)

    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        if "/actions/runs?" in url:
            run_id = 11 if "owner/auditcore" in url else 22
            payload = {"workflow_runs": [{"id": run_id}]}
        elif "/runs/11/jobs?" in url:
            payload = {"jobs": [{"status": "queued", "labels": ["self-hosted", "auditcore", "cpu-gross"]}]}
        elif "/runs/22/jobs?" in url:
            payload = {
                "jobs": [
                    {"status": "queued", "labels": ["self-hosted", "auditcore", "cpu-gross"]},
                    {"status": "queued", "labels": ["self-hosted", "auditcore", "cpu-gross"]},
                ]
            }
        else:
            payload = {}
        return 200, {}, json.dumps(payload).encode()

    client = github.Client("t", fetch)
    assert github.queued_by_repo(client, profile) == {
        "owner/auditcore": {"cpu-gross": 1},
        "owner/flow-agent": {"cpu-gross": 2},
    }
    assert github.registration_base(client, profile, "cpu-gross", "cpu-gross-1") == "repos/owner/flow-agent"


def test_empty_repo_pool_spreads_slots_deterministically(workstation: Profile) -> None:
    target = replace(
        workstation.target,
        name="owner/auditcore",
        watched_repos=("owner/flow-agent",),
    )
    profile = replace(workstation, target=target)
    client = github.Client("t", lambda method, url, headers, body: (200, {}, b'{"workflow_runs":[]}'))
    first = github.registration_base(client, profile, "cpu-gross", "cpu-gross-1")
    second = github.registration_base(client, profile, "cpu-gross", "cpu-gross-2")
    assert first == github.registration_base(client, profile, "cpu-gross", "cpu-gross-1")
    assert {first, second} == {"repos/owner/auditcore", "repos/owner/flow-agent"}


def test_cached_repo_routing_reuses_a_fresh_queue_snapshot(
    workstation: Profile, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = replace(workstation.target, name="owner/auditcore", watched_repos=("owner/flow-agent",))
    profile = replace(workstation, target=target)
    monkeypatch.setattr(github, "state_dir", lambda: tmp_path)
    calls: list[str] = []

    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        calls.append(url)
        if "/actions/runs?" in url:
            run_id = 11 if "owner/auditcore" in url else 22
            payload = {"workflow_runs": [{"id": run_id}]}
        elif "/runs/11/jobs?" in url or "/runs/22/jobs?" in url:
            payload = {"jobs": [{"status": "queued", "labels": ["self-hosted", "cpu-gross"]}]}
        else:
            payload = {}
        return 200, {}, json.dumps(payload).encode()

    client = github.Client("t", fetch)
    first = github.cached_registration_base(client, profile, "cpu-gross", "slot-1")
    call_count = len(calls)
    second = github.cached_registration_base(client, profile, "cpu-gross", "slot-1")

    assert first == second == "repos/owner/auditcore"
    github.cached_registration_base(client, profile, "gpu-16gb", "slot-2")
    assert any("status=in_progress" in url for url in calls)
    assert call_count > 0 and len(calls) == call_count
    cache = next((tmp_path / "routing").glob("*.json"))
    assert cache.stat().st_mode & 0o777 == 0o600


def test_cached_repo_routing_refreshes_stale_queue_snapshot(
    workstation: Profile, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from auditcore_runner.profile_io import content_hash

    target = replace(workstation.target, name="owner/auditcore", watched_repos=("owner/flow-agent",))
    profile = replace(workstation, target=target)
    monkeypatch.setattr(github, "state_dir", lambda: tmp_path)
    cache_dir = tmp_path / "routing"
    cache_dir.mkdir()
    cache = cache_dir / f"{content_hash(profile)}.json"
    cache.write_text('{"owner/auditcore":{"cpu-gross":99},"owner/flow-agent":{"cpu-gross":0}}', encoding="utf-8")
    os.utime(cache, (0, 0))

    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        if "/actions/runs?" in url:
            payload = {"workflow_runs": [{"id": 11 if "owner/auditcore" in url else 22}]}
        elif "/runs/11/jobs?" in url:
            payload = {"jobs": [{"status": "queued", "labels": ["self-hosted", "cpu-gross"]}]}
        elif "/runs/22/jobs?" in url:
            payload = {}
        else:
            payload = {}
        return 200, {}, json.dumps(payload).encode()

    selected = github.cached_registration_base(github.Client("t", fetch), profile, "cpu-gross", "slot-1")

    assert selected == "repos/owner/auditcore"
    refreshed = json.loads(cache.read_text(encoding="utf-8"))
    assert refreshed["owner/auditcore"]["cpu-gross"] == 1


def test_org_routing_uses_one_registration_scope(workstation: Profile) -> None:
    target = replace(workstation.target, scope="org", name="flowaudit-ai", watched_repos=("owner/auditcore",))
    profile = replace(workstation, target=target)
    client = github.Client("t", lambda *args: (_ for _ in ()).throw(AssertionError("no queue fetch for org")))

    assert github.registration_base(client, profile, "cpu-gross", "slot-1") == "orgs/flowaudit-ai"
    assert github.cached_registration_base(client, profile, "cpu-gross", "slot-1") == "orgs/flowaudit-ai"


def test_repo_routing_falls_back_when_cache_storage_is_unavailable(
    workstation: Profile, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = replace(workstation.target, name="owner/auditcore", watched_repos=("owner/flow-agent",))
    profile = replace(workstation, target=target)
    monkeypatch.setattr(github, "state_dir", lambda: Path("/dev/null"))

    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        payload = {"workflow_runs": []} if "/actions/runs?" in url else {}
        return 200, {}, json.dumps(payload).encode()

    selected = github.cached_registration_base(github.Client("t", fetch), profile, "cpu-gross", "slot-1")

    assert selected == "repos/owner/auditcore"


def test_http_error_raises_without_token(workstation: Profile) -> None:
    client = github.Client("geheim", lambda method, url, headers, body: (401, {}, b""))
    with pytest.raises(github.GitHubError) as error:
        github.list_runners(client, workstation.target)
    assert "geheim" not in str(error.value)


def test_pat_token_from_file(tmp_path: Path) -> None:
    token = tmp_path / "token"
    token.write_text("abc\n", encoding="utf-8")
    assert github.resolve_token(Auth("pat", token_file=str(token))) == "abc"


class _AppTokenFetch:
    """Counts token requests; each answer expires ``lifetime`` after ``issued``."""

    def __init__(self, issued: datetime, lifetime: timedelta = timedelta(hours=1), zulu: bool = False) -> None:
        self.calls = 0
        self.issued = issued
        self.lifetime = lifetime
        self.zulu = zulu

    def __call__(self, method: str, url: str, headers: dict[str, str], body: bytes | None):
        self.calls += 1
        expires = (self.issued + self.lifetime).isoformat()
        if self.zulu:  # Format der GitHub-Antwort: 2026-12-02T11:00:00Z
            expires = (self.issued + self.lifetime).strftime("%Y-%m-%dT%H:%M:%SZ")
        return 201, {}, json.dumps({"token": f"ghs_{self.calls}", "expires_at": expires}).encode()


@pytest.fixture
def app_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Auth:
    import sys
    import types

    monkeypatch.setitem(sys.modules, "jwt", types.SimpleNamespace(encode=lambda *a, **k: "jwt"))
    monkeypatch.delenv("AUDITCORE_RUNNER_TOKEN_MAX_AGE", raising=False)
    key = tmp_path / "app.pem"
    key.write_text("schluessel", encoding="utf-8")
    return Auth("app", app_id=1, installation_id=2, app_key_file=str(key))


START = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)


@pytest.mark.parametrize("zulu", [False, True])
def test_app_token_cache_reuses_fresh_token(tmp_path: Path, app_auth: Auth, zulu: bool) -> None:
    """ziel/token holen nicht bei jedem Aufruf ein neues Installations-Token."""
    fetch = _AppTokenFetch(START, zulu=zulu)
    cache = tmp_path / "state" / "token" / "app-2.json"
    assert app_token.cached_app_token(app_auth, fetch, cache, now=START) == "ghs_1"
    assert app_token.cached_app_token(app_auth, fetch, cache, now=START + timedelta(minutes=10)) == "ghs_1"
    assert fetch.calls == 1
    assert cache.stat().st_mode & 0o777 == 0o600
    assert cache.parent.stat().st_mode & 0o777 == 0o700
    # Weniger als 45 Minuten Restlaufzeit: neues Token, damit der Supervisor es
    # noch 30 Minuten nutzen kann.
    assert app_token.cached_app_token(app_auth, fetch, cache, now=START + timedelta(minutes=16)) == "ghs_2"
    assert fetch.calls == 2


def test_app_token_cache_force_replaces_revoked_token(tmp_path: Path, app_auth: Auth) -> None:
    """token --neu holt trotz jungem Token ein neues und teilt es mit den anderen."""
    fetch = _AppTokenFetch(START)
    cache = tmp_path / "token" / "app-2.json"
    assert app_token.cached_app_token(app_auth, fetch, cache, now=START) == "ghs_1"
    assert app_token.cached_app_token(app_auth, fetch, cache, now=START, force=True) == "ghs_2"
    assert app_token.cached_app_token(app_auth, fetch, cache, now=START) == "ghs_2"
    assert fetch.calls == 2


@pytest.mark.parametrize(
    ("max_age", "reuse_until"),
    [("2400", timedelta(minutes=5)), ("3000", None), ("abc", timedelta(minutes=15)), ("03000", timedelta(minutes=15))],
)
def test_app_token_cache_follows_supervisor_max_age(
    tmp_path: Path, app_auth: Auth, monkeypatch: pytest.MonkeyPatch, max_age: str, reuse_until: timedelta | None
) -> None:
    """Die nötige Restlaufzeit ist Höchstalter + 15 Minuten, mindestens 45 Minuten."""
    monkeypatch.setenv("AUDITCORE_RUNNER_TOKEN_MAX_AGE", max_age)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    if reuse_until is None:
        # 50 + 15 Minuten übersteigen die Laufzeit: kein Zwischenspeicher
        fetch = _AppTokenFetch(datetime.now(UTC))
        monkeypatch.setattr(github, "_https", fetch)
        assert github.resolve_token(app_auth) == "ghs_1"
        assert github.resolve_token(app_auth) == "ghs_2"
        assert not (tmp_path / "state").exists()
        return
    fetch = _AppTokenFetch(START)
    cache = tmp_path / "token" / "app-2.json"
    app_token.cached_app_token(app_auth, fetch, cache, now=START)
    assert app_token.cached_app_token(app_auth, fetch, cache, now=START + reuse_until) == "ghs_1"
    later = START + reuse_until + timedelta(seconds=1)
    assert app_token.cached_app_token(app_auth, fetch, cache, now=later) == "ghs_2"


def test_app_token_cache_ignores_broken_file(tmp_path: Path, app_auth: Auth) -> None:
    cache = tmp_path / "token" / "app-2.json"
    cache.parent.mkdir()
    cache.write_text("kein json", encoding="utf-8")
    fetch = _AppTokenFetch(START)
    assert app_token.cached_app_token(app_auth, fetch, cache, now=START) == "ghs_1"
    assert json.loads(cache.read_text(encoding="utf-8"))["token"] == "ghs_1"


def test_app_token_cache_hardens_existing_files(tmp_path: Path, app_auth: Auth) -> None:
    """Vorhandene .tmp-Datei und offenes Verzeichnis übertragen ihre Rechte nicht."""
    cache = tmp_path / "token" / "app-2.json"
    cache.parent.mkdir(mode=0o755)
    cache.parent.chmod(0o755)
    stale = cache.with_suffix(".tmp")
    stale.write_text("alt", encoding="utf-8")
    stale.chmod(0o644)
    app_token.cached_app_token(app_auth, _AppTokenFetch(START), cache, now=START)
    assert cache.stat().st_mode & 0o777 == 0o600
    assert cache.parent.stat().st_mode & 0o777 == 0o700


def test_app_token_cache_returns_token_when_write_fails(tmp_path: Path, app_auth: Auth) -> None:
    """Ein geholtes Token wird zurückgegeben, ohne ein zweites zu holen."""
    cache = tmp_path / "token" / "app-2.json"
    cache.with_suffix(".tmp").mkdir(parents=True)
    fetch = _AppTokenFetch(START)
    assert app_token.cached_app_token(app_auth, fetch, cache, now=START) == "ghs_1"
    assert fetch.calls == 1


def test_resolve_token_without_usable_cache_fetches_once(
    tmp_path: Path, app_auth: Auth, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ist das Zustandsverzeichnis nicht anlegbar, geht es mit genau einem Abruf weiter."""
    blocker = tmp_path / "state"
    blocker.write_text("keine Verzeichnis", encoding="utf-8")
    monkeypatch.setenv("XDG_STATE_HOME", str(blocker))
    fetch = _AppTokenFetch(datetime.now(UTC))
    monkeypatch.setattr(github, "_https", fetch)
    assert github.resolve_token(app_auth) == "ghs_1"
    assert fetch.calls == 1


def test_app_token_cache_lock_has_timeout(tmp_path: Path, app_auth: Auth, monkeypatch: pytest.MonkeyPatch) -> None:
    """Ein hängender Halter der Sperre blockiert nicht; resolve_token holt dann ohne Speicher."""
    import fcntl

    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    cache = app_token.cache_path(app_auth)
    cache.parent.mkdir(parents=True)
    with cache.with_suffix(".lock").open("a", encoding="utf-8") as holder:
        fcntl.flock(holder.fileno(), fcntl.LOCK_EX)
        with pytest.raises(TimeoutError):
            app_token.cached_app_token(app_auth, _AppTokenFetch(START), cache, now=START, lock_timeout=0.2)
        monkeypatch.setattr(app_token, "APP_TOKEN_LOCK_TIMEOUT", 0.2)
        fetch = _AppTokenFetch(datetime.now(UTC))
        monkeypatch.setattr(github, "_https", fetch)
        assert github.resolve_token(app_auth) == "ghs_1"
        assert fetch.calls == 1


def test_app_token_cache_refuses_foreign_directory(
    tmp_path: Path, app_auth: Auth, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ein Verzeichnis eines anderen Nutzers wird nicht benutzt; resolve_token holt ohne Speicher."""
    cache = tmp_path / "token" / "app-2.json"
    cache.parent.mkdir()
    monkeypatch.setattr(app_token.os, "getuid", lambda: cache.parent.stat().st_uid + 1)
    with pytest.raises(PermissionError):
        app_token.cached_app_token(app_auth, _AppTokenFetch(START), cache, now=START)
    assert not cache.exists()


def test_app_token_cache_concurrent_callers_fetch_once(tmp_path: Path, app_auth: Auth) -> None:
    from concurrent.futures import ThreadPoolExecutor

    cache = tmp_path / "token" / "app-2.json"
    fetch = _AppTokenFetch(START)
    with ThreadPoolExecutor(max_workers=8) as pool:
        tokens = list(pool.map(lambda _: app_token.cached_app_token(app_auth, fetch, cache, now=START), range(16)))
    assert set(tokens) == {"ghs_1"}
    assert fetch.calls == 1


def test_resolve_token_with_test_fetch_bypasses_cache(
    tmp_path: Path, app_auth: Auth, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nur der echte HTTPS-Abruf nutzt den Zwischenspeicher im Zustandsverzeichnis."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    fetch = _AppTokenFetch(datetime.now(UTC))
    assert github.resolve_token(app_auth, fetch) == "ghs_1"
    assert github.resolve_token(app_auth, fetch) == "ghs_2"
    assert not (tmp_path / "state").exists()


def test_resolve_token_uses_cache_and_neu(tmp_path: Path, app_auth: Auth, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    fetch = _AppTokenFetch(datetime.now(UTC))
    monkeypatch.setattr(github, "_https", fetch)
    assert github.resolve_token(app_auth) == "ghs_1"
    assert github.resolve_token(app_auth) == "ghs_1"
    assert github.resolve_token(app_auth, neu=True) == "ghs_2"
    assert github.resolve_token(app_auth) == "ghs_2"
    assert fetch.calls == 2


def test_status_and_prometheus(
    workstation: Profile, workstation_facts: HostFacts, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(status.install, "image_present", lambda image: True)
    monkeypatch.setattr(status.install, "network_present", lambda name: False)
    monkeypatch.setattr(status, "active_instances", lambda name: 2)
    workstation = replace(workstation, source=replace(workstation.source, kind="datei", file="/nonexistent/pool"))
    current = status.collect(workstation, workstation_facts, github.Client("t", FakeGitHub()))
    assert current["unbekannte_runner"] == ["fremder-runner", "server-host2-cpu-3-17904"]
    known = replace(workstation, target=replace(workstation.target, known_runner_prefixes=("server-",)))
    assert status.unknown_runners(known, github.list_runners(github.Client("t", FakeGitHub()), known.target)) == [
        "fremder-runner"
    ]
    classes = current["klassen"]
    assert (
        isinstance(classes, dict) and classes["cpu-gross"]["registriert"] == 1 and classes["cpu-gross"]["belegt"] == 1
    )
    assert classes["cpu-gross"]["wartend"] == classes["cpu-gross"]["warteschlange"] == 1
    text = status.prometheus(current)
    assert 'auditcore_runner_instances{rechner="workstation",klasse="cpu-gross",zustand="max"} 3' in text
    assert 'auditcore_runner_unknown_registered{rechner="workstation"} 2' in text
    assert current["profil_version"] == 0 and current["sync"] == "aus" and len(str(current["profil_hash"])) == 16
    path = status.write(current)
    assert json.loads(path.read_text(encoding="utf-8"))["schema"] == "auditcore-runner/status/1"


def test_external_jit_demand_is_unknown_without_a_queue_source(
    workstation: Profile, monkeypatch: pytest.MonkeyPatch
) -> None:
    profile = replace(workstation, source=replace(workstation.source, kind="datei"))
    monkeypatch.setattr(status.nachfrage, "load", lambda: pytest.fail("must not reuse another backend's demand"))
    assert status._capacity_demand(profile, None) is None
    org = replace(profile, target=replace(profile.target, scope="org", watched_repos=()))
    assert status._capacity_demand(org, github.Client("t", FakeGitHub())) is None


def test_status_without_github(
    workstation: Profile, workstation_facts: HostFacts, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(status.install, "image_present", lambda image: False)
    monkeypatch.setattr(status.install, "network_present", lambda name: False)
    monkeypatch.setattr(status, "active_instances", lambda name: 0)
    current = status.collect(workstation, workstation_facts, None)
    assert current["unbekannte_runner"] is None and current["klassen"]["cpu-gross"]["registriert"] is None  # type: ignore[index]


def _runs_fetch(recent: dict[str, object], calls: list[str]) -> github.Fetch:
    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        calls.append(url)
        if "status=queued" in url:
            data: object = {"workflow_runs": [{"id": 5}]}
        elif "status=in_progress" in url:
            data = {"workflow_runs": [{"id": 6}]}
        elif "/jobs?" in url:
            data = {"jobs": [{"status": "queued", "labels": ["cpu-gross"]}]}
        else:
            data = recent
        return 200, {}, json.dumps(data).encode()

    return fetch


def _only_repo(workstation: Profile) -> Profile:
    target = replace(workstation.target, name="owner/auditcore", watched_repos=())
    return replace(workstation, target=target)


def _scan(workstation: Profile, recent: dict[str, object], *, full: bool = False) -> tuple[dict[str, int], list[str]]:
    calls: list[str] = []
    client = github.Client("t", _runs_fetch(recent, calls))
    counts = github.queued_by_repo(client, _only_repo(workstation), full=full)
    return counts["owner/auditcore"], calls


def _stamp(age: timedelta) -> str:
    return (datetime.now(UTC) - age).isoformat()


def _page(oldest: timedelta) -> dict[str, object]:
    runs = [{"id": i, "status": "completed", "created_at": _stamp(timedelta(hours=1))} for i in range(100)]
    runs[37]["created_at"] = _stamp(oldest)  # ältester Eintrag nicht am Ende
    return {"total_count": 4000, "workflow_runs": runs}


def test_quiet_repo_skips_only_the_in_progress_list(workstation: Profile) -> None:
    recent = {"total_count": 2, "workflow_runs": [{"id": 1, "status": "completed"}, {"id": 2, "status": "in_progress"}]}
    counts, calls = _scan(workstation, recent)

    # Re-run eines alten Laufs (ID 5) kommt nur über status=queued.
    assert counts == {"cpu-gross": 2}
    assert sum("status=queued" in url for url in calls) == 1
    assert not any("status=in_progress" in url for url in calls)
    assert any("/runs/2/jobs?" in url for url in calls) and any("/runs/5/jobs?" in url for url in calls)


def test_full_scan_always_reads_both_filtered_lists(workstation: Profile) -> None:
    recent = {"total_count": 0, "workflow_runs": []}
    counts, calls = _scan(workstation, recent, full=True)

    assert counts == {"cpu-gross": 2}
    assert sum("status=" in url for url in calls) == 2


@pytest.mark.parametrize(
    ("oldest", "skips"),
    [(timedelta(days=7, hours=1), True), (timedelta(days=6, hours=23), False)],
)
def test_horizon_is_measured_at_the_oldest_listed_run(workstation: Profile, oldest: timedelta, skips: bool) -> None:
    _, calls = _scan(workstation, _page(oldest))

    assert any("status=queued" in url for url in calls)
    assert any("status=in_progress" in url for url in calls) is not skips


@pytest.mark.parametrize(
    "recent",
    [
        {"workflow_runs": [{"id": 1, "status": "completed"}]},
        {"total_count": True, "workflow_runs": [{"id": 1, "status": "completed"}]},
        {"total_count": "2", "workflow_runs": []},
        {"total_count": 3, "workflow_runs": [{"id": 1, "status": "completed"}]},
        {"total_count": -1, "workflow_runs": []},
        {"total_count": 100, "workflow_runs": [{"id": i, "status": "completed"} for i in range(100)]},
        {"total_count": 4000, "workflow_runs": [{"id": i, "created_at": "gestern"} for i in range(100)]},
        {"total_count": 4000, "workflow_runs": [{"id": i, "created_at": "2020-01-01T00:00:00"} for i in range(100)]},
        {"message": "unerwartet"},
    ],
)
def test_incomplete_run_list_reads_both_filtered_lists(workstation: Profile, recent: dict[str, object]) -> None:
    _, calls = _scan(workstation, recent)

    assert sum("status=" in url for url in calls) == 2


def test_cached_queue_runs_a_full_scan_every_half_hour(
    workstation: Profile, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    profile = _only_repo(workstation)
    monkeypatch.setattr(github, "state_dir", lambda: tmp_path)
    calls: list[str] = []
    client = github.Client("t", _runs_fetch({"total_count": 0, "workflow_runs": []}, calls))

    github.cached_queued_by_repo(client, profile)
    assert sum("status=in_progress" in url for url in calls) == 1
    marker = next((tmp_path / "routing").glob("*.voll"))
    cache = next((tmp_path / "routing").glob("*.json"))

    os.utime(cache, (0, 0))
    calls.clear()
    github.cached_queued_by_repo(client, profile)
    assert not any("status=in_progress" in url for url in calls)

    os.utime(cache, (0, 0))
    os.utime(marker, (0, 0))
    calls.clear()
    github.cached_queued_by_repo(client, profile)
    assert sum("status=in_progress" in url for url in calls) == 1
