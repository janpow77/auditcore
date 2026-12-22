"""``watch_allowed``: requests to GitHub are counted, and no running job is ever stopped."""

from __future__ import annotations

import shutil
import subprocess
from importlib.resources import files
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(not shutil.which("bash") or not shutil.which("jq"), reason="benötigt Bash und jq")

BASE = "repos/owner/one"
# Die Uhr läuft nur über sleep. ``top`` und ``github`` sagen je Zeitpunkt, was Docker und GitHub melden.
WORLD = r"""
echo 1000000 > uhr
now() { echo $(( $(< uhr) - 1000000 )); }
sleep() { echo $(( $(< uhr) + $1 )) > uhr; }
date() { cat uhr; }
timeout() { shift 3; command timeout -k 1 0.3 "$@"; }
kill() { [[ ! -e gestoppt ]] && (( $(now) < ENDE )); }
log() { echo "$*" >> protokoll; }
allowed() { [[ ! -e gesenkt ]]; }
registration_base() { if [[ -e wechsel ]]; then echo repos/owner/two; else echo "$1"; fi; }
release_placement() { echo x >> abgemeldet; }
refresh_token() { if [[ "${1:-}" == jetzt ]]; then echo x >> token; fi; }
github() { echo false; }
gh() {
  if [[ "$*" == *DELETE* ]]; then echo delete >> anfragen; loeschen; return; fi
  if [[ "$*" == *per_page=1* ]]; then echo liste >> anfragen; liste; return; fi
  echo status >> anfragen
  github
}
loeschen() { :; }
liste() { :; }
gone() { echo "gh: Not Found (HTTP 404)" >&2; return 1; }
"""
DOCKER = """#!/usr/bin/env bash
t=$(( $(< uhr) - 1000000 ))
frei() { echo Runner.Listener; }
belegt() { echo Runner.Listener; echo Runner.Worker; }
case "$1" in
  stop) echo "$t" >> gestoppt ;;
  top) %s ;;
esac
"""


def _watch(tmp_path: Path, top: str = "frei", setup: str = "", seconds: int = 400) -> dict[str, list[str]]:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    docker = tmp_path / "bin" / "docker"
    docker.parent.mkdir()
    docker.write_text(DOCKER % top, encoding="utf-8")
    docker.chmod(0o755)
    (tmp_path / "profil").write_text('{"ziel":{"art":"repo","name":"owner/one"}}', encoding="utf-8")
    harness = script.rsplit("\nwhile true; do", 1)[0] + WORLD + setup
    subprocess.run(
        ["bash", "-c", f"{harness}\nwatch_allowed 42 runner {BASE} 1", "supervisor", "cpu", "1"],
        cwd=tmp_path,
        env={
            "PATH": f"{docker.parent}:/usr/bin:/bin",
            "HOME": str(tmp_path),
            "AUDITCORE_RUNNER_PROFILE": "profil",
            "ENDE": str(seconds),
        },
        timeout=60,
        check=True,
    )
    names = ("anfragen", "gestoppt", "abgemeldet", "protokoll", "token")
    return {n: (tmp_path / n).read_text().splitlines() if (tmp_path / n).exists() else [] for n in names}


@pytest.mark.parametrize(("top", "expected"), [("frei", 4), ("belegt", 0)])
def test_requests_of_one_slot_per_hour(tmp_path: Path, top: str, expected: int) -> None:
    """Bis 0.1.27 waren es in beiden Fällen 180 Anfragen."""
    seen = _watch(tmp_path, top, seconds=3600)
    assert seen["anfragen"] == ["status"] * expected
    assert not seen["gestoppt"]


def test_running_job_releases_the_placement_once(tmp_path: Path) -> None:
    seen = _watch(tmp_path, "belegt", "touch wechsel gesenkt")
    assert (seen["abgemeldet"], seen["anfragen"], seen["gestoppt"]) == (["x"], [], [])


@pytest.mark.parametrize("reason", ["wechsel", "gesenkt"])
def test_free_runner_is_asked_deleted_then_stopped(tmp_path: Path, reason: str) -> None:
    seen = _watch(tmp_path, setup=f"touch {reason}")
    assert seen["anfragen"] == ["status", "delete"]
    assert seen["gestoppt"] == ["20"]
    # Beim Wechsel gilt der Platz schon für das neue Ziel und bleibt gemeldet.
    assert len(seen["abgemeldet"]) == (reason == "gesenkt")


@pytest.mark.parametrize("reason", ["wechsel", "gesenkt"])
@pytest.mark.parametrize(
    "github",
    [
        # GitHub kennt die Zuteilung schon, Runner.Worker startet erst nach 30 s.
        "github() { echo true; }",
        # Die Zuteilung fällt zwischen Abfrage und Löschen: GitHub lehnt das Löschen ab.
        "loeschen() { return 1; }",
        # GitHub antwortet nicht.
        "github() { return 1; }",
        # Unerwartete Antwort.
        "github() { echo null; }",
    ],
)
def test_job_assigned_before_the_worker_starts_is_not_stopped(tmp_path: Path, reason: str, github: str) -> None:
    top = "if (( t < 30 )); then frei; else belegt; fi"
    seen = _watch(tmp_path, top, f"touch {reason}\n{github}")
    assert not seen["gestoppt"]
    assert len(seen["anfragen"]) <= 2


def test_worker_starting_during_the_deletion_is_not_stopped(tmp_path: Path) -> None:
    top = "if [[ -e geloescht ]]; then belegt; else frei; fi"
    seen = _watch(tmp_path, top, "touch wechsel\nloeschen() { touch geloescht; }")
    assert seen["anfragen"] == ["status", "delete"]
    assert not seen["gestoppt"]


@pytest.mark.parametrize("failure", ["sleep 5", "exit 1", ":"])
@pytest.mark.parametrize("busy", ["true", "false"])
def test_unanswered_docker_top_never_stops_a_container(tmp_path: Path, failure: str, busy: str) -> None:
    """Hängt oder scheitert ``docker top``, entscheidet GitHub – und ohne lokalen Beleg wird nie gestoppt."""
    seen = _watch(tmp_path, failure, f"touch wechsel gesenkt\ngithub() {{ echo {busy}; }}", seconds=100)
    assert not seen["gestoppt"]
    assert ("delete" in seen["anfragen"]) is (busy == "false")
    assert len(seen["abgemeldet"]) == (busy == "true")


def test_deleted_runner_is_stopped_once_docker_answers_again(tmp_path: Path) -> None:
    seen = _watch(tmp_path, "if (( t < 70 )); then exit 1; else frei; fi", "touch wechsel")
    assert seen["gestoppt"] == ["80"]
    assert seen["anfragen"].count("delete") == 1


def test_dead_registration_frees_the_slot(tmp_path: Path) -> None:
    seen = _watch(tmp_path, setup="github() { gone; }", seconds=1000)
    assert seen["gestoppt"] == ["900"]
    assert seen["anfragen"] == ["status", "liste"]
    assert "besteht bei GitHub nicht mehr" in seen["protokoll"][0]


def test_missing_registration_never_stops_a_running_job(tmp_path: Path) -> None:
    top = "if [[ -e gefragt ]]; then belegt; else frei; fi"
    seen = _watch(tmp_path, top, "github() { touch gefragt; gone; }", seconds=1000)
    assert seen["anfragen"] == ["status", "liste"]
    assert not seen["gestoppt"]


def test_404_without_permission_is_no_dead_registration(tmp_path: Path) -> None:
    """GitHub meldet fehlende Rechte ebenfalls als 404."""
    seen = _watch(tmp_path, setup="github() { gone; }\nliste() { return 1; }", seconds=1000)
    assert not seen["gestoppt"]
    assert seen["token"] == ["x"]
    assert len(seen["anfragen"]) == 6


def test_unreachable_github_is_asked_three_times_per_check(tmp_path: Path) -> None:
    seen = _watch(tmp_path, setup="github() { return 1; }", seconds=1900)
    assert not seen["gestoppt"]
    assert len(seen["anfragen"]) == 6


def test_container_carries_the_runner_name() -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    assert 'args+=(--label "auditcore-runner.name=$runner_name")' in script
    assert 'runner_name="$(jq -r \'.runner.name // empty\' <<<"$response")"' in script
