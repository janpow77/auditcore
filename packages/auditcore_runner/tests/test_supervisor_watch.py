"""``watch_allowed``: requests to GitHub are counted, and no running job is ever stopped."""

from __future__ import annotations

import os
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
    assert seen["gestoppt"] == ["25"]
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
    assert len(seen["gestoppt"]) == 1 and int(seen["gestoppt"][0]) >= 70
    assert seen["anfragen"].count("delete") == 1


def test_worker_starting_seconds_after_the_deletion_is_not_stopped(tmp_path: Path) -> None:
    """Zwischen Löschen und letzter lokaler Prüfung liegen 5 s."""
    top = "if (( t < 23 )); then frei; else belegt; fi"
    seen = _watch(tmp_path, top, "touch wechsel")
    assert seen["anfragen"] == ["status", "delete"]
    assert not seen["gestoppt"]


def test_dead_registration_frees_the_slot_after_the_second_answer(tmp_path: Path) -> None:
    seen = _watch(tmp_path, setup="github() { now >> zeiten; gone; }", seconds=1100)
    first, second = (int(moment) for moment in (tmp_path / "zeiten").read_text().split())
    assert first == 900 and second - first >= 20
    assert seen["gestoppt"] == [str(second)]
    assert "besteht bei GitHub nicht mehr" in seen["protokoll"][-1]


@pytest.mark.parametrize("reason", [":", "touch wechsel", "touch gesenkt"])
def test_a_single_404_does_not_stop_a_living_runner(tmp_path: Path, reason: str) -> None:
    """Danach kennt GitHub den Runner wieder; er hat gerade einen Auftrag bekommen."""
    setup = f"{reason}\ngithub() {{ if [[ -e gefragt ]]; then echo true; else touch gefragt; gone; fi; }}"
    assert not _watch(tmp_path, setup=setup, seconds=1100)["gestoppt"]


def test_missing_registration_never_stops_a_running_job(tmp_path: Path) -> None:
    top = "if [[ -e gefragt ]]; then belegt; else frei; fi"
    seen = _watch(tmp_path, top, "github() { touch gefragt; gone; }", seconds=1100)
    assert seen["anfragen"] == ["status", "liste"]
    assert not seen["gestoppt"]


@pytest.mark.parametrize("setup", ["touch wechsel", "touch wechsel\ngithub() { gone; }"])
def test_container_without_listener_is_stopped_after_five_minutes(tmp_path: Path, setup: str) -> None:
    """Registrierung weg, Docker antwortet, aber der Listener ist abgestürzt."""
    seen = _watch(tmp_path, "if (( t < 25 )); then frei; else :; fi", setup, seconds=1000)
    assert len(seen["gestoppt"]) == 1 and 325 <= int(seen["gestoppt"][0]) <= 400
    assert any("weder Runner.Listener noch Runner.Worker" in line for line in seen["protokoll"])


def test_silence_counts_only_while_docker_answers(tmp_path: Path) -> None:
    top = "if (( t < 25 )); then frei; elif (( t < 700 )); then exit 1; else :; fi"
    seen = _watch(tmp_path, top, "touch wechsel", seconds=1200)
    assert int(seen["gestoppt"][0]) >= 1000


GPU_CHECK = "GPU=karte\nprogramm() {{ if (( $(now) < 100 )); then {early}; fi; {late}; }}\nPROGRAM=programm"


@pytest.mark.parametrize("early", ["return 127", "return 1", "return 2", "return 124"])
def test_failed_gpu_check_never_evicts(tmp_path: Path, early: str) -> None:
    """Während einer Installation fehlt das Programm kurz (127)."""
    seen = _watch(tmp_path, "belegt", GPU_CHECK.format(early=early, late="return 0"))
    assert not seen["gestoppt"]
    assert len([line for line in seen["protokoll"] if "GPU-Prüfung gescheitert" in line]) == 1


def test_user_priority_evicts_a_running_job(tmp_path: Path) -> None:
    seen = _watch(tmp_path, "belegt", GPU_CHECK.format(early="return 0", late="return 10"))
    assert seen["gestoppt"] == ["100"]


def test_404_without_permission_is_no_dead_registration(tmp_path: Path) -> None:
    """GitHub meldet fehlende Rechte ebenfalls als 404."""
    seen = _watch(tmp_path, setup="github() { gone; }\nliste() { return 1; }", seconds=1000)
    assert not seen["gestoppt"]
    assert seen["token"] == ["x"]


@pytest.mark.parametrize("failure", ["github() { return 1; }", "loeschen() { return 1; }"])
def test_requests_are_stretched_while_github_fails(tmp_path: Path, failure: str) -> None:
    """Ohne Streckung wären es 180 Runden mit ein bis zwei Anfragen."""
    seen = _watch(tmp_path, setup=f"touch wechsel\n{failure}", seconds=3600)
    assert not seen["gestoppt"]
    assert 10 <= seen["anfragen"].count("status") <= 16
    assert seen["anfragen"].count("delete") <= 16


def test_switch_follows_soon_after_github_recovers(tmp_path: Path) -> None:
    setup = "touch wechsel\ngithub() { if (( $(now) < 500 )); then return 1; else echo false; fi; }"
    seen = _watch(tmp_path, setup=setup, seconds=1000)
    assert 500 <= int(seen["gestoppt"][0]) <= 830


def _main_loop(tmp_path: Path, update: str) -> str:
    """Runs the real script; ``update`` happens during the first of three jobs."""
    script = tmp_path / "supervisor.sh"
    text = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    functions, loop = text.rsplit("\nwhile true; do", 1)
    stubs = f"""
wait_for_prerequisites() {{ :; }}
allowed() {{ return 0; }}
sleep() {{ :; }}
run_one_job() {{
  echo auftrag >> ablauf
  if [[ "$(wc -l < ablauf)" == 1 ]]; then {update}; fi
  if [[ "$(wc -l < ablauf)" == 3 ]]; then echo ende >> ablauf; exit 7; fi
}}
"""
    script.write_text(functions + stubs + "\nwhile true; do" + loop, encoding="utf-8")
    program = tmp_path / "programm"
    program.write_text("#!/bin/sh\n", encoding="utf-8")
    program.chmod(0o755)
    environment = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "XDG_RUNTIME_DIR": str(tmp_path),
        "AUDITCORE_RUNNER_PROFILE": "profil",
        "AUDITCORE_RUNNER_PROGRAM": str(program),
    }
    result = subprocess.run(
        ["bash", str(script), "cpu", "1"], cwd=tmp_path, env=environment, timeout=30, check=False, capture_output=True
    )
    return f"{result.returncode} {(tmp_path / 'ablauf').read_text().split()}"


@pytest.mark.parametrize(
    ("update", "expected"),
    [
        ("cp supervisor.sh neu; echo '# neu' >> neu; mv neu supervisor.sh", "0 ['auftrag']"),
        # Gleicher Inhalt, neue Datei: nichts zu tun.
        ("cp supervisor.sh neu; mv neu supervisor.sh", "7 ['auftrag', 'auftrag', 'auftrag', 'ende']"),
        # Mitten in der Installation fehlt die Datei oder das Programm.
        ("mv supervisor.sh weg", "7 ['auftrag', 'auftrag', 'auftrag', 'ende']"),
        (
            "cp supervisor.sh neu; echo '# neu' >> neu; mv neu supervisor.sh; rm programm",
            "7 ['auftrag', 'auftrag', 'auftrag', 'ende']",
        ),
    ],
)
def test_new_version_takes_over_between_two_jobs(tmp_path: Path, update: str, expected: str) -> None:
    assert _main_loop(tmp_path, update) == expected


def test_container_carries_the_runner_name() -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    assert 'args+=(--label "auditcore-runner.name=$runner_name")' in script
    assert 'runner_name="$(jq -r \'.runner.name // empty\' <<<"$response")"' in script
