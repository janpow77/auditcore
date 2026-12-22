"""Which repository one free registration should wait at (pure decision, no files, no network)."""

from __future__ import annotations

import time

from ._fairness import Arrival, History
from .profile import Target

MAX_WAIT_SECONDS = 900


def _slot_number(slot: str, runner_class: str) -> int | None:
    """Instance number of ``<klasse>-<n>`` slots (the supervisor's naming)."""
    suffix = slot.removeprefix(f"{runner_class}-")
    return int(suffix) if suffix != slot and suffix.isdigit() and int(suffix) > 0 else None


def _registration_base(
    target: Target,
    counts: dict[str, dict[str, int]],
    runner_class: str,
    slot: str,
    current: str | None = None,
    placements: dict[str, str] | None = None,
    arrivals: list[Arrival] | None = None,
    history: History | None = None,
) -> str:
    """Choose where one free registration of ``slot`` should wait.

    ``placements`` (slot → base of the free registrations of this class, incl.
    this one) lets slots that already wait where jobs wait stay there; only the
    surplus moves, so two slots never swap repositories.
    """
    repos = target.registration_repos
    waiting = {repo: counts.get(repo, {}).get(runner_class, 0) for repo in repos}
    held = current is not None and current in target.registration_bases
    if not any(waiting.values()):
        # Ohne wartenden Job bleibt eine freie Registrierung, wo sie ist (kein Hin und Her).
        if held and current is not None:
            return current
        offset = sum(map(ord, slot)) % len(repos)
        return f"repos/{repos[offset]}"
    free = dict(placements or {})
    if held and current is not None:
        free[slot] = current
    stay, remaining, movers = _keep_where_demanded(waiting, free)
    if slot in stay:
        return free[slot]
    if not any(remaining.values()):
        # Jeder wartende Job hat schon einen freien Platz: nicht umziehen.
        return current if held and current is not None else f"repos/{_busiest(waiting, slot)}"
    overdue = _overdue(arrivals or [], runner_class, waiting, remaining)
    number = _slot_number(slot, runner_class)
    if overdue or number is not None or slot in movers:
        # Je verbleibendem Job ein Platz; überzählige Plätze reihum dieselbe Liste. Warten
        # Jobs zu lange, wechseln sich die Repositories ab, sonst zählt die Länge der Schlange.
        if overdue:
            demand = (history or History()).order(remaining, overdue)
        else:
            demand = [repo for repo in sorted(repos, key=lambda r: (-remaining[r], r)) for _ in range(remaining[repo])]
        index = movers.index(slot) if slot in movers else (0 if overdue else (number or 1) - 1)
        if slot in movers and index >= len(demand) and held and current is not None:
            # Die übrige Nachfrage decken schon vorrangige Wechsler: bleiben statt nachlaufen.
            return current
        return f"repos/{demand[index % len(demand)]}"
    return f"repos/{_busiest(remaining, slot)}"


def _overdue(
    arrivals: list[Arrival], runner_class: str, waiting: dict[str, int], remaining: dict[str, int]
) -> dict[str, float]:
    """Repositories with overdue jobs no free slot covers → creation of the oldest of them."""
    seen = dict.fromkeys(waiting, 0)
    cutoff = time.time() - MAX_WAIT_SECONDS
    overdue: dict[str, float] = {}
    for created, repo, kind in sorted(arrivals):
        if kind != runner_class or not waiting.get(repo) or not 0 < created <= cutoff:
            continue
        seen[repo] += 1
        if waiting[repo] - remaining[repo] < seen[repo] <= waiting[repo]:
            overdue.setdefault(repo, created)
    return overdue


def _keep_where_demanded(waiting: dict[str, int], free: dict[str, str]) -> tuple[set[str], dict[str, int], list[str]]:
    """Slots that stay (at most one per waiting job and repo), demand left, slots that move."""
    stay: set[str] = set()
    remaining = dict(waiting)
    for other in sorted(free, key=lambda name: (_slot_sort(name), name)):
        repo = free[other].removeprefix("repos/")
        if remaining.get(repo, 0) > 0:
            remaining[repo] -= 1
            stay.add(other)
    movers = sorted((name for name in free if name not in stay), key=lambda name: (_slot_sort(name), name))
    return stay, remaining, movers


def _slot_sort(slot: str) -> int:
    suffix = slot.rsplit("-", 1)[-1]
    return int(suffix) if suffix.isdigit() else 0


def _busiest(waiting: dict[str, int], slot: str) -> str:
    busiest = max(waiting.values(), default=0)
    candidates = [repo for repo, count in waiting.items() if count == busiest]
    return candidates[sum(map(ord, slot)) % len(candidates)]
