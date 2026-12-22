"""Registration target for runner slots in a repository pool (queue snapshot and placement).

Which repository a free JIT registration should wait at: a shared, short-lived
queue snapshot (polling scan or, while deliveries arrive, the webhook state of
:mod:`webhook`), plus the placements free slots report, so slots stay where
jobs wait and only the surplus moves.
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections.abc import Collection
from contextlib import suppress
from pathlib import Path

from . import _queue_refresh, _queue_scan
from ._routing_cache import ScanBusy, cached_arrivals, during_scan, mark, older_than, queue_key, refresh_lock, snapshot
from .github import FULL_SCAN_SECONDS, Client, GitHubError, QueuedJob, _count, queued_by_repo, queued_jobs
from .profile import Profile, Target, state_dir

MAX_WAIT_SECONDS = 900
START_GRACE = 60  # so lange darf ein gestarteter Abgleich bis zur Abfragesperre brauchen
Arrival = tuple[float, str, str]  # creation, repository, class
_ScanBusy = ScanBusy  # bisheriger Name für Aufrufer außerhalb des Pakets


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
    counts = cached_queued_by_repo(client, profile, arrivals, runner_class)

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
    client: Client, profile: Profile, arrivals: list[Arrival] | None = None, runner_class: str | None = None
) -> dict[str, dict[str, int]]:
    """The queue for a slot; starts or runs the polling scan when it is due.

    While ``workflow_job`` webhooks arrive (:mod:`webhook`), their state is the
    answer; the polling scan only corrects it and runs in its own process, so
    no slot waits for it. Without recent deliveries the slot scans itself. If
    that stays unfinished, waiting jobs of ``runner_class`` it found still count.
    """
    path = _cache_path(profile)
    if _hooked():
        started = path.with_suffix(".start")
        if refresh_due(profile) and older_than(started, START_GRACE):
            mark(started)
            _queue_refresh.start(profile)
        return known_queue(profile, arrivals)
    ttl = _scan_interval(profile)
    try:
        return _cached_scan(client, profile, ttl, arrivals)
    except GitHubError:
        with suppress(ScanBusy):
            return during_scan(path, profile.target, ttl, arrivals)
        partial = _queue_scan.load_partial(path, profile.target.queue_repos, ttl + 300)
        jobs = [job for result in partial.values() for job in result.jobs]
        if not any(job.runner_class == runner_class for job in jobs):
            raise
        if arrivals is not None:
            arrivals.extend(_arrivals(jobs))
        return _count(jobs, profile)


def known_queue(profile: Profile, arrivals: list[Arrival] | None = None) -> dict[str, dict[str, int]]:
    """What is known without asking GitHub or starting a scan; raises if nothing is."""
    from . import webhook

    state = webhook.load_state()
    # Noch nie abgeglichen und nichts gemeldet: Die Schlange ist unbekannt, nicht leer.
    if state is None or not _hooked() or not (state.jobs or state.reconciled):
        return during_scan(_cache_path(profile), profile.target, _scan_interval(profile), arrivals)
    if arrivals is not None:
        arrivals.extend((job.since, job.repo, job.runner_class) for job in state.jobs.values())
    return webhook.counts(state, profile)


def refresh_due(profile: Profile) -> bool:
    path = _cache_path(profile)
    return snapshot(path, profile.target, _scan_interval(profile)) is None and _may_scan(path)


def _may_scan(path: Path) -> bool:
    return time.time() >= _queue_scan.load_note(path).next_attempt(_hooked())


def _hooked() -> bool:
    from . import webhook

    return webhook.active(webhook.load_state(), webhook.load_settings())


def _scan_interval(profile: Profile) -> int:
    """Seconds a scan result lasts; jobs the webhook missed are a reason to look more often."""
    from . import webhook

    settings, state = webhook.load_settings(), webhook.load_state()
    short = max(15, 10 * len(profile.target.queue_repos))
    if state is None or not webhook.active(state, settings):
        return short
    return min(short, settings.scan_seconds) if state.missed else settings.scan_seconds


def refresh_queue(client: Client, profile: Profile) -> None:
    """One reconciliation, unless another one runs or has just finished."""
    with suppress(ScanBusy):
        _cached_scan(client, profile, _scan_interval(profile))


def _reconcile_webhook(
    client: Client, jobs: list[QueuedJob], started: float, unread: Collection[str] = (), complete: bool = True
) -> None:
    """Correct the webhook state with a fresh scan (only if a receiver ever wrote one)."""
    from . import webhook
    from .job_checks import check_jobs

    if webhook.load_state() is None:
        return
    scanned = {
        job.job_id: webhook.Job(job.repo, job.runner_class, job.created or started, started)
        for job in jobs
        if job.job_id
    }
    gone, waiting = check_jobs(client, set(scanned), started, unread)
    with webhook.locked_state() as state:
        webhook.reconcile(state, scanned, started, gone=gone, waiting=waiting, unread=unread, complete=complete)


def _cache_path(profile: Profile) -> Path:
    return state_dir() / "routing" / f"{queue_key(profile)}.json"


def _during_wait(path: Path, target: Target, ttl: int, arrivals: list[Arrival] | None) -> dict[str, dict[str, int]]:
    """The waiting time after an unfinished scan applies to every caller."""
    try:
        return during_scan(path, target, ttl, arrivals)
    except ScanBusy:
        raise GitHubError(_queue_scan.load_note(path).reason) from None


def _scan(client: Client, profile: Profile, cache_path: Path, ttl: int) -> dict[str, dict[str, int]]:
    """Scan under the refresh lock; continues an unfinished one, only a complete one becomes the snapshot."""
    from .profile_io import write_atomic

    repos = profile.target.queue_repos
    results = _queue_scan.load_partial(cache_path, repos, ttl)
    pending = tuple(repo for repo in repos if repo not in results)
    full_marker = cache_path.with_suffix(".voll")
    full = older_than(full_marker, FULL_SCAN_SECONDS)
    started = time.time()
    unread: dict[str, GitHubError] = {}
    jobs = queued_jobs(client, profile, full=full, unread=unread, repos=pending)
    missing = [repo for repo, error in unread.items() if _queue_scan.is_missing(error)]
    if len(missing) == len(repos):
        missing = []  # Gar nichts sichtbar: Dann fehlt das Recht, nicht jedes einzelne Repository.
    failed = {repo: error for repo, error in unread.items() if repo not in missing}
    missing = _queue_scan.all_missing(cache_path, missing, pending)
    progress = len(failed) < len(pending)
    # Ein Fehler beim Abgleich darf weder das Scan-Ergebnis verwerfen noch
    # (über das äußere except) einen zweiten, ungecachten Scan auslösen.
    try:
        if progress:
            _reconcile_webhook(client, jobs, started, {*failed, *results}, not failed)
    except (OSError, ValueError) as error:
        print(f"Webhook-Abgleich fehlgeschlagen: {type(error).__name__}", file=sys.stderr)
    for repo in pending:
        if repo not in failed:
            results[repo] = _queue_scan.RepoResult(started, [job for job in jobs if job.repo == repo])
    if failed:
        reason = max(failed.values(), key=lambda error: (error.retry_after, str(error) != _queue_scan.TIME_LIMIT))
        message = f"Warteschlange unvollständig, {len(failed)} von {len(repos)} Repos nicht gelesen: {reason}"
        _queue_scan.save_partial(cache_path, results)
        _queue_scan.note_unfinished(cache_path, reason, message, missing, progress=progress)
        raise GitHubError(message)
    if full:
        full_marker.touch(mode=0o600)
    jobs = [job for result in results.values() for job in result.jobs]
    counts = _count(jobs, profile)
    write_atomic(cache_path, json.dumps(counts, sort_keys=True), mode=0o600)
    with suppress(OSError):
        metadata = (cache_path.stat().st_mtime_ns, _arrivals(jobs))
        write_atomic(cache_path.with_suffix(".zeiten"), json.dumps(metadata), mode=0o600)
    _queue_scan.note_complete(cache_path, missing)
    return counts


def _cached_scan(
    client: Client, profile: Profile, ttl_seconds: int, arrivals: list[Arrival] | None = None
) -> dict[str, dict[str, int]]:
    target = profile.target
    cache_path = _cache_path(profile)
    directory = cache_path.parent
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with refresh_lock(profile, cache_path) as busy:
            if busy is not None:
                return during_scan(busy, target, ttl_seconds, arrivals)
            counts = snapshot(cache_path, target, ttl_seconds)
            if counts is None:
                if not _may_scan(cache_path):
                    return _during_wait(cache_path, target, ttl_seconds, arrivals)
                counts = _scan(client, profile, cache_path, ttl_seconds)
            if arrivals is not None:
                arrivals.extend(cached_arrivals(cache_path))
    except (ImportError, OSError):
        counts = queued_by_repo(client, profile)
    return counts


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
