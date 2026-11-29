"""Installed-wheel smoke test; runs with ``python -I`` and no pytest dependency."""

from __future__ import annotations

from importlib.metadata import distribution
from importlib.util import find_spec

from auditcore_company_research import CompanyRecords


def main() -> None:
    """Check the installed distribution and its isolated public dispatcher."""
    package = distribution("auditcore_company_research")
    requirements = package.requires or []
    assert any(requirement.startswith("requests>=2.28") for requirement in requirements)
    assert any(requirement.startswith("urllib3>=1.26") for requirement in requirements)
    assert any(requirement.startswith("lxml>=4.9") for requirement in requirements)
    assert find_spec("auditcore") is None

    records = CompanyRecords(
        enable_tam=False,
        enable_handelsregister=False,
        enable_natura=False,
        enable_kohesio=False,
        enable_ted=False,
        enable_had=False,
        enable_sanctions=False,
        enable_insolvency=False,
        enable_gleif=False,
        enable_lobbyregister=False,
        enable_eu_transparency=False,
    )
    result = records.query({"name": "Example Ltd"})
    assert result.company_name == "Example Ltd"
    print("PASS: installed company research package and dispatcher")


if __name__ == "__main__":
    main()
