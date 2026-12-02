"""Installations-Tokens einer GitHub App holen und je Rechner teilen.

``auditcore-runner ziel`` und ``token`` laufen je Aufruf als eigener Prozess
(je wartender Instanz alle 20 s). Damit nicht jeder Aufruf ein neues Token
holt, liegt das zuletzt geholte im Zustandsverzeichnis (0600, Verzeichnis 0700).
"""

from __future__ import annotations

import contextlib
import json
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .github import Fetch, GitHubError
from .profile import Auth, expand, state_dir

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


def cache_path(auth: Auth) -> Path:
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


def _write_cache(target: Path, token: str, expires_at: str) -> None:
    temporary = target.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump({"token": token, "expires_at": expires_at}, handle)
    os.replace(temporary, target)


def cached_app_token(
    auth: Auth,
    fetch: Fetch,
    cache_file: Path,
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
    _private_directory(cache_file.parent)
    lock_path = cache_file.with_suffix(".lock")
    with lock_path.open("a", encoding="utf-8") as lock_file:
        _lock(lock_file, APP_TOKEN_LOCK_TIMEOUT if lock_timeout is None else lock_timeout)
        if not force:
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                expires = datetime.fromisoformat(str(cached["expires_at"]).replace("Z", "+00:00"))
                token = str(cached["token"])
                if token and expires - current >= minimum:
                    return token
            except (OSError, ValueError, KeyError, TypeError):
                pass
        token, expires_at = app_token_with_expiry(auth, fetch)
        # Token ist geholt; scheitert das Schreiben, entfällt nur das Teilen.
        with contextlib.suppress(OSError):
            _write_cache(cache_file, token, expires_at)
        return token


def app_token(auth: Auth, fetch: Fetch) -> str:
    """Installation token of a GitHub App (needs the optional ``PyJWT[crypto]``)."""
    return app_token_with_expiry(auth, fetch)[0]


def app_token_with_expiry(auth: Auth, fetch: Fetch) -> tuple[str, str]:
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
