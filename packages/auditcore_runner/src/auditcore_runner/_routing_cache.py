"""Identity and upgrade of the queue snapshot shared by the runner slots."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from .profile import Profile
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
