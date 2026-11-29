"""_DataframeMixin helper methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .models import CompanyResult

if TYPE_CHECKING:
    import pandas as pd


class _DataframeMixin:
    def print_summary(self, results: list[CompanyResult]) -> None:
        """Druckt eine tabellarische Zusammenfassung."""
        header = (
            f"{'Nr':>3} │ {'Unternehmen':<30} │ "
            f"{'TAM':>4} │ {'HR':>5} │ {'NAT':>4} │ "
            f"{'KOH':>4} │ {'TED':>4} │ {'HAD':>4} │ "
            f"{'SANK':>4} │ {'INSO':>4}"
        )
        print("=" * len(header))
        print("ERGEBNISÜBERSICHT")
        print("=" * len(header))
        print(header)
        print("─" * len(header))
        for i, r in enumerate(results, 1):
            nat = len(r.natura_ffh_nearby) + len(r.natura_spa_nearby)
            print(
                f"{i:3d} │ {r.company_name[:30]:<30} │ "
                f"{r.tam_total:4d} │ {r.hr_status[:5]:>5} │ {nat:4d} │ "
                f"{r.kohesio_total:4d} │ {r.ted_total:4d} │ {r.had_total:4d} │ "
                f"{len(r.sanctions_matches):4d} │ {len(r.insolvency_matches):4d}"
            )
        print("=" * len(header))

    def to_summary_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame:
        """Erstellt einen zusammenfassenden DataFrame."""
        import pandas as pd

        rows = []
        for r in results:
            rows.append(
                {
                    "Unternehmen": r.company_name,
                    "TAM_Status": r.tam_status,
                    "TAM_Treffer": r.tam_total,
                    "TAM_Verspätet": r.tam_late_publications,
                    "TAM_Betrag": r.tam_total_amount,
                    "HR_Status": r.hr_status,
                    "HR_Rechtsform": r.hr_legal_form,
                    "HR_Gründung": r.hr_founded,
                    "HR_Kapital": r.hr_capital,
                    "NATURA_Status": r.natura_status,
                    "NATURA_Standorte": len(r.natura_checks),
                    "NATURA_FFH": len(r.natura_ffh_nearby),
                    "NATURA_SPA": len(r.natura_spa_nearby),
                    "Kohesio_Status": r.kohesio_status,
                    "Kohesio_Projekte": r.kohesio_total,
                    "Kohesio_Budget": r.kohesio_total_budget,
                    "TED_Status": r.ted_status,
                    "TED_Treffer": r.ted_total,
                    "TED_Wert": r.ted_total_value,
                    "HAD_Status": r.had_status,
                    "HAD_Treffer": r.had_total,
                    "Sanktionen_Status": r.sanctions_status,
                    "Sanktionen_Treffer": len(r.sanctions_matches),
                    "Insolvenz_Status": r.insolvency_status,
                    "Insolvenz_Treffer": len(r.insolvency_matches),
                }
            )
        df = pd.DataFrame(rows)
        return df

    def to_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame:
        """Erstellt einen Detail-DataFrame für TAM-Beihilfen."""
        import pandas as pd

        rows = []
        for r in results:
            for a in r.tam_awards:
                rows.append(
                    {
                        "Unternehmen": r.company_name,
                        "Begünstigter": a.beneficiary_name,
                        "Maßnahme": a.measure_title,
                        "SA_Nummer": a.sa_number,
                        "Nominalbetrag": a.nominal_amount,
                        "Beihilfeelement": a.aid_element,
                        "Währung": a.currency,
                        "Instrument": a.aid_instrument,
                        "Gewährt_am": a.date_granted,
                        "Veröffentlicht_am": a.publication_date,
                        "Bewilligungsbehörde": a.granting_authority,
                        "Ziel": a.objective,
                        "Sektor": a.sector,
                        "Verspätet": "JA" if a.is_late_publication() else "NEIN",
                        "Verspätung_Tage": a.delay_days(),
                    }
                )
        return pd.DataFrame(rows)

    def to_ted_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame:
        """Erstellt einen DataFrame für TED-Vergabebekanntmachungen."""
        import pandas as pd

        rows = []
        for r in results:
            for n in r.ted_notices:
                rows.append(
                    {
                        "Unternehmen": r.company_name,
                        "Publ_Nr": n.publication_number,
                        "Datum": n.publication_date,
                        "Titel": n.notice_title,
                        "Auftraggeber": n.buyer_name,
                        "Gewinner": n.winner_name,
                        "Zuschlagsdatum": n.award_date,
                        "Endwert": n.final_value,
                        "Vertragsart": n.contract_type,
                        "Verfahren": n.procedure_type,
                        "Schätzwert": n.estimated_value,
                        "CPV": n.cpv_code,
                        "Land": n.buyer_country,
                        "Typ": n.notice_type,
                        "URL": n.url,
                    }
                )
        return pd.DataFrame(rows)

    def to_had_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame:
        """Erstellt einen DataFrame für HAD-Ausschreibungen."""
        import pandas as pd

        rows = []
        for r in results:
            for n in r.had_notices:
                rows.append(
                    {
                        "Unternehmen": r.company_name,
                        "Titel": n.titel,
                        "Vergabestelle": n.vergabestelle,
                        "Vergabeart": n.vergabeart,
                        "Leistungsart": n.leistungsart,
                        "CPV": n.cpv,
                        "Ort": n.ort,
                        "Frist": n.frist,
                        "Datum": n.datum,
                        "ID": n.bekanntmachung_id,
                        "URL": n.url,
                    }
                )
        return pd.DataFrame(rows)

    def to_directors_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame:
        """DataFrame: Geschäftsführer / Vertretungsberechtigte."""
        import pandas as pd

        rows = []
        for r in results:
            for d in r.hr_directors:
                role = d.get("role", d.get("position", ""))
                # Dict-Position in lesbaren String umwandeln
                if isinstance(role, dict):
                    role = role.get("de", {}).get("long", "") if "de" in role else str(role)
                rows.append(
                    {
                        "Unternehmen": r.company_name,
                        "Name": d.get("name", ""),
                        "Position": role,
                        "Seit": d.get("since", d.get("startDate", "")),
                        "Bis": d.get("until", d.get("endDate", "")),
                    }
                )
        return pd.DataFrame(rows)

    def to_shareholders_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame:
        """DataFrame: Gesellschafter."""
        import pandas as pd

        rows = []
        for r in results:
            for s in r.hr_shareholders:
                rows.append(
                    {
                        "Unternehmen": r.company_name,
                        "Name": s.get("name", ""),
                        "Anteil": s.get("share", s.get("percentage", "")),
                        "Typ": s.get("type", ""),
                    }
                )
        return pd.DataFrame(rows)

    def to_financial_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame:
        """DataFrame: Finanzkennzahlen (HR)."""
        import pandas as pd

        rows = []
        for r in results:
            for kpi in r.hr_financial_kpi:
                rows.append(
                    {
                        "Unternehmen": r.company_name,
                        "Jahr": kpi.get("year", kpi.get("reportingYear", "")),
                        "Bilanzsumme": kpi.get(
                            "active_total",
                            kpi.get("totalAssets", kpi.get("balanceSheetTotal")),
                        ),
                        "Eigenkapital": kpi.get("equity", ""),
                        "Umsatz": kpi.get("revenue", kpi.get("turnover")),
                        "Gewinn": kpi.get("net_income", kpi.get("profit", kpi.get("netIncome"))),
                        "Personalaufwand": kpi.get("personnel_expenses"),
                        "Materialaufwand": kpi.get("material_expenses"),
                        "Mitarbeiter": kpi.get("employees"),
                    }
                )
        return pd.DataFrame(rows)

    def to_sanctions_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame:
        """DataFrame: Sanktionslisten-Prüfung (Firma + GF + Gesellschafter)."""
        import pandas as pd

        rows = []
        for r in results:
            # Geprüfte Namen dokumentieren
            checked_names: list[tuple[str, str]] = [("Firma", r.company_name)]
            for d in r.hr_directors:
                name = d.get("name")
                if isinstance(name, str) and name:
                    checked_names.append(("Geschäftsführer", name))
            for s in r.hr_shareholders:
                name = s.get("name")
                if isinstance(name, str) and name:
                    checked_names.append(("Gesellschafter", name))

            if r.sanctions_matches:
                for m in r.sanctions_matches:
                    rows.append(
                        {
                            "Unternehmen": r.company_name,
                            "Geprüfte_Rolle": m.get("geprüft_als", ""),
                            "Suchbegriff": m.get("suchbegriff", ""),
                            "Treffer_Name": m.get("name", ""),
                            "Typ": m.get("type", ""),
                            "Programm": m.get("programme", ""),
                            "Gelistet_seit": m.get("listed_since", ""),
                            "Match_Typ": m.get("match_type", ""),
                            "Bemerkung": m.get("remark", ""),
                            "Stichtag": r.sanctions_checked_at,
                        }
                    )
            else:
                # Alle geprüften Namen als "kein Treffer" dokumentieren
                for rolle, suchname in checked_names:
                    rows.append(
                        {
                            "Unternehmen": r.company_name,
                            "Geprüfte_Rolle": rolle,
                            "Suchbegriff": suchname,
                            "Treffer_Name": "",
                            "Typ": "",
                            "Programm": "",
                            "Gelistet_seit": "",
                            "Match_Typ": "KEIN_TREFFER",
                            "Bemerkung": "",
                            "Stichtag": r.sanctions_checked_at,
                        }
                    )
        return pd.DataFrame(rows)

    def to_insolvency_dataframe(self, results: list[CompanyResult]) -> pd.DataFrame:
        """DataFrame: Insolvenzbekanntmachungen."""
        import pandas as pd

        rows = []
        for r in results:
            if r.insolvency_matches:
                for m in r.insolvency_matches:
                    rows.append(
                        {
                            "Unternehmen": r.company_name,
                            "Schuldner": m.get("name", ""),
                            "Gericht": m.get("gericht", ""),
                            "Aktenzeichen": m.get("aktenzeichen", ""),
                            "Art": m.get("art", ""),
                            "Datum": m.get("datum", ""),
                            "Stichtag": r.insolvency_checked_at,
                        }
                    )
            else:
                rows.append(
                    {
                        "Unternehmen": r.company_name,
                        "Schuldner": "",
                        "Gericht": "",
                        "Aktenzeichen": "",
                        "Art": r.insolvency_status,
                        "Datum": "",
                        "Stichtag": r.insolvency_checked_at,
                    }
                )
        return pd.DataFrame(rows)
