"""Demand per repository and class from GitHub ``workflow_job`` webhooks.

The receiver (:mod:`webhook_server`) verifies ``X-Hub-Signature-256`` with a
secret file (0600, ``~/.config/auditcore-runner/webhook-secret``, never in the
profile), drops replays by ``X-GitHub-Delivery`` and keeps the waiting jobs of
the profile's classes in ``~/.local/state/auditcore-runner/webhook/zustand.json``
(contract ``auditcore-runner/webhook/1``).

Routing (:func:`routing.cached_queued_by_repo`) prefers this state while events
arrive; the polling scan then runs rarely (``abgleich_s``, default 15 min) and
corrects the state. Without recent events everything works as before.

Optional settings in ``~/.config/auditcore-runner/webhook.json`` (no secrets)::

    {"adresse": "127.0.0.1", "port": 8471, "pfad": "/github/webhook",
     "abgleich_s": 900, "frisch_s": 1800}
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import time
from dataclasses import dataclass
from pathlib import Path

from .profile import config_dir, state_dir
from .profile_io import write_atomic
from .webhook_state import (
    GRACE_SECONDS,
    IGNORED_KEEP_SECONDS,
    JOB_MAX_AGE,
    KEEP_SECONDS,
    MAX_DELIVERIES,
    MISSES_TO_DROP,
    SCHEMA,
    Job,
    State,
    active,
    apply_event,
    counts,
    load_state,
    locked_state,
    prune,
    reconcile,
    state_from_json,
    state_path,
    state_to_json,
)

DEFAULT_PORT = 8471
DEFAULT_PATH = "/github/webhook"
DELIVERY_ID = re.compile(r"^[0-9A-Za-z-]{1,100}$")

# Zustand und Abgleich stehen in webhook_state; hier für bestehende Aufrufer wieder exportiert.
__all__ = [
    "GRACE_SECONDS",
    "IGNORED_KEEP_SECONDS",
    "JOB_MAX_AGE",
    "KEEP_SECONDS",
    "MAX_DELIVERIES",
    "MISSES_TO_DROP",
    "SCHEMA",
    "Job",
    "State",
    "active",
    "apply_event",
    "counts",
    "load_state",
    "locked_state",
    "prune",
    "reconcile",
    "state_from_json",
    "state_path",
    "state_to_json",
]


class WebhookError(RuntimeError):
    """Setup or secret problem; the message never contains the secret."""


def secret_path() -> Path:
    return config_dir() / "webhook-secret"


def settings_path() -> Path:
    return config_dir() / "webhook.json"


def trigger_path() -> Path:
    """Touched on new demand; supervisors poll it (``AUDITCORE_RUNNER_TRIGGER``)."""
    return state_dir() / "webhook" / "ausloeser"


@dataclass(frozen=True)
class Settings:
    address: str = "127.0.0.1"
    port: int = DEFAULT_PORT
    path: str = DEFAULT_PATH
    scan_seconds: int = 900
    fresh_seconds: int = 1800


def _positive(value: object, default: int, minimum: int) -> int:
    if isinstance(value, int) and not isinstance(value, bool) and value >= minimum:
        return value
    return default


def load_settings(path: Path | None = None) -> Settings:
    """Settings file or defaults; invalid fields fall back to their default."""
    try:
        raw = json.loads((path or settings_path()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    base = Settings()
    address = raw.get("adresse")
    route = raw.get("pfad")
    return Settings(
        address=address if isinstance(address, str) and address else base.address,
        port=min(_positive(raw.get("port"), base.port, 1), 65535),
        path=route if isinstance(route, str) and route.startswith("/") else base.path,
        scan_seconds=_positive(raw.get("abgleich_s"), base.scan_seconds, 60),
        fresh_seconds=_positive(raw.get("frisch_s"), base.fresh_seconds, 300),
    )


def settings_json(settings: Settings) -> dict[str, object]:
    return {
        "adresse": settings.address,
        "port": settings.port,
        "pfad": settings.path,
        "abgleich_s": settings.scan_seconds,
        "frisch_s": settings.fresh_seconds,
    }


def load_secret(path: Path | None = None) -> bytes:
    """The shared secret; refuses files readable by group or others."""
    target = path or secret_path()
    try:
        mode = target.stat().st_mode & 0o777
        value = target.read_bytes().strip()
    except OSError as error:
        raise WebhookError(f"Webhook-Secret fehlt: {target}") from error
    if mode & 0o077:
        raise WebhookError(f"Webhook-Secret {target} ist für andere lesbar (Modus {mode:o}, erwartet 600)")
    if len(value) < 20:
        raise WebhookError(f"Webhook-Secret {target} ist zu kurz")
    return value


def new_secret() -> str:
    return secrets.token_hex(32)


def store_secret(value: str, path: Path | None = None) -> None:
    """Write the secret atomically (0600, directory 0700)."""
    target = path or secret_path()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_atomic(target, value + "\n", mode=0o600)


def create_secret(path: Path | None = None, *, rotate: bool = False) -> bool:
    """Write a new random secret (0600); keeps an existing one unless ``rotate``."""
    target = path or secret_path()
    if target.exists() and not rotate:
        return False
    store_secret(new_secret(), target)
    return True


def signature_valid(secret: bytes, body: bytes, header: str | None) -> bool:
    """``X-Hub-Signature-256: sha256=<hex>`` over the raw body (constant-time compare)."""
    # compare_digest verlangt ASCII-Text; alles andere ist ohnehin keine gültige Signatur.
    if not header or not header.isascii() or not header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.strip())


def touch_trigger(path: Path | None = None) -> None:
    """Wake supervisors: content changes on every new job (they compare, not mtime)."""
    target = path or trigger_path()
    write_atomic(target, f"{time.time_ns()}\n", mode=0o600)


def configured() -> bool:
    """A receiver is set up on this machine (secret present)."""
    return secret_path().exists()


def summary(settings: Settings | None = None, now: float | None = None) -> dict[str, object]:
    """Short status block for ``runner status`` and ``webhook pruefen`` (no secret)."""
    chosen = settings or load_settings()
    state = load_state()
    current = time.time() if now is None else now
    return {
        "eingerichtet": configured(),
        "aktiv": active(state, chosen, current),
        "letztes_ereignis_vor_s": int(current - state.last_event) if state and state.last_event else None,
        "abgleich_vor_s": int(current - state.reconciled) if state and state.reconciled else None,
        "korrekturen_letzter_abgleich": state.corrections if state else None,
        "verpasst_letzter_abgleich": state.missed if state else None,
        "wartende_jobs": len(state.jobs) if state else None,
        "abgleich_s": chosen.scan_seconds,
    }
