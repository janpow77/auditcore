"""Vertrauensbereiche ohne Zusatzpaket: Wilson, Poisson (exakt) und hypergeometrisch (exakt)."""

import math
from collections.abc import Callable

_ERROR = 0.05
_Z = 1.96


def wilson_interval(count: int, total: int) -> tuple[float, float]:
    """Bereich für einen Anteil aus einer Zufallsauswahl, 95 %."""
    if not 0 <= count <= total or total == 0:
        raise ValueError("Anzahl muss zwischen 0 und der geprüften Menge liegen.")
    p = count / total
    centre = (p + _Z * _Z / (2 * total)) / (1 + _Z * _Z / total)
    spread = math.sqrt(p * (1 - p) / total + _Z * _Z / (4 * total * total))
    half = _Z * spread / (1 + _Z * _Z / total)
    return max(0.0, centre - half), min(1.0, centre + half)


def _at_most(count: int, mean: float) -> float:
    """Poisson-Wahrscheinlichkeit für höchstens ``count`` Ereignisse."""
    logs = (k * math.log(mean) - mean - math.lgamma(k + 1) for k in range(count + 1))
    return math.fsum(map(math.exp, logs))


def _solve(low: float, high: float, above: Callable[[float], bool]) -> float:
    for _ in range(100):
        middle = (low + high) / 2
        low, high = (middle, high) if above(middle) else (low, middle)
    return (low + high) / 2


def poisson_interval(count: int) -> tuple[float, float]:
    """Exakter Bereich für eine Anzahl, 95 % (Garwood 1936)."""
    if type(count) is not int or count < 0:
        raise ValueError("Anzahl muss eine ganze Zahl ab 0 sein.")
    limit = count + 10 * math.sqrt(count + 1) + 10
    tail = _ERROR / 2
    low = _solve(1e-12, limit, lambda m: 1 - _at_most(count - 1, m) < tail) if count else 0.0
    return low, _solve(1e-12, limit, lambda m: _at_most(count, m) > tail)


def upper_bound(population: int, sample: int, found: int) -> int:
    """Größte Fehlerzahl in der Grundmenge, die zur Stichprobe noch passt, einseitig 95 %.

    Rechnet exakt mit der hypergeometrischen Verteilung, also ohne Zurücklegen.
    """
    if not 0 <= found <= sample <= population or sample == 0:
        raise ValueError("Es muss gelten: 0 ≤ Fehler ≤ Stichprobe ≤ Grundmenge, Stichprobe über 0.")
    every = math.comb(population, sample)

    def fits(errors: int) -> bool:
        ways = sum(
            math.comb(errors, k) * math.comb(population - errors, sample - k)
            for k in range(found + 1)
        )
        return ways / every > _ERROR

    low, high = found, population - (sample - found)
    while low < high:
        middle = (low + high + 1) // 2
        low, high = (middle, high) if fits(middle) else (low, middle - 1)
    return low
