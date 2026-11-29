"""Funding registry query operations."""

from __future__ import annotations

from ._protocols import CompanyResearchContext
from ._shared import _generate_name_variants, _is_relevant_tam_match, log
from .models import CompanyResult


class _TAMQueryMixin:
    def _query_tam(
        self: CompanyResearchContext,
        name: str,
        vorhaben: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None = None,
    ) -> None:
        if self.tam:
            try:
                log.info(f"  [TAM] Suche '{name}'...")
                ms = "DEU" if self.country == "DE" else self.country
                awards = self.tam.search(
                    name,
                    member_state=ms,
                    vat_id=_optional_text(vorhaben.get("vat_id")),
                )
                # Bei 0 Treffern: Namensvarianten automatisch probieren
                if not awards:
                    for variant in _generate_name_variants(name):
                        log.info(f"  [TAM] Variante: '{variant}'...")
                        variant_awards = self.tam.search(variant, member_state=ms)
                        if variant_awards:
                            # False-Positive-Filter: nur Treffer behalten,
                            # deren Beneficiary-Name zum Original passt
                            filtered = [
                                a
                                for a in variant_awards
                                if _is_relevant_tam_match(a.beneficiary_name, name)
                            ]
                            n_fp = len(variant_awards) - len(filtered)
                            if filtered:
                                awards = filtered
                                fp_info = f" ({n_fp} False Positives gefiltert)" if n_fp else ""
                                log.info(
                                    f"  [TAM] ✓ {len(filtered)} Treffer mit '{variant}'{fp_info}"
                                )
                                break
                            else:
                                log.info(
                                    f"  [TAM] {len(variant_awards)} Treffer für '{variant}', "
                                    f"aber alle als False Positive gefiltert"
                                )

                result.tam_awards = awards
                result.tam_total = len(awards)
                result.tam_late_publications = sum(1 for a in awards if a.is_late_publication())
                result.tam_on_time = result.tam_total - result.tam_late_publications
                result.tam_max_delay_days = max((a.delay_days() for a in awards), default=0)
                result.tam_total_amount = sum(
                    float(a.nominal_amount)
                    for a in awards
                    if a.nominal_amount
                    and a.nominal_amount.replace(".", "").replace("-", "").isdigit()
                )
                result.tam_status = "TREFFER" if awards else "KEIN_TREFFER"
            except Exception as e:
                log.error(f"  [TAM] Fehler: {e}")
                result.tam_status = "FEHLER"


class _KohesioQueryMixin:
    def _query_kohesio(
        self: CompanyResearchContext,
        name: str,
        vorhaben: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None = None,
    ) -> None:
        if self.kohesio:
            try:
                log.info(f"  [KOHESIO] Suche '{name}'...")
                projects = self.kohesio.search(name, self.country)
                # Bei 0 Treffern: Namensvarianten automatisch probieren
                if not projects:
                    for variant in _generate_name_variants(name):
                        log.info(f"  [KOHESIO] Variante: '{variant}'...")
                        variant_projects = self.kohesio.search(variant, self.country)
                        if variant_projects:
                            projects = variant_projects
                            log.info(f"  [KOHESIO] ✓ {len(projects)} Treffer mit '{variant}'")
                            break

                result.kohesio_results = projects
                result.kohesio_total = len(projects)
                result.kohesio_total_budget = sum(
                    amount
                    for p in projects
                    if (amount := _numeric_amount(p.get("total_budget"))) is not None
                )
                result.kohesio_total_eu = sum(
                    amount
                    for p in projects
                    if (amount := _numeric_amount(p.get("eu_contribution"))) is not None
                )
                result.kohesio_status = "TREFFER" if projects else "KEIN_TREFFER"
            except Exception as e:
                log.error(f"  [KOHESIO] Fehler: {e}")
                result.kohesio_status = "FEHLER"


def _optional_text(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _numeric_amount(value: object) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return None
    normalized = value.replace(".", "").replace("-", "").strip()
    return float(normalized) if normalized.isdigit() else None
