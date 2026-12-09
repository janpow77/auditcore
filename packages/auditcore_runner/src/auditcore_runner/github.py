"""Minimal GitHub REST client: credentials, runners and queued jobs per label.

Credentials are read from files named in the profile (fine-grained PAT or
GitHub App private key) or from ``gh auth token``; they are never stored in
the profile. GET requests use ETag/If-None-Match, so unchanged answers do not
count against the rate limit.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

from .profile import Auth, Profile, Target, expand, state_dir

API_HOST = "api.github.com"
# (method, path, headers, body) → (status, response headers, body)
Fetch = Callable[[str, str, dict[str, str], bytes | None], tuple[int, dict[str, str], bytes]]


class GitHubError(RuntimeError):
    """A GitHub call failed; the message is safe to show (no token)."""


def _https(method: str, path: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
    """One request to the fixed GitHub API host over TLS."""
    connection = http.client.HTTPSConnection(API_HOST, timeout=20)
    try:
        connection.request(method, path, body=body, headers={"User-Agent": "auditcore-runner", **headers})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    except OSError as error:
        raise GitHubError(f"GitHub nicht erreichbar: {type(error).__name__}") from error
    finally:
        connection.close()


def app_jwt(auth: Auth) -> str:
    """Short-lived JWT of the GitHub App itself (``/app/...`` endpoints; needs ``PyJWT[crypto]``)."""
    try:
        import jwt
    except ImportError as error:  # pragma: no cover - depends on optional extra
        raise GitHubError("GitHub App braucht das Extra auditcore_runner[github-app]") from error
    key = expand(auth.app_key_file).read_text(encoding="utf-8")
    now = int(time.time())
    return str(jwt.encode({"iat": now - 60, "exp": now + 540, "iss": str(auth.app_id)}, key, algorithm="RS256"))


def _app_token(auth: Auth, fetch: Fetch) -> str:
    """Installation token of a GitHub App."""
    assertion = app_jwt(auth)
    status, _, body = fetch(
        "POST",
        f"/app/installations/{auth.installation_id}/access_tokens",
        {"Authorization": f"Bearer {assertion}", "Accept": "application/vnd.github+json"},
        None,
    )
    if status != 201:
        raise GitHubError(f"App-Token: HTTP {status}")
    return str(json.loads(body)["token"])


def resolve_token(auth: Auth, fetch: Fetch = _https) -> str:
    """Token for API calls according to the profile's auth kind."""
    if auth.kind == "pat":
        return expand(auth.token_file).read_text(encoding="utf-8").strip()
    if auth.kind == "app":
        return _app_token(auth, fetch)
    try:
        result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitHubError("gh ist nicht verfügbar") from error
    if result.returncode != 0 or not result.stdout.strip():
        raise GitHubError("gh ist nicht angemeldet (gh auth login)")
    return result.stdout.strip()


@dataclass
class Client:
    """REST client; with ``token_source`` the token is fetched on the first request only."""

    token: str
    fetch: Fetch = _https
    etags: dict[str, tuple[str, object]] = field(default_factory=dict)
    remaining: int | None = None
    token_source: Callable[[], str] | None = None

    def get(self, path: str) -> object:
        if not self.token and self.token_source is not None:
            self.token = self.token_source()
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        cached = self.etags.get(path)
        if cached:
            headers["If-None-Match"] = cached[0]
        status, response_headers, body = self.fetch("GET", f"/{path}", headers, None)
        lowered = {k.lower(): v for k, v in response_headers.items()}
        if lowered.get("x-ratelimit-remaining", "").isdigit():
            self.remaining = int(lowered["x-ratelimit-remaining"])
        if status == 304 and cached:
            return cached[1]
        if status != 200:
            raise GitHubError(f"GET {path}: HTTP {status}")
        data: object = json.loads(body)
        if "etag" in lowered:
            self.etags[path] = (lowered["etag"], data)
        return data


@dataclass(frozen=True)
class RunnerInfo:
    runner_id: int
    name: str
    online: bool
    busy: bool
    labels: tuple[str, ...]


def _objects(data: object, key: str) -> list[dict[str, object]]:
    items = data.get(key, []) if isinstance(data, dict) else []
    return (
        [cast(dict[str, object], item) for item in items if isinstance(item, dict)] if isinstance(items, list) else []
    )


def _label_names(item: dict[str, object]) -> tuple[str, ...]:
    labels = item.get("labels", [])
    if not isinstance(labels, list):
        return ()
    names = [x.get("name") if isinstance(x, dict) else x for x in labels]
    return tuple(str(name) for name in names if name)


def list_runners(client: Client, target: Target, max_pages: int = 20) -> list[RunnerInfo]:
    """Every registered runner of the target (all pages)."""
    runners: list[RunnerInfo] = []
    for base in target.registration_bases:
        for page in range(1, max_pages + 1):
            items = _objects(client.get(f"{base}/actions/runners?per_page=100&page={page}"), "runners")
            runners += [
                RunnerInfo(
                    runner_id=int(str(item.get("id", 0))),
                    name=str(item.get("name", "")),
                    online=item.get("status") == "online",
                    busy=bool(item.get("busy")),
                    labels=_label_names(item),
                )
                for item in items
            ]
            if len(items) < 100:
                break
    return runners


def class_of(labels: tuple[str, ...], profile: Profile) -> str | None:
    """The profile class whose labels a job requests (all job labels must match)."""
    wanted = set(labels)
    for name, settings in sorted(profile.classes.items()):
        if wanted and wanted <= set(settings.labels):
            return name
    return None


def _pages(client: Client, path: str, key: str) -> Iterator[dict[str, object]]:
    page = 1
    while True:
        items = _objects(client.get(f"{path}&per_page=100&page={page}"), key)
        yield from items
        if len(items) < 100:
            return
        page += 1


# Reicht die jüngste ungefilterte Run-Liste so weit zurück, steht jeder Lauf, der
# seither aktiv wurde, darin. Ein neu angestoßener alter Lauf (Re-run) behält aber
# seine ID und sein Erstellungsdatum: Er steht dann nicht in der Liste, sondern nur
# in den nach Status gefilterten Listen. ``status=queued`` wird deshalb immer
# gelesen, ``status=in_progress`` nur, wenn die Liste nicht weit genug reicht,
# und in jedem Fall bei der regelmäßigen Vollabfrage (``FULL_SCAN_SECONDS``).
RECENT_HORIZON = timedelta(days=7)
FULL_SCAN_SECONDS = 1800


def _recent_covers_active_runs(recent: object, now: datetime) -> bool:
    """True if the unfiltered run list shows every run started within the horizon."""
    if not isinstance(recent, dict) or not isinstance(recent.get("workflow_runs"), list):
        return False
    runs = _objects(recent, "workflow_runs")
    if len(runs) < 100:
        total = recent.get("total_count")
        return isinstance(total, int) and not isinstance(total, bool) and 0 <= total <= len(runs)
    oldest: datetime | None = None
    for run in runs:
        created = run.get("created_at")
        if not isinstance(created, str):
            return False
        try:
            stamp = datetime.fromisoformat(created.replace("Z", "+00:00"))
        except ValueError:
            return False
        if stamp.tzinfo is None:
            return False
        oldest = stamp if oldest is None else min(oldest, stamp)
    return oldest is not None and now - oldest > RECENT_HORIZON


@dataclass(frozen=True)
class QueuedJob:
    job_id: int
    repo: str
    runner_class: str
    created: float | None = None


def queued_jobs(client: Client, profile: Profile, *, full: bool = True) -> list[QueuedJob]:
    """Every waiting job a profile class could take (polling scan over all queue repos).

    With ``full=False`` quiet repositories cost two requests instead of three: the
    unfiltered run list and ``status=queued``; ``status=in_progress`` is skipped
    when the unfiltered list already covers the horizon.
    """
    found: list[QueuedJob] = []
    now = datetime.now(UTC)
    for repo in profile.target.queue_repos:
        run_ids: set[int] = set()
        # GitHub can omit an active PR run from its status-filtered index.
        recent = client.get(f"repos/{repo}/actions/runs?per_page=100")
        for run in _objects(recent, "workflow_runs"):
            run_id = run.get("id")
            if run.get("status") in ("queued", "in_progress") and isinstance(run_id, int):
                run_ids.add(run_id)
        states = ("queued", "in_progress") if full or not _recent_covers_active_runs(recent, now) else ("queued",)
        for state in states:
            runs = _pages(client, f"repos/{repo}/actions/runs?status={state}", "workflow_runs")
            run_ids.update(run_id for run in runs if isinstance(run_id := run.get("id"), int))
        for run_id in run_ids:
            jobs = _pages(client, f"repos/{repo}/actions/runs/{run_id}/jobs?filter=latest", "jobs")
            for job in jobs:
                name = class_of(_label_names(job), profile) if job.get("status") == "queued" else None
                if name:
                    job_id = job.get("id")
                    found.append(QueuedJob(job_id if isinstance(job_id, int) else 0, repo, name, _created_at(job)))
    return found


def _created_at(job: dict[str, object]) -> float | None:
    value = job.get("created_at")
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp.timestamp() if stamp.tzinfo else None


def _count(jobs: list[QueuedJob], profile: Profile) -> dict[str, dict[str, int]]:
    counts: dict[str, dict[str, int]] = {repo: {} for repo in profile.target.queue_repos}
    for job in jobs:
        counts[job.repo][job.runner_class] = counts[job.repo].get(job.runner_class, 0) + 1
    return counts


def queued_by_repo(client: Client, profile: Profile, *, full: bool = True) -> dict[str, dict[str, int]]:
    """Waiting jobs by repository and runner class for repo-level pool routing."""
    return _count(queued_jobs(client, profile, full=full), profile)


def queued_by_class(client: Client, profile: Profile) -> dict[str, int]:
    """Waiting jobs that one of this machine's classes could take."""
    totals: dict[str, int] = {}
    for classes in queued_by_repo(client, profile).values():
        for name, count in classes.items():
            totals[name] = totals.get(name, 0) + count
    return totals


def registration_base(client: Client, profile: Profile, runner_class: str, slot: str) -> str:
    """Choose the repo with the most queued work; spread idle slots deterministically."""
    target = profile.target
    if target.scope == "org":
        return target.api_base
    repos = target.registration_repos
    if len(repos) < 2:
        return target.api_base
    return _registration_base(target, queued_by_repo(client, profile), runner_class, slot)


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
    counts = cached_queued_by_repo(client, profile)
    placements = _free_placements(profile, runner_class)
    if current is not None:
        placements[slot] = current
    chosen = _registration_base(target, counts, runner_class, slot, current, placements)
    _record_placement(profile, runner_class, slot, chosen)
    return chosen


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


def cached_queued_by_repo(client: Client, profile: Profile) -> dict[str, dict[str, int]]:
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
        return _cached_scan(client, profile, ttl)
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
    return webhook.counts(state, profile) if state is not None else {repo: {} for repo in profile.target.queue_repos}


def _reconcile_webhook(jobs: list[QueuedJob], started: float) -> None:
    """Correct the webhook state with a fresh scan (only if a receiver ever wrote one)."""
    from . import webhook

    if webhook.load_state() is None:
        return
    scanned = {
        job.job_id: webhook.Job(job.repo, job.runner_class, job.created or started, started)
        for job in jobs
        if job.job_id
    }
    with webhook.locked_state() as state:
        webhook.reconcile(state, scanned, started)


RECONCILE_BACKOFF = 300


def _cache_path(profile: Profile) -> Path:
    from .profile_io import content_hash

    return state_dir() / "routing" / f"{content_hash(profile)}.json"


def _cached_scan(client: Client, profile: Profile, ttl_seconds: int) -> dict[str, dict[str, int]]:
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
                    _reconcile_webhook(jobs, started)
                except (OSError, ValueError) as error:
                    print(f"Webhook-Abgleich fehlgeschlagen: {type(error).__name__}", file=sys.stderr)
                if full:
                    full_marker.touch(mode=0o600)
                temporary = cache_path.with_suffix(f".{os.getpid()}.tmp")
                temporary.write_text(json.dumps(counts, sort_keys=True), encoding="utf-8")
                temporary.chmod(0o600)
                temporary.replace(cache_path)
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
    number = _slot_number(slot, runner_class)
    if number is not None or slot in movers:
        # Je verbleibendem Job ein Platz, nach Länge der Warteschlange geordnet; überzählige
        # Plätze reihum dieselbe Liste. Mehrere Staus teilen sich die Plätze anteilig.
        demand = [repo for repo in sorted(repos, key=lambda r: (-remaining[r], r)) for _ in range(remaining[repo])]
        index = movers.index(slot) if slot in movers else (number or 1) - 1
        if slot in movers and index >= len(demand) and held and current is not None:
            # Die übrige Nachfrage decken schon vorrangige Wechsler: bleiben statt nachlaufen.
            return current
        return f"repos/{demand[index % len(demand)]}"
    return f"repos/{_busiest(remaining, slot)}"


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


def busy_by_class(runners: list[RunnerInfo], profile: Profile, prefix: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for runner in runners:
        if not runner.busy or not runner.name.startswith(prefix):
            continue
        name = class_of(runner.labels, profile)
        if name:
            counts[name] = counts.get(name, 0) + 1
    return counts
