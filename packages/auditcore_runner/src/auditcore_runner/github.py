"""Minimal GitHub REST client: credentials, runners and queued jobs per label.

Credentials are read from files named in the profile (fine-grained PAT or
GitHub App private key) or from ``gh auth token``; they are never stored in
the profile. App installation tokens are shared per host in the state dir
while they stay valid long enough for the supervisor. GET requests use
ETag/If-None-Match.
"""

from __future__ import annotations

import contextlib
import http.client
import json
import os
import subprocess
import time
from collections.abc import Callable, Iterator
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


# Ein Installations-Token gilt eine Stunde. Wiederverwendet wird es nur, solange
# es noch so lange gilt, wie der Supervisor ein geholtes Token nutzt
# (AUDITCORE_RUNNER_TOKEN_MAX_AGE, Standard 30 Minuten), plus 15 Minuten Rand,
# mindestens aber 45 Minuten. Der Vergleich nutzt die Uhr des Rechners (NTP).
APP_TOKEN_MIN_REMAINING = timedelta(minutes=45)
APP_TOKEN_MARGIN = timedelta(minutes=15)
APP_TOKEN_LIFETIME = timedelta(hours=1)
# Länger als ein Abruf (20 s Verbindungs-Zeitlimit), damit Wartende das Token übernehmen.
APP_TOKEN_LOCK_TIMEOUT = 30.0


def supervisor_token_max_age() -> timedelta:
    """Höchstalter eines Tokens im Supervisor; gleiche Prüfung wie in supervisor.sh."""
    value = os.environ.get("AUDITCORE_RUNNER_TOKEN_MAX_AGE", "1800")
    # Wie in Bash: nur Ziffern ohne führende Null (Bash läse 0600 oktal).
    seconds = int(value) if value.isascii() and value.isdigit() and not value.startswith("0") else 1800
    if not 60 <= seconds < 3600:
        seconds = 1800
    return timedelta(seconds=seconds)


def app_token_min_remaining() -> timedelta:
    return max(APP_TOKEN_MIN_REMAINING, supervisor_token_max_age() + APP_TOKEN_MARGIN)


def _app_token_cache_path(auth: Auth) -> Path:
    return state_dir() / "token" / f"app-{auth.installation_id}.json"


def _private_directory(directory: Path) -> None:
    """Eigenes Verzeichnis mit 0700; ein fremdes oder offenes wird nicht benutzt."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.lstat()
    if info.st_uid != os.getuid() or not directory.is_dir() or directory.is_symlink():
        raise PermissionError("Token-Verzeichnis gehört nicht dem Runner-Nutzer")
    if info.st_mode & 0o077:
        directory.chmod(0o700)
        if directory.stat().st_mode & 0o077:
            raise PermissionError("Token-Verzeichnis lässt sich nicht auf 0700 setzen")


def _lock(lock_file: object, timeout: float) -> None:
    """Exklusive Sperre mit Zeitlimit; ein hängender Halter blockiert nicht dauerhaft."""
    import fcntl

    deadline = time.monotonic() + timeout
    while True:
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)  # type: ignore[attr-defined]
            return
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise TimeoutError("Token-Zwischenspeicher gesperrt") from None
            time.sleep(0.1)


def _write_cache(cache_path: Path, token: str, expires_at: str) -> None:
    temporary = cache_path.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump({"token": token, "expires_at": expires_at}, handle)
    os.replace(temporary, cache_path)


def _cached_app_token(
    auth: Auth,
    fetch: Fetch,
    cache_path: Path,
    now: datetime | None = None,
    *,
    force: bool = False,
    lock_timeout: float | None = None,
) -> str:
    """Installation token shared by all slots of a host while it is fresh enough.

    ``auditcore-runner ziel`` and ``token`` start a new process per call (every
    20 s per waiting slot); without the cache each call minted a new token.
    The file holds only the short-lived installation token (0600, state dir).
    ``force`` skips reading but stores the new token for the other slots.
    Errors before the request (directory not private, lock timeout) raise
    ``OSError``; once a token
    has been fetched it is returned even if it cannot be stored.
    """
    current = now or datetime.now(UTC)
    minimum = app_token_min_remaining()
    _private_directory(cache_path.parent)
    lock_path = cache_path.with_suffix(".lock")
    with lock_path.open("a", encoding="utf-8") as lock_file:
        _lock(lock_file, APP_TOKEN_LOCK_TIMEOUT if lock_timeout is None else lock_timeout)
        if not force:
            try:
                cached = json.loads(cache_path.read_text(encoding="utf-8"))
                expires = datetime.fromisoformat(str(cached["expires_at"]).replace("Z", "+00:00"))
                token = str(cached["token"])
                if token and expires - current >= minimum:
                    return token
            except (OSError, ValueError, KeyError, TypeError):
                pass
        token, expires_at = _app_token_with_expiry(auth, fetch)
        # Token ist geholt; scheitert das Schreiben, entfällt nur das Teilen.
        with contextlib.suppress(OSError):
            _write_cache(cache_path, token, expires_at)
        return token


def _app_token(auth: Auth, fetch: Fetch) -> str:
    """Installation token of a GitHub App (needs the optional ``PyJWT[crypto]``)."""
    return _app_token_with_expiry(auth, fetch)[0]


def _app_token_with_expiry(auth: Auth, fetch: Fetch) -> tuple[str, str]:
    """Fresh installation token and its ``expires_at`` (ISO 8601 from GitHub)."""
    try:
        import jwt
    except ImportError as error:  # pragma: no cover - depends on optional extra
        raise GitHubError("GitHub App braucht das Extra auditcore_runner[github-app]") from error
    key = expand(auth.app_key_file).read_text(encoding="utf-8")
    now = int(time.time())
    assertion = jwt.encode({"iat": now - 60, "exp": now + 540, "iss": str(auth.app_id)}, key, algorithm="RS256")
    status, _, body = fetch(
        "POST",
        f"/app/installations/{auth.installation_id}/access_tokens",
        {"Authorization": f"Bearer {assertion}", "Accept": "application/vnd.github+json"},
        None,
    )
    if status != 201:
        raise GitHubError(f"App-Token: HTTP {status}")
    answer = json.loads(body)
    fallback = (datetime.now(UTC) + timedelta(minutes=55)).isoformat()
    return str(answer["token"]), str(answer.get("expires_at") or fallback)


def resolve_token(auth: Auth, fetch: Fetch | None = None, *, neu: bool = False) -> str:
    """Token for API calls according to the profile's auth kind.

    Only the real HTTPS request (``fetch`` omitted) uses the per-host cache for
    App tokens; ``neu`` fetches a new one and replaces the cached token.
    """
    if auth.kind == "pat":
        return expand(auth.token_file).read_text(encoding="utf-8").strip()
    if auth.kind == "app":
        if fetch is not None:
            return _app_token(auth, fetch)
        if app_token_min_remaining() < APP_TOKEN_LIFETIME:
            try:
                return _cached_app_token(auth, _https, _app_token_cache_path(auth), force=neu)
            except OSError:
                pass  # Verzeichnis oder Sperre nicht nutzbar: ohne Zwischenspeicher weiter
        return _app_token(auth, _https)
    try:
        result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GitHubError("gh ist nicht verfügbar") from error
    if result.returncode != 0 or not result.stdout.strip():
        raise GitHubError("gh ist nicht angemeldet (gh auth login)")
    return result.stdout.strip()


@dataclass
class Client:
    token: str
    fetch: Fetch = _https
    etags: dict[str, tuple[str, object]] = field(default_factory=dict)
    remaining: int | None = None

    def get(self, path: str) -> object:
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


def queued_by_repo(client: Client, profile: Profile, *, full: bool = True) -> dict[str, dict[str, int]]:
    """Waiting jobs by repository and runner class for repo-level pool routing.

    With ``full=False`` quiet repositories cost two requests instead of three: the
    unfiltered run list and ``status=queued``; ``status=in_progress`` is skipped
    when the unfiltered list already covers the horizon.
    """
    counts: dict[str, dict[str, int]] = {repo: {} for repo in profile.target.queue_repos}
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
                    counts[repo][name] = counts[repo].get(name, 0) + 1
    return counts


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


def cached_registration_base(client: Client, profile: Profile, runner_class: str, slot: str) -> str:
    """Share a short-lived queue snapshot across slots to keep GitHub API use bounded."""
    target = profile.target
    if target.scope == "org" or len(target.registration_repos) < 2:
        return target.api_base
    return _registration_base(target, cached_queued_by_repo(client, profile), runner_class, slot)


def cached_queued_by_repo(client: Client, profile: Profile) -> dict[str, dict[str, int]]:
    """One queue snapshot for registration and capacity reporting."""
    from .profile_io import content_hash

    target = profile.target

    directory = state_dir() / "routing"
    cache_path = directory / f"{content_hash(profile)}.json"
    lock_path = cache_path.with_suffix(".lock")
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with lock_path.open("a", encoding="utf-8") as lock_file:
            import fcntl

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            counts = _read_queue_cache(cache_path, max(15, 10 * len(target.queue_repos)))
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
                counts = queued_by_repo(client, profile, full=full)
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


def _registration_base(target: Target, counts: dict[str, dict[str, int]], runner_class: str, slot: str) -> str:
    repos = target.registration_repos
    busiest = max((classes.get(runner_class, 0) for classes in counts.values()), default=0)
    if busiest:
        candidates = [repo for repo in repos if counts[repo].get(runner_class, 0) == busiest]
        offset = sum(map(ord, slot)) % len(candidates)
        return f"repos/{candidates[offset]}"
    offset = sum(map(ord, slot)) % len(repos)
    return f"repos/{repos[offset]}"


def busy_by_class(runners: list[RunnerInfo], profile: Profile, prefix: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for runner in runners:
        if not runner.busy or not runner.name.startswith(prefix):
            continue
        name = class_of(runner.labels, profile)
        if name:
            counts[name] = counts.get(name, 0) + 1
    return counts
