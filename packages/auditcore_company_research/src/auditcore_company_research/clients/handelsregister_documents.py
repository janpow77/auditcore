"""Handelsregister client _HandelsregisterDocumentMixin behavior."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Protocol

import requests

from .._shared import log

_LEGAL_FORMS = (
    "GmbH",
    "AG",
    "KG",
    "OHG",
    "UG",
    "SE",
    "Ltd",
    "Inc",
    "S.A.",
    "B.V.",
    "mbH",
)


class _DocumentContext(Protocol):
    session: requests.Session
    BASE_URL: str

    def search_company(self, name: str, address: str | None = None) -> dict[str, object] | None: ...

    def fetch_document(
        self,
        company_id: str,
        document_type: str = "AD",
        max_attempts: int = 4,
        min_interval_seconds: float = 12.5,
    ) -> bytes | None: ...

    def _handle_document_response(
        self,
        response: requests.Response,
        document_type: str,
        attempt: int,
        max_attempts: int,
        min_interval_seconds: float,
    ) -> tuple[bool, bytes | None]: ...

    def _retry_document_error(
        self,
        error: Exception,
        document_type: str,
        attempt: int,
        max_attempts: int,
        interval: float,
    ) -> bool: ...


class _HandelsregisterDocumentMixin:
    def fetch_document(
        self: _DocumentContext,
        company_id: str,
        document_type: str = "AD",
        max_attempts: int = 4,
        min_interval_seconds: float = 12.5,
    ) -> bytes | None:
        """Download one register document with rate-limit retries."""
        params = {"company_id": company_id, "document_type": document_type}
        for attempt in range(1, max_attempts + 1):
            try:
                response = self.session.get(
                    f"{self.BASE_URL}/fetch-document", params=params, timeout=60
                )
                finished, content = self._handle_document_response(
                    response, document_type, attempt, max_attempts, min_interval_seconds
                )
                if finished:
                    return content
            except Exception as exc:
                if not self._retry_document_error(
                    exc, document_type, attempt, max_attempts, min_interval_seconds
                ):
                    return None
        return None

    def _handle_document_response(
        self,
        response: requests.Response,
        document_type: str,
        attempt: int,
        max_attempts: int,
        min_interval_seconds: float,
    ) -> tuple[bool, bytes | None]:
        status = response.status_code
        if status == 200:
            return True, self._document_content(response, document_type)
        if status == 402:
            log.error("HR Dokument '%s': Nicht genügend Credits!", document_type)
            return True, None
        if status == 404:
            log.info("HR Dokument '%s': nicht verfügbar", document_type)
            return True, None
        if status == 429 and attempt < max_attempts:
            wait_seconds = _retry_seconds(response.headers.get("Retry-After"), min_interval_seconds)
            log.warning(
                "HR Dokument '%s': Rate-Limit (429), warte %.1fs (Versuch %s/%s)",
                document_type,
                wait_seconds,
                attempt,
                max_attempts,
            )
            time.sleep(wait_seconds)
            return False, None
        log.warning("HR Dokument HTTP %s für '%s': %s", status, document_type, response.text[:200])
        return True, None

    @staticmethod
    def _document_content(response: requests.Response, document_type: str) -> bytes | None:
        content_type = response.headers.get("content-type", "")
        if "pdf" in content_type or len(response.content) > 1000:
            log.info("HR Dokument '%s' geladen (%s bytes)", document_type, len(response.content))
            return bytes(response.content)
        log.warning("HR Dokument '%s': Unerwarteter Content-Type (%s)", document_type, content_type)
        return None

    @staticmethod
    def _retry_document_error(
        error: Exception,
        document_type: str,
        attempt: int,
        max_attempts: int,
        interval: float,
    ) -> bool:
        if attempt >= max_attempts:
            log.error("HR Dokument-Fehler für '%s': %s", document_type, error)
            return False
        log.warning(
            "HR Dokument-Fehler '%s' (Versuch %s/%s): %s – retry in %.1fs",
            document_type,
            attempt,
            max_attempts,
            error,
            interval,
        )
        time.sleep(interval)
        return True

    def fetch_all_documents(
        self: _DocumentContext,
        company_id: str,
        save_dir: str | None = None,
        document_types: list[str] | None = None,
        use_cache: bool = True,
        min_interval_seconds: float = 12.5,
    ) -> dict[str, bytes | None]:
        """Lädt alle verfügbaren Dokumente (AD, CD, Gesellschafterliste, Satzung).

        Args:
            company_id: entity_id
            save_dir: Optional – speichert PDFs in diesem Verzeichnis.

        Returns:
            Dict mit document_type -> bytes (oder None).
        """
        docs: dict[str, bytes | None] = {}
        if document_types is None:
            document_types = [
                "AD",
                "CD",
                "shareholders_list",
                "articles_of_association",
            ]

        save_path = Path(save_dir) if save_dir else None
        if save_path:
            save_path.mkdir(parents=True, exist_ok=True)

        for idx, doc_type in enumerate(document_types):
            cached_path = (save_path / f"{company_id}_{doc_type}.pdf") if save_path else None
            if (
                use_cache
                and cached_path
                and cached_path.exists()
                and cached_path.stat().st_size > 500
            ):
                docs[doc_type] = cached_path.read_bytes()
                log.info(f"HR Dokument '{doc_type}' aus Cache: {cached_path.name}")
            else:
                pdf_bytes = self.fetch_document(
                    company_id,
                    doc_type,
                    min_interval_seconds=min_interval_seconds,
                )
                docs[doc_type] = pdf_bytes
                if pdf_bytes and cached_path:
                    cached_path.write_bytes(pdf_bytes)
                    log.info(f"HR Dokument gespeichert: {cached_path}")

            if idx < len(document_types) - 1:
                time.sleep(min_interval_seconds)
        return docs

    def fetch_connected_companies(
        self: _DocumentContext, data: dict[str, object]
    ) -> list[dict[str, object]]:
        """Sucht verbundene Unternehmen basierend auf Gesellschaftern.

        Prüft ob Gesellschafter selbst Unternehmen sind (z.B. "XY GmbH")
        und holt deren Basisdaten via search.
        """
        connected: list[dict[str, object]] = []
        for shareholder in _shareholder_records(data.get("shareholders", [])):
            name = shareholder.get("name")
            if not isinstance(name, str) or len(name) < 4 or not _is_company_name(name):
                continue
            log.info("HR: Verbundenes Unternehmen: '%s'", name)
            connected.append(
                _connected_company_record(self.search_company(name), shareholder, name)
            )
        return connected


def _shareholder_records(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    return [
        {str(key): item for key, item in shareholder.items()}
        for shareholder in value
        if isinstance(shareholder, dict)
    ]


def _is_company_name(name: str) -> bool:
    return any(legal_form in name for legal_form in _LEGAL_FORMS)


def _connected_company_record(
    search_result: dict[str, object] | None,
    shareholder: dict[str, object],
    name: str,
) -> dict[str, object]:
    record: dict[str, object] = {
        "relation": "Gesellschafter",
        "share": shareholder.get("share", shareholder.get("ownership_percentage", "")),
        "name": name,
        "entity_id": search_result.get("entity_id", "") if search_result else "",
        "matched_name": search_result.get("name", "") if search_result else "",
        "address": search_result.get("address", {}) if search_result else {},
    }
    if search_result is None:
        record["note"] = "Nicht im HR gefunden"
    return record


def _retry_seconds(retry_after: str | None, interval: float) -> float:
    try:
        return max(float(retry_after), interval) if retry_after else interval
    except ValueError:
        return interval
