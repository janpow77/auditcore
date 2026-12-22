"""Minimal GitHub REST client: credentials, runners and queued jobs per label.

Credentials are read from files named in the profile (fine-grained PAT or
GitHub App private key) or from ``gh auth token``; they are never stored in
the profile. GET requests use ETag/If-None-Match, so unchanged answers do not
count against the rate limit.
"""

from __future__ import annotations

import http.client
import json
import random
import subprocess
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TypeVar, cast

from .profile import Auth, Profile, Target, expand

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
    except (OSError, http.client.HTTPException) as error:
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


_Item = TypeVar("_Item")


def _collect_targets(
    client: Client, targets: tuple[str, ...], read: Callable[[Client, str], list[_Item]]
) -> list[_Item]:
    if len(targets) < 8:
        return [job for repo in targets for job in read(client, repo)]
    # Token genau einmal auflösen. ETags gehören zu disjunkten Repo-Pfaden.
    if not client.token and client.token_source is not None:
        client.token = client.token_source()
    found: list[_Item] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for index in range(0, len(targets), 4):
            batch = targets[index : index + 4]
            workers = [Client(client.token, client.fetch, client.etags) for _ in batch]
            futures = [pool.submit(read, worker, repo) for worker, repo in zip(workers, batch, strict=True)]
            for future in futures:
                found.extend(future.result())
            limits = [worker.remaining for worker in workers if worker.remaining is not None]
            if limits:
                client.remaining = min(limits)
    return found


# Lesezeit eines Durchlaufs; was bis dahin fehlt, gilt als nicht gelesen.
SCAN_SECONDS = 540
# So viele Fehler in Folge (oder eine Ablehnung) heißen: GitHub ist gerade nicht nutzbar.
MAX_FAILURES_IN_A_ROW = 8
REFUSED = ("HTTP 401", "HTTP 403", "HTTP 429")


def _collect_available(
    client: Client, repos: tuple[str, ...], read: Callable[[Client, str], list[_Item]], unread: dict[str, GitHubError]
) -> list[_Item]:
    """Read what answers in time; repositories without an answer end up in ``unread``, never as empty."""
    if not client.token and client.token_source is not None:
        client.token = client.token_source()
    deadline = time.monotonic() + SCAN_SECONDS
    found: dict[str, list[_Item]] = {}
    failures: list[GitHubError] = []  # in Folge

    def attempt(repo: str) -> None:
        if time.monotonic() >= deadline or len(failures) >= MAX_FAILURES_IN_A_ROW:
            return
        worker = Client(client.token, client.fetch, client.etags)
        try:
            found[repo] = read(worker, repo)
            failures.clear()
        except (GitHubError, OSError, ValueError) as error:
            reason = error if isinstance(error, GitHubError) else GitHubError(f"GitHub: {type(error).__name__}")
            unread[repo] = reason
            failures.extend([reason] * (MAX_FAILURES_IN_A_ROW if str(reason).endswith(REFUSED) else 1))
        if worker.remaining is not None:
            client.remaining = min(worker.remaining, client.remaining or worker.remaining)

    pool = ThreadPoolExecutor(max_workers=4)
    try:
        for _ in range(2):  # einzelne Aussetzer einmal wiederholen
            # Wechselnde Reihenfolge: Auch wenn die Zeit nie für alle reicht, kommt jedes Repository dran.
            pending = random.sample(repos, len(repos)) if not found else [repo for repo in repos if repo not in found]
            wait([pool.submit(attempt, repo) for repo in pending], timeout=max(0.0, deadline - time.monotonic()))
            if not found:
                break
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    answered = dict(found)
    reasons = dict(unread)
    unread.clear()
    stopped = failures[:1] if len(failures) >= MAX_FAILURES_IN_A_ROW else []
    late = stopped[0] if stopped else GitHubError("Zeitgrenze der Abfrage erreicht")
    unread.update({repo: reasons.get(repo, late) for repo in repos if repo not in answered})
    return [item for repo in repos for item in answered.get(repo, [])]


def list_runners(client: Client, target: Target, max_pages: int = 20) -> list[RunnerInfo]:
    """Every registered runner of the target (all pages)."""
    return _collect_targets(client, target.registration_bases, lambda worker, base: _runners(worker, base, max_pages))


def _runners(client: Client, base: str, max_pages: int) -> list[RunnerInfo]:
    runners: list[RunnerInfo] = []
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


def queued_jobs(
    client: Client, profile: Profile, *, full: bool = True, unread: dict[str, GitHubError] | None = None
) -> list[QueuedJob]:
    """Every waiting job a profile class could take (polling scan over all queue repos).

    With ``full=False`` quiet repositories cost two requests instead of three: the
    unfiltered run list and ``status=queued``; ``status=in_progress`` is skipped
    when the unfiltered list already covers the horizon.

    With ``unread`` a failing repository does not end the scan: it is named
    there and says nothing about its queue.
    """
    now = datetime.now(UTC)
    repos = profile.target.queue_repos

    def read(worker: Client, repo: str) -> list[QueuedJob]:
        return _repo_jobs(worker, profile, repo, full, now)

    return _collect_targets(client, repos, read) if unread is None else _collect_available(client, repos, read, unread)


def _repo_jobs(client: Client, profile: Profile, repo: str, full: bool, now: datetime) -> list[QueuedJob]:
    found: list[QueuedJob] = []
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


def busy_by_class(runners: list[RunnerInfo], profile: Profile, prefix: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for runner in runners:
        if not runner.busy or not runner.name.startswith(prefix):
            continue
        name = class_of(runner.labels, profile)
        if name:
            counts[name] = counts.get(name, 0) + 1
    return counts
