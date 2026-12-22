"""Queue scan in its own process with a hard time limit.

Runner slots start it detached (:func:`start`). The status service waits for it
(:func:`run`): systemd ends a oneshot unit's remaining processes with the unit,
so a detached scan would not survive there. The scan lock of
:mod:`_routing_cache` keeps it to one scan per machine.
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

# Zuschlag zur Lesezeit für Token, Einzelabfragen und Schreiben. Danach beendet das
# Betriebssystem den Prozess und gibt damit die Abfragesperre frei.
MARGIN_SECONDS = 90


def _command(seconds: int) -> list[str]:
    return [sys.executable, "-P", "-m", __name__, str(seconds)]


def start(profile: Profile) -> None:
    """Start the scan detached; the profile goes through stdin, nothing keeps the caller's stdout open."""
    with suppress(OSError):
        process = subprocess.Popen(
            _command(SCAN_SECONDS),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            text=True,
        )
        if process.stdin is not None:
            with process.stdin as pipe:
                pipe.write(json.dumps(to_json(profile)))


def run(profile: Profile, seconds: int) -> None:
    """Scan and wait for it; the result is in the queue files, the reason of a failure too."""
    with suppress(OSError, subprocess.TimeoutExpired):
        subprocess.run(
            _command(seconds),
            input=json.dumps(to_json(profile)),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=seconds + MARGIN_SECONDS + 5,
            check=False,
        )


def main(arguments: list[str]) -> int:
    from .routing import refresh_queue

    seconds = int(arguments[0])
    signal.alarm(seconds + MARGIN_SECONDS)
    profile = from_json(json.load(sys.stdin))
    client = Client("", token_source=lambda: resolve_token(profile.auth), scan_seconds=seconds)
    try:
        refresh_queue(client, profile)
    except GitHubError:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
