"""Queue scan in its own short-lived process, so no runner slot waits for GitHub.

Started by :mod:`routing` while webhook deliveries are the answer anyway. The
scan lock of :mod:`_routing_cache` keeps it to one scan per machine.
"""

from __future__ import annotations

import json
import signal
import subprocess
import sys
from contextlib import suppress

from .github import SCAN_SECONDS, Client, GitHubError, resolve_token
from .profile import Profile
from .profile_io import from_json, to_json

# Danach beendet das Betriebssystem den Prozess und gibt damit die Abfragesperre frei:
# Lesezeit des Durchlaufs zuzüglich Token, Einzelabfragen und Schreiben.
PROCESS_SECONDS = SCAN_SECONDS + 120


def start(profile: Profile) -> None:
    """Start the scan detached; the profile goes through stdin, nothing keeps the caller's stdout open."""
    with suppress(OSError):
        process = subprocess.Popen(
            [sys.executable, "-P", "-m", __name__],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            text=True,
        )
        if process.stdin is not None:
            with process.stdin as pipe:
                pipe.write(json.dumps(to_json(profile)))


def main() -> int:
    from .routing import refresh_queue

    signal.alarm(PROCESS_SECONDS)
    profile = from_json(json.load(sys.stdin))
    try:
        refresh_queue(Client("", token_source=lambda: resolve_token(profile.auth)), profile)
    except GitHubError:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
