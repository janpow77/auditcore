"""Runner guard for this repository's workflows, using ``auditcore_runner``.

The rules (``fork``, ``dependabot``, ``secrets``, ``runner-var``) live in
``auditcore_runner.workflows.workflow_findings``; general workflow security is
checked by zizmor and actionlint in ``code-quality-gate``. What remains here is
auditcore-specific: the runner variable ``AUDITCORE_RUNNER`` and the expectation
that every job that can land on the own runners (workstation, GPU host) is clean.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
RUNNER_VARIABLES = ("AUDITCORE_RUNNER",)

# The package is not a dependency of the platform; load its pure module directly.
_SPEC = importlib.util.spec_from_file_location(
    "auditcore_runner_workflows",
    ROOT / "packages/auditcore_runner/src/auditcore_runner/workflows.py",
)
assert _SPEC is not None and _SPEC.loader is not None
workflows = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = workflows  # dataclasses resolve the module by name
_SPEC.loader.exec_module(workflows)

DOCUMENTS = {p.name: yaml.safe_load(p.read_text("utf-8")) for p in sorted(WORKFLOWS.glob("*.yml"))}
FINDINGS = {
    name: workflows.workflow_findings(name, document, RUNNER_VARIABLES)
    for name, document in DOCUMENTS.items()
}


def test_self_hosted_capable_jobs_exist() -> None:
    capable = [
        (name, job)
        for name, document in DOCUMENTS.items()
        for job, body in (document.get("jobs") or {}).items()
        if "uses" not in body and workflows.may_be_self_hosted(body.get("runs-on", ""))
    ]
    assert len(capable) >= 5, "the own runners must still be selectable; parser broken?"


@pytest.mark.parametrize("workflow", sorted(DOCUMENTS))
def test_workflow_is_safe_for_own_runners(workflow: str) -> None:
    findings = [f"{f.job} [{f.rule}] {f.message}" for f in FINDINGS[workflow]]
    assert not findings, "\n".join(findings)


def test_dependabot_is_routed_to_hosted_runners() -> None:
    for name in ("quality.yml", "domain-packages.yml", "js-packages.yml", "code-quality-gate.yml"):
        jobs = DOCUMENTS[name]["jobs"]
        runs_on = [str(body.get("runs-on", "")) for body in jobs.values() if "uses" not in body]
        assert any("github.actor == 'dependabot[bot]'" in r for r in runs_on), name


def test_code_quality_gate_routes_trusted_pull_requests_locally() -> None:
    runs_on = DOCUMENTS["code-quality-gate.yml"]["jobs"]["code-quality-gate"]["runs-on"]
    assert "vars.AUDITCORE_RUNNER" in runs_on
    assert "head.repo.full_name != github.repository" in runs_on
    assert "ubuntu-latest" in runs_on


def test_pr_checks_are_linked_to_ci_ok() -> None:
    """No new PR workflow may silently escape the required aggregate check."""
    triggers = {name for name, doc in DOCUMENTS.items() if "pull_request" in doc.get(True, {})}
    assert triggers == {"autofix.yml", "dependabot-automerge.yml", "code-quality-gate.yml"}
    jobs = DOCUMENTS["code-quality-gate.yml"]["jobs"]
    assert set(jobs["ci-ok"]["needs"]) == jobs.keys() - {"ci-ok"}
    assert "always()" in jobs["ci-ok"]["if"]
    paths = jobs["changes"]["steps"][-1]["run"]
    for name in ("domain-packages", "js-packages", "donut-train-image"):
        target = DOCUMENTS[f"{name}.yml"][True]
        assert "workflow_call" in target
        assert jobs[name]["uses"] == f"./.github/workflows/{name}.yml"
        section = paths.split(f"affected {name} ", 1)[1].split("\naffected ", 1)[0]
        for pattern in target["push"]["paths"]:
            assert f"':(top,glob){pattern}'" in section


def test_ci_ok_is_named_only_in_pull_requests() -> None:
    """A dispatch or push run must not post a skipped (= passing) ``ci-ok``."""
    job = DOCUMENTS["code-quality-gate.yml"]["jobs"]["ci-ok"]
    assert job["name"] == (
        "${{ github.event_name == 'pull_request' && 'ci-ok' || 'ci-ok (kein PR)' }}"
    )
    assert job["if"] == "always() && github.event_name != 'push'"
    script = job["steps"][0]["run"]
    assert 'os.environ["EVENT"] != "pull_request"' in script


def test_aggregate_jobs_do_not_queue_for_own_runners() -> None:
    """Neither runs PR code; they must not wait for the scarce own runners."""
    jobs = DOCUMENTS["code-quality-gate.yml"]["jobs"]
    for name in ("changes", "ci-ok"):
        assert jobs[name]["runs-on"] == "ubuntu-latest", name
    assert "actions/checkout" not in str(jobs["ci-ok"].get("steps"))


def test_ci_ok_evaluates_every_needed_job() -> None:
    script = DOCUMENTS["code-quality-gate.yml"]["jobs"]["ci-ok"]["steps"][0]["run"]
    assert "for name in sorted(jobs):" in script
