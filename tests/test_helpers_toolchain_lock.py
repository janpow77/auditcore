"""The Node toolchain is installed once even when several processes start at the same time."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from auditcore.tools.helpers import nodetools
from auditcore.tools.helpers.model import HelperToolError

FAKE_NPM = """#!/bin/sh
# Slow fake "npm ci": counts calls and fails like npm when another run is busy.
echo x >> "$NPM_CALLS"
[ -d node_modules ] && { echo "ENOTEMPTY" >&2; exit 1; }
mkdir node_modules
sleep 1
for m in typescript tsx; do mkdir -p node_modules/$m; echo '{}' > node_modules/$m/package.json; done
"""

CALL = "from auditcore.tools.helpers.nodetools import ensure_toolchain; print(ensure_toolchain())"


def test_parallel_processes_install_once(tmp_path: Path) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    npm = bin_dir / "npm"
    npm.write_text(FAKE_NPM)
    npm.chmod(0o755)
    calls = tmp_path / "calls"
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "XDG_CACHE_HOME": str(tmp_path / "cache"),
        "NPM_CALLS": str(calls),
    }
    env.pop("AUDITCORE_HELPERS_TOOLCHAIN", None)
    processes = [
        subprocess.Popen(  # noqa: S603
            [sys.executable, "-c", CALL], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        for _ in range(4)
    ]
    results = [process.communicate(timeout=60) for process in processes]
    assert [p.returncode for p in processes] == [0, 0, 0, 0], [r[1] for r in results]
    assert calls.read_text().count("x") == 1


# In-process tests of the install path: the warm cache of a self-hosted runner and the
# timing of pytest-xdist workers must not decide which lines the coverage ratchet sees.

FAKE_NPM_OK = """#!/bin/sh
echo "$@" > "$NPM_ARGS"
for m in typescript tsx; do mkdir -p node_modules/$m; echo '{}' > node_modules/$m/package.json; done
"""

FAKE_NPM_FAIL = """#!/bin/sh
echo "npm ERR! simulated" >&2
exit 1
"""


def _fake_npm(tmp_path: Path, script: str, monkeypatch: pytest.MonkeyPatch) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    npm = bin_dir / "npm"
    npm.write_text(script)
    npm.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("NPM_ARGS", str(tmp_path / "npm-args"))
    monkeypatch.delenv(nodetools.ENV_TOOLCHAIN, raising=False)


def test_cold_cache_installs_from_shipped_lockfile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_npm(tmp_path, FAKE_NPM_OK, monkeypatch)
    directory = nodetools.ensure_toolchain()
    assert directory.parent == tmp_path / "cache" / "auditcore"
    assert nodetools.is_installed(directory)
    for name in nodetools.MANIFEST_FILES:
        assert (directory / name).read_bytes() == (nodetools.NODE_DIR / name).read_bytes()
    assert (tmp_path / "npm-args").read_text().startswith("ci --ignore-scripts")
    assert nodetools.ensure_toolchain() == directory


def test_second_check_under_the_lock_short_circuits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The second ``is_installed`` check under the lock returns without running npm."""
    _fake_npm(tmp_path, FAKE_NPM_FAIL, monkeypatch)
    answers = iter([False, True])
    monkeypatch.setattr(nodetools, "is_installed", lambda _directory: next(answers))
    assert nodetools.ensure_toolchain() == nodetools.toolchain_dir()


def test_failed_npm_ci_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_npm(tmp_path, FAKE_NPM_FAIL, monkeypatch)
    with pytest.raises(HelperToolError, match="simulated"):
        nodetools.ensure_toolchain()


def test_missing_npm_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_npm(tmp_path, FAKE_NPM_OK, monkeypatch)
    monkeypatch.setattr(nodetools.shutil, "which", lambda _name: None)
    with pytest.raises(HelperToolError, match="npm nicht gefunden"):
        nodetools.ensure_toolchain()
