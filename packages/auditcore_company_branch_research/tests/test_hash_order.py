"""Ergebnisse hängen nicht vom zufälligen Startwert für Hashwerte eines Prozesses ab."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from auditcore_company_branch_research import (
    Branch,
    Hit,
    evidence_strength,
    group_candidates,
    load_rules,
    match_row,
    review_sample,
    similar_names,
)
from auditcore_company_branch_research.database import CompanyQuery, LocalDatabase, contract

SEEDS = range(1, 7)
# Dieselbe Fassung wie in diesem Prozess, auch wenn eine andere installiert ist.
SOURCE = str(Path(contract.__file__).parents[2])
MIXED = (
    Hit("fachwort_titel", "Enzyme", "stark"),
    Hit("fachwort_titel", "Proteine", "schwach"),
    Hit("foerderbereich", "B00308", "mittel"),
    Hit("foerderbereich", "B00309", "schwach"),
)
PLACES = ("Kassel", "Fulda", "Kassel, Hessen", "", "Gießen", "Hanau")


def _rows() -> list[dict[str, object]]:
    """Zwölf Einrichtungen mit wechselnden Namen, Orten, Quellen und gemischten Stärken."""
    return [
        {
            "Name": f"Muster {i % 12} {('GmbH', 'AG', 'Enzyme GmbH')[i % 3]}",
            "Ort": PLACES[i % len(PLACES)],
            "NUTS": f"DE7{i % 3 + 1}",
            "Quellsystem": ("bund", "cordis")[i % 2],
            "Organisations_ID": str(i % 9) if i % 4 else "",
            "Fundstelle": str(i),
            "Quelle": f"https://example.org/{i}",
            "Projekt": "Erfundene Enzyme",
            "Treffer": MIXED[i % 3 :],
        }
        for i in range(48)
    ]


def _candidates() -> object:
    first = group_candidates(_rows()[:24])
    stock = [{"Name": f"Muster {i} GmbH", "Ort": place} for i in range(6) for place in PLACES]
    found = group_candidates(_rows(), inventory=stock, previous=[c.keys for c in first])
    return found, [evidence_strength(candidate) for candidate in found]


def _names() -> object:
    names = [f"Muster {i} Enzyme GmbH" for i in range(12)]
    rules = load_rules(
        {"wortstaemme": ["protein", "enzym"], "namensbestandteile": ["biotech", "genom"]}
    )
    row = {"Name": "Biotech Genom Protein Enzymwerk", "Projekt": "Enzyme und Proteine"}
    hits = match_row(rules, Branch(("Enzyme", "Proteine")), row)
    return similar_names("Muster Enzyme", names), hits, review_sample(names, seed=1, size=4)


def _decided(path: Path) -> object:
    """Acht aufgenommene Firmen erweisen sich als eine; ihre Belege zählen weiter."""
    store = LocalDatabase(path)
    store.save_rows(
        [{**row, "Name": f"Firma {i} GmbH", "Ort": ""} for i, row in enumerate(_rows()[:8])]
    )
    hits = sorted(store.search(CompanyQuery(region="DE7")).data, key=lambda hit: hit.name)
    for hit in hits:
        store.decide(hit, "aufgenommen")
    object.__setattr__(hits[0], "keys", tuple(key for hit in hits for key in hit.keys))
    decision = store.decide(hits[0], "aufgenommen")
    assert decision.evidence == tuple(mark for hit in hits for mark in hit.evidence)
    found = store.search(CompanyQuery(region="DE7")).data
    shown = [(hit.name, hit.keys, hit.names, hit.places, hit.evidence, hit.notes) for hit in found]
    return decision.keys, decision.names, decision.evidence, shown


def _violations() -> object:
    """Bei mehreren Verstößen nennt die Meldung den ersten in der Reihenfolge des Vertrags."""
    found = []
    for name in ("treffer", "beleg", "schritt", "huelle"):
        schema = contract._definition(name)
        with pytest.raises(contract.ContractError) as caught:
            contract.check(name, dict.fromkeys(schema["properties"], object()))  # type: ignore
        found.append(str(caught.value))
    return found


@pytest.mark.parametrize("part", ["candidates", "names", "decided", "violations"])
def test_same_result_for_every_hash_seed(part: str, tmp_path: Path) -> None:
    found = set()
    for seed in SEEDS:
        done = subprocess.run(  # noqa: S603
            [sys.executable, __file__, part, str(tmp_path / f"{seed}.sqlite")],
            env={**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONPATH": SOURCE},
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert not done.returncode, done.stderr
        found.add(done.stdout)
    assert len(found) == 1


if __name__ == "__main__":
    PARTS = {"candidates": _candidates, "names": _names, "violations": _violations}
    chosen = sys.argv[1]
    print(ascii(PARTS[chosen]() if chosen in PARTS else _decided(Path(sys.argv[2]))))
