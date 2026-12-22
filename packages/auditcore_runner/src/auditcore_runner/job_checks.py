"""Single-job checks for webhook jobs the queue scan no longer shows."""

from __future__ import annotations

import time
from collections.abc import Collection

from . import webhook
from .github import Client, GitHubError

# Einzelabfragen je Abgleich; für den Rest gilt die Zählung der Durchläufe.
MAX_JOB_CHECKS = 50
JOB_CHECK_SECONDS = 20.0


def check_jobs(
    client: Client, scanned: set[int], started: float, unread: Collection[str] = ()
) -> tuple[set[int], set[int]]:
    """Ask GitHub about webhook jobs the scan misses: (no longer waiting, still waiting).

    A lost ``completed`` delivery would otherwise keep attracting free runners
    until enough scans missed the job. Without a clear answer the job stays and
    the usual miss counter decides. Runs under the scan lock, so it stops at the
    first failure other than 404 and after :data:`JOB_CHECK_SECONDS`. Jobs of
    repositories the scan could not read (``unread``) are no suspects.
    """
    gone: set[int] = set()
    waiting: set[int] = set()
    state = webhook.load_state()
    if state is None:
        return gone, waiting
    cutoff = started - webhook.GRACE_SECONDS
    suspects = [
        (i, job)
        for i, job in state.jobs.items()
        if i not in scanned and job.received < cutoff and job.repo not in unread
    ]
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
