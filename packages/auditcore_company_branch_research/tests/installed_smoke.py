"""Run with python -I against an installed wheel or Debian package; no pytest needed."""

from importlib.metadata import distribution
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from auditcore_company_branch_research import (
    Branch,
    Evidence,
    assess,
    methods,
    missing,
    organisation,
)
from auditcore_company_branch_research.database import (
    INTERFACE_VERSION,
    CompanyQuery,
    CompanySearch,
    Settings,
    interface_contract,
)


def main() -> None:
    """Exercise search, kind of organisation and checklist without optional extras."""
    package = distribution("auditcore_company_branch_research")
    assert package.version == "0.3.0"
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
    _search_without_database()


def _search_without_database() -> None:
    """The search creates its local database and never reports an outage as no companies."""
    assert interface_contract()["x-fassung"] == INTERFACE_VERSION
    with TemporaryDirectory() as folder:
        path = Path(folder) / "firmen.sqlite"
        answer = CompanySearch(Settings(path)).search(CompanyQuery("Enzyme"))
        assert path.exists() and answer.data == () and not answer.complete


if __name__ == "__main__":
    main()
