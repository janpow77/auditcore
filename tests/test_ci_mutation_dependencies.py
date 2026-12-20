"""Interne Pakete aus dem Checkout auflösen, nicht über die Registry."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from ci_mutation_dependencies import dependencies  # noqa: E402

sys.path.pop(0)


def test_dependency_closure(tmp_path: Path) -> None:
    for name, dep in (
        ("app", "helper-lib"),
        ("helper_lib", "core"),
        ("core", "app"),
        ("unused", "app"),
    ):
        package = tmp_path / "packages" / name
        package.mkdir(parents=True)
        (package / "pyproject.toml").write_text(
            f'[project]\nname="{name}"\n[project.optional-dependencies]\n'
            f'dev=["{dep}==1.0", "pytest"]\n'
        )
    paths = dependencies(tmp_path, tmp_path / "packages/app")
    assert [path.name for path in paths] == ["core", "helper_lib"]
    with pytest.raises(ValueError):
        dependencies(tmp_path, tmp_path.parent)


def test_probe_restores_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    sys.path.insert(0, str(ROOT / "scripts"))
    from ci_mutation_probe import pytest_load_initial_conftests

    sys.path.pop(0)
    for value in ("fail", "stats", "module.function__mutmut_2"):
        monkeypatch.setenv("MUTANT_UNDER_TEST", value)
        hook = pytest_load_initial_conftests()
        next(hook)
        assert os.environ["MUTANT_UNDER_TEST"] == ("" if value == "fail" else value)
        hook.close()
        assert os.environ["MUTANT_UNDER_TEST"] == value
