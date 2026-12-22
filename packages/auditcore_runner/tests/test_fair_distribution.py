"""Simulation des Verteilungsfehlers vom 22.12.2026: Ein Repository bekam fast alle freien Plätze.

Die Simulation nutzt nur ``cached_registration_base``, ``clear_placement`` und die
Zustandsdatei des Webhooks, läuft also auch gegen ältere Fassungen.
"""

from __future__ import annotations

import os
import time
from collections import Counter
from dataclasses import dataclass, field, replace
from pathlib import Path

import pytest

from auditcore_runner import github, routing, webhook
from auditcore_runner.hardware import HostFacts
from auditcore_runner.profile import Profile
from auditcore_runner.propose import propose

BIG, SMALL, SINGLE, MEDIUM = "owner/big", "owner/small", "owner/single", "owner/medium"
REPOS = (BIG, SMALL, SINGLE, MEDIUM, *(f"owner/quiet{n}" for n in range(10)))


@pytest.fixture
def profile(server_facts: HostFacts) -> Profile:
    base = propose(server_facts, REPOS[0])
    return replace(base, target=replace(base.target, watched_repos=REPOS[1:]))


@dataclass
class GitHub:
    """Waiting jobs per repo (creation, id); a runner gets the youngest job of its repository."""

    now: float
    jobs: dict[str, dict[int, float]] = field(default_factory=dict)
    number: int = 0

    def add(self, repo: str, minutes: float) -> int:
        self.number += 1
        self.jobs.setdefault(repo, {})[self.number] = self.now - minutes * 60
        return self.number

    def take(self, repo: str) -> int | None:
        waiting = self.jobs.get(repo, {})
        if not waiting:
            return None
        job = max(waiting, key=lambda number: (waiting[number], number))
        del waiting[job]
        return job


class Machine:
    """Own state directory; repositories in ``silent`` send no messages and are known from scans only."""

    def __init__(self, path: Path, profile: Profile, hub: GitHub, patch: pytest.MonkeyPatch) -> None:
        self.path, self.profile, self.hub, self.patch = path, profile, hub, patch
        self.silent: frozenset[str] = frozenset()
        self.known: dict[int, str] = {}
        self.reconciled = 0.0

    def scan(self) -> None:
        self.known = {number: repo for repo, jobs in self.hub.jobs.items() for number in jobs}
        self.reconciled = self.hub.now

    def _write(self, created: dict[int, float]) -> None:
        for repo, jobs in self.hub.jobs.items():
            if repo not in self.silent:
                self.known.update(dict.fromkeys(jobs, repo))
        waiting = {number for jobs in self.hub.jobs.values() for number in jobs}
        self.known = {n: repo for n, repo in self.known.items() if n in waiting or repo in self.silent}
        with webhook.locked_state() as state:
            state.last_event, state.reconciled = self.hub.now, self.reconciled
            state.jobs = {
                n: webhook.Job(repo, "cpu", created[n], self.reconciled if repo in self.silent else created[n])
                for n, repo in self.known.items()
            }
            state.deliveries = {
                f"job:{n}:queued": self.hub.now + 9e4 for n, repo in self.known.items() if repo not in self.silent
            }

    def ask(self, slot: str, created: dict[int, float], current: str | None = None) -> str:
        self.patch.setenv("XDG_STATE_HOME", str(self.path))
        self._write(created)
        client = github.Client("", lambda *a: (_ for _ in ()).throw(AssertionError("keine Anfrage")))
        base = routing.cached_registration_base(
            client, self.profile, "cpu", slot, None if current is None else f"repos/{current}"
        )
        # Die Uhr der Simulation gilt auch für die Frist der Platzdateien.
        for entry in (routing._placement_dir(self.profile) / "cpu").iterdir():
            if entry.name == slot:
                os.utime(entry, (self.hub.now, self.hub.now))
        return base.removeprefix("repos/")

    def busy(self, slot: str) -> None:
        self.patch.setenv("XDG_STATE_HOME", str(self.path))
        routing.clear_placement(self.profile, "cpu", slot)


@pytest.fixture
def hub(monkeypatch: pytest.MonkeyPatch) -> GitHub:
    result = GitHub(time.time())
    monkeypatch.setattr(time, "time", lambda: result.now)
    return result


class Simulation:
    def __init__(self, hub: GitHub, machines: list[Machine]) -> None:
        self.hub, self.machines = hub, machines
        self.created: dict[int, float] = {}
        self.order: list[str] = []

    def add(self, repo: str, minutes: float) -> int:
        number = self.hub.add(repo, minutes)
        self.created[number] = self.hub.jobs[repo][number]
        return number

    def free_slot(self, machine: Machine, slot: str) -> str:
        """One slot becomes free, registers and gets a job; without one it asks again every 20 s."""
        base = machine.ask(slot, self.created)
        for _ in range(30):
            if self.hub.take(base) is not None:
                machine.busy(slot)
                self.order.append(base)
                return base
            self.hub.now += 20
            moved = machine.ask(slot, self.created, current=base)
            if moved != base:
                base = machine.ask(slot, self.created)
        self.order.append("ohne Auftrag")
        return ""


def _evening(tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch, count: int) -> Simulation:
    """The queue at 19:10; new jobs keep arriving in the big repository."""
    machines = [Machine(tmp_path / str(n), profile, hub, monkeypatch) for n in range(count)]
    simulation = Simulation(hub, machines)
    stale = simulation.add(BIG, 93)
    for n in range(11):
        simulation.add(BIG, 60 - n)
    for n in range(8):
        simulation.add(SMALL, 54 - n)
    simulation.add(SINGLE, 58)
    for n in range(9):
        simulation.add(MEDIUM, 44 - n / 10)
    for machine in machines:
        machine.silent = frozenset({BIG})
        machine.scan()
    # Bei GitHub ist der älteste Auftrag längst fertig, eine Meldung kam nie.
    del hub.jobs[BIG][stale]
    return simulation


@pytest.mark.parametrize("count", [1, 2])
def test_no_repository_is_left_out(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch, count: int
) -> None:
    simulation = _evening(tmp_path, profile, hub, monkeypatch, count)
    for step in range(24):
        hub.now += 60
        for _ in range(2):
            simulation.add(BIG, 0)
        if step % 15 == 14:
            for machine in simulation.machines:
                machine.scan()
        simulation.free_slot(simulation.machines[step % count], "cpu-1")
    first = {repo: simulation.order.index(repo) for repo in (BIG, SMALL, SINGLE, MEDIUM) if repo in simulation.order}
    got = Counter(simulation.order)
    print(f"{count} Rechner, 24 Zuteilungen: {dict(got)}, erste Zuteilung: {first}")
    # Vier Repositories mit überfälligen Aufträgen: jedes nach höchstens zwei Runden je Rechner.
    assert len(first) == 4 and max(first.values()) < 8 * count
    assert got[SINGLE] == 1 and got[SMALL] >= 4 and got[BIG] >= 4


def test_long_queues_get_more_slots(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    simulation = Simulation(hub, [Machine(tmp_path, profile, hub, monkeypatch)])
    for repo, count in ((BIG, 60), (MEDIUM, 20), (SMALL, 20)):
        for n in range(count):
            simulation.add(repo, 60 - n / 10)
    simulation.machines[0].scan()
    for _ in range(40):
        hub.now += 30
        simulation.free_slot(simulation.machines[0], "cpu-1")
    got = Counter(simulation.order)
    assert got[BIG] > 1.4 * max(got[MEDIUM], got[SMALL]) and min(got[MEDIUM], got[SMALL]) >= 9


def test_idle_slot_leaves_jobs_that_no_longer_wait(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Die Fertigmeldung ging verloren: Der Platz wartet drei Minuten, zieht um und kehrt nicht zurück."""
    machine = Machine(tmp_path, profile, hub, monkeypatch)
    simulation = Simulation(hub, [machine])
    simulation.add(SINGLE, 60)
    simulation.add(SMALL, 40)
    machine.scan()
    assert machine.ask("cpu-1", simulation.created) == SINGLE
    monkeypatch.setattr(machine, "_write", lambda created: None)
    places = [SINGLE]
    for _ in range(40):
        hub.now += 20
        base = machine.ask("cpu-1", simulation.created, current=places[-1])
        if base != places[-1]:
            assert machine.ask("cpu-1", simulation.created) == base
        places.append(base)
    assert places == [SINGLE] * 9 + [SMALL] * 32


def test_free_slots_do_not_move_back_and_forth(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Sechs freie Plätze, wartende Aufträge in vier Repositories, niemand bekommt einen Auftrag."""
    machine = Machine(tmp_path, profile, hub, monkeypatch)
    simulation = Simulation(hub, [machine])
    for repo in (BIG, BIG, SMALL, SINGLE, MEDIUM):
        simulation.add(repo, 60)
    machine.scan()
    places = {f"cpu-{n}": "owner/quiet1" for n in range(1, 7)}
    moves: Counter[str] = Counter()
    for _ in range(8):
        hub.now += 20
        for slot, base in places.items():
            chosen = machine.ask(slot, simulation.created, current=base)
            if chosen != base:
                moves[slot] += 1
                assert machine.ask(slot, simulation.created) == chosen
            places[slot] = chosen
    assert Counter(places.values()) == {BIG: 2, SMALL: 1, SINGLE: 1, MEDIUM: 1, "owner/quiet1": 1}
    assert max(moves.values()) == 1


def test_slow_move_keeps_its_target(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Zwischen Umzugsentscheidung und neuer Anmeldung vergehen mehr als 25 Sekunden."""
    machine = Machine(tmp_path, profile, hub, monkeypatch)
    simulation = Simulation(hub, [machine])
    for repo in (SMALL, SINGLE, MEDIUM):
        simulation.add(repo, 60)
        hub.now += 1
    machine.scan()
    chosen = machine.ask("cpu-1", simulation.created, current=BIG)
    hub.now += 60
    assert machine.ask("cpu-1", simulation.created) == chosen
    # Nach dem Auftrag gilt die Ankündigung nicht mehr, auch wenn er zu kurz für eine Meldung war.
    hub.now += 5
    assert machine.ask("cpu-1", simulation.created) != chosen


def test_failed_moves_are_counted_once(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    from auditcore_runner._fairness import History

    history = History()
    for _ in range(3):
        history.assign("cpu-1", f"repos/{SMALL}", f"repos/{BIG}")
        history.release("cpu-1")
        hub.now += 20
    assert history.turns == 1


@pytest.mark.parametrize("released", [True, False])
def test_a_failed_move_does_not_finish_a_job(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch, released: bool
) -> None:
    """GitHub lehnt das Löschen ab: Der einzige Auftrag eines stummen Repositories wartet weiter."""
    machine = Machine(tmp_path, profile, hub, monkeypatch)
    machine.silent = frozenset({BIG})
    simulation = Simulation(hub, [machine])
    simulation.add(BIG, 60)
    machine.scan()
    hub.now += 10
    for _ in range(3):
        assert machine.ask("cpu-1", simulation.created, current=SMALL) == BIG
        if released:
            machine.busy("cpu-1")
        hub.now += 40
    # Ein anderer Platz übernimmt; nach dessen Auftrag ist die Schlange bis zum Abgleich leer.
    assert machine.ask("cpu-2", simulation.created) == BIG
    machine.busy("cpu-2")
    hub.now += 10
    assert machine.ask("cpu-3", simulation.created, current=SMALL) == SMALL


def test_a_repeated_move_that_succeeds_counts(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    machine = Machine(tmp_path, profile, hub, monkeypatch)
    machine.silent = frozenset({BIG})
    simulation = Simulation(hub, [machine])
    simulation.add(BIG, 60)
    machine.scan()
    hub.now += 10
    assert machine.ask("cpu-1", simulation.created, current=SMALL) == BIG
    machine.busy("cpu-1")
    hub.now += 20
    assert machine.ask("cpu-1", simulation.created, current=SMALL) == BIG
    assert machine.ask("cpu-1", simulation.created) == BIG
    machine.busy("cpu-1")
    hub.now += 10
    assert machine.ask("cpu-2", simulation.created, current=SMALL) == SMALL


@pytest.mark.parametrize(("jump", "wait"), [(-7200, 20), (0, 1800)])
def test_idle_note_ends_after_a_clock_jump_or_without_scans(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch, jump: int, wait: int
) -> None:
    """Springt die Uhr zurück oder steht der Abgleich, bleibt ein Repository nicht stundenlang ausgeblendet."""
    machine = Machine(tmp_path, profile, hub, monkeypatch)
    simulation = Simulation(hub, [machine])
    simulation.add(SINGLE, 200)
    machine.reconciled = hub.now - 10000
    assert machine.ask("cpu-1", simulation.created) == SINGLE
    for _ in range(10):
        hub.now += 20
        machine.ask("cpu-1", simulation.created, current=SINGLE)
    assert machine.ask("cpu-2", simulation.created, current=SMALL) == SMALL
    hub.now += jump + wait
    assert machine.ask("cpu-2", simulation.created, current=SMALL) == SINGLE


@pytest.mark.parametrize("content", ["", "[]", "{", '{"cpu": 1}', '{"cpu": {"zuteilungen": 1}}'])
def test_damaged_history_starts_over(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch, content: str
) -> None:
    machine = Machine(tmp_path, profile, hub, monkeypatch)
    simulation = Simulation(hub, [machine])
    simulation.add(SMALL, 60)
    machine.scan()
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    path = routing._cache_path(profile).with_suffix(".verteilung")
    path.parent.mkdir(parents=True)
    path.write_text(content, encoding="utf-8")
    assert machine.ask("cpu-1", simulation.created) == SMALL


def test_parallel_slots_keep_the_history_complete(
    tmp_path: Path, profile: Profile, hub: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    from threading import Thread

    from auditcore_runner._fairness import served_state

    path = tmp_path / "x.json"

    def assign(number: int) -> None:
        for _ in range(10):
            with served_state(path) as served:
                served.of("cpu").assign(f"cpu-{number}", f"repos/{SMALL}", None)

    threads = [Thread(target=assign, args=(n,)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    with served_state(path) as served:
        assert served.of("cpu").turns == 40
