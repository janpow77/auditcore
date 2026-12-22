"""Delete own orphaned registrations at GitHub (profile ``verwaiste_loeschen``, off by default).

Only names this machine gives its own runners qualify. A registration must stay
orphaned for an hour over several status runs; right before deleting, Docker and
GitHub are asked again. Any doubt starts the hour anew instead of deleting.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from pathlib import Path

from . import _runner_registry
from ._routing_cache import _acquire
from .github import Client, GitHubError, RunnerInfo
from .profile import Profile, state_dir
from .profile_io import write_atomic

ORPHANED_SECONDS = 3600
MIN_RUNS = 3
MAX_DELETIONS = 5
MAX_LOG = 20


@dataclass(frozen=True)
class Finding:
    first: float
    since: str
    runs: int = 1


@dataclass
class State:
    """Findings are timed with the monotonic clock: a jump of the wall clock never makes one older."""

    boot: str
    findings: dict[str, Finding] = field(default_factory=dict)
    per_repo: dict[str, int] = field(default_factory=dict)
    log: list[dict[str, str]] = field(default_factory=list)


def state_path() -> Path:
    return state_dir() / "verwaiste_runner.json"


def _boot() -> str:
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    except OSError:
        return ""


def _load() -> State:
    try:
        raw = json.loads(state_path().read_text(encoding="utf-8"))
        state = State(
            str(raw["boot"]),
            {key: Finding(float(f["first"]), str(f["since"]), int(f["runs"])) for key, f in raw["findings"].items()},
            {str(base): int(count) for base, count in raw["per_repo"].items()},
            [{str(key): str(value) for key, value in entry.items()} for entry in raw["log"]],
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return State(_boot())
    if state.boot != _boot():
        state.boot, state.findings = _boot(), {}
    return state


def _save(state: State) -> None:
    write_atomic(state_path(), json.dumps(asdict(state), ensure_ascii=False) + "\n", mode=0o600)


@contextmanager
def _single_run() -> Iterator[bool]:
    state_path().parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(state_path().with_suffix(".lock"), os.O_CREAT | os.O_RDWR | os.O_CLOEXEC, 0o600)
    try:
        yield _acquire(descriptor)
    finally:
        os.close(descriptor)


def own_name(profile: Profile, name: str) -> bool:
    """Exactly ``<rechner>-<hostname>-<klasse>-<n>-<zeit>`` as the supervisor of this machine builds it."""
    host = os.uname().nodename.split(".", 1)[0]
    classes = "|".join(re.escape(runner_class) for runner_class in profile.classes)
    prefix = f"{re.escape(profile.host)}-{re.escape(host)}"
    return bool(host and classes and re.fullmatch(rf"{prefix}-(?:{classes})-[1-9][0-9]*-[0-9]{{10}}", name))


def _candidates(profile: Profile) -> dict[str, tuple[str, RunnerInfo]]:
    """Own orphans of the last search; empty when Docker does not answer."""
    local = _runner_registry.local_runners()
    return {
        f"{base}/actions/runners/{runner.runner_id} {runner.name}": (base, runner)
        for base, runners in _runner_registry.last_seen(profile).items()
        for runner in runners
        if own_name(profile, runner.name) and _runner_registry.orphans(profile, [runner], local)
    }


def _still_orphaned(client: Client, profile: Profile, base: str, runner: RunnerInfo) -> bool:
    current = client.get(f"{base}/actions/runners/{runner.runner_id}")
    if not isinstance(current, dict):
        return False
    same = current.get("id") == runner.runner_id and current.get("name") == runner.name
    idle = current.get("status") == "offline" and current.get("busy") is False
    # Docker zuletzt fragen: Zwischen dieser Liste und dem Löschen liegt keine weitere Abfrage.
    return same and idle and bool(_runner_registry.orphans(profile, [runner], _runner_registry.local_runners()))


def _delete(client: Client, profile: Profile, base: str, runner: RunnerInfo) -> bool:
    """True if this run deleted it. False: keep watching from the start."""
    path = f"{base}/actions/runners/{runner.runner_id}"
    try:
        if not _still_orphaned(client, profile, base, runner):
            return False
    except GitHubError as error:
        if str(error).endswith("HTTP 404"):
            return False
        raise
    code = client.delete(path)
    if code == 204:
        return True
    # 404: inzwischen weg; 409 und 422: GitHub lehnt ab, etwa weil doch ein Auftrag läuft.
    if code in (404, 409, 422):
        return False
    raise GitHubError(f"DELETE {path}: HTTP {code}")


def _record(state: State, base: str, name: str) -> None:
    moment = datetime.now().astimezone().isoformat(timespec="seconds")
    repo = base.split("/", 1)[1]
    state.per_repo[repo] = state.per_repo.get(repo, 0) + 1
    state.log = [*state.log, {"name": name, "ziel": repo, "zeit": moment}][-MAX_LOG:]
    print(
        f"verwaiste Runner-Registrierung {name!r} in {repo} gelöscht (dort bisher {state.per_repo[repo]})",
        file=sys.stderr,
        flush=True,
    )


def _clean(client: Client, profile: Profile) -> None:
    state, now = _load(), time.monotonic()
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    candidates = _candidates(profile)
    known = state.findings
    state.findings = {
        key: replace(known[key], runs=known[key].runs + 1) if key in known else Finding(now, stamp)
        for key in candidates
    }
    # Vor dem Löschen: Ist der Zustand nicht schreibbar, wird nichts gelöscht.
    _save(state)
    due = [key for key, f in state.findings.items() if now - f.first >= ORPHANED_SECONDS and f.runs >= MIN_RUNS]
    attempts = 0
    for key in sorted(due, key=lambda key: state.findings[key].first):
        base, runner = candidates[key]
        if key not in state.findings:
            continue
        if attempts == MAX_DELETIONS:
            break
        attempts += 1
        try:
            deleted = _delete(client, profile, base, runner)
        except GitHubError as error:
            if not str(error).endswith("HTTP 403") or error.retry_after:
                raise
            # Fehlt das Recht nur hier, sollen die übrigen Repositories nicht warten.
            print(f"WARNUNG: verwaiste Runner in {base} übersprungen: {error}", file=sys.stderr)
            state.findings = {other: f for other, f in state.findings.items() if candidates[other][0] != base}
            _save(state)
            continue
        del state.findings[key]
        if deleted:
            _record(state, base, runner.name)
            _runner_registry.forget(base, runner.runner_id)
        _save(state)


def run(client: Client, profile: Profile) -> None:
    """One pass; never fails the status run."""
    if not profile.delete_orphans or profile.backend != "jit":
        return
    try:
        with _single_run() as alone:
            if alone:
                _clean(client, profile)
    except (GitHubError, OSError, ValueError) as error:
        print(f"WARNUNG: verwaiste Runner nicht bereinigt: {error}", file=sys.stderr)


def summary() -> dict[str, object] | None:
    """Deletions so far for the status; None if there were none."""
    state = _load()
    if not state.per_repo:
        return None
    return {"gesamt": sum(state.per_repo.values()), "je_ziel": state.per_repo, "zuletzt": state.log}
