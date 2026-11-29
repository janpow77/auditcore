"""Handelsregister result mapping."""

from __future__ import annotations

from ._protocols import CompanyResearchContext
from ._shared import log
from .models import CompanyResult


class _HRQueryMixin:
    def _query_hr(
        self: CompanyResearchContext,
        name: str,
        project: dict[str, object],
        result: CompanyResult,
        hr_features: dict[str, object] | None,
    ) -> None:
        client = self.hr
        if client is None:
            return
        try:
            company_name_value = project.get("official_name", name)
            company_name = company_name_value if isinstance(company_name_value, str) else name
            log.info("  [HR] Suche '%s'...", company_name)
            found = client.search_company(str(company_name), str(project.get("address", "")))
            if not found:
                result.hr_status = "KEIN_TREFFER"
                return
            entity_id = found.get("entity_id", "")
            result.hr_company_id = entity_id if isinstance(entity_id, str) else ""
            details = self._get_hr_details(company_name, found, hr_features)
            if details:
                self._apply_hr_details(details, result)
                result.hr_status = "TREFFER"
            else:
                result.hr_status = "KEIN_TREFFER"
        except Exception as exc:
            log.error("  [HR] Fehler: %s", exc)
            result.hr_status = "FEHLER"

    def _get_hr_details(
        self: CompanyResearchContext,
        name: str,
        found: dict[str, object],
        features: dict[str, object] | None,
    ) -> dict[str, object] | None:
        client = self.hr
        if client is None:
            return None
        entity_id = str(found.get("entity_id", ""))
        cached = client._load_cache(entity_id) if entity_id else None
        if cached:
            return cached
        selected = (features or {}).get("features", client.DEFAULT_FEATURES)
        selected_features = selected if isinstance(selected, list) else client.DEFAULT_FEATURES
        return client.fetch_organization(str(found.get("name", name)), features=selected_features)

    def _apply_hr_details(
        self: CompanyResearchContext, details: dict[str, object], result: CompanyResult
    ) -> None:
        result.hr_raw = details
        result.hr_company_name = str(details.get("name", ""))
        result.hr_legal_form = str(details.get("legal_form", ""))
        result.hr_founded = str(details.get("registration_date", ""))
        result.hr_capital = str(details.get("registered_capital", details.get("share_capital", "")))
        self._set_hr_registration(details, result)
        self._set_hr_people(details, result)
        self._set_hr_financials(details, result)
        client = self.hr
        if result.hr_shareholders and client is not None:
            result.hr_connected_companies = client.fetch_connected_companies(
                {"shareholders": result.hr_shareholders}
            )

    @staticmethod
    def _set_hr_registration(details: dict[str, object], result: CompanyResult) -> None:
        registration = details.get("registration", {})
        if isinstance(registration, dict):
            result.hr_registration = " ".join(
                str(registration.get(key, ""))
                for key in ("court", "register_type", "register_number")
            ).strip()
        else:
            result.hr_registration = str(registration)
        result.hr_purpose = str(details.get("purpose", ""))[:500]
        address = details.get("address", "")
        result.hr_address = address if isinstance(address, (str, dict)) else ""
        contact = details.get("contact_data", {})
        result.hr_contact_data = contact if isinstance(contact, dict) else {}

    def _set_hr_people(
        self: CompanyResearchContext, details: dict[str, object], result: CompanyResult
    ) -> None:
        related = details.get("related_persons", {})
        if isinstance(related, dict):
            result.hr_directors = _dict_records(related.get("current", []))
        elif isinstance(related, list):
            result.hr_directors = _dict_records(related)
        raw = details.get("shareholders", [])
        result.hr_shareholders = self._normalize_shareholders(raw, result)

    @staticmethod
    def _normalize_shareholders(raw: object, result: CompanyResult) -> list[dict[str, object]]:
        if isinstance(raw, list):
            return raw
        if not isinstance(raw, dict):
            return []
        total = raw.get("total_capital", {})
        if total and not result.hr_capital:
            amount = total.get("amount", "")
            result.hr_capital = f"{amount} {total.get('currency', 'EUR')}" if amount else ""
        entries = raw.get("entries", [])
        return [CompanyRecordsValue.shareholder(entry) for entry in entries]

    @staticmethod
    def _set_hr_financials(details: dict[str, object], result: CompanyResult) -> None:
        result.hr_financial_kpi = _dict_records(details.get("financial_kpi", []))
        result.hr_balance_sheets = _dict_records(details.get("balance_sheet_accounts", []))
        result.hr_profit_and_loss = _dict_records(details.get("profit_and_loss_account", []))
        result.hr_publications = _dict_records(details.get("publications", []))
        result.hr_insolvency_publications = _dict_records(
            details.get("insolvency_publications", [])
        )
        result.hr_annual_statements = _dict_records(details.get("annual_financial_statements", []))
        result.hr_news = _dict_records(details.get("news", []))


class CompanyRecordsValue:
    @staticmethod
    def shareholder(entry: dict[str, object]) -> dict[str, object]:
        person = _object_mapping(entry.get("shareholder", {}))
        full_name = f"{person.get('first_name', '')} {person.get('last_name', '')}".strip()
        return {
            "name": full_name or person.get("name", ""),
            "share": entry.get("contribution_ratio", 0),
            "contribution": entry.get("contribution", {}),
            "address": person.get("address", ""),
            "birth_date": person.get("birth_date", ""),
            "raw": entry,
        }


def _dict_records(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    return [_object_mapping(record) for record in value if isinstance(record, dict)]


def _object_mapping(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        return {}
    return {str(key): item for key, item in value.items()}
