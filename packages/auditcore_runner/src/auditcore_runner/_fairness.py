"""Which repositories the free slots of this machine served, so that none is left out.

A slot is assigned to a repository, but GitHub picks the job, often a younger
one. The oldest job may therefore stay and must not win every free slot. The
history (``routing/<key>.verteilung``) is kept per machine; both the guarantee
and the shares hold without knowing what other machines do.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from collections.abc import Collection, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path

from .profile_io import write_atomic

Arrival = tuple[float, str, str]  # creation, repository, class
Counts = dict[str, dict[str, int]]

LOG_SECONDS = 24 * 3600
LOG_ENTRIES = 500
# Die Anteile langer Schlangen berücksichtigen die Zuteilungen der letzten halben Stunde.
SHARE_SECONDS = 1800
# So lange gilt ein angekündigter Umzug für die folgende Registrierung.
MOVE_SECONDS = 120
# Bekommt ein freier Runner so lange keinen der wartenden Jobs, warten sie nicht wirklich.
IDLE_SECONDS = 180
# Danach zählen sie wieder, auch wenn der nächste Abgleich ausbleibt.
IDLE_KEEP = 1800


@dataclass(frozen=True)
class Offer:
    """A job believed to wait. ``since``: free runners could take it from then on (as far as known)."""

    created: float
    repo: str
    runner_class: str
    since: float
    delivered: bool


@dataclass
class Seat:
    """Where a slot without a job waits; ``registered`` is False between a move and the new registration."""

    repo: str
    since: float
    registered: bool


@dataclass
class History:
    """Assignments of one runner class: (time, repository, slot), oldest first."""

    turns: int = 0
    log: list[tuple[float, str, str]] = field(default_factory=list)
    seats: dict[str, Seat] = field(default_factory=dict)
    # Repository → (Jobs bis zu diesem Zeitpunkt warten nicht wirklich, festgestellt um)
    idle: dict[str, tuple[float, float]] = field(default_factory=dict)
    # Zuteilungen (Zeit, Platz), denen keine Registrierung folgte: Dort wurde kein Auftrag bearbeitet.
    failed: list[tuple[float, str]] = field(default_factory=list)

    def order(self, remaining: dict[str, int], overdue: dict[str, float]) -> list[str]:
        """Repositories for the next free slots, one entry per waiting job.

        Every other turn goes to the repository with overdue jobs that waited
        longest since its oldest job or its last assignment, so with ``n`` such
        repositories each gets a slot within ``2 n`` assignments. The turns in
        between follow the length of the queues.
        """
        rest = dict(remaining)
        now = time.time()
        last: dict[str, float] = {}
        for moment, repo, _ in self.log:
            last[repo] = max(moment, last.get(repo, 0.0))
        served = Counter(repo for moment, repo, _ in self.log if moment > now - SHARE_SECONDS)
        result: list[str] = []
        for step in range(sum(rest.values())):
            open_repos = sorted(repo for repo, count in rest.items() if count > 0)
            late = [repo for repo in open_repos if repo in overdue]
            if late and (self.turns + step) % 2 == 0:
                repo = min(late, key=lambda name: max(overdue[name], last.get(name, 0.0)))
            else:
                repo = max(open_repos, key=lambda name: remaining[name] / (served[name] + 1))
            rest[repo] -= 1
            served[repo] += 1
            last[repo] = now + step
            result.append(repo)
        return result

    def settle(self, slot: str, current: str | None) -> None:
        """Note where the slot waits now; notice jobs a free runner did not get for :data:`IDLE_SECONDS`."""
        now = time.time()
        # Nach einem Uhrsprung zurück gelten Einträge aus der Zukunft nicht.
        self.log = [entry for entry in self.log if entry[0] <= now]
        if current is None:
            # Der Auftrag ist fertig, auch wenn er zu kurz war, um als „belegt“ aufzufallen.
            if slot in self.seats and self.seats[slot].registered:
                self.release(slot)
            return
        repo = current.removeprefix("repos/")
        seat = self.seats.get(slot)
        if seat is None or seat.repo != repo or not seat.registered or seat.since > now:
            self.release(slot)
            self.seats[slot] = Seat(repo, now, True)
        elif now - seat.since >= IDLE_SECONDS:
            self.idle[repo] = (now - IDLE_SECONDS, now)

    def announced(self, slot: str, waiting: Collection[str]) -> str | None:
        """The repository a move of this slot has just chosen, for the registration that follows."""
        seat = self.seats.get(slot)
        if seat is None or seat.registered or seat.repo not in waiting:
            return None
        return f"repos/{seat.repo}" if 0 <= time.time() - seat.since <= MOVE_SECONDS else None

    def assign(self, slot: str, base: str, current: str | None) -> None:
        """Remember the decision; staying and the registration after a move are no new assignment."""
        if base == current:
            return
        now, repo = time.time(), base.removeprefix("repos/")
        seat = self.seats.get(slot)
        announced = current is None and seat is not None and not seat.registered and seat.repo == repo
        repeated = current is not None and any(
            entry[1:] == (repo, slot) and 0 <= now - entry[0] <= MOVE_SECONDS for entry in self.log
        )
        if not announced:
            self.release(slot)
        self.seats[slot] = Seat(repo, now, current is None)
        if repeated:
            self.failed = [entry for entry in self.failed if entry != self._latest(slot)]
        if announced or repeated:
            return
        self.turns += 1
        self.log = [entry for entry in self.log if 0 <= now - entry[0] <= LOG_SECONDS][1 - LOG_ENTRIES :]
        self.log.append((now, repo, slot))
        kept = {(moment, name) for moment, _, name in self.log}
        self.failed = [entry for entry in self.failed if entry in kept]

    def release(self, slot: str) -> None:
        """The slot is busy or a move failed; without a registration nobody took a job there."""
        seat = self.seats.pop(slot, None)
        entry = self._latest(slot)
        if seat is not None and not seat.registered and entry is not None and entry not in self.failed:
            self.failed.append(entry)

    def _latest(self, slot: str) -> tuple[float, str] | None:
        return next(((moment, name) for moment, _, name in reversed(self.log) if name == slot), None)

    def open_demand(
        self, counts: Counts, runner_class: str, offers: list[Offer], last_scan: float
    ) -> tuple[Counts, list[Arrival]]:
        """The queue without jobs that are most likely gone although no message said so.

        Jobs known from a scan only (their repository sends no ``workflow_job``)
        also end unnoticed: every slot assigned there since the scan stands for
        one of them, the oldest first. Jobs an idle runner did not get do not
        count until the next scan confirms them.
        """
        gone, now = self._taken(last_scan), time.time()
        result = {repo: dict(classes) for repo, classes in counts.items()}
        arrivals: list[Arrival] = []
        for offer in sorted(offers, key=lambda item: (item.created, item.repo, item.runner_class, item.since)):
            if offer.runner_class != runner_class:
                continue
            until, noticed = self.idle.get(offer.repo, (0.0, 0.0))
            dropped = max(last_scan, now - IDLE_KEEP) < noticed <= now and offer.since <= until
            if not dropped and not offer.delivered and offer.since <= last_scan and gone[offer.repo] > 0:
                gone[offer.repo] -= 1
                dropped = True
            if dropped:
                classes = result.get(offer.repo, {})
                classes[runner_class] = max(0, classes.get(runner_class, 0) - 1)
            else:
                arrivals.append((offer.created, offer.repo, offer.runner_class))
        return result, arrivals

    def _taken(self, last_scan: float) -> Counter[str]:
        """Assignments per repository since the scan, without slots that still wait there."""
        taken = Counter(
            repo for moment, repo, name in self.log if moment > last_scan and (moment, name) not in self.failed
        )
        latest = {name: (moment, repo) for moment, repo, name in self.log}
        for name, seat in self.seats.items():
            moment, repo = latest.get(name, (0.0, ""))
            if moment > last_scan and repo == seat.repo:
                taken[repo] -= 1
        return taken


def _to_json(history: History) -> dict[str, object]:
    return {
        "zuteilungen": history.turns,
        "verlauf": history.log,
        "plaetze": {slot: [seat.repo, seat.since, seat.registered] for slot, seat in history.seats.items()},
        "ohne_auftrag": history.idle,
        "gescheitert": history.failed,
    }


@dataclass
class Served:
    classes: dict[str, History] = field(default_factory=dict)

    def of(self, runner_class: str) -> History:
        return self.classes.setdefault(runner_class, History())


def _load(path: Path) -> Served:
    served = Served()
    try:
        for name, raw in json.loads(path.read_text(encoding="utf-8")).items():
            served.classes[name] = History(
                int(raw["zuteilungen"]),
                [(float(moment), str(repo), str(slot)) for moment, repo, slot in raw["verlauf"]],
                {slot: Seat(str(repo), float(since), bool(at)) for slot, (repo, since, at) in raw["plaetze"].items()},
                {repo: (float(until), float(noticed)) for repo, (until, noticed) in raw["ohne_auftrag"].items()},
                [(float(moment), str(slot)) for moment, slot in raw.get("gescheitert", [])],
            )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return Served()
    return served


@contextmanager
def served_state(cache_path: Path) -> Iterator[Served]:
    """Read-modify-write of the history; serializes the assignment of the slots of this machine."""
    path = cache_path.with_suffix(".verteilung")
    with _assignment_lock(cache_path):
        served = _load(path)
        yield served
        content = {name: _to_json(history) for name, history in served.classes.items()}
        with suppress(OSError):
            write_atomic(path, json.dumps(content, sort_keys=True) + "\n", mode=0o600)


@contextmanager
def _assignment_lock(cache_path: Path) -> Iterator[None]:
    """Without a usable lock the assignment goes on unserialized, as a free slot must not stand still."""
    try:
        import fcntl

        cache_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        lock = cache_path.with_suffix(".vergabe").open("a")
    except (ImportError, OSError):
        yield
        return
    with lock:
        with suppress(OSError):
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        yield
