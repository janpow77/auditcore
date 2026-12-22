"""Runners for the status: our own from the local containers, foreign and orphaned ones from GitHub.

A registration of this machine lives exactly as long as its container, so the
own numbers need no request. Only GitHub knows foreign runners and
registrations whose container is gone; :func:`search` looks for them in one
repository after the other instead of everywhere at every status run.
"""

from __future__ import annotations

import json
import math
import subprocess
import time
from contextlib import suppress
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from . import _queue_scan
from .github import Client, GitHubError, RunnerInfo, _runners
from .profile import Profile, state_dir
from .profile_io import write_atomic

# Jede API-Basis (Repository oder Organisation) höchstens einmal je Umlauf: 45 s je
# Basis, höchstens eine Stunde. Das sind bis 80 Basen höchstens 80 Abfragen je Stunde.
SECONDS_PER_BASE = 45
MAX_ROUND_SECONDS = 3600
# Basen mit Befund werden bei jedem Lauf erneut gelesen, damit Warnungen schnell enden.
MAX_RECHECKS = 5
SEARCH_SECONDS = 60
# Nicht gelesene Basen kommen nach dieser Zeit erneut dran.
RETRY_SECONDS = 600
# Zwischen Registrierung und Containerstart vergeht Zeit; vorher ist nichts verwaist.
ORPHAN_AFTER = 600


@dataclass(frozen=True)
class LocalRunner:
    slot: str
    runner_id: str
    runner_class: str
    busy: bool | None
    # Leer bei Containern, die eine Fassung vor 0.1.28 gestartet hat.
    name: str = ""


def _docker(*arguments: str) -> str | None:
    try:
        result = subprocess.run(["docker", *arguments], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout if result.returncode == 0 else None


def _containers() -> dict[str, tuple[str, str]] | None:
    """Container → class and runner name."""
    listed = _docker(
        "ps",
        "--filter",
        "label=auditcore-runner.platz",
        "--format",
        '{{.Names}} {{.Label "auditcore-runner.klasse"}} {{.Label "auditcore-runner.name"}}',
    )
    if listed is None:
        return None
    rows = [line.split() for line in listed.splitlines()]
    return {row[0]: (row[1], row[2] if len(row) == 3 else "") for row in rows if len(row) in (2, 3)}


def local_runners() -> list[LocalRunner] | None:
    """Running runner containers; busy while ``Runner.Worker`` runs a job. None: Docker does not answer."""
    containers = _containers()
    if containers is None:
        return None
    processes = {name: _docker("top", name, "-eo", "pid,comm") for name in containers}
    if None in processes.values():
        # Ein Container kann zwischen beiden Aufrufen geendet haben; sonst ist „belegt“ unbekannt.
        remaining = _containers()
        if remaining is None:
            return None
        containers = {name: labels for name, labels in containers.items() if processes[name] or name in remaining}
    return [
        LocalRunner(*_slot_and_id(name), kind, None if (seen := processes[name]) is None else _works(seen), runner_name)
        for name, (kind, runner_name) in containers.items()
    ]


def _slot_and_id(container: str) -> tuple[str, str]:
    """``auditcore-runner-<klasse>-<n>-<runner-id>`` (the supervisor's naming)."""
    slot, _, runner_id = container.removeprefix("auditcore-runner-").rpartition("-")
    return slot, runner_id


def _works(processes: str) -> bool:
    return any(line.split()[-1:] == ["Runner.Worker"] for line in processes.splitlines())


def local_counts(profile: Profile, runners: list[LocalRunner] | None) -> dict[str, dict[str, int | None]]:
    """``registriert`` and ``belegt`` per class; None stays unknown."""
    if runners is None:
        return {name: {"registriert": None, "belegt": None} for name in profile.classes}
    counts: dict[str, dict[str, int | None]] = {}
    for name in profile.classes:
        busy = [runner.busy for runner in runners if runner.runner_class == name]
        counts[name] = {"registriert": len(busy), "belegt": None if None in busy else busy.count(True)}
    return counts


@dataclass(frozen=True)
class BaseResult:
    attempted: float
    read: float = 0.0
    runners: tuple[RunnerInfo, ...] = ()


def search_path() -> Path:
    return state_dir() / "runner_suche.json"


def _load() -> dict[str, BaseResult]:
    try:
        raw = json.loads(search_path().read_text(encoding="utf-8"))
        return {
            base: BaseResult(
                float(entry["versucht_unix"]),
                float(entry["gelesen_unix"]),
                tuple(RunnerInfo(**{**runner, "labels": tuple(runner["labels"])}) for runner in entry["runner"]),
            )
            for base, entry in raw.items()
        }
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {}


def _save(results: dict[str, BaseResult]) -> None:
    raw = {
        base: {
            "versucht_unix": result.attempted,
            "gelesen_unix": result.read,
            "runner": [asdict(runner) for runner in result.runners],
        }
        for base, result in results.items()
    }
    with suppress(OSError):
        write_atomic(search_path(), json.dumps(raw) + "\n", mode=0o600)


def orphans(profile: Profile, runners: list[RunnerInfo], local: list[LocalRunner] | None) -> list[str]:
    """Own registrations that are offline although no container belongs to them any more."""
    if local is None:
        return []
    alive = {runner.name for runner in local if runner.name}
    # Ohne Namen am Container: Runner-IDs gelten nur je Repository, der Platz im Namen (…-<klasse>-<n>-<zeit>) dazu.
    unnamed = [(f"-{runner.slot}", runner.runner_id) for runner in local if not runner.name]
    limit = time.time() - ORPHAN_AFTER
    return sorted(
        runner.name
        for runner in runners
        if runner.name.startswith(profile.runner_prefix())
        and not runner.online
        and runner.name not in alive
        and not any(
            str(runner.runner_id) == number and runner.name.rsplit("-", 1)[0].endswith(slot) for slot, number in unnamed
        )
        # Der Name endet mit der Zeit der Registrierung.
        and (stamp := runner.name.rsplit("-", 1)[-1]).isdigit()
        and int(stamp) < limit
    )


def _round_seconds(profile: Profile) -> int:
    return min(MAX_ROUND_SECONDS, SECONDS_PER_BASE * len(profile.target.registration_bases))


def _due(profile: Profile, results: dict[str, BaseResult], local: list[LocalRunner] | None, now: float) -> list[str]:
    bases = profile.target.registration_bases
    round_seconds = _round_seconds(profile)
    known = {base: results.get(base, BaseResult(0.0)) for base in bases}

    def turn(base: str, moment: float) -> int:
        # Jede Basis hat ihren festen Zeitpunkt im Umlauf; auch nach einem Lauf über alle verteilt sich der nächste.
        return math.floor(moment / round_seconds - bases.index(base) / len(bases))

    due = [
        base
        for base, result in known.items()
        if turn(base, now) != turn(base, result.attempted)
        or (result.read < result.attempted and now - result.attempted >= RETRY_SECONDS)
    ]
    findings = [
        base
        for base, result in known.items()
        if base not in due
        and (
            any(not runner.name.startswith(profile.known_prefixes()) for runner in result.runners)
            or orphans(profile, list(result.runners), local)
        )
    ]
    return due + sorted(findings, key=lambda base: known[base].attempted)[:MAX_RECHECKS]


def search(client: Client, profile: Profile, local: list[LocalRunner] | None) -> tuple[list[RunnerInfo], bool]:
    """Registered runners as last seen, and whether every base was read recently enough to say "none"."""
    now = time.time()
    bases = profile.target.registration_bases
    results = _load()
    due = _due(profile, results, local, now)
    unread: dict[str, GitHubError] = {}

    def read(worker: Client, base: str) -> list[tuple[str, tuple[RunnerInfo, ...]]]:
        return [(base, tuple(_runners(worker, base, 20)))]

    if due:
        limited = replace(client, scan_seconds=SEARCH_SECONDS)
        found = dict(_queue_scan.collect_available(limited, tuple(due), read, unread))
        client.remaining = limited.remaining
        # Ein gelöschtes Repository hat keine Runner. Antwortet daneben keins, fehlt eher das Recht.
        gone = {base for base, error in unread.items() if found and str(error).endswith("HTTP 404")}
        for base in due:
            if base in unread and base not in gone:
                results[base] = replace(results.get(base, BaseResult(now)), attempted=now)
            else:
                results[base] = BaseResult(now, now, found.get(base, ()))
        results = {base: result for base, result in results.items() if base in bases}
        _save(results)
    runners = [runner for base in bases if base in results for runner in results[base].runners]
    complete = all(base in results and 0 <= now - results[base].read <= 3 * MAX_ROUND_SECONDS for base in bases)
    return runners, complete


def last_seen(profile: Profile) -> dict[str, tuple[RunnerInfo, ...]]:
    """Runners per base of this profile as :func:`search` last read them."""
    results = _load()
    return {base: results[base].runners for base in profile.target.registration_bases if base in results}


def forget(base: str, runner_id: int) -> None:
    """Drop a deleted registration so the next status does not report it again."""
    results = _load()
    if base in results:
        left = tuple(runner for runner in results[base].runners if runner.runner_id != runner_id)
        results[base] = replace(results[base], runners=left)
        _save(results)
