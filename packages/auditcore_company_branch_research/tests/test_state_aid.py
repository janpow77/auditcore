import pytest

from auditcore_company_branch_research import state_aid_candidates

AWARD = dict(
    source_key="tam_de",
    source_record_id="id",
    nuts_code="DE712",
    beneficiary_name="Mühltal GmbH",
    granting_date="2025-10-03",
    source_url="https://example.org/award",
)


def test_state_aid_distinguishes_awards_and_ambiguous_names() -> None:
    rows = [AWARD, AWARD, dict(AWARD, source_key="other"), dict(AWARD, nuts_code="DE21")]
    profiles = [{"Profil": "02", "Name": "Muehltal AG"}, {"Profil": "01", "Name": "Mühltal GmbH"}]
    result = state_aid_candidates(rows, profiles, region="DE7*")
    assert len(result) == 2
    assert result[0]["Profilhinweise"] == "01 | 02"
    assert result[0]["Namensabgleich"] == "mehrdeutig"
    assert result[0]["Prüfstatus"] == "Offen"


def test_state_aid_unmatched_kept_and_conflict_detected() -> None:
    assert state_aid_candidates([AWARD], [], region="DE")[0]["Profilhinweise"] == ""
    with pytest.raises(ValueError, match="Widersprüchliche"):
        state_aid_candidates([AWARD, dict(AWARD, beneficiary_name="Other")], [], region="DE")
    with pytest.raises(ValueError, match="HTTPS"):
        state_aid_candidates([dict(AWARD, source_url="file:///etc")], [], region="DE")
