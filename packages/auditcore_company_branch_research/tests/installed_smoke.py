"""Run with python -I against an installed wheel or Debian package; no pytest needed."""

from importlib.metadata import distribution
from importlib.util import find_spec

from auditcore_company_branch_research import (
    Branch,
    Evidence,
    assess,
    methods,
    missing,
    organisation,
)


def main() -> None:
    """Exercise search, kind of organisation and checklist without optional extras."""
    package = distribution("auditcore_company_branch_research")
    assert package.version == "0.2.0"
    runtime = [r for r in package.requires or [] if "extra ==" not in r]
    assert runtime == [], runtime
    assert find_spec("auditcore") is None
    text = Evidence("https://example.org/", "HTML", "Biotechnologie und Handel")
    result = assess(Branch(("Biotechnologie",), region="DE7"), "test", [text], region="DE712")
    assert result.matches == ("Biotechnologie",) and result.region_match is True
    assert all(entry.version and entry.grenzen for entry in methods())
    row = {"Name": "Bundesinstitut für Impfstoffe und biomedizinische Arzneimittel"}
    assert organisation(row).kind == "behoerde"
    assert missing([row], ["Paul-Ehrlich-Institut", "Georg-Speyer-Haus"]) == ["Georg-Speyer-Haus"]


if __name__ == "__main__":
    main()
