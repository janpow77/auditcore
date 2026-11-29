"""Handelsregister client _HandelsregisterSearchMixin behavior."""

from __future__ import annotations

from difflib import SequenceMatcher
from typing import Protocol

import requests

from .._shared import _strip_legal, log


class _SearchContext(Protocol):
    session: requests.Session
    BASE_URL: str
    MATCH_THRESHOLD: float
    DEFAULT_FEATURES: list[str]

    def _best_company_match(
        self, name: str, results: list[dict[str, object]]
    ) -> dict[str, object] | None: ...

    def _log_search_error(self, response: requests.Response) -> None: ...

    def fetch_organization(
        self,
        name: str,
        features: list[str] | None = None,
        use_cache: bool = True,
    ) -> dict[str, object]: ...

    def _save_cache(self, entity_id: str, data: dict[str, object]) -> None: ...

    def _load_cache(self, entity_id: str) -> dict[str, object] | None: ...


class _HandelsregisterSearchMixin:
    BASE_URL = "https://handelsregister.ai/api/v1"
    MATCH_THRESHOLD = 0.6
    ALL_FEATURES = {
        "financial_kpi": 1,
        "balance_sheet_accounts": 3,
        "profit_and_loss_account": 3,
        "related_persons": 2,
        "publications": 1,
        "insolvency_publications": 1,
        "annual_financial_statements": 5,
        "shareholders": 5,
    }
    DEFAULT_FEATURES = list(ALL_FEATURES)

    def search_company(
        self: _SearchContext, name: str, address: str | None = None
    ) -> dict[str, object] | None:
        """Search the register and return the best fuzzy-name match."""
        try:
            response = self.session.get(
                f"{self.BASE_URL}/search-organizations",
                params={"q": name, "limit": "5"},
                timeout=20,
            )
            if response.status_code != 200:
                self._log_search_error(response)
                return None
            payload = _json_record(response.json())
            raw_results = payload.get("results", [])
            results = (
                [_json_record(item) for item in raw_results if isinstance(item, dict)]
                if isinstance(raw_results, list)
                else []
            )
            meta = _json_record(payload.get("meta"))
            credits = meta.get("credits_remaining", "?")
            log.info("HR Search: %s Ergebnisse (Credits verbleibend: %s)", len(results), credits)
            return self._best_company_match(name, results)
        except Exception as exc:
            log.error("HR-Suchfehler für '%s': %s", name, exc)
            return None

    def _best_company_match(
        self: _SearchContext, name: str, results: list[dict[str, object]]
    ) -> dict[str, object] | None:
        if not results:
            return None
        query_clean = _strip_legal(name).lower()
        best_match, best_ratio = _find_best_match(query_clean, results)
        if best_match and best_ratio >= self.MATCH_THRESHOLD:
            log.info(
                "HR: Match '%s' (Score: %.2f) für '%s'",
                best_match.get("name"),
                best_ratio,
                name,
            )
            return best_match
        top_name = results[0].get("name", "")
        log.warning(
            "HR: Kein ausreichender Match für '%s' (bester Kandidat: '%s', Score: %.2f < %s)",
            name,
            top_name,
            best_ratio,
            self.MATCH_THRESHOLD,
        )
        return None

    @staticmethod
    def _log_search_error(response: requests.Response) -> None:
        if response.status_code == 401:
            log.error("HR Search: Ungültiger API-Key!")
        elif response.status_code == 402:
            log.error("HR Search: Nicht genügend Credits!")
        else:
            log.warning("HR Search HTTP %s: %s", response.status_code, response.text[:200])

    def fetch_organization(
        self: _SearchContext,
        name: str,
        features: list[str] | None = None,
        use_cache: bool = True,
    ) -> dict[str, object]:
        """Ruft vollständige Firmendaten ab via /v1/fetch-organization.

        Args:
            name: Firmenname (oder entity_id).
            features: Liste der Features (default: alle Standard-Features).
            use_cache: Bei True wird zuerst im Cache gesucht.

        Returns:
            Vollständiges API-Response-Dict oder {}.
        """
        if features is None:
            features = self.DEFAULT_FEATURES

        try:
            # URL-Parameter: q=... + feature=... (wiederholt)
            params = [("q", name)]
            for f in features:
                params.append(("feature", f))

            resp = self.session.get(
                f"{self.BASE_URL}/fetch-organization",
                params=params,
                timeout=60,
            )
            if resp.status_code == 200:
                data = _json_record(resp.json())
                entity_id = data.get("entity_id", "")
                meta = _json_record(data.get("meta"))
                cost = meta.get("request_credit_cost", "?")
                left = meta.get("credits_remaining", "?")
                log.info(
                    f"HR Fetch: '{data.get('name')}' (Kosten: {cost} Credits, verbleibend: {left})"
                )
                # Im Cache speichern
                if isinstance(entity_id, str) and entity_id:
                    self._save_cache(entity_id, data)
                return data
            elif resp.status_code == 402:
                log.error("HR Fetch: Nicht genügend Credits!")
            elif resp.status_code == 401:
                log.error("HR Fetch: Ungültiger API-Key!")
            else:
                body = resp.text[:300]
                log.warning(f"HR Fetch HTTP {resp.status_code}: {body}")
        except Exception as e:
            log.error(f"HR-Detailfehler für '{name}': {e}")
        return {}

    def get_company_details(
        self: _SearchContext,
        entity_id: str,
        features: list[str] | None = None,
        use_cache: bool = True,
    ) -> dict[str, object]:
        """Holt Details: zuerst Cache, dann API.

        Abwärtskompatibel – akzeptiert entity_id oder Firmennamen.
        """
        cached = self._load_cache(entity_id)
        if cached:
            return cached
        return self.fetch_organization(entity_id, features=features, use_cache=use_cache)

    @classmethod
    def estimate_credits(
        cls,
        features: list[str] | None = None,
        documents: list[str] | None = None,
        search: bool = True,
    ) -> int:
        """Schätzt den Credit-Verbrauch pro Unternehmen.

        Args:
            features: Liste der Features (default: alle Standard-Features).
            documents: Liste der Dokumenttypen (default: keine).
            search: Ob eine Suche durchgeführt wird (1 Credit).
        """
        COSTS = {
            "financial_kpi": 1,
            "balance_sheet_accounts": 3,
            "profit_and_loss_account": 3,
            "related_persons": 2,
            "publications": 1,
            "insolvency_publications": 1,
            "annual_financial_statements": 5,
            "shareholders": 5,
            "news": 10,
            "website_content": 0,
        }
        c = 1 if search else 0  # Suche
        c += 5  # Basis fetch-organization
        if features is None:
            features = list(cls.ALL_FEATURES.keys())
        for f in features:
            c += COSTS.get(f, 0)
        if documents:
            c += len(documents) * 5
        return c


def _find_best_match(
    query: str, results: list[dict[str, object]]
) -> tuple[dict[str, object] | None, float]:
    best_match = None
    best_ratio = 0.0
    for result in results:
        candidate_value = result.get("name", "")
        candidate = candidate_value.strip() if isinstance(candidate_value, str) else ""
        if not candidate:
            continue
        cleaned = _strip_legal(candidate).lower()
        ratio = SequenceMatcher(None, query, cleaned).ratio()
        if query in cleaned or cleaned in query:
            ratio = max(ratio, 0.85)
        if ratio > best_ratio:
            best_match, best_ratio = result, ratio
    return best_match, best_ratio


def _json_record(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        return {}
    return {str(key): item for key, item in value.items()}
