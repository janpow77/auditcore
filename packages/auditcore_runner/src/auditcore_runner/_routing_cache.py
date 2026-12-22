"""Identity and upgrade of the queue snapshot shared by the runner slots."""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import cast

from .github import GitHubError
from .profile import Profile, Target
from .profile_io import content_hash, to_json


def queue_key(profile: Profile) -> str:
    """Only reuse counts where destinations, credentials and job matching agree."""
    data = to_json(profile)
    identity = {key: data[key] for key in ("rechner", "ziel", "auth", "backend", "scale_set")}
    identity["klassen"] = {name: (item.kind, item.enabled, item.labels) for name, item in profile.classes.items()}
    return "queue-" + hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:32]


def _acquire(fd: int) -> bool:
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


@contextmanager
def refresh_lock(profile: Profile, path: Path) -> Iterator[Path | None]:
    """Yield the busy snapshot path or None while holding the refresh lock."""
    with path.with_suffix(".lock").open("a") as lock:
        if not _acquire(lock.fileno()):
            yield path
            return
        if path.exists():
            yield None
            return
        # Older supervisors used the complete settings hash. Never search for a
        # nearby profile. Keep the old lock during the first refresh as well.
        old = path.with_name(f"{content_hash(profile)}.json")
        with old.with_suffix(".lock").open("a") as previous:
            if not _acquire(previous.fileno()):
                yield old
                return
            if old.is_file() and not old.is_symlink():
                # Both files are replaced atomically by the writer. Hard links
                # preserve nanosecond timestamps and never refresh the old TTL.
                for suffix in (".zeiten", ".json"):
                    source = old.with_suffix(suffix)
                    if source.is_file() and not source.is_symlink():
                        with suppress(OSError):
                            os.link(source, path.with_suffix(suffix))
            yield None


def mark(path: Path) -> None:
    with suppress(OSError):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        path.touch(mode=0o600)


def older_than(path: Path, seconds: int) -> bool:
    try:
        return time.time() - path.stat().st_mtime > seconds
    except OSError:
        return True


def read_queue_cache(path: Path, ttl_seconds: int) -> dict[str, dict[str, int]] | None:
    try:
        if not 0 <= time.time() - path.stat().st_mtime <= ttl_seconds:
            return None
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(raw, dict) or any(not isinstance(value, dict) for value in raw.values()):
        return None
    return cast(dict[str, dict[str, int]], raw)


def snapshot(path: Path, target: Target, ttl: int) -> dict[str, dict[str, int]] | None:
    counts = read_queue_cache(path, ttl)
    if counts is None or set(counts) != set(target.queue_repos):
        return None
    if any(type(n) is not int or n < 0 for classes in counts.values() for n in classes.values()):
        return None
    return counts


def cached_arrivals(path: Path) -> list[tuple[float, str, str]]:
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


class ScanBusy(GitHubError):
    """No usable snapshot while another process refreshes the queue."""


def during_scan(
    path: Path, target: Target, ttl: int, arrivals: list[tuple[float, str, str]] | None
) -> dict[str, dict[str, int]]:
    # Atomar ersetzte Zähler bleiben lesbar. Beim Kaltstart ohne Daten nie
    # eine leere Schlange vortäuschen oder einen zweiten Vollscan beginnen.
    counts = snapshot(path, target, ttl + 300)
    if counts is None:
        raise ScanBusy("Warteschlange wird gerade ermittelt, noch kein gültiger Zwischenstand")
    if arrivals is not None:
        arrivals.extend(cached_arrivals(path))
    return counts
