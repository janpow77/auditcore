"""Queue scan that survives failures: partial results, resuming and waiting times.

Files next to the queue snapshot (0600): ``.teil`` holds the repositories an
unfinished scan has read, so the next round only asks for the others;
``.fehler`` says why a scan is unfinished and when to try again, and names
repositories GitHub does not show (HTTP 404).
"""

from __future__ import annotations

import json
import random
import time
from collections.abc import Callable, Collection
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

from .github import Client, GitHubError, QueuedJob
from .profile_io import write_atomic

# So viele Fehler in Folge heißen: GitHub ist gerade nicht nutzbar.
MAX_FAILURES_IN_A_ROW = 8
REFUSED = ("HTTP 401", "HTTP 403", "HTTP 429")
TIME_LIMIT = "Zeitgrenze der Abfrage erreicht"
# Wartezeit nach einem unvollständigen Durchlauf: kurz, wenn er vorankam; sonst
# verdoppelt bis MAX_BACKOFF. Ohne Webhook hängt die Zielauswahl am Durchlauf,
# dann bleibt es bei RECONCILE_BACKOFF.
PROGRESS_BACKOFF = 120
RECONCILE_BACKOFF = 300
MAX_BACKOFF = 3600

_Item = TypeVar("_Item")


def collect_available(
    client: Client, repos: tuple[str, ...], read: Callable[[Client, str], list[_Item]], unread: dict[str, GitHubError]
) -> list[_Item]:
    """Read what answers in time; repositories without an answer end up in ``unread``, never as empty."""
    deadline = time.monotonic() + client.scan_seconds
    try:
        if not client.token and client.token_source is not None:
            client.token = client.token_source()
    except (GitHubError, OSError) as error:
        unread.update(dict.fromkeys(repos, _reason(error, "Zugangsdaten nicht lesbar")))
        return []
    found: dict[str, list[_Item]] = {}
    failed: dict[str, GitHubError] = {}
    in_a_row: list[GitHubError] = []
    stop: list[GitHubError] = []  # Grund des Abbruchs; spätere Erfolge heben ihn nicht auf

    def attempt(repo: str) -> None:
        if stop or time.monotonic() >= deadline:
            return
        worker = Client(client.token, client.fetch, client.etags)
        try:
            found[repo] = read(worker, repo)
            in_a_row.clear()
        except (GitHubError, OSError, ValueError) as error:
            failed[repo] = reason = _reason(error, "GitHub")
            in_a_row.append(reason)
            if str(reason).endswith(REFUSED) or len(in_a_row) >= MAX_FAILURES_IN_A_ROW:
                stop.append(reason)
        if worker.remaining is not None:
            client.remaining = min(worker.remaining, client.remaining or worker.remaining)

    pool = ThreadPoolExecutor(max_workers=4)
    try:
        # Wechselnde Reihenfolge: Auch wenn die Zeit nie für alle reicht, kommt jedes Repository dran.
        pending = random.sample(repos, len(repos))
        for _ in range(2):  # einzelne Aussetzer einmal wiederholen
            wait([pool.submit(attempt, repo) for repo in pending], timeout=max(0.0, deadline - time.monotonic()))
            pending = [repo for repo in repos if repo not in found and not is_missing(failed.get(repo))]
            if not found:
                break
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    answered = dict(found)
    late = stop[0] if stop else GitHubError(TIME_LIMIT)
    unread.update({repo: failed.get(repo, late) for repo in repos if repo not in answered})
    return [item for repo in repos for item in answered.get(repo, [])]


def _reason(error: Exception, prefix: str) -> GitHubError:
    return error if isinstance(error, GitHubError) else GitHubError(f"{prefix}: {type(error).__name__}")


def is_missing(error: GitHubError | None) -> bool:
    """The repository itself is gone or not visible (not just one deleted run)."""
    return error is not None and str(error).endswith("/actions/runs?per_page=100: HTTP 404")


@dataclass(frozen=True)
class RepoResult:
    read: float
    jobs: list[QueuedJob]


def load_partial(path: Path, repos: Collection[str], max_age: float) -> dict[str, RepoResult]:
    """What an unfinished scan has read so far, without outdated repositories."""
    try:
        raw = json.loads(path.with_suffix(".teil").read_text(encoding="utf-8"))
        return {
            repo: RepoResult(read, [QueuedJob(int(i), repo, str(kind), created) for i, kind, created in rows])
            for repo, (read, rows) in raw.items()
            if repo in repos and 0 <= time.time() - read <= max_age
        }
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def save_partial(path: Path, results: dict[str, RepoResult]) -> None:
    rows = {
        repo: [result.read, [[job.job_id, job.runner_class, job.created] for job in result.jobs]]
        for repo, result in results.items()
    }
    with suppress(OSError):
        write_atomic(path.with_suffix(".teil"), json.dumps(rows), mode=0o600)


@dataclass(frozen=True)
class Note:
    """Why the last scan stayed unfinished (empty reason: it was complete)."""

    reason: str = ""
    written: float = 0.0
    failures: int = 0  # Durchläufe in Folge ohne Fortschritt
    at_least: float = 0.0
    missing: list[str] = field(default_factory=list)

    def next_attempt(self, hooked: bool) -> float:
        if not self.reason:
            return 0.0
        limit = MAX_BACKOFF if hooked else RECONCILE_BACKOFF
        backoff = min(RECONCILE_BACKOFF * 2 ** min(self.failures - 1, 10), limit) if self.failures else 0
        return self.written + max(self.at_least, backoff)


def load_note(path: Path) -> Note:
    try:
        raw = json.loads(path.with_suffix(".fehler").read_text(encoding="utf-8"))
        return Note(
            str(raw["grund"]),
            float(raw["zeit_unix"]),
            int(raw["versuche"]),
            float(raw["mindestens_s"]),
            [str(repo) for repo in raw["repos_ohne_zugriff"]],
        )
    except (OSError, ValueError, TypeError, KeyError):
        return Note()  # auch die leere Marke älterer Versionen


def _save_note(path: Path, note: Note) -> None:
    raw = {
        "grund": note.reason,
        "zeit_unix": note.written,
        "versuche": note.failures,
        "mindestens_s": note.at_least,
        "repos_ohne_zugriff": note.missing,
    }
    with suppress(OSError):
        write_atomic(path.with_suffix(".fehler"), json.dumps(raw, ensure_ascii=False) + "\n", mode=0o600)


def note_unfinished(path: Path, error: GitHubError, message: str, missing: list[str], *, progress: bool) -> None:
    # Nur Antworten von GitHub verlängern die Wartezeit. Nach einem Ausfall der Verbindung
    # soll der Abgleich bald nachholen, was in der Zwischenzeit nicht zugestellt wurde.
    answered = ": HTTP " in str(error)
    failures = load_note(path).failures + 1 if answered and not progress else 0
    at_least = max(PROGRESS_BACKOFF if progress else RECONCILE_BACKOFF, min(error.retry_after, MAX_BACKOFF))
    _save_note(path, Note(message[:300], time.time(), failures, at_least, sorted(missing)))


def all_missing(path: Path, missing: list[str], asked: Collection[str]) -> list[str]:
    """Missing repositories of this round plus those noted earlier and not asked again."""
    return [*missing, *(repo for repo in load_note(path).missing if repo not in asked)]


def note_complete(path: Path, missing: list[str]) -> None:
    with suppress(OSError):
        path.with_suffix(".teil").unlink(missing_ok=True)
        if not missing:
            path.with_suffix(".fehler").unlink(missing_ok=True)
            return
    _save_note(path, Note(written=time.time(), missing=sorted(missing)))
