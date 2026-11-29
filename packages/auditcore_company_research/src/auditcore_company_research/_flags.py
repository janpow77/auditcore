"""Risk flag collection for company research results."""

from __future__ import annotations

from datetime import datetime

from .models import CompanyResult

Flag = dict[str, str]


class _FlagMixin:
    def _collect_flags(self, results: list[CompanyResult]) -> list[Flag]:
        flags: list[Flag] = []
        for result in results:
            flags.extend(self._flags_for_result(result))
        return flags

    def _flags_for_result(self, result: CompanyResult) -> list[Flag]:
        flags: list[Flag] = []
        for create_flag in (
            self._tam_flag,
            self._natura_flag,
            self._kohesio_flag,
            self._ted_flag,
            self._had_flag,
            self._sanctions_flag,
            self._insolvency_flag,
            self._new_company_flag,
            self._missing_register_flag,
            self._address_mismatch_flag,
        ):
            flag = create_flag(result)
            if flag:
                flags.append(flag)
        return flags

    @staticmethod
    def _tam_flag(result: CompanyResult) -> Flag | None:
        if not result.tam_late_publications:
            return None
        return {
            "Unternehmen": result.company_name,
            "Quelle": "TAM",
            "Flag": (
                f"{result.tam_late_publications} verspätete Beihilfe-Veröffentlichungen "
                "(Art. 9 AGVO)"
            ),
            "Schwere": "HOCH" if result.tam_max_delay_days > 365 else "MITTEL",
            "Detail": f"Max. Verspätung: {result.tam_max_delay_days} Tage",
        }

    @staticmethod
    def _natura_flag(result: CompanyResult) -> Flag | None:
        if not result.natura_in_protected_area:
            return None
        labels = sorted(
            label
            for check in result.natura_checks
            if check.get("ffh") or check.get("spa")
            if isinstance((label := check.get("label")), str)
        )
        label_text = " + ".join(labels) if labels else "Standort"
        areas = [
            name
            for area in (result.natura_ffh_nearby + result.natura_spa_nearby)[:3]
            if isinstance((name := area.get("name")), str)
        ]
        return {
            "Unternehmen": result.company_name,
            "Quelle": "NATURA",
            "Flag": f"{label_text} in/nahe NATURA 2000: {', '.join(areas)}",
            "Schwere": "HOCH",
            "Detail": f"FFH: {len(result.natura_ffh_nearby)}, SPA: {len(result.natura_spa_nearby)}",
        }

    @staticmethod
    def _kohesio_flag(result: CompanyResult) -> Flag | None:
        if not result.kohesio_total:
            return None
        return {
            "Unternehmen": result.company_name,
            "Quelle": "Kohesio",
            "Flag": f"{result.kohesio_total} weitere EU-Förderprojekte → Doppelförderungs-Check",
            "Schwere": "MITTEL",
            "Detail": f"Gesamtbudget: {result.kohesio_total_budget:,.0f} EUR",
        }

    @staticmethod
    def _ted_flag(result: CompanyResult) -> Flag | None:
        if not result.ted_total:
            return None
        return {
            "Unternehmen": result.company_name,
            "Quelle": "TED",
            "Flag": f"{result.ted_total} Vergabebekanntmachungen in TED",
            "Schwere": "INFO",
            "Detail": f"Geschätzter Gesamtwert: {result.ted_total_value:,.0f} EUR",
        }

    @staticmethod
    def _had_flag(result: CompanyResult) -> Flag | None:
        if not result.had_total:
            return None
        return {
            "Unternehmen": result.company_name,
            "Quelle": "HAD",
            "Flag": f"{result.had_total} Ausschreibungen in der HAD",
            "Schwere": "INFO",
            "Detail": "Prüfung auf Vergaberecht-Compliance empfohlen",
        }

    @staticmethod
    def _sanctions_flag(result: CompanyResult) -> Flag | None:
        if not result.sanctions_matches:
            return None
        details = "; ".join(
            name
            for match in result.sanctions_matches[:3]
            if isinstance((name := match.get("name")), str)
        )
        return {
            "Unternehmen": result.company_name,
            "Quelle": "Sanktionen",
            "Flag": f"⚠ {len(result.sanctions_matches)} Treffer in EU-Sanktionsliste!",
            "Schwere": "KRITISCH",
            "Detail": details,
        }

    @staticmethod
    def _insolvency_flag(result: CompanyResult) -> Flag | None:
        if not result.insolvency_matches:
            return None
        details = "; ".join(
            f"{match.get('art', 'Verfahren')} ({match.get('gericht', '')})"
            for match in result.insolvency_matches[:3]
        )
        return {
            "Unternehmen": result.company_name,
            "Quelle": "Insolvenz",
            "Flag": f"⚠ {len(result.insolvency_matches)} Insolvenzbekanntmachung(en)!",
            "Schwere": "HOCH",
            "Detail": details,
        }

    @staticmethod
    def _new_company_flag(result: CompanyResult) -> Flag | None:
        try:
            age = datetime.now().year - int(result.hr_founded[:4])
        except (ValueError, IndexError):
            return None
        if not result.hr_founded or age > 3:
            return None
        return {
            "Unternehmen": result.company_name,
            "Quelle": "HR",
            "Flag": f"Firma erst {age} Jahr(e) alt (gegr. {result.hr_founded})",
            "Schwere": "MITTEL",
            "Detail": "Junge Firma – ggf. erhöhtes Risiko prüfen",
        }

    @staticmethod
    def _missing_register_flag(result: CompanyResult) -> Flag | None:
        if result.hr_status != "KEIN_TREFFER":
            return None
        return {
            "Unternehmen": result.company_name,
            "Quelle": "HR",
            "Flag": "Kein Handelsregister-Eintrag gefunden",
            "Schwere": "MITTEL",
            "Detail": "Firma ggf. nicht eingetragen oder Namensabweichung",
        }

    @staticmethod
    def _address_mismatch_flag(result: CompanyResult) -> Flag | None:
        if not result.hr_address or not result.location:
            return None
        address = str(result.hr_address).lower()
        city = result.location.lower().split(",")[0].strip()
        if not city or len(city) <= 3 or city in address:
            return None
        return {
            "Unternehmen": result.company_name,
            "Quelle": "HR",
            "Flag": (
                f"Adress-Diskrepanz: HR='{result.hr_address}' "
                f"vs. Durchführungsort='{result.location}'"
            ),
            "Schwere": "INFO",
            "Detail": "Registrierte Adresse weicht vom Durchführungsort ab",
        }
