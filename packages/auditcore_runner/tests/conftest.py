from __future__ import annotations

from importlib.resources import files
from pathlib import Path

import pytest

from auditcore_runner import _queue_refresh, _runner_registry
from auditcore_runner.hardware import Gpu, HostFacts
from auditcore_runner.profile import Profile

WORKSTATION_GPUS = (
    Gpu(0, "GPU-00000000-0000-0000-0000-000000000000", "Karte 0 (Beispiel)", 16384),
    Gpu(1, "GPU-11111111-1111-1111-1111-111111111111", "Karte 1 (Beispiel)", 16384),
)


@pytest.fixture
def workstation_facts() -> HostFacts:
    """A workstation with 32 threads, 64 GB and two 16-GB cards (matches the example template)."""
    return HostFacts("workstation", 32, 64 * 1024, 8 * 1024, 0, WORKSTATION_GPUS)


@pytest.fixture
def server_facts() -> HostFacts:
    gpu = Gpu(0, "GPU-22222222-2222-2222-2222-222222222222", "Karte (Beispiel)", 8192)
    return HostFacts("server", 20, 62 * 1024, 32 * 1024, 16 * 1024, (gpu,))


@pytest.fixture(autouse=True)
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Never touch the real ~/.config, ~/.local/state or ~/.cache."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(home / ".local" / "state"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(home / ".cache"))
    monkeypatch.delenv("AUDITCORE_RUNNER_PROFILE", raising=False)
    return home


@pytest.fixture(autouse=True)
def refreshes(monkeypatch: pytest.MonkeyPatch) -> list[Profile]:
    """Started background scans; tests never start the process, they run ``routing.refresh_queue``."""
    started: list[Profile] = []
    monkeypatch.setattr(_queue_refresh, "start", started.append)
    return started


@pytest.fixture(autouse=True)
def waited_refreshes(monkeypatch: pytest.MonkeyPatch) -> list[Profile]:
    """Scans the status service would have waited for."""
    waited: list[Profile] = []
    monkeypatch.setattr(_queue_refresh, "run", lambda profile, seconds: waited.append(profile))
    return waited


@pytest.fixture(autouse=True)
def containers(monkeypatch: pytest.MonkeyPatch) -> dict[str, str | None]:
    """Container → process list as ``docker`` would report it; never asks the real Docker."""
    running: dict[str, str | None] = {}

    def docker(*arguments: str) -> str | None:
        if arguments[0] == "top":
            return running[arguments[1]]
        # Wie Container einer Fassung vor 0.1.28: ohne Label mit dem Runner-Namen.
        return "".join(f"{name} {name.removeprefix('auditcore-runner-').rsplit('-', 2)[0]}\n" for name in running)

    monkeypatch.setattr(_runner_registry, "_docker", docker)
    return running


@pytest.fixture
def watcher() -> str:
    """``watch_allowed`` and its helpers from ``supervisor.sh``; ``docker`` may be a shell function."""
    script = files("auditcore_runner").joinpath("data", "supervisor.sh").read_text(encoding="utf-8")
    names = (
        "local_busy",
        "github_busy",
        "postpone",
        "ask_github",
        "confirm_gone",
        "may_stop",
        "gpu_needed",
        "remove_free_registration",
        "watch_allowed",
    )
    functions = [f"{name}() {{" + script.split(f"\n{name}() {{", 1)[1].split("\n}", 1)[0] + "\n}" for name in names]
    return (
        "\n".join(
            [
                # Die Uhr läuft nur über sleep.
                "REGISTRATION_CHECK=900 ASK_DELAY_MAX=300 SILENT_MAX=300 CLOCK=$(date +%s)",
                'date() { echo "$CLOCK"; }',
                "sleep() { CLOCK=$((CLOCK + $1)); }",
                'docker_quick() { docker "$@"; }',
                *functions,
            ]
        )
        + "\n"
    )
