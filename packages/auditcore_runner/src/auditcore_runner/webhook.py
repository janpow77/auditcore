"""Demand per repository and class from GitHub ``workflow_job`` webhooks.

The receiver (:mod:`webhook_server`) verifies ``X-Hub-Signature-256`` with a
secret file (0600, ``~/.config/auditcore-runner/webhook-secret``, never in the
profile), drops replays by ``X-GitHub-Delivery`` and keeps the waiting jobs of
the profile's classes in ``~/.local/state/auditcore-runner/webhook/zustand.json``
(contract ``auditcore-runner/webhook/1``).

Routing (:func:`github.cached_queued_by_repo`) prefers this state while events
arrive; the polling scan then runs rarely (``abgleich_s``, default 15 min) and
corrects the state. Without recent events everything works as before.

Optional settings in ``~/.config/auditcore-runner/webhook.json`` (no secrets)::

    {"adresse": "127.0.0.1", "port": 8471, "pfad": "/github/webhook",
     "abgleich_s": 900, "frisch_s": 21600}
"""

from __future__ import annotations

import fcntl
import hashlib
import hmac
import json
import re
import secrets
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .profile import Profile, config_dir, state_dir
from .profile_io import write_atomic

SCHEMA = "auditcore-runner/webhook/1"
DEFAULT_PORT = 8471
DEFAULT_PATH = "/github/webhook"
# GitHub bricht Jobs, die 24 Stunden warten, ab. Ältere „queued“-Meldungen sind
# damit gegenstandslos; Zustellungs-IDs und Erledigt-Marken reichen etwas länger.
JOB_MAX_AGE = 24 * 3600
KEEP_SECONDS = JOB_MAX_AGE + 3600
DELIVERY_ID = re.compile(r"^[0-9A-Za-z-]{1,100}$")


class WebhookError(RuntimeError):
    """Setup or secret problem; the message never contains the secret."""


def secret_path() -> Path:
    return config_dir() / "webhook-secret"


def settings_path() -> Path:
    return config_dir() / "webhook.json"


def state_path() -> Path:
    return state_dir() / "webhook" / "zustand.json"


def trigger_path() -> Path:
    """Touched on new demand; supervisors poll it (``AUDITCORE_RUNNER_TRIGGER``)."""
    return state_dir() / "webhook" / "ausloeser"


@dataclass(frozen=True)
class Settings:
    address: str = "127.0.0.1"
    port: int = DEFAULT_PORT
    path: str = DEFAULT_PATH
    scan_seconds: int = 900
    fresh_seconds: int = 6 * 3600


def _positive(value: object, default: int, minimum: int) -> int:
    if isinstance(value, int) and not isinstance(value, bool) and value >= minimum:
        return value
    return default


def load_settings(path: Path | None = None) -> Settings:
    """Settings file or defaults; invalid fields fall back to their default."""
    try:
        raw = json.loads((path or settings_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    base = Settings()
    address = raw.get("adresse")
    route = raw.get("pfad")
    return Settings(
        address=address if isinstance(address, str) and address else base.address,
        port=min(_positive(raw.get("port"), base.port, 1), 65535),
        path=route if isinstance(route, str) and route.startswith("/") else base.path,
        scan_seconds=_positive(raw.get("abgleich_s"), base.scan_seconds, 60),
        fresh_seconds=_positive(raw.get("frisch_s"), base.fresh_seconds, 300),
    )


def settings_json(settings: Settings) -> dict[str, object]:
    return {
        "adresse": settings.address,
        "port": settings.port,
        "pfad": settings.path,
        "abgleich_s": settings.scan_seconds,
        "frisch_s": settings.fresh_seconds,
    }


def load_secret(path: Path | None = None) -> bytes:
    """The shared secret; refuses files readable by group or others."""
    target = path or secret_path()
    try:
        mode = target.stat().st_mode & 0o777
        value = target.read_bytes().strip()
    except OSError as error:
        raise WebhookError(f"Webhook-Secret fehlt: {target}") from error
    if mode & 0o077:
        raise WebhookError(f"Webhook-Secret {target} ist für andere lesbar (Modus {mode:o}, erwartet 600)")
    if len(value) < 20:
        raise WebhookError(f"Webhook-Secret {target} ist zu kurz")
    return value


def create_secret(path: Path | None = None, *, replace: bool = False) -> bool:
    """Write a new random secret (0600); keeps an existing one unless ``replace``."""
    target = path or secret_path()
    if target.exists() and not replace:
        return False
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_atomic(target, secrets.token_hex(32) + "\n", mode=0o600)
    return True


def signature_valid(secret: bytes, body: bytes, header: str | None) -> bool:
    """``X-Hub-Signature-256: sha256=<hex>`` over the raw body (constant-time compare)."""
    if not header or not header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.strip())


@dataclass(frozen=True)
class Job:
    repo: str
    runner_class: str
    since: float


@dataclass
class State:
    last_event: float = 0.0
    reconciled: float = 0.0
    corrections: int = 0
    jobs: dict[int, Job] = field(default_factory=dict)
    done: dict[int, float] = field(default_factory=dict)
    deliveries: dict[str, float] = field(default_factory=dict)


def state_to_json(state: State) -> dict[str, object]:
    return {
        "schema": SCHEMA,
        "letztes_ereignis_unix": state.last_event,
        "abgleich_unix": state.reconciled,
        "korrekturen_letzter_abgleich": state.corrections,
        "jobs": {
            str(job_id): {"repo": job.repo, "klasse": job.runner_class, "seit_unix": job.since}
            for job_id, job in sorted(state.jobs.items())
        },
        "erledigt": {str(job_id): stamp for job_id, stamp in sorted(state.done.items())},
        "zustellungen": dict(sorted(state.deliveries.items())),
    }


def _float(value: object) -> float:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else 0.0


def _stamps(raw: object) -> dict[str, float]:
    return {str(k): _float(v) for k, v in raw.items()} if isinstance(raw, dict) else {}


def state_from_json(raw: object) -> State:
    """Parse the state file; anything unreadable yields an empty state (= no webhook data)."""
    if not isinstance(raw, dict) or raw.get("schema") != SCHEMA:
        return State()
    jobs: dict[int, Job] = {}
    entries = raw.get("jobs")
    for key, entry in entries.items() if isinstance(entries, dict) else ():
        if str(key).isdigit() and isinstance(entry, dict):
            repo, runner_class = entry.get("repo"), entry.get("klasse")
            if isinstance(repo, str) and isinstance(runner_class, str):
                jobs[int(key)] = Job(repo, runner_class, _float(entry.get("seit_unix")))
    corrections = raw.get("korrekturen_letzter_abgleich")
    return State(
        last_event=_float(raw.get("letztes_ereignis_unix")),
        reconciled=_float(raw.get("abgleich_unix")),
        corrections=corrections if isinstance(corrections, int) and not isinstance(corrections, bool) else 0,
        jobs=jobs,
        done={int(k): v for k, v in _stamps(raw.get("erledigt")).items() if k.isdigit()},
        deliveries=_stamps(raw.get("zustellungen")),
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
    state.deliveries = {k: v for k, v in state.deliveries.items() if now - v <= KEEP_SECONDS}


def _created(job: dict[str, object]) -> float | None:
    value = job.get("created_at")
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp.timestamp() if stamp.tzinfo else None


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
    ``erledigt``: a known job left the queue, ``doppelt``: delivery already seen,
    ``ignoriert``: anything else (other event, repo, label set or installation).
    """
    current = time.time() if now is None else now
    prune(state, current)
    if delivery in state.deliveries:
        return "doppelt"
    state.deliveries[delivery] = current
    if event != "workflow_job" or not isinstance(payload, dict) or _foreign_installation(profile, payload):
        return "ignoriert"
    job, action = payload.get("workflow_job"), payload.get("action")
    if not isinstance(job, dict) or not isinstance(job.get("id"), int):
        return "ignoriert"
    # Jede echte Zustellung zeigt, dass der Webhook ankommt – auch für Jobs gehosteter Runner.
    state.last_event = current
    job_id = int(job["id"])
    if action == "queued":
        return _queued(state, profile, payload, job, job_id, current)
    known = state.jobs.pop(job_id, None)
    if action in ("in_progress", "completed"):
        state.done[job_id] = current
    # „waiting“ (Umgebungsfreigabe) zählt nicht als Nachfrage, kann aber wieder „queued“ werden.
    return "erledigt" if known else "ignoriert"


def _queued(
    state: State, profile: Profile, payload: dict[str, object], job: dict[str, object], job_id: int, now: float
) -> str:
    from .github import _label_names, class_of

    repo = _repo_name(profile, payload)
    runner_class = class_of(_label_names(job), profile)
    created = _created(job)
    # Eine verspätete „queued“-Meldung nach „in_progress“/„completed“ zählt nicht.
    if repo is None or runner_class is None or job_id in state.done or job_id in state.jobs:
        return "ignoriert"
    if created is not None and now - created > JOB_MAX_AGE:
        return "ignoriert"
    state.jobs[job_id] = Job(repo, runner_class, created if created is not None else now)
    return "neu"


def counts(state: State, profile: Profile) -> dict[str, dict[str, int]]:
    """Waiting jobs by repository and class, same shape as :func:`github.queued_by_repo`."""
    result: dict[str, dict[str, int]] = {repo: {} for repo in profile.target.queue_repos}
    for job in state.jobs.values():
        if job.repo in result and job.runner_class in profile.classes:
            result[job.repo][job.runner_class] = result[job.repo].get(job.runner_class, 0) + 1
    return result


def active(state: State | None, settings: Settings, now: float | None = None) -> bool:
    """Webhook data is trusted while deliveries arrived within ``frisch_s``."""
    if state is None or state.last_event <= 0:
        return False
    return (time.time() if now is None else now) - state.last_event <= settings.fresh_seconds


def reconcile(state: State, scanned: dict[int, Job], scan_started: float, now: float | None = None) -> int:
    """Replace the jobs with a polling scan; keeps what changed while the scan ran.

    Returns the number of corrections (jobs the webhook missed plus phantom jobs).
    """
    current = time.time() if now is None else now
    prune(state, current)
    # Was während des Scans ankam oder erledigt wurde, ist neuer als das Scan-Ergebnis.
    recent_done = {job_id for job_id, stamp in state.done.items() if stamp >= scan_started}
    jobs = {job_id: job for job_id, job in scanned.items() if job_id not in recent_done}
    for job_id, job in state.jobs.items():
        if job_id not in jobs and job.since >= scan_started:
            jobs[job_id] = job
    changes = len(set(jobs) ^ set(state.jobs))
    state.jobs = jobs
    state.reconciled = current
    state.corrections = changes
    return changes


def touch_trigger(path: Path | None = None) -> None:
    """Wake supervisors: content changes on every new job (they compare, not mtime)."""
    target = path or trigger_path()
    write_atomic(target, f"{time.time_ns()}\n", mode=0o600)


def configured() -> bool:
    """A receiver is set up on this machine (secret present)."""
    return secret_path().exists()


def summary(settings: Settings | None = None, now: float | None = None) -> dict[str, object]:
    """Short status block for ``runner status`` and ``webhook pruefen`` (no secret)."""
    chosen = settings or load_settings()
    state = load_state()
    current = time.time() if now is None else now
    return {
        "eingerichtet": configured(),
        "aktiv": active(state, chosen, current),
        "letztes_ereignis_vor_s": int(current - state.last_event) if state and state.last_event else None,
        "abgleich_vor_s": int(current - state.reconciled) if state and state.reconciled else None,
        "korrekturen_letzter_abgleich": state.corrections if state else None,
        "wartende_jobs": len(state.jobs) if state else None,
        "abgleich_s": chosen.scan_seconds,
    }
