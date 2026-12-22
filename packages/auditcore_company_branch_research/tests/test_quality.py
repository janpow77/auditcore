"""Vertrauensbereiche, geglättete Kreiswerte, Stichproben, Güte und Trichter."""

from fractions import Fraction
from itertools import combinations

import pytest

from auditcore_company_branch_research import (
    Population,
    StepCheck,
    agreement,
    review_sample,
    run_funnel,
    sample_result,
    step_quality,
)
from auditcore_company_branch_research.intervals import (
    poisson_interval,
    upper_bound,
    wilson_interval,
)
from auditcore_company_branch_research.regions import density, smoothed


@pytest.mark.parametrize(
    "count,low,high",
    # Veröffentlichte Tafelwerte des exakten Bereichs, 95 % (Garwood 1936), gerundet.
    [(0, 0.0, 3.689), (1, 0.025, 5.572), (5, 1.623, 11.668), (10, 4.795, 18.390)],
)
def test_poisson_interval(count: int, low: float, high: float) -> None:
    assert poisson_interval(count) == pytest.approx((low, high), abs=0.001)


def test_interval_input() -> None:
    for bad in (-1, 1.5, True):
        with pytest.raises(ValueError):
            poisson_interval(bad)  # type: ignore[arg-type]
    for pair in ((1, 0), (3, 2), (-1, 2)):
        with pytest.raises(ValueError):
            wilson_interval(*pair)
    for numbers in ((5, 0, 0), (5, 6, 0), (5, 2, 3)):
        with pytest.raises(ValueError):
            upper_bound(*numbers)


def _by_listing(population: int, sample: int, found: int) -> int:
    """Referenz: alle möglichen Stichproben aufzählen statt mit Formeln zu rechnen."""
    draws = list(combinations(range(population), sample))
    return max(
        errors
        for errors in range(found, population - (sample - found) + 1)
        if Fraction(sum(sum(i < errors for i in d) <= found for d in draws), len(draws))
        > Fraction(1, 20)
    )


def test_upper_bound_against_listing() -> None:
    for population in range(1, 10):
        for sample in range(1, population + 1):
            for found in range(sample + 1):
                expected = _by_listing(population, sample, found)
                assert upper_bound(population, sample, found) == expected
    assert upper_bound(400, 50, 0) == 21


def test_density_and_smoothing() -> None:
    people = {
        "DE711": Population(100_000, "2025", "Amt"),
        "DE712": Population(200_000, "2025", "Amt"),
        "DE713": Population(700_000, "2025", "Amt"),
        "DE7": Population(6_000_000, "2025", "Amt"),
    }
    rates = density({"DE711": 10, "DE712": 2, "DE714": 1}, people)
    assert [m.bezug[0] for m in rates] == ["DE711", "DE712", "DE713", "DE714"]
    assert rates[0].wert == pytest.approx(10)
    assert dict(rates[0].einzelwerte)["obere_grenze"] == pytest.approx(18.390, abs=0.001)
    # Ein Kreis ohne Einrichtung hat eine Obergrenze, einer ohne Einwohnerzahl keinen Wert.
    assert rates[2].wert == 0 and dict(rates[2].einzelwerte)["obere_grenze"] > 0
    assert rates[3].wert is None

    found = smoothed(rates)
    # Referenzrechnung mit Brüchen nach Marshall 1991.
    counts, sizes = (10, 2, 0), (100_000, 200_000, 700_000)
    mean = Fraction(sum(counts), sum(sizes))
    values = [Fraction(c, n) for c, n in zip(counts, sizes, strict=True)]
    spread = sum(n * (v - mean) ** 2 for v, n in zip(values, sizes, strict=True)) / sum(sizes)
    between = spread - mean / Fraction(sum(sizes), 3)
    assert between > 0
    for entry, value, size in zip(found, values, sizes, strict=True):
        weight = between / (between + mean / size)
        expected = (mean + weight * (value - mean)) * 100_000
        assert entry.wert == pytest.approx(float(expected))
        assert dict(entry.einzelwerte)["gewicht_eigener_wert"] == pytest.approx(float(weight))


def test_smoothing_without_real_differences() -> None:
    people = {key: Population(100_000, "2025", "Amt") for key in ("DE711", "DE712")}
    found = smoothed(density({"DE711": 3, "DE712": 2}, people))
    assert [m.wert for m in found] == pytest.approx([2.5, 2.5])
    assert "zufälliger Streuung" in found[0].hinweis
    assert [m.wert for m in smoothed(density({}, people))] == [0, 0]
    single = smoothed(density({"DE711": 3}, {"DE711": people["DE711"]}))
    assert single[0].wert is None and "nur ein Kreis" in single[0].hinweis


def test_area_codes_are_unified() -> None:
    people = {" de711 ": Population(100_000, "2025", "Amt")}
    assert [(m.bezug, m.wert) for m in density({"DE711": 3}, people)] == [(("DE711",), 3)]
    twice = {**people, "DE711": Population(100_000, "2025", "Amt")}
    with pytest.raises(ValueError, match="mehrfach"):
        density({}, twice)


def test_sample_result() -> None:
    cases = [f"k{i}" for i in range(40)]
    sample = review_sample(cases, seed=7, size=10)
    assert sample == review_sample(reversed(cases), seed=7, size=10)
    errors = dict.fromkeys(sample.ids, False)
    base = "Lauf vom 22.12.2026, nur schwache Belege"
    clean = sample_result(sample, errors, group="knapp_verworfen", base=base)
    assert clean.wert == upper_bound(40, 10, 0) and (clean.zaehler, clean.nenner) == (0, 10)
    assert dict(clean.einzelwerte)["startwert"] == 7 and clean.bezug[1] == base
    assert "nur für diese Grundmenge" in clean.hinweis
    errors[sample.ids[0]] = True
    worse = sample_result(sample, errors, group="vorgeschlagen", base=base)
    assert worse.belege[0].fundstelle == sample.ids[0]
    assert worse.wert == upper_bound(40, 10, 1)
    empty = sample_result(review_sample([], seed=1, size=0), {}, group="vorgeschlagen", base=base)
    assert empty.wert is None and empty.hinweis == "nicht belegt"


def test_sample_needs_every_judgement() -> None:
    sample = review_sample("abcd", seed=1, size=2)
    errors = dict.fromkeys(sample.ids, False)
    with pytest.raises(ValueError, match="auslassen"):
        sample_result(sample, {}, group="vorgeschlagen", base="Lauf")
    with pytest.raises(ValueError, match="Gruppe"):
        sample_result(sample, errors, group="alle", base="Lauf")
    layers = review_sample("ab", seed=1, strata={"a": "x", "b": "y"}, allocation={"x": 1, "y": 1})
    with pytest.raises(ValueError, match="Schichten"):
        sample_result(layers, {"a": False, "b": False}, group="vorgeschlagen", base="Lauf")


def test_step_quality() -> None:
    checks = [StepCheck("fach_richtig", f"k{i}", i > 1, "Durchsicht") for i in range(20)]
    found = {m.bezug[0]: m for m in step_quality(checks)}
    right = found["fach_richtig"]
    assert (right.zaehler, right.nenner) == (18, 20) and len(right.belege) == 2
    same = agreement(
        {str(i): "ja" for i in range(20)}, {str(i): "ja" if i > 1 else "nein" for i in range(20)}
    )
    assert tuple(value for _, value in right.einzelwerte) == (same.low, same.high)
    assert found["quelle_stabil"].wert is None
    assert found["quelle_stabil"].hinweis == "noch nicht geprüft"
    with pytest.raises(ValueError, match="doppelt"):
        step_quality([checks[0], checks[0]])
    with pytest.raises(ValueError, match="Schritt"):
        StepCheck("gesamt", "a", True, "Durchsicht")


def test_funnel() -> None:
    found = run_funnel(
        read=1000, matched=80, proposed=30, accepted=10, excluded={"Doppelt": 3, "Anderes Fach": 5}
    )
    assert {" / ".join(m.bezug): m.wert for m in found} == {
        "gelesen": 1000,
        "passend": 80,
        "vorgeschlagen": 30,
        "aufgenommen": 10,
        "ausgeschlossen / Anderes Fach": 5,
        "ausgeschlossen / Doppelt": 3,
        "offen": 12,
    }
    with pytest.raises(ValueError, match="Stufe"):
        run_funnel(read=10, matched=20, proposed=0, accepted=0, excluded={})
    with pytest.raises(ValueError, match="Stufe"):
        run_funnel(read=10, matched=5, proposed=2, accepted=1, excluded={"Doppelt": 2})
    with pytest.raises(ValueError, match="Grund"):
        run_funnel(read=10, matched=5, proposed=2, accepted=1, excluded={" ": 1})
