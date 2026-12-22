"""Der Status zählt eigene Runner lokal und sucht fremde sparsam."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

import pytest

from auditcore_runner import _runner_registry as registry
from auditcore_runner import github, status
from auditcore_runner.hardware import HostFacts
from auditcore_runner.profile import Profile
from auditcore_runner.propose import propose

REPOS = tuple(f"owner/repo{n}" for n in range(80))
FREE = "    PID COMMAND\n      1 docker-init\n      8 Runner.Listener\n"
BUSY = FREE + "     99 Runner.Worker\n"


@pytest.fixture
def profile(server_facts: HostFacts, monkeypatch: pytest.MonkeyPatch) -> Profile:
    monkeypatch.setattr(status, "active_instances", lambda name: 0)
    monkeypatch.setattr(status.install, "image_present", lambda image: True)
    monkeypatch.setattr(status.install, "network_present", lambda name: True)
    base = replace(propose(server_facts, REPOS[0]), host="build-01")
    return replace(base, target=replace(base.target, watched_repos=REPOS[1:]))


class GitHub:
    """Runner je Repository; ``errors`` nennt den HTTP-Status eines Repositories."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.free = 0
        self.runners: dict[str, list[dict[str, object]]] = {}
        self.errors: dict[str, int] = {}

    def __call__(
        self, method: str, url: str, headers: dict[str, str], body: bytes | None
    ) -> tuple[int, dict[str, str], bytes]:
        limits = {"X-RateLimit-Remaining": "4000"}
        if url == "/rate_limit":
            self.free += 1
            return 200, limits, b"{}"
        repo = "/".join(url.split("/")[2:4])
        self.calls.append(repo)
        code = self.errors.get(repo, 200)
        return code, limits, json.dumps({"runners": self.runners.get(repo, [])}).encode()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    now = [time.time()]
    monkeypatch.setattr(registry.time, "time", lambda: now[0])
    return now


def _run(profile: Profile, fake: GitHub, facts: HostFacts) -> dict[str, object]:
    return status.collect(profile, facts, github.Client("t", fake))


def _hour(profile: Profile, fake: GitHub, facts: HostFacts, clock: list[float], step: int = 300) -> int:
    fake.calls.clear()
    # Kein Lauf liest mehr als seinen Anteil am Umlauf, auch nicht nach dem ersten Lauf über alle.
    share = -(-len(REPOS) * step // 3600)
    for _ in range(3600 // step):
        before = len(fake.calls)
        clock[0] += step
        _run(profile, fake, facts)
        assert len(fake.calls) - before <= share
    return len(fake.calls)


@pytest.mark.parametrize(("step", "before"), [(300, 960), (60, 4800)])
def test_requests_per_hour(
    profile: Profile, server_facts: HostFacts, clock: list[float], step: int, before: int
) -> None:
    fake = GitHub()
    # Bisher las jeder Lauf alle Repositories.
    github.list_runners(github.Client("t", fake), profile.target)
    assert len(fake.calls) * 3600 // step == before
    _run(profile, fake, server_facts)
    hours = [_hour(profile, fake, server_facts, clock, step) for _ in range(4)]
    assert hours == [80] * 4
    fake.calls.clear()
    clock[0] += step
    current = _run(profile, fake, server_facts)
    assert len(fake.calls) <= 7 and current["github_rest_kontingent"] == 4000


def test_every_repo_is_read_every_hour(profile: Profile, server_facts: HostFacts, clock: list[float]) -> None:
    fake = GitHub()
    _run(profile, fake, server_facts)
    for _ in range(3):
        _hour(profile, fake, server_facts, clock)
        assert set(fake.calls) == set(REPOS)


def test_own_numbers_come_from_containers(
    profile: Profile, server_facts: HostFacts, containers: dict[str, str | None]
) -> None:
    containers.update({"auditcore-runner-cpu-1-11": BUSY, "auditcore-runner-cpu-2-12": FREE})
    fake = GitHub()
    classes = _run(profile, fake, server_facts)["klassen"]
    assert isinstance(classes, dict)
    assert (classes["cpu"]["registriert"], classes["cpu"]["belegt"]) == (2, 1)
    assert (classes["gpu-8gb"]["registriert"], classes["gpu-8gb"]["belegt"]) == (0, 0)
    # Der Container läuft, seine Prozesse sind nicht lesbar: belegt ist unbekannt, nicht 0.
    containers["auditcore-runner-cpu-2-12"] = None
    assert registry.local_counts(profile, registry.local_runners())["cpu"] == {"registriert": 2, "belegt": None}


def test_container_ending_during_the_count_is_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    lists = ["auditcore-runner-cpu-1-11 cpu\nauditcore-runner-cpu-2-12 cpu\n", "auditcore-runner-cpu-1-11 cpu\n"]

    def docker(*arguments: str) -> str | None:
        if arguments[0] == "ps":
            return lists.pop(0)
        return BUSY if arguments[1].endswith("-11") else None

    monkeypatch.setattr(registry, "_docker", docker)
    assert registry.local_runners() == [registry.LocalRunner("cpu-1", "11", "cpu", True)]


def test_docker_command_failures_are_unknown(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.undo()
    program = tmp_path / "docker"
    monkeypatch.setenv("PATH", str(tmp_path))
    assert registry.local_runners() is None
    program.write_text("#!/bin/sh\nexit 1\n")
    program.chmod(0o755)
    assert registry.local_runners() is None
    program.write_text(
        '#!/bin/sh\nif [ "$1" = ps ]; then echo "auditcore-runner-cpu-1-7 cpu"; else echo "9 Runner.Worker"; fi\n'
    )
    assert registry.local_runners() == [registry.LocalRunner("cpu-1", "7", "cpu", True)]


def test_foreign_runner_is_found_and_the_warning_ends_quickly(
    profile: Profile, server_facts: HostFacts, clock: list[float]
) -> None:
    fake = GitHub()
    assert _run(profile, fake, server_facts)["unbekannte_runner"] == []
    fake.runners[REPOS[42]] = [{"id": 5, "name": "fremd", "status": "online", "labels": []}]
    runs = 0
    while not _run(profile, fake, server_facts)["unbekannte_runner"]:
        clock[0] += 300
        runs += 1
        assert runs <= 13
    del fake.runners[REPOS[42]]
    clock[0] += 300
    assert _run(profile, fake, server_facts)["unbekannte_runner"] == []


def test_orphaned_registration_is_reported(
    profile: Profile, server_facts: HostFacts, containers: dict[str, str | None], clock: list[float]
) -> None:
    fake = GitHub()
    old, new = int(clock[0]) - 7200, int(clock[0]) - 5

    def entry(number: int, stamp: int, state: str) -> dict[str, object]:
        return {"id": number, "name": f"build-01-host-cpu-{number}-{stamp}", "status": state, "labels": []}

    # 1 verwaist, 2 mit Container, 3 gerade erst registriert, 4 online.
    fake.runners[REPOS[7]] = [
        entry(1, old, "offline"),
        entry(2, old, "offline"),
        entry(3, new, "offline"),
        entry(4, old, "online"),
    ]
    containers["auditcore-runner-cpu-2-2"] = FREE
    current = _run(profile, fake, server_facts)
    assert current["verwaiste_runner"] == [f"build-01-host-cpu-1-{old}"] and current["unbekannte_runner"] == []
    assert "auditcore_runner_orphaned_registered" in status.prometheus(current)
    assert status.collect(profile, server_facts, None)["verwaiste_runner"] is None


def test_same_runner_id_in_another_repo_does_not_hide_an_orphan(
    profile: Profile, server_facts: HostFacts, containers: dict[str, str | None], clock: list[float]
) -> None:
    fake = GitHub()
    name = f"build-01-host-cpu-1-{int(clock[0]) - 7200}"
    fake.runners[REPOS[7]] = [{"id": 5, "name": name, "status": "offline", "labels": []}]
    containers["auditcore-runner-cpu-2-5"] = BUSY  # gleiche ID, anderer Platz: Runner eines anderen Repositories
    assert _run(profile, fake, server_facts)["verwaiste_runner"] == [name]


def test_runner_name_on_the_container_decides(monkeypatch: pytest.MonkeyPatch, profile: Profile) -> None:
    """Gleicher Platz und gleiche ID in einem anderen Repository verdecken nichts, wenn der Name am Container steht."""
    old = f"build-01-host-cpu-1-{int(time.time()) - 7200}"
    listed = f"auditcore-runner-cpu-1-5 cpu {old}\nauditcore-runner-cpu-2-6 cpu \n"
    monkeypatch.setattr(registry, "_docker", lambda *arguments: FREE if arguments[0] == "top" else listed)
    local = registry.local_runners()
    assert local == [
        registry.LocalRunner("cpu-1", "5", "cpu", False, old),
        registry.LocalRunner("cpu-2", "6", "cpu", False),
    ]
    other = old[:-1] + ("1" if old[-1] == "0" else "0")
    runners = [github.RunnerInfo(5, name, False, False, ()) for name in (old, other)]
    assert registry.orphans(profile, runners, local) == [other]


def test_own_runners_are_counted_after_the_search(
    profile: Profile, server_facts: HostFacts, containers: dict[str, str | None]
) -> None:
    containers["auditcore-runner-cpu-1-11"] = BUSY
    fake = GitHub()

    def slow(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        containers["auditcore-runner-cpu-1-11"] = FREE  # Der Job endet während der Suche.
        return fake(method, url, headers, body)

    classes = status.collect(profile, server_facts, github.Client("t", slow))["klassen"]
    assert isinstance(classes, dict) and classes["cpu"]["belegt"] == 0


def test_unread_repos_keep_the_answer_unknown(profile: Profile, server_facts: HostFacts, clock: list[float]) -> None:
    fake = GitHub()
    fake.errors = {REPOS[3]: 502, REPOS[4]: 404}
    current = _run(profile, fake, server_facts)
    assert current["unbekannte_runner"] is None and current["verwaiste_runner"] is None
    fake.errors = {REPOS[4]: 404}  # gelöscht: keine Runner, aber kein Hindernis
    fake.calls.clear()
    clock[0] += registry.RETRY_SECONDS
    assert _run(profile, fake, server_facts)["unbekannte_runner"] == [] and REPOS[3] in fake.calls


def test_missing_permission_is_not_an_empty_answer(profile: Profile, server_facts: HostFacts) -> None:
    fake = GitHub()
    fake.errors = dict.fromkeys(REPOS, 404)
    assert _run(profile, fake, server_facts)["unbekannte_runner"] is None
    assert len(fake.calls) < 20  # GitHub lehnt alles ab: nicht jedes Repository einzeln fragen


def test_budget_is_known_without_other_requests(profile: Profile, server_facts: HostFacts, clock: list[float]) -> None:
    fake = GitHub()
    _run(profile, fake, server_facts)
    fake.calls.clear()
    assert _run(profile, fake, server_facts)["github_rest_kontingent"] == 4000
    assert not fake.calls and fake.free == 1
