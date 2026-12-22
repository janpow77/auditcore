from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import replace
from importlib.resources import files
from pathlib import Path

import pytest

from auditcore_runner import anwenden, cli, install, install_netz, profile_io
from auditcore_runner.hardware import HostFacts
from auditcore_runner.profile import Profile, TargetSource
from auditcore_runner.validation import validate


@pytest.fixture
def workstation() -> Profile:
    text = files("auditcore_runner").joinpath("data", "beispiele", "workstation-2gpu.json").read_text(encoding="utf-8")
    return profile_io.from_json(json.loads(text))


def test_program_path_uses_console_script_beside_python(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    binary_dir = tmp_path / "bin"
    binary_dir.mkdir()
    executable = binary_dir / "auditcore-runner"
    executable.touch()
    monkeypatch.setattr(install.shutil, "which", lambda _name: None)
    monkeypatch.setattr(install.sys, "executable", str(binary_dir / "python"))

    assert install.program_path() == str(executable)


def test_program_path_fails_closed_without_console_script(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(install.shutil, "which", lambda _name: None)
    monkeypatch.setattr(install.sys, "executable", str(tmp_path / "bin" / "python"))

    with pytest.raises(FileNotFoundError, match="console script"):
        install.program_path()


def test_plan_renders_units_without_placeholders(workstation: Profile, tmp_path: Path) -> None:
    changes = install.plan(workstation, tmp_path / "profil.json")
    names = {c.path.name for c in changes}
    assert {
        "auditcore-runner-cpu-gross@.service",
        "auditcore-runner-gpu-16gb@.service",
        "auditcore-runner-status.timer",
        "auditcore-runner-regler.service",
        "auditcore-ci-firewall.sh",
        "firewall-installieren.sh",
    } <= names
    unit = next(c.new for c in changes if c.path.name == "auditcore-runner-cpu-gross@.service")
    assert "Nice=19" in unit and "CPUWeight=idle" in unit and "IOWeight=10" in unit
    assert "supervisor cpu-gross %i" in unit and "soll.json" in unit
    for change in changes:
        assert not re.search(r"\$\{[a-z_]+\}", change.new), change.path  # template fields are lower case


def test_firewall_script_blocks_private_ranges(workstation: Profile) -> None:
    script = install.render_firewall(workstation)["auditcore-ci-firewall.sh"]
    assert 'SUBNET="172.30.250.0/24"' in script and 'BRIDGE="br-auditcore-ci"' in script
    for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10"):
        assert net in script
    assert install.firewall_command().startswith("sudo bash ") and install.firewall_command().endswith(
        "firewall-installieren.sh"
    )


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck nicht installiert")
def test_rendered_scripts_pass_shellcheck(workstation: Profile, tmp_path: Path) -> None:
    for name, text in install.render_firewall(workstation).items():
        if name.endswith(".sh"):
            script = tmp_path / name
            script.write_text(text, encoding="utf-8")
            result = subprocess.run(["shellcheck", str(script)], capture_output=True, text=True, check=False)
            assert result.returncode == 0, result.stdout
    supervisor = files("auditcore_runner").joinpath("data", "supervisor.sh")
    result = subprocess.run(["shellcheck", str(supervisor)], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout


@pytest.mark.skipif(not shutil.which("bash") or not shutil.which("jq"), reason="Supervisor benötigt Bash und jq")
@pytest.mark.parametrize("backend", ["jit", "scaleset"])
def test_supervisor_keeps_registration_target(tmp_path: Path, backend: str) -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    functions, _ = script.rsplit("\nwhile true; do", 1)
    harness = (
        functions
        + r"""
registration_base() { echo repos/example/project; }
registration_bases() { echo repos/example/other; echo repos/example/project; }
cfg() { echo 1; }
gh() {
  echo "$*" >> calls
  if [[ "$*" == "api repos/example/project --silent" ]]; then return 0; fi
  cat >/dev/null
  [[ "$*" == *"repos/example/project/actions/runners/generate-jitconfig"* ]] || return 1
  echo '{"runner":{"id":42},"encoded_jit_config":"test"}'
}
program() { echo '{"runner":{"id":42},"encoded_jit_config":"test"}'; }
PROGRAM=program
container_args() { args=(); }
docker() { :; }
watch_allowed() { :; }
remove_registration() { printf '%s %s' "$1" "$2" > removed; }
run_one_job
"""
    )
    subprocess.run(
        ["bash", "-c", harness, "supervisor", "cpu", "1"],
        cwd=tmp_path,
        env={
            "PATH": "/usr/bin:/bin",
            "AUDITCORE_RUNNER_PROFILE": "test",
            "AUDITCORE_RUNNER_BACKEND": backend,
            "XDG_RUNTIME_DIR": str(tmp_path),
        },
        check=True,
    )
    assert (tmp_path / "removed").read_text() == "42 repos/example/project"
    calls = (tmp_path / "calls").read_text().splitlines()
    assert calls[0] == "api repos/example/project --silent"
    assert len(calls) == (2 if backend == "jit" else 1)


def test_supervisor_persists_cargo_cache_per_runner_instance() -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")

    assert '--init --rm --name "$container"' in script
    assert "auditcore-runner-cargo-$CLASS-$INSTANCE:/home/runner/.cargo" in script
    assert "--env CARGO_HOME=/home/runner/.cargo" in script


def test_static_source_has_no_regulator_and_empty_pool(workstation: Profile, tmp_path: Path) -> None:
    static = replace(workstation, source=TargetSource("statisch"))
    changes = install.plan(static, tmp_path / "p.json")
    assert "auditcore-runner-regler.service" not in {c.path.name for c in changes}
    unit = next(c.new for c in changes if c.path.name == "auditcore-runner-cpu-gross@.service")
    assert "AUDITCORE_RUNNER_POOL=\n" in unit


def test_steps_enable_up_to_maximum_and_never_stop(workstation: Profile) -> None:
    steps = [s.text() for s in install.instance_steps(workstation)]
    assert "systemctl --user enable --now auditcore-runner-cpu-gross@3.service" in steps
    assert not any("stop" in s or "disable" in s for s in steps)
    docker = [s.text() for s in install.docker_steps(workstation, has_image=False, has_network=False)]
    assert docker[0].startswith("docker build") and "com.docker.network.bridge.name=br-auditcore-ci" in docker[1]


def test_network_mtu_only_when_set(workstation: Profile) -> None:
    def create(profile: Profile) -> str:
        return install.docker_steps(profile, has_image=True, has_network=False)[0].text()

    assert "driver.mtu" not in create(workstation) and "mtu" not in profile_io.dumps(workstation)
    tunnel = replace(workstation, network=replace(workstation.network, mtu=1280))
    assert "--opt com.docker.network.driver.mtu=1280" in create(tunnel)
    assert profile_io.from_json(json.loads(profile_io.dumps(tunnel))).network.mtu == 1280


@pytest.mark.parametrize(("mtu", "valid"), [(1280, True), (9000, True), (1279, False), (9001, False), (-1, False)])
def test_network_mtu_limits(workstation: Profile, workstation_facts: HostFacts, mtu: int, valid: bool) -> None:
    changed = replace(workstation, network=replace(workstation.network, mtu=mtu))
    assert ("netz.mtu" in {p.field for p in validate(changed, workstation_facts)}) is not valid


def test_existing_network_with_other_mtu_is_reported(
    workstation: Profile, workstation_facts: HostFacts, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    tunnel = replace(workstation, network=replace(workstation.network, mtu=1280))
    assert "MTU 1500" in install_netz.mtu_hints(tunnel, lambda name: 1500)[0]
    assert install_netz.mtu_hints(tunnel, lambda name: 1280) == install_netz.mtu_hints(tunnel, lambda name: None) == []
    assert install_netz.mtu_hints(workstation, lambda name: pytest.fail("ohne Angabe keine Abfrage")) == []
    for code, text, expected in ((0, "\n", 1500), (0, "1280\n", 1280), (1, "", None)):
        done = subprocess.CompletedProcess([], code, text, "")
        monkeypatch.setattr(install_netz.subprocess, "run", lambda *a, _done=done, **k: _done)
        assert install_netz.network_mtu("netz") == expected
    monkeypatch.setattr(install_netz, "network_mtu", lambda name: 1500)
    assert any("MTU 1500" in hint for hint in install.hints(tunnel, (tmp_path,), lambda name: None))
    raw = json.loads(profile_io.dumps(tunnel))
    assert "hinweise" in anwenden.evaluate(raw, tmp_path / "p.json", workstation_facts)[1]


def test_docker_without_answer_gives_no_mtu(monkeypatch: pytest.MonkeyPatch) -> None:
    for error in (FileNotFoundError("docker"), subprocess.TimeoutExpired("docker", 30)):

        def fail(*args: object, _error: Exception = error, **options: object) -> None:
            raise _error

        monkeypatch.setattr(install_netz.subprocess, "run", fail)
        assert install_netz.network_mtu("netz") is None


def test_invalid_subnet_gives_no_addresses(workstation: Profile) -> None:
    broken = replace(
        workstation,
        network=replace(workstation.network, subnet="kein-netz"),
        buildkit=replace(workstation.buildkit, enabled=True, address=""),
    )
    assert broken.buildkit_address() == "" and broken.dynamic_range() == ""
    single = replace(broken, network=replace(broken.network, subnet="10.0.0.1/32"))
    assert single.dynamic_range() == ""


def test_uninstall_dry_run_runs_nothing(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(install, "run_steps", lambda steps: pytest.fail("Trockenlauf darf nichts ausführen"))
    monkeypatch.setattr(install, "remove_paths", lambda paths: pytest.fail("Trockenlauf darf nichts löschen"))
    monkeypatch.setattr(install, "uninstall_steps", lambda: [install.Step(("systemctl", "--user", "x"), "Test")])
    monkeypatch.setattr(install, "uninstall_files", lambda everything: [Path("/nicht/vorhanden")])
    assert cli.main(["runner", "uninstall", "--trockenlauf"]) == 0
    printed = capsys.readouterr().out
    assert "$ systemctl --user x" in printed and "entfernen: /nicht/vorhanden" in printed


def test_write_changes_and_diff(workstation: Profile, tmp_path: Path) -> None:
    changes = install.plan(workstation, tmp_path / "p.json")
    written = install.write_changes(changes)
    assert written and all(path.exists() for path in written)
    assert not any(c.changed for c in install.plan(workstation, tmp_path / "p.json"))
    script = next(p for p in written if p.name == "auditcore-ci-firewall.sh")
    assert script.stat().st_mode & 0o111
    first = changes[0]
    assert first.diff().startswith("---")


def test_uninstall_lists_paths(tmp_path: Path) -> None:
    unit = install.unit_dir() / "auditcore-runner-cpu@.service"
    unit.parent.mkdir(parents=True)
    unit.write_text("x", encoding="utf-8")
    paths = install.uninstall_files(everything=True)
    assert unit in paths and any(p.name == "auditcore-runner" for p in paths)
    install.remove_paths(paths)
    assert not unit.exists()


def test_supervisor_observes_container_after_delayed_creation(tmp_path: Path, watcher: str) -> None:
    harness = (
        watcher
        + r"""
GPU=""
docker() {
  if [[ "$1" == inspect && ! -f created ]]; then touch created; return 1; fi
  if [[ "$1" == top ]]; then echo Runner.Listener; fi
  if [[ "$1" == stop ]]; then touch stopped; fi
  return 0
}
gh() { echo false; }
cfg() { echo repo; }
refresh_token() { :; }
registration_base() { echo repos/example/new; }
remove_registration() { [[ "$2" == repos/example/old ]]; }
log() { :; }
watch_allowed 42 runner repos/example/old "$$"
"""
    )
    subprocess.run(["bash", "-ec", harness], cwd=tmp_path, timeout=5, check=True)
    assert (tmp_path / "stopped").exists()


def _supervisor_function(script: str, name: str) -> str:
    return f"{name}() {{" + script.split(f"\n{name}() {{", 1)[1].split("\n}", 1)[0] + "\n}"


def test_supervisor_watcher_renews_expired_app_token(tmp_path: Path, watcher: str) -> None:
    """Ein wartender Runner überlebt die Stunde eines App-Tokens (Stillstand 02.12.2026).

    Mit dem Token vom Start schlägt jede Statusabfrage fehl, der Runner bliebe am
    falschen Repository. Der Überwacher holt das Token nach TOKEN_MAX_AGE neu und
    kann die freie Registrierung danach zum nachgefragten Repository umziehen.
    """
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    functions = "\n".join(_supervisor_function(script, n) for n in ("load_token", "refresh_token"))
    harness = (
        watcher
        + functions
        + r"""
GPU=""
PROGRAM=fake_program
TOKEN_MAX_AGE=1800
TOKEN_AT=$(( $(date +%s) - 3700 ))
GH_TOKEN=abgelaufen
fake_program() { echo frisch; }
docker() { case "$1" in top) echo Runner.Listener ;; stop) touch stopped ;; esac; }
gh() { if [[ "$GH_TOKEN" == frisch ]]; then echo false; else return 1; fi; }
cfg() { case "$1" in *auth*) echo app ;; *) echo repo ;; esac; }
registration_base() { echo repos/example/new; }
remove_registration() { [[ "$GH_TOKEN" == frisch && "$2" == repos/example/old ]]; }
log() { :; }
watch_allowed 42 runner repos/example/old "$$"
"""
    )
    subprocess.run(["bash", "-ec", harness], cwd=tmp_path, timeout=5, check=True)
    assert (tmp_path / "stopped").exists()


def test_supervisor_renews_token_after_repeated_status_failures(tmp_path: Path, watcher: str) -> None:
    """Drei gescheiterte Statusabfragen erneuern das Token sofort, auch wenn es jung ist."""
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    functions = "\n".join(_supervisor_function(script, n) for n in ("load_token", "refresh_token"))
    harness = (
        watcher
        + functions
        + r"""
GPU=""
PROGRAM=fake_program
TOKEN_MAX_AGE=1800
TOKEN_AT=$(date +%s)
GH_TOKEN=widerrufen
fake_program() { echo frisch; }
docker() { case "$1" in top) echo Runner.Listener ;; stop) touch stopped ;; esac; }
release_placement() { :; }
gh() { if [[ "$GH_TOKEN" == frisch ]]; then echo false; else echo x >> fehlversuche; return 1; fi; }
cfg() { case "$1" in *auth*) echo app ;; *) echo repo ;; esac; }
registration_base() { echo repos/example/new; }
remove_registration() { [[ "$GH_TOKEN" == frisch ]]; }
log() { :; }
watch_allowed 42 runner repos/example/old "$$"
"""
    )
    subprocess.run(["bash", "-ec", harness], cwd=tmp_path, timeout=5, check=True)
    assert (tmp_path / "stopped").exists()
    assert (tmp_path / "fehlversuche").read_text().count("x") == 3


def test_supervisor_keeps_token_when_renewal_fails(tmp_path: Path) -> None:
    """Scheitert das Erneuern, bleibt das bisherige Token gesetzt (nie leer)."""
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    functions = "\n".join(_supervisor_function(script, n) for n in ("load_token", "refresh_token"))
    harness = (
        functions
        + r"""
PROGRAM=fake_program
TOKEN_MAX_AGE=1800
TOKEN_AT=0
GH_TOKEN=bisher
fake_program() { return 1; }
cfg() { echo app; }
log() { :; }
refresh_token
[[ "$GH_TOKEN" == bisher ]]
"""
    )
    subprocess.run(["bash", "-euo", "pipefail", "-c", harness], cwd=tmp_path, timeout=5, check=True)


def test_supervisor_rejects_empty_token_and_skips_program_for_gh(tmp_path: Path) -> None:
    """Ein leeres Token gilt als Fehlschlag; bei auth.art=gh wird kein Token geholt."""
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    functions = "\n".join(_supervisor_function(script, n) for n in ("load_token", "refresh_token"))
    harness = (
        functions
        + r"""
PROGRAM=fake_program
TOKEN_MAX_AGE=1800
TOKEN_AT=0
GH_TOKEN=bisher
fake_program() { echo ""; }
art=app
cfg() { echo "$art"; }
log() { echo "$*" >> log.txt; }
refresh_token
[[ "$GH_TOKEN" == bisher ]]
grep -q "nicht erneuert" log.txt
fake_program() { echo "aufgerufen" >> program.txt; echo neu; }
art=gh
TOKEN_AT=0
refresh_token
[[ ! -e program.txt ]]
[[ "$GH_TOKEN" == bisher ]]
(( TOKEN_AT > 0 ))
"""
    )
    subprocess.run(["bash", "-euo", "pipefail", "-c", harness], cwd=tmp_path, timeout=5, check=True)


@pytest.mark.parametrize("value", ["30m", "abc", "0", "5", "3600"])
def test_supervisor_falls_back_on_invalid_token_max_age(tmp_path: Path, value: str) -> None:
    """Ungültige AUDITCORE_RUNNER_TOKEN_MAX_AGE-Werte fallen auf 1800 s zurück."""
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    start = script.index('TOKEN_MAX_AGE="${AUDITCORE_RUNNER_TOKEN_MAX_AGE')
    end = script.index("\nfi\n", start) + 4
    harness = script[start:end] + '[[ "$TOKEN_MAX_AGE" == 1800 && "$TOKEN_MAX_AGE_INVALID" == "$V" ]]\n'
    env = {**os.environ, "AUDITCORE_RUNNER_TOKEN_MAX_AGE": value, "V": value}
    subprocess.run(["bash", "-euo", "pipefail", "-c", harness], cwd=tmp_path, env=env, timeout=5, check=True)


@pytest.mark.skipif(not shutil.which("bash") or not shutil.which("jq"), reason="Supervisor benötigt Bash und jq")
@pytest.mark.parametrize(
    ("target", "available", "ok", "calls"),
    [("orgs/owner", True, True, 1), ("orgs/foreign", True, False, 0), ("orgs/owner", False, False, 1)],
)
def test_supervisor_verifies_the_selected_target(
    tmp_path: Path, target: str, available: bool, ok: bool, calls: int
) -> None:
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    harness = (
        script.rsplit("\nwhile true; do", 1)[0]
        + """
current_base="$3"
gh() { echo "$*" >> calls; "$available"; }
target_accessible
"""
    )
    (tmp_path / "profile").write_text('{"ziel":{"art":"org","name":"owner"}}')
    (tmp_path / "calls").touch()
    result = subprocess.run(
        ["bash", "-c", harness, "supervisor", "cpu", "1", target],
        cwd=tmp_path,
        env={"PATH": "/usr/bin:/bin", "AUDITCORE_RUNNER_PROFILE": "profile", "available": str(available).lower()},
        timeout=5,
        check=False,
    )
    assert (result.returncode == 0) is ok
    assert (tmp_path / "calls").read_text().splitlines() == ["api orgs/owner --silent"] * calls
