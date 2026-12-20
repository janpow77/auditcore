"""Den künstlichen mutmut-Selbsttest erst nach den Importen auslösen.

pytest endet bei absichtlich fehlschlagenden conftest-Importen mit Exit 4
(Aufruffehler). Nur die künstliche Probe wird bis zum Testbeginn aufgeschoben.
Echte Mutanten, Statistik und Referenzlauf bleiben unverändert.
"""

import os

import pytest


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_load_initial_conftests():
    probe = os.environ.get("MUTANT_UNDER_TEST") == "fail"
    if probe:
        os.environ["MUTANT_UNDER_TEST"] = ""
    try:
        yield
    finally:
        if probe:
            os.environ["MUTANT_UNDER_TEST"] = "fail"
