"""Run with python -I against an installed wheel or Debian package; no pytest needed."""

from auditcore_flowstat_catalog import block_ids_for_node, find_block, load_catalog, load_schema


def main() -> None:
    """Data files are installed and the lookup works."""
    assert len(load_catalog()["blocks"]) == 91
    assert load_schema()["type"] == "object"
    assert block_ids_for_node("sampling", {"method": "MUS"}) == ("mus",)
    assert find_block("mus") is not None
    assert block_ids_for_node("company_research", {"modus": "bestand"}) == ("company_filter",)
    assert block_ids_for_node("company_research", {"storage_id": "s-1"}) == ("company_check",)
    print("auditcore_flowstat_catalog ok")


if __name__ == "__main__":
    main()
