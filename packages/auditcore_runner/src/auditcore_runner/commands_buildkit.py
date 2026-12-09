"""CLI-Gruppe ``buildkit``: Zertifikate, Dienst und Runner-Zugang für Docker-Builds."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from . import buildkit, profile_io
from .profile import Profile, default_profile_path
from .validation import validate_buildkit


def _profile(args: argparse.Namespace) -> Profile:
    return profile_io.load(Path(args.profil) if args.profil else default_profile_path())


def _checked(profile: Profile) -> bool:
    """Netz- und BuildKit-Teil des Profils prüfen, bevor Zertifikate oder Container entstehen."""
    if not profile.buildkit.enabled:
        print("Fehler: BuildKit-Dienst ist im Profil aus (buildkit.aktiv).", file=sys.stderr)
        return False
    problems = validate_buildkit(profile)
    for problem in problems:
        print(f"Fehler {problem.field}: {problem.message}", file=sys.stderr)
    return not problems


def cmd_certificates(args: argparse.Namespace) -> int:
    profile = _profile(args)
    if not _checked(profile):
        return 1
    try:
        renewed = buildkit.ensure_certificates(profile, renew=args.erneuern, renew_ca=args.ca_erneuern)
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 1
    if renewed:
        print("erneuert: " + ", ".join(renewed))
        if "server" in renewed and args.neustart:
            return _restart_service()
        if "server" in renewed:
            print("buildkitd liest neue Zertifikate erst nach einem Neustart des Dienstes.")
    elif not args.still:
        print("Zertifikate gültig.")
    return 0


def _restart_service() -> int:
    """Laufenden Dienst neu starten (ein gestoppter bleibt gestoppt)."""
    command = ["systemctl", "--user", "try-restart", buildkit.UNIT]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"Fehler: {' '.join(command)}: {error}", file=sys.stderr)
        return 1
    if result.returncode != 0:
        print(f"Fehler: {' '.join(command)}: {result.stderr.strip()[:300]}", file=sys.stderr)
    return result.returncode


def prepare_service(profile: Profile) -> list[str] | None:
    """Alles für den Start vorbereiten; ``None`` bei Fehler (Meldung ohne Traceback auf stderr)."""
    if not _checked(profile):
        return None
    try:
        buildkit.ensure_certificates(profile)
        buildkit.write_service_files(profile)
        buildkit.prepare_volume(profile)
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return None
    return buildkit.run_args(profile)


def cmd_service(args: argparse.Namespace) -> int:
    command = prepare_service(_profile(args))
    if command is None:
        return 1
    os.execvp(command[0], command)  # noqa: S606 # pragma: no cover - fester Befehl aus dem Profil, keine Shell


def cmd_runner_args(args: argparse.Namespace) -> int:
    """Eine Zeile je Argument; der Supervisor hängt sie an ``docker run`` an."""
    for item in buildkit.runner_args(_profile(args), args.klasse):
        print(item)
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    profile = _profile(args)
    settings = profile.buildkit
    data = {
        "aktiv": settings.enabled,
        "endpunkt": settings.endpoint,
        "adresse": profile.buildkit_address(),
        "image": settings.image_ref(),
        "label": settings.label,
        "klassen": profile.buildkit_classes(),
        "cache_gb": settings.cache_gb,
        "uid": settings.uid,
        "dynamischer_bereich": profile.dynamic_range(),
        "zertifikate": str(buildkit.base_dir()) if buildkit.certificates_ready() else None,
        "umgebung_im_runner": buildkit.runner_env(profile),
    }
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return 0


def add_buildkit_commands(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    group = sub.add_parser("buildkit", help="BuildKit-Dienst für Docker-Builds der Runner").add_subparsers(
        dest="aktion", required=True
    )
    certificates = group.add_parser("zertifikate", help="mTLS-Zertifikate anlegen oder bei Bedarf erneuern")
    certificates.add_argument("--erneuern", action="store_true", help="Server- und Client-Zertifikat neu ausstellen")
    certificates.add_argument("--ca-erneuern", action="store_true", help="auch die CA neu erzeugen")
    certificates.add_argument("--still", action="store_true")
    certificates.add_argument("--neustart", action="store_true", help="Dienst bei neuem Server-Zertifikat neu starten")
    certificates.set_defaults(func=cmd_certificates)
    group.add_parser("dienst", help="buildkitd im Vordergrund starten (von systemd)").set_defaults(func=cmd_service)
    runner = group.add_parser("runner-argumente", help="docker-run-Argumente einer Klasse (für den Supervisor)")
    runner.add_argument("klasse")
    runner.set_defaults(func=cmd_runner_args)
    group.add_parser("anzeigen", help="Einstellungen und Endpunkt anzeigen").set_defaults(func=cmd_show)
