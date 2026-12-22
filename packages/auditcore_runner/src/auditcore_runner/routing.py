"""Registration target for runner slots in a repository pool (queue snapshot and placement).

Which repository a free JIT registration should wait at: a shared, short-lived
queue snapshot (polling scan or, while deliveries arrive, the webhook state of
:mod:`webhook`), plus the placements free slots report, so slots stay where
jobs wait and only the surplus moves.
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import time
from contextlib import suppress
from pathlib import Path
from typing import cast

from .github import FULL_SCAN_SECONDS, Client, GitHubError, QueuedJob, _count, queued_by_repo, queued_jobs
from .profile import Profile, Target, state_dir

MAX_WAIT_SECONDS = 900
Arrival = tuple[float, str, str]  # creation, repository, class


def _arrivals(jobs: list[QueuedJob]) -> list[Arrival]:
    return [(job.created, job.repo, job.runner_class) for job in jobs if job.created is not None]


def registration_base(client: Client, profile: Profile, runner_class: str, slot: str) -> str:
    """Prioritize old jobs, then queue length; spread idle slots deterministically."""
    target = profile.target
    if target.scope == "org":
        return target.api_base
    repos = target.registration_repos
    if len(repos) < 2:
        return target.api_base
    jobs = queued_jobs(client, profile)
    return _registration_base(target, _count(jobs, profile), runner_class, slot, arrivals=_arrivals(jobs))


def cached_registration_base(
    client: Client, profile: Profile, runner_class: str, slot: str, current: str | None = None
) -> str:
    """Share a short-lived queue snapshot across slots to keep GitHub API use bounded.

    ``current`` is the base a free registration already uses; without waiting
    jobs it is kept instead of moving the runner to its spread position.
    """
    target = profile.target
    if target.scope == "org" or len(target.registration_repos) < 2:
        return target.api_base
    arrivals: list[Arrival] = []
    counts = cached_queued_by_repo(client, profile, arrivals)

    def choose() -> str:
        placements = _free_placements(profile, runner_class)
        if current is not None:
            placements[slot] = current
        chosen = _registration_base(target, counts, runner_class, slot, current, placements, arrivals)
        _record_placement(profile, runner_class, slot, chosen)
        return chosen

    # Nur die lokale Platzvergabe serialisieren, keine Netzaufrufe unter dieser Sperre.
    try:
        import fcntl

        with _cache_path(profile).with_suffix(".vergabe").open("a") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            return choose()
    except (ImportError, OSError):
        return choose()


# Freie Plätze melden sich bei jeder Prüfung (alle ~20 s); ältere Einträge gelten als belegt oder weg.
# Belegte Plätze löschen ihren Eintrag selbst (``ziel --belegt``), die Frist fängt Abstürze ab.
PLACEMENT_FRESH = 25
SLOT_NAME = re.compile(r"[0-9A-Za-z_-][0-9A-Za-z._-]{0,99}")


def _placement_dir(profile: Profile) -> Path:
    return _cache_path(profile).with_suffix(".plaetze")


def _free_placements(profile: Profile, runner_class: str) -> dict[str, str]:
    """Slot → base of the free registrations of this class on this machine (recent ``ziel`` calls)."""
    result: dict[str, str] = {}
    directory = _placement_dir(profile) / runner_class
    try:
        entries = list(directory.iterdir())
    except OSError:
        return result
    for entry in entries:
        # Temporärdateien von write_atomic (``.<slot>.…``) sind keine Plätze.
        if not SLOT_NAME.fullmatch(entry.name):
            continue
        try:
            if time.time() - entry.stat().st_mtime > PLACEMENT_FRESH:
                continue
            base = entry.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if base.startswith("repos/"):
            result[entry.name] = base
    return result


def _record_placement(profile: Profile, runner_class: str, slot: str, base: str) -> None:
    from .profile_io import write_atomic

    if not SLOT_NAME.fullmatch(slot) or not SLOT_NAME.fullmatch(runner_class):
        return
    directory = _placement_dir(profile) / runner_class
    with suppress(OSError):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_atomic(directory / slot, base + "\n", mode=0o600)


def clear_placement(profile: Profile, runner_class: str, slot: str) -> None:
    """The slot is busy (or its registration is gone): it no longer covers demand anywhere."""
    if SLOT_NAME.fullmatch(slot) and SLOT_NAME.fullmatch(runner_class):
        with suppress(OSError):
            (_placement_dir(profile) / runner_class / slot).unlink(missing_ok=True)


def cached_queued_by_repo(
    client: Client, profile: Profile, arrivals: list[Arrival] | None = None
) -> dict[str, dict[str, int]]:
    """One queue snapshot for registration and capacity reporting.

    While ``workflow_job`` webhooks arrive (:mod:`webhook`), their state is the
    answer and the polling scan only runs every ``abgleich_s`` to correct it.
    Without recent deliveries the scan result is used as before.
    """
    from . import webhook

    settings = webhook.load_settings()
    hooked = webhook.active(webhook.load_state(), settings)
    ttl = settings.scan_seconds if hooked else max(15, 10 * len(profile.target.queue_repos))
    if not hooked:
        return _cached_scan(client, profile, ttl, arrivals)
    # Der Abgleich ist nur Korrektur: Scheitert er, gilt der Webhook-Zustand weiter,
    # und der nächste Versuch folgt frühestens nach RECONCILE_BACKOFF Sekunden.
    failed = _cache_path(profile).with_suffix(".fehler")
    if _older_than(failed, RECONCILE_BACKOFF):
        try:
            _cached_scan(client, profile, ttl)
        except GitHubError:
            with suppress(OSError):
                failed.touch(mode=0o600)
    state = webhook.load_state()
    if arrivals is not None and state is not None:
        arrivals.extend((job.since, job.repo, job.runner_class) for job in state.jobs.values())
    return webhook.counts(state, profile) if state is not None else {repo: {} for repo in profile.target.queue_repos}


def _check_jobs(client: Client, scanned: set[int], started: float) -> tuple[set[int], set[int]]:
    """Ask GitHub about webhook jobs the scan misses: (no longer waiting, still waiting).

    A lost ``completed`` delivery would otherwise keep attracting free runners
    until enough scans missed the job. Without a clear answer the job stays and
    the usual miss counter decides. Runs under the scan lock, so it stops at the
    first failure other than 404 and after :data:`JOB_CHECK_SECONDS`.
    """
    from . import webhook

    gone: set[int] = set()
    waiting: set[int] = set()
    state = webhook.load_state()
    if state is None:
        return gone, waiting
    cutoff = started - webhook.GRACE_SECONDS
    suspects = [(i, job) for i, job in state.jobs.items() if i not in scanned and job.received < cutoff]
    deadline = time.monotonic() + JOB_CHECK_SECONDS
    for job_id, job in sorted(suspects, key=lambda item: item[1].since)[:MAX_JOB_CHECKS]:
        if time.monotonic() >= deadline:
            break
        try:
            answer = client.get(f"repos/{job.repo}/actions/jobs/{job_id}")
        except (GitHubError, OSError, ValueError) as error:
            if "HTTP 404" in str(error):
                continue
            break
        status = answer.get("status") if isinstance(answer, dict) else None
        if status in ("in_progress", "completed"):
            gone.add(job_id)
        elif status == "queued":
            waiting.add(job_id)
    return gone, waiting


def _reconcile_webhook(client: Client, jobs: list[QueuedJob], started: float) -> None:
    """Correct the webhook state with a fresh scan (only if a receiver ever wrote one)."""
    from . import webhook

    if webhook.load_state() is None:
        return
    scanned = {
        job.job_id: webhook.Job(job.repo, job.runner_class, job.created or started, started)
        for job in jobs
        if job.job_id
    }
    gone, waiting = _check_jobs(client, set(scanned), started)
    with webhook.locked_state() as state:
        webhook.reconcile(state, scanned, started, gone=gone, waiting=waiting)


RECONCILE_BACKOFF = 300
# Einzelabfragen je Abgleich; für den Rest gilt die Zählung der Durchläufe.
MAX_JOB_CHECKS = 50
JOB_CHECK_SECONDS = 20.0


def _cache_path(profile: Profile) -> Path:
    from .profile_io import content_hash

    return state_dir() / "routing" / f"{content_hash(profile)}.json"


def _cached_arrivals(path: Path) -> list[Arrival]:
    """Only trust timestamps for this exact scan. Older installations write counts alone."""
    try:
        stamp, rows = json.loads(path.with_suffix(".zeiten").read_text(encoding="utf-8"))
        if stamp == path.stat().st_mtime_ns:
            return [
                (t, r, c)
                for t, r, c in rows
                if isinstance(t, (int, float)) and math.isfinite(t) and isinstance(r, str) and isinstance(c, str)
            ]
    except (OSError, ValueError, TypeError, OverflowError):
        pass
    return []


def _cached_scan(
    client: Client, profile: Profile, ttl_seconds: int, arrivals: list[Arrival] | None = None
) -> dict[str, dict[str, int]]:
    target = profile.target
    cache_path = _cache_path(profile)
    directory = cache_path.parent
    lock_path = cache_path.with_suffix(".lock")
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with lock_path.open("a", encoding="utf-8") as lock_file:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            counts = _read_queue_cache(cache_path, ttl_seconds)
            if counts is not None and (
                set(counts) != set(target.queue_repos)
                or any(
                    not isinstance(count, int) or count < 0 for values in counts.values() for count in values.values()
                )
            ):
                counts = None
            if counts is None:
                full_marker = cache_path.with_suffix(".voll")
                full = _older_than(full_marker, FULL_SCAN_SECONDS)
                started = time.time()
                jobs = queued_jobs(client, profile, full=full)
                counts = _count(jobs, profile)
                # Ein Fehler beim Abgleich darf weder das Scan-Ergebnis verwerfen noch
                # (über das äußere except) einen zweiten, ungecachten Scan auslösen.
                try:
                    _reconcile_webhook(client, jobs, started)
                except (OSError, ValueError) as error:
                    print(f"Webhook-Abgleich fehlgeschlagen: {type(error).__name__}", file=sys.stderr)
                if full:
                    full_marker.touch(mode=0o600)
                temporary = cache_path.with_suffix(f".{os.getpid()}.tmp")
                temporary.write_text(json.dumps(counts, sort_keys=True), encoding="utf-8")
                temporary.chmod(0o600)
                temporary.replace(cache_path)
                from .profile_io import write_atomic

                with suppress(OSError):
                    metadata = (cache_path.stat().st_mtime_ns, _arrivals(jobs))
                    write_atomic(cache_path.with_suffix(".zeiten"), json.dumps(metadata), mode=0o600)
            if arrivals is not None:
                arrivals.extend(_cached_arrivals(cache_path))
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
    except (ImportError, OSError):
        counts = queued_by_repo(client, profile)
    return counts


def _older_than(path: Path, seconds: int) -> bool:
    try:
        return time.time() - path.stat().st_mtime > seconds
    except OSError:
        return True


def _read_queue_cache(path: Path, ttl_seconds: int) -> dict[str, dict[str, int]] | None:
    try:
        if time.time() - path.stat().st_mtime > ttl_seconds:
            return None
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(raw, dict) or any(not isinstance(value, dict) for value in raw.values()):
        return None
    return cast(dict[str, dict[str, int]], raw)


def _slot_number(slot: str, runner_class: str) -> int | None:
    """Instance number of ``<klasse>-<n>`` slots (the supervisor's naming)."""
    suffix = slot.removeprefix(f"{runner_class}-")
    return int(suffix) if suffix != slot and suffix.isdigit() and int(suffix) > 0 else None


def _registration_base(
    target: Target,
    counts: dict[str, dict[str, int]],
    runner_class: str,
    slot: str,
    current: str | None = None,
    placements: dict[str, str] | None = None,
    arrivals: list[Arrival] | None = None,
) -> str:
    """Choose where one free registration of ``slot`` should wait.

    ``placements`` (slot → base of the free registrations of this class, incl.
    this one) lets slots that already wait where jobs wait stay there; only the
    surplus moves, so two slots never swap repositories.
    """
    repos = target.registration_repos
    waiting = {repo: counts.get(repo, {}).get(runner_class, 0) for repo in repos}
    held = current is not None and current in target.registration_bases
    if not any(waiting.values()):
        # Ohne wartenden Job bleibt eine freie Registrierung, wo sie ist (kein Hin und Her).
        if held and current is not None:
            return current
        offset = sum(map(ord, slot)) % len(repos)
        return f"repos/{repos[offset]}"
    free = dict(placements or {})
    if held and current is not None:
        free[slot] = current
    stay, remaining, movers = _keep_where_demanded(waiting, free)
    if slot in stay:
        return free[slot]
    if not any(remaining.values()):
        # Jeder wartende Job hat schon einen freien Platz: nicht umziehen.
        return current if held and current is not None else f"repos/{_busiest(waiting, slot)}"
    priority = _overdue(arrivals or [], runner_class, waiting, remaining)
    number = _slot_number(slot, runner_class)
    if priority or number is not None or slot in movers:
        # Je verbleibendem Job ein Platz, nach Länge der Warteschlange geordnet; überzählige
        # Plätze reihum dieselbe Liste. Mehrere Staus teilen sich die Plätze anteilig.
        rest = remaining.copy()
        for repo in priority:
            rest[repo] -= 1
        demand = priority + [repo for repo in sorted(repos, key=lambda r: (-rest[r], r)) for _ in range(rest[repo])]
        index = movers.index(slot) if slot in movers else (0 if priority else (number or 1) - 1)
        if slot in movers and index >= len(demand) and held and current is not None:
            # Die übrige Nachfrage decken schon vorrangige Wechsler: bleiben statt nachlaufen.
            return current
        return f"repos/{demand[index % len(demand)]}"
    return f"repos/{_busiest(remaining, slot)}"


def _overdue(
    arrivals: list[Arrival], runner_class: str, waiting: dict[str, int], remaining: dict[str, int]
) -> list[str]:
    """Free slots cover the oldest jobs at their current repo. Order uncovered old jobs by age."""
    seen = dict.fromkeys(waiting, 0)
    cutoff = time.time() - MAX_WAIT_SECONDS
    overdue = []
    for created, repo, kind in sorted(arrivals):
        if kind != runner_class or not waiting.get(repo) or not 0 < created <= cutoff:
            continue
        seen[repo] += 1
        if waiting[repo] - remaining[repo] < seen[repo] <= waiting[repo]:
            overdue.append(repo)
    return overdue


def _keep_where_demanded(waiting: dict[str, int], free: dict[str, str]) -> tuple[set[str], dict[str, int], list[str]]:
    """Slots that stay (at most one per waiting job and repo), demand left, slots that move."""
    stay: set[str] = set()
    remaining = dict(waiting)
    for other in sorted(free, key=lambda name: (_slot_sort(name), name)):
        repo = free[other].removeprefix("repos/")
        if remaining.get(repo, 0) > 0:
            remaining[repo] -= 1
            stay.add(other)
    movers = sorted((name for name in free if name not in stay), key=lambda name: (_slot_sort(name), name))
    return stay, remaining, movers


def _slot_sort(slot: str) -> int:
    suffix = slot.rsplit("-", 1)[-1]
    return int(suffix) if suffix.isdigit() else 0


def _busiest(waiting: dict[str, int], slot: str) -> str:
    busiest = max(waiting.values(), default=0)
    candidates = [repo for repo, count in waiting.items() if count == busiest]
    return candidates[sum(map(ord, slot)) % len(candidates)]
