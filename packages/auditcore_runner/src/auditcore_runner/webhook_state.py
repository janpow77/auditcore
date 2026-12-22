"""Waiting jobs from ``workflow_job`` deliveries: state file, events and reconciliation.

Contract ``auditcore-runner/webhook/1`` in
``~/.local/state/auditcore-runner/webhook/zustand.json``. Written by the
receiver (:mod:`webhook_server`) under a file lock and corrected by the polling
scan (:func:`reconcile`, called from :mod:`routing`). Re-exported by
:mod:`webhook`.
"""

from __future__ import annotations

import fcntl
import json
import threading
import time
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING

from .profile import Profile, state_dir
from .profile_io import write_atomic

if TYPE_CHECKING:
    from .webhook import Settings

SCHEMA = "auditcore-runner/webhook/1"
# GitHub bricht Jobs, die 24 Stunden warten, ab. Ältere „queued“-Meldungen sind
# damit gegenstandslos; Zustellungs-IDs und Erledigt-Marken reichen etwas länger.
JOB_MAX_AGE = 24 * 3600
KEEP_SECONDS = JOB_MAX_AGE + 3600
# Zustellungen ohne Wirkung (fremde Repos, gehostete Runner) genügen eine Stunde.
IGNORED_KEEP_SECONDS = 3600
MAX_DELIVERIES = 20000
# Karenz für den Abgleich: Die REST-API zeigt einen gerade gemeldeten Job oft erst
# Sekunden später; Uhren von GitHub und Rechner weichen leicht ab.
GRACE_SECONDS = 120
# So viele Abgleiche ohne Treffer, bis ein per Webhook gemeldeter Job als Phantom gilt.
MISSES_TO_DROP = 2


def state_path() -> Path:
    return state_dir() / "webhook" / "zustand.json"


@dataclass(frozen=True)
class Job:
    """A waiting job; ``since`` = creation (expiry), ``received`` = when this machine learned of it."""

    repo: str
    runner_class: str
    since: float
    received: float = 0.0
    misses: int = 0

    def __post_init__(self) -> None:
        # Ohne Eingangszeit (ältere Zustände, Aufrufer ohne Angabe) gilt die Erstellung.
        if not self.received:
            object.__setattr__(self, "received", self.since)


@dataclass
class State:
    last_event: float = 0.0
    reconciled: float = 0.0
    corrections: int = 0
    missed: int = 0
    jobs: dict[int, Job] = field(default_factory=dict)
    done: dict[int, float] = field(default_factory=dict)
    # Zustellungs-ID (bzw. ``job:<id>:<aktion>``) → Ablaufzeit
    deliveries: dict[str, float] = field(default_factory=dict)


def state_to_json(state: State) -> dict[str, object]:
    return {
        "schema": SCHEMA,
        "letztes_ereignis_unix": state.last_event,
        "abgleich_unix": state.reconciled,
        "korrekturen_letzter_abgleich": state.corrections,
        "verpasst_letzter_abgleich": state.missed,
        "jobs": {
            str(job_id): {
                "repo": job.repo,
                "klasse": job.runner_class,
                "seit_unix": job.since,
                "empfangen_unix": job.received,
                "fehlt_im_abgleich": job.misses,
            }
            for job_id, job in sorted(state.jobs.items())
        },
        "erledigt": {str(job_id): stamp for job_id, stamp in sorted(state.done.items())},
        "zustellungen_bis": dict(sorted(state.deliveries.items())),
    }


def _float(value: object) -> float:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else 0.0


def _int(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def _stamps(raw: object) -> dict[str, float]:
    return {str(k): _float(v) for k, v in raw.items()} if isinstance(raw, dict) else {}


def _job(entry: object) -> Job | None:
    if not isinstance(entry, dict):
        return None
    repo, runner_class = entry.get("repo"), entry.get("klasse")
    if not isinstance(repo, str) or not isinstance(runner_class, str):
        return None
    since = _float(entry.get("seit_unix"))
    return Job(
        repo, runner_class, since, _float(entry.get("empfangen_unix")) or since, _int(entry.get("fehlt_im_abgleich"))
    )


def state_from_json(raw: object) -> State:
    """Parse the state file; anything unreadable yields an empty state (= no webhook data)."""
    if not isinstance(raw, dict) or raw.get("schema") != SCHEMA:
        return State()
    jobs: dict[int, Job] = {}
    entries = raw.get("jobs")
    for key, entry in entries.items() if isinstance(entries, dict) else ():
        job = _job(entry)
        if str(key).isdigit() and job is not None:
            jobs[int(key)] = job
    return State(
        last_event=_float(raw.get("letztes_ereignis_unix")),
        reconciled=_float(raw.get("abgleich_unix")),
        corrections=_int(raw.get("korrekturen_letzter_abgleich")),
        missed=_int(raw.get("verpasst_letzter_abgleich")),
        jobs=jobs,
        done={int(k): v for k, v in _stamps(raw.get("erledigt")).items() if k.isdigit()},
        deliveries=_stamps(raw.get("zustellungen_bis")),
    )


def load_state(path: Path | None = None) -> State | None:
    """None if no receiver ever wrote a state (webhook not set up)."""
    try:
        return state_from_json(json.loads((path or state_path()).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


_THREAD_LOCK = threading.Lock()


@contextmanager
def locked_state(path: Path | None = None) -> Iterator[State]:
    """Read-modify-write under a file lock (receiver threads and routing scans)."""
    target = path or state_path()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _THREAD_LOCK, target.with_suffix(".lock").open("a", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            state = load_state(target) or State()
            yield state
            write_atomic(target, json.dumps(state_to_json(state), sort_keys=True) + "\n", mode=0o600)
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def prune(state: State, now: float) -> None:
    """Forget expired jobs, completion marks and delivery IDs (drift limit without a scan)."""
    state.jobs = {k: v for k, v in state.jobs.items() if now - v.since <= JOB_MAX_AGE}
    state.done = {k: v for k, v in state.done.items() if now - v <= KEEP_SECONDS}
    state.deliveries = {k: v for k, v in state.deliveries.items() if v > now}
    if len(state.deliveries) > MAX_DELIVERIES:
        # Obergrenze gegen eine Flut gültig signierter Zustellungen: die zuerst ablaufenden fallen weg.
        newest = sorted(state.deliveries.items(), key=lambda item: item[1])[-MAX_DELIVERIES:]
        state.deliveries = dict(newest)


def _created(job: dict[str, object]) -> float | None:
    from .github import _created_at

    return _created_at(job)


def _repo_name(profile: Profile, payload: dict[str, object]) -> str | None:
    """The profile's spelling of the event's repository, or None if not watched."""
    repository = payload.get("repository")
    name = repository.get("full_name") if isinstance(repository, dict) else None
    if not isinstance(name, str):
        return None
    known = {repo.lower(): repo for repo in profile.target.queue_repos}
    return known.get(name.lower())


def _foreign_installation(profile: Profile, payload: dict[str, object]) -> bool:
    installation = payload.get("installation")
    found = installation.get("id") if isinstance(installation, dict) else None
    return profile.auth.kind == "app" and isinstance(found, int) and found != profile.auth.installation_id


def apply_event(
    state: State, profile: Profile, event: str, delivery: str, payload: object, now: float | None = None
) -> str:
    """Update the state with one verified delivery; returns what happened.

    ``neu``: a job of a profile class waits (supervisors should look now),
    ``erledigt``: a known job left the queue, ``doppelt``: delivery (or the same
    job action) already seen, ``ignoriert``: anything else (other event, repo,
    label set or installation).
    """
    current = time.time() if now is None else now
    prune(state, current)
    if delivery in state.deliveries:
        return "doppelt"
    outcome = _apply(state, profile, event, payload, current)
    keep = IGNORED_KEEP_SECONDS if outcome == "ignoriert" else KEEP_SECONDS
    state.deliveries[delivery] = current + keep
    return outcome


def _apply(state: State, profile: Profile, event: str, payload: object, now: float) -> str:
    if event != "workflow_job" or not isinstance(payload, dict) or _foreign_installation(profile, payload):
        return "ignoriert"
    job, action = payload.get("workflow_job"), payload.get("action")
    if not isinstance(job, dict) or not isinstance(job.get("id"), int) or not isinstance(action, str):
        return "ignoriert"
    # Jede echte Zustellung zeigt, dass der Webhook ankommt – auch für Jobs gehosteter Runner.
    state.last_event = now
    repo = _repo_name(profile, payload)
    if repo is None:
        return "ignoriert"
    job_id = int(job["id"])
    # Dieselbe Aktion desselben Jobs unter neuer Zustellungs-ID zählt nur einmal.
    action_key = f"job:{job_id}:{action}"
    if action_key in state.deliveries:
        return "doppelt"
    state.deliveries[action_key] = now + KEEP_SECONDS
    if action == "queued":
        return _queued(state, profile, repo, job, job_id, now)
    known = state.jobs.pop(job_id, None)
    if action in ("in_progress", "completed"):
        state.done[job_id] = now
    elif action == "waiting":
        # Nach der Umgebungsfreigabe kommt dieser Job erneut als „queued“.
        state.deliveries.pop(f"job:{job_id}:queued", None)
    return "erledigt" if known else "ignoriert"


def _queued(state: State, profile: Profile, repo: str, job: dict[str, object], job_id: int, now: float) -> str:
    from .github import _label_names, class_of

    runner_class = class_of(_label_names(job), profile)
    created = _created(job)
    # Eine verspätete „queued“-Meldung nach „in_progress“/„completed“ zählt nicht.
    if runner_class is None or job_id in state.done or job_id in state.jobs:
        return "ignoriert"
    if created is not None and now - created > JOB_MAX_AGE:
        return "ignoriert"
    state.jobs[job_id] = Job(repo, runner_class, created if created is not None else now, now)
    return "neu"


def counts(state: State, profile: Profile) -> dict[str, dict[str, int]]:
    """Waiting jobs by repository and class, same shape as :func:`github.queued_by_repo`."""
    result: dict[str, dict[str, int]] = {repo: {} for repo in profile.target.queue_repos}
    for job in state.jobs.values():
        if job.repo in result and job.runner_class in profile.classes:
            result[job.repo][job.runner_class] = result[job.repo].get(job.runner_class, 0) + 1
    return result


def active(state: State | None, settings: Settings, now: float | None = None) -> bool:
    """Webhook data is used while deliveries arrive.

    Fand der letzte Abgleich Jobs, die der Webhook nicht kannte (``missed``), verkürzt
    das nur den Abstand zum nächsten Abgleich (:func:`routing._scan_interval`).
    """
    if state is None or state.last_event <= 0:
        return False
    return (time.time() if now is None else now) - state.last_event <= settings.fresh_seconds


def _delivered(state: State, job_id: int) -> bool:
    """Reported as queued before; if it is gone by now, that is no lost delivery."""
    return f"job:{job_id}:queued" in state.deliveries


def reconcile(
    state: State,
    scanned: dict[int, Job],
    scan_started: float,
    now: float | None = None,
    gone: Collection[int] = (),
    waiting: Collection[int] = (),
    unread: Collection[str] = (),
    complete: bool = True,
) -> int:
    """Correct the jobs with a polling scan; returns the number of corrections.

    Scanned jobs the state lacks are added (``missed`` counts those the webhook
    should have reported: created before the scan minus the grace period and
    never delivered). A
    webhook job the scan does not show stays while it arrived after
    ``scan_started - GRACE_SECONDS`` (the API lags) and is dropped as a phantom
    only after :data:`MISSES_TO_DROP` scans without it, or at once if GitHub
    confirmed that it no longer waits (``gone``). Jobs GitHub confirmed as
    ``waiting`` stay although the run lists omit them. The scan says nothing
    about ``unread`` repositories: their jobs stay as they are. Only a
    ``complete`` pass counts as reconciliation and resets ``missed``.
    """
    current = time.time() if now is None else now
    prune(state, current)
    cutoff = scan_started - GRACE_SECONDS
    # Was während des Scans erledigt wurde, ist neuer als das Scan-Ergebnis.
    recent_done = {job_id for job_id, stamp in state.done.items() if stamp >= scan_started}
    jobs: dict[int, Job] = {}
    added = missed = removed = 0
    for job_id, job in scanned.items():
        if job_id in recent_done:
            continue
        known = state.jobs.get(job_id)
        if known is not None:
            jobs[job_id] = replace(known, misses=0)
            continue
        jobs[job_id] = job
        added += 1
        missed += job.since < cutoff and not _delivered(state, job_id)
    for job_id, job in state.jobs.items():
        if job_id in jobs:
            continue
        if job.received >= cutoff or job.repo in unread:
            jobs[job_id] = job
        elif job_id in waiting:
            jobs[job_id] = replace(job, misses=0)
        elif job_id not in gone and job.misses + 1 < MISSES_TO_DROP:
            jobs[job_id] = replace(job, misses=job.misses + 1)
        else:
            state.done[job_id] = current
            removed += 1
    state.jobs = jobs
    state.corrections = added + removed
    state.missed = missed if complete else max(state.missed, missed)
    if complete:
        state.reconciled = current
    return added + removed
