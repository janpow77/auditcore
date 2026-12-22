"""Nur eigene, seit einer Stunde verwaiste Registrierungen werden gelöscht."""

from __future__ import annotations

import json
import os
import time
from dataclasses import replace
from pathlib import Path

import pytest

from auditcore_runner import _orphan_cleanup as cleanup
from auditcore_runner import _runner_registry as registry
from auditcore_runner import github, profile_io, status
from auditcore_runner.hardware import HostFacts
from auditcore_runner.profile import Profile
from auditcore_runner.propose import propose

REPO = "owner/one"
FREE = "8 Runner.Listener\n"
HOST = os.uname().nodename.split(".", 1)[0]


@pytest.fixture
def profile(server_facts: HostFacts) -> Profile:
    return replace(propose(server_facts, REPO), host="build-01", delete_orphans=True)


class GitHub:
    """One repository; ``answers`` overrides what GitHub says when asked for a single runner."""

    def __init__(self) -> None:
        self.runners: dict[int, dict[str, object]] = {}
        self.answers: dict[int, dict[str, object]] = {}
        self.deleted: list[int] = []
        self.asked: list[int] = []
        self.code = 204
        self.get_code = 200

    def add(self, name: str, number: int = 1) -> None:
        self.runners[number] = {"id": number, "name": name, "status": "offline", "busy": False, "labels": []}

    def __call__(
        self, method: str, url: str, headers: dict[str, str], body: bytes | None
    ) -> tuple[int, dict[str, str], bytes]:
        last = url.split("?")[0].rsplit("/", 1)[1]
        if last == "runners":
            return 200, {}, json.dumps({"runners": list(self.runners.values())}).encode()
        number = int(last)
        if method == "DELETE":
            self.deleted.append(number)
            return self.code, {}, b""
        self.asked.append(number)
        return self.get_code, {}, json.dumps({**self.runners[number], **self.answers.get(number, {})}).encode()


class World:
    def __init__(self, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
        self.profile, self.github = profile, GitHub()
        # Ganze Sekunden: Mit Bruchteilen ergaben zwölf Schritte manchmal 3599,999… statt 3600.
        self.clock, self.jump = 10_000.0, 0.0
        wall = time.time() - self.clock
        monkeypatch.setattr(cleanup.time, "monotonic", lambda: self.clock)
        monkeypatch.setattr(registry.time, "time", lambda: wall + self.clock + self.jump)

    def run(self, minutes: float = 5) -> None:
        self.clock += minutes * 60
        client = github.Client("t", self.github)
        registry.search(client, self.profile, registry.local_runners())
        cleanup.run(client, self.profile)

    def runs(self, minutes: int) -> None:
        for _ in range(minutes // 5):
            self.run()


@pytest.fixture
def world(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> World:
    return World(profile, monkeypatch)


def _name(slot: str = "cpu-1", host: str = f"build-01-{HOST}") -> str:
    return f"{host}-{slot}-{int(time.time()) - 7200}"


def test_deletes_after_an_hour_and_records_it(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    world.github.add(_name())
    world.runs(60)
    assert not world.github.deleted and not world.github.asked
    world.run()
    assert (world.github.asked, world.github.deleted) == ([1], [1])
    summary = cleanup.summary()
    assert summary is not None and summary["gesamt"] == 1 and summary["je_ziel"] == {REPO: 1}
    assert "gelöscht" in capsys.readouterr().err
    # Auch ohne neue Suche meldet der nächste Status sie nicht mehr.
    assert not registry.last_seen(world.profile)[f"repos/{REPO}"]


def test_off_by_default(world: World, profile: Profile, server_facts: HostFacts) -> None:
    assert not propose(server_facts, REPO).delete_orphans
    assert "verwaiste_loeschen" not in profile_io.to_json(replace(profile, delete_orphans=False))
    assert profile_io.from_json(profile_io.to_json(profile)) == profile
    world.profile = replace(profile, delete_orphans=False)
    world.github.add(_name())
    world.runs(120)
    assert not world.github.deleted and not cleanup.state_path().exists()


@pytest.mark.parametrize(
    "answer",
    [
        {"status": "online"},
        {"busy": True},
        {"busy": None},
        {"status": None},
        {"name": "anderer"},
        {"id": 2},
    ],
)
def test_github_is_asked_right_before(world: World, answer: dict[str, object]) -> None:
    world.github.add(_name())
    world.github.answers[1] = answer
    world.runs(70)
    assert world.github.asked == [1] and not world.github.deleted
    # Danach beginnt die Stunde von vorn.
    world.github.answers.clear()
    world.runs(50)
    assert not world.github.deleted
    world.runs(20)
    assert world.github.deleted == [1]


# Feste Testnamen: xdist bricht ab, wenn seine Prozesse verschiedene sammeln (Uhrzeit, Hostname).
@pytest.mark.parametrize(
    "template",
    [
        "build-02-HOST-cpu-1-ZEIT",
        "build-01-andererhost-cpu-1-ZEIT",
        "build-01-HOST2-cpu-1-ZEIT",
        "build-01-HOST-x-cpu-1-ZEIT",
        "xbuild-01-HOST-cpu-1-ZEIT",
        "build-01-HOST-unbekannt-1-ZEIT",
        "build-01-HOST-cpu-0-ZEIT",
        "build-01-HOST-cpu-x-ZEIT",
        "build-01-HOST-cpu-1-ZEIT-1",
        "build-01-HOST-cpu-1",
        "build-01-HOST-cpu-1-123",
        "fremd",
    ],
)
def test_foreign_or_unclear_names_are_never_touched(world: World, template: str) -> None:
    world.github.add(template.replace("HOST", HOST).replace("ZEIT", str(int(time.time()) - 7200)))
    world.runs(180)
    assert not world.github.deleted and not world.github.asked


def test_dots_in_names_are_literal(profile: Profile) -> None:
    dotted = replace(profile, host="build.01")
    assert cleanup.own_name(dotted, _name(host=f"build.01-{HOST}"))
    assert not cleanup.own_name(dotted, _name(host=f"build-01-{HOST}"))


def test_a_container_resets_the_hour(world: World, containers: dict[str, str | None]) -> None:
    world.github.add(_name())
    world.runs(50)
    containers["auditcore-runner-cpu-1-1"] = FREE
    world.run()
    containers.clear()
    world.runs(55)
    assert not world.github.deleted
    world.runs(15)
    assert world.github.deleted == [1]


def test_docker_failure_resets_the_hour(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.github.add(_name())
    world.runs(50)
    with monkeypatch.context() as patch:
        patch.setattr(registry, "_docker", lambda *arguments: None)
        world.runs(90)
    assert not world.github.asked
    world.runs(55)
    assert not world.github.deleted
    world.runs(15)
    assert world.github.deleted == [1]


@pytest.mark.parametrize("late", [None, "container"])
def test_docker_is_asked_again_right_before(world: World, monkeypatch: pytest.MonkeyPatch, late: str | None) -> None:
    """Zwischen Fund und Löschen fällt Docker aus oder der Container erscheint doch."""
    world.github.add(_name())
    world.runs(60)
    found = registry.LocalRunner("cpu-1", "1", "cpu", False)
    monkeypatch.setattr(registry, "local_runners", lambda: ([found] if late else None) if world.github.asked else [])
    world.run()
    assert world.github.asked == [1] and not world.github.deleted


@pytest.mark.parametrize("jump", [7200.0, 864000.0, -3600.0, -864000.0])
def test_clock_jumps_do_not_shorten_the_hour(world: World, jump: float) -> None:
    world.github.add(_name())
    world.runs(20)
    world.jump = jump
    world.runs(35)
    assert not world.github.deleted


def test_reboot_resets_the_hour(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.github.add(_name())
    world.runs(55)
    monkeypatch.setattr(cleanup, "_boot", lambda: "anderer Start")
    world.runs(55)
    assert not world.github.deleted


def test_one_long_gap_is_not_enough(world: World) -> None:
    world.github.add(_name())
    world.run()
    world.run(minutes=300)
    assert not world.github.deleted
    world.run()
    assert world.github.deleted == [1]


def test_at_most_five_per_run(world: World) -> None:
    for number in range(1, 8):
        world.github.add(_name(f"cpu-{number}"), number)
    world.runs(65)
    assert len(world.github.deleted) == 5
    world.run()
    assert sorted(set(world.github.deleted)) == list(range(1, 8))


def test_parallel_runs_do_nothing(world: World) -> None:
    world.github.add(_name())
    world.runs(60)
    with cleanup._single_run() as alone:
        assert alone
        world.run()
    assert not world.github.asked and not world.github.deleted


@pytest.mark.parametrize("code", [404, 409, 422])
def test_refused_or_vanished_is_no_deletion(world: World, code: int) -> None:
    world.github.add(_name())
    world.github.code = code
    world.runs(65)
    assert world.github.deleted == [1]
    assert cleanup.summary() is None
    world.runs(30)
    assert world.github.deleted == [1]


def test_vanished_before_the_question(world: World) -> None:
    world.github.add(_name())
    world.github.get_code = 404
    world.runs(70)
    assert world.github.asked == [1] and not world.github.deleted


@pytest.mark.parametrize(("get", "delete"), [(500, 204), (200, 500)])
def test_errors_stop_the_run_but_not_the_status(
    world: World, capsys: pytest.CaptureFixture[str], get: int, delete: int
) -> None:
    world.github.add(_name("cpu-1"), 1)
    world.github.add(_name("cpu-2"), 2)
    world.github.get_code, world.github.code = get, delete
    world.runs(65)
    assert world.github.asked == [1]
    assert "nicht bereinigt" in capsys.readouterr().err
    assert cleanup.summary() is None


@pytest.mark.parametrize("refused", ["GET", "DELETE"])
def test_a_repo_without_permission_does_not_block_the_others(
    profile: Profile, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], refused: str
) -> None:
    several = replace(profile, target=replace(profile.target, watched_repos=("owner/two",)))
    world = World(several, monkeypatch)
    for number in range(1, 8):
        world.github.add(_name(f"cpu-{number}"), number)
    deleted: list[str] = []

    def fetch(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, str], bytes]:
        if url.split("?")[0].endswith("/runners"):
            return world.github(method, url, headers, body)
        if REPO in url and method == refused:
            return 403, {}, b"{}"
        if method == "DELETE":
            deleted.append(url)
        return world.github(method, url, headers, body)

    client = github.Client("t", fetch)
    for _ in range(16):
        world.clock += 300
        registry.search(client, several, [])
        cleanup.run(client, several)
    assert len({url for url in deleted if "owner/two" in url}) == 7
    assert not [url for url in deleted if REPO in url]
    assert f"repos/{REPO} übersprungen" in capsys.readouterr().err


def test_nothing_is_deleted_without_a_writable_state(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.github.add(_name())
    world.runs(60)

    def full(path: Path, text: str, mode: int = 0) -> None:
        raise OSError("Platte voll")

    monkeypatch.setattr(cleanup, "write_atomic", full)
    world.run()
    assert not world.github.asked


@pytest.mark.parametrize("content", ["", "[]", '{"boot": 1}', "{"])
def test_damaged_state_starts_over(world: World, content: str) -> None:
    world.github.add(_name())
    world.runs(60)
    cleanup.state_path().write_text(content, encoding="utf-8")
    world.runs(55)
    assert not world.github.deleted


def test_status_deletes_only_when_writing(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(status, "refresh_demand", lambda profile: calls.append("abgleich"))
    monkeypatch.setattr(cleanup, "run", lambda client, profile: calls.append("loeschen"))
    status.follow_up(profile, None)
    assert calls == ["abgleich"]
    status.follow_up(profile, github.Client("t"))
    assert calls == ["abgleich", "abgleich", "loeschen"]
