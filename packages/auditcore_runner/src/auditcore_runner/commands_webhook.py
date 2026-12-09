"""CLI group ``webhook``: receiver, idempotent setup of the GitHub App webhook and a check.

``einrichten`` only shows its plan unless ``--anwenden`` is given. With it, it
creates the secret file (kept if present), writes ``webhook.json`` and sets URL
and secret of the App webhook with the App JWT (``PATCH /app/hook/config``).
GitHub offers no REST call to subscribe App events or to switch the webhook
on; both are printed as the remaining manual steps when they are missing.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlparse

from . import github, profile_io, webhook, webhook_server
from .profile import Auth, Profile, default_profile_path

EVENT = "workflow_job"


def _profile_path(args: argparse.Namespace) -> Path:
    return Path(args.profil) if args.profil else default_profile_path()


def _log(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def _app_call(
    auth: Auth, method: str, path: str, body: dict[str, object] | None = None, fetch: github.Fetch | None = None
) -> dict[str, object]:
    """One call to an ``/app`` endpoint with the App JWT; the answer never contains the secret."""
    if auth.kind != "app":
        raise github.GitHubError("Webhook-Einrichtung braucht eine GitHub App im Profil (auth.art = app)")
    headers = {
        "Authorization": f"Bearer {github.app_jwt(auth)}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    data = json.dumps(body).encode() if body is not None else None
    if data is not None:
        headers["Content-Type"] = "application/json"
    status, _, raw = (fetch or github._https)(method, path, headers, data)
    if status != 200:
        raise github.GitHubError(f"{method} {path}: HTTP {status}")
    parsed = json.loads(raw or b"{}")
    return parsed if isinstance(parsed, dict) else {}


def app_overview(auth: Auth, fetch: github.Fetch | None = None) -> dict[str, object]:
    """Read only: subscribed events, Actions permission and webhook URL of the App."""
    app = _app_call(auth, "GET", "/app", fetch=fetch)
    hook = _app_call(auth, "GET", "/app/hook/config", fetch=fetch)
    events = app.get("events")
    permissions = app.get("permissions")
    return {
        "app": app.get("slug"),
        "ereignis_abonniert": isinstance(events, list) and EVENT in events,
        "actions_recht": permissions.get("actions") if isinstance(permissions, dict) else None,
        "url": hook.get("url"),
        "content_type": hook.get("content_type"),
        "secret_gesetzt": bool(hook.get("secret")),
    }


def manual_steps(overview: dict[str, object]) -> list[str]:
    """What only the App settings page can do (no REST API for it)."""
    slug = overview.get("app") or "<app>"
    page = f"https://github.com/settings/apps/{slug}"
    steps: list[str] = []
    if overview.get("actions_recht") not in ("read", "write"):
        steps.append(f"{page}/permissions: Repository permissions → Actions: Read-only (Installation bestätigen)")
    if not overview.get("ereignis_abonniert"):
        steps.append(f"{page}/permissions: Subscribe to events → „Workflow job“ ankreuzen und speichern")
    steps.append(f"{page}: Webhook → „Active“ angekreuzt lassen bzw. ankreuzen (per REST nicht prüfbar)")
    steps.append(f"{page}/advanced: Recent Deliveries – der Ping bzw. erste workflow_job muss 200 liefern")
    return steps


def _check_url(url: str, settings: webhook.Settings) -> str | None:
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        return "URL muss mit https:// beginnen"
    if parsed.path != settings.path:
        return f"URL-Pfad {parsed.path or '/'} passt nicht zu pfad {settings.path}"
    return None


def cmd_listen(args: argparse.Namespace) -> int:  # pragma: no cover - blocking server
    settings = webhook.load_settings()
    webhook.load_secret()
    receiver = webhook_server.Receiver(_profile_path(args), settings, log=_log)
    _log(f"Webhook-Empfänger: http://{settings.address}:{settings.port}{settings.path}")
    webhook_server.serve(receiver)
    return 0


def _settings_from(args: argparse.Namespace) -> webhook.Settings:
    current = webhook.load_settings()
    return replace(
        current,
        address=args.adresse or current.address,
        port=args.port or current.port,
        path=args.pfad or current.path,
    )


def cmd_setup(args: argparse.Namespace, fetch: github.Fetch | None = None) -> int:
    profile: Profile = profile_io.load(_profile_path(args))
    settings = _settings_from(args)
    problem = _check_url(args.url, settings)
    if problem:
        print(f"Fehler: {problem}", file=sys.stderr)
        return 2
    secret_file = webhook.secret_path()
    secret_action = "neu erzeugen" if args.neues_secret or not secret_file.exists() else "vorhandenes nutzen"
    plan = [
        f"Secret {secret_file} (0600): {secret_action}",
        f"Einstellungen {webhook.settings_path()}: {json.dumps(webhook.settings_json(settings))}",
        f"GitHub App: PATCH /app/hook/config url={args.url} content_type=json insecure_ssl=0 secret=<Datei>",
        "Unit auditcore-runner-webhook.service: danach `auditcore-runner runner install`",
        f"Tunnel: öffentliche URL {args.url} → http://{settings.address}:{settings.port}{settings.path}",
    ]
    for line in plan:
        print(f"- {line}")
    if not args.anwenden:
        print("Trockenlauf: nichts geändert. Mit --anwenden ausführen.")
        return 0
    # Ein neues Secret wird erst gespeichert, wenn GitHub es angenommen hat; scheitert der
    # PATCH, bleiben Datei und Empfänger beim alten Secret (keine Signaturfehler).
    fresh = args.neues_secret or not secret_file.exists()
    secret = webhook.new_secret() if fresh else webhook.load_secret(secret_file).decode()
    body: dict[str, object] = {"url": args.url, "content_type": "json", "insecure_ssl": "0", "secret": secret}
    _app_call(profile.auth, "PATCH", "/app/hook/config", body, fetch=fetch)
    if fresh:
        webhook.store_secret(secret, secret_file)
    profile_io.write_atomic(webhook.settings_path(), json.dumps(webhook.settings_json(settings), indent=2) + "\n")
    overview = app_overview(profile.auth, fetch=fetch)
    print("App-Webhook gesetzt. Verbleibend in den App-Einstellungen:")
    for step in manual_steps(overview):
        print(f"- {step}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    result: dict[str, object] = {
        "einstellungen": webhook.settings_json(webhook.load_settings()),
        "zustand": webhook.summary(),
    }
    if args.github:
        overview = app_overview(profile_io.load(_profile_path(args)).auth)
        result["github_app"] = overview
        result["offen"] = manual_steps(overview)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def add_webhook_commands(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    group = sub.add_parser("webhook", help="workflow_job-Webhooks der GitHub App (sofortige Nachfrage)")
    actions = group.add_subparsers(dest="aktion", required=True)
    actions.add_parser("lauschen", help="Empfänger starten (von systemd gestartet)").set_defaults(func=cmd_listen)
    setup = actions.add_parser("einrichten", help="Secret, Einstellungen und App-Webhook (Trockenlauf ohne --anwenden)")
    setup.add_argument("--url", required=True, help="öffentliche HTTPS-URL, z. B. https://<host>/github/webhook")
    setup.add_argument("--adresse", help="lokale Adresse des Empfängers (Standard 127.0.0.1)")
    setup.add_argument("--port", type=int, help=f"lokaler Port (Standard {webhook.DEFAULT_PORT})")
    setup.add_argument("--pfad", help=f"Pfad (Standard {webhook.DEFAULT_PATH})")
    setup.add_argument("--neues-secret", action="store_true", help="Secret neu erzeugen (Rotation)")
    setup.add_argument("--anwenden", action="store_true", help="wirklich ausführen")
    setup.set_defaults(func=cmd_setup)
    check = actions.add_parser("pruefen", help="Zustand des Empfängers, mit --github auch die App (nur lesend)")
    check.add_argument("--github", action="store_true")
    check.set_defaults(func=cmd_check)
