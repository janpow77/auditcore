"""Public records returned by company research."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime


@dataclass
class TAMAward:
    """Einzelne Beihilfe aus dem TAM."""

    beneficiary_name: str = ""
    national_id: str = ""
    sa_number: str = ""
    aid_instrument: str = ""
    aid_element: str = ""
    nominal_amount: str = ""
    currency: str = "EUR"
    date_granted: str = ""
    granting_authority: str = ""
    measure_title: str = ""
    member_state: str = ""
    objective: str = ""
    sector: str = ""
    publication_date: str = ""

    def is_late_publication(self) -> bool:
        """Prüft, ob die Veröffentlichung verspätet war (>6 Monate nach Gewährung)."""
        try:
            granted = datetime.strptime(self.date_granted, "%Y-%m-%d")
            published = datetime.strptime(self.publication_date, "%Y-%m-%d")
            return (published - granted).days > 182
        except (ValueError, TypeError):
            return False

    def delay_days(self) -> int:
        try:
            granted = datetime.strptime(self.date_granted, "%Y-%m-%d")
            published = datetime.strptime(self.publication_date, "%Y-%m-%d")
            return max(0, (published - granted).days - 182)
        except (ValueError, TypeError):
            return 0


@dataclass
class TEDNotice:
    """Einzelne Vergabebekanntmachung aus TED."""

    publication_number: str = ""
    publication_date: str = ""
    notice_title: str = ""
    buyer_name: str = ""
    buyer_country: str = ""
    contract_type: str = ""
    procedure_type: str = ""
    cpv_code: str = ""
    estimated_value: str = ""
    currency: str = "EUR"
    winner_name: str = ""
    award_date: str = ""
    final_value: str = ""
    notice_type: str = ""
    url: str = ""


@dataclass
class HADNotice:
    """Einzelne Ausschreibung aus der HAD."""

    titel: str = ""
    vergabestelle: str = ""
    vergabeart: str = ""
    leistungsart: str = ""
    cpv: str = ""
    ort: str = ""
    frist: str = ""
    bekanntmachung_id: str = ""
    url: str = ""
    datum: str = ""


@dataclass
class CompanyResult:
    """Aggregiertes Ergebnis aller Datenquellen für ein Unternehmen."""

    # Identifikation
    company_name: str = ""
    location: str = ""
    query_timestamp: str = ""

    # --- TAM ---
    tam_status: str = "NICHT_GEPRÜFT"  # TREFFER / KEIN_TREFFER / FEHLER / NICHT_GEPRÜFT
    tam_total: int = 0
    tam_on_time: int = 0
    tam_late_publications: int = 0
    tam_max_delay_days: int = 0
    tam_total_amount: float = 0.0
    tam_awards: list[TAMAward] = field(default_factory=list)

    # --- Handelsregister ---
    hr_status: str = "NICHT_GEPRÜFT"
    hr_company_name: str = ""
    hr_legal_form: str = ""
    hr_founded: str = ""
    hr_capital: str = ""
    hr_registration: str = ""
    hr_purpose: str = ""
    hr_address: str | dict[str, object] = ""
    hr_directors: list[dict[str, object]] = field(default_factory=list)
    hr_shareholders: list[dict[str, object]] = field(default_factory=list)
    hr_financial_kpi: list[dict[str, object]] = field(default_factory=list)
    hr_balance_sheets: list[dict[str, object]] = field(default_factory=list)
    hr_company_id: str = ""  # entity_id für Dokument-Downloads
    hr_raw: dict[str, object] = field(default_factory=dict)
    hr_publications: list[dict[str, object]] = field(default_factory=list)
    hr_insolvency_publications: list[dict[str, object]] = field(default_factory=list)
    hr_annual_statements: list[dict[str, object]] = field(default_factory=list)
    hr_profit_and_loss: list[dict[str, object]] = field(default_factory=list)
    hr_news: list[dict[str, object]] = field(default_factory=list)
    hr_contact_data: dict[str, object] = field(default_factory=dict)
    hr_documents: dict[str, object] = field(default_factory=dict)  # doc_type -> filename
    hr_connected_companies: list[dict[str, object]] = field(default_factory=list)

    # --- NATURA 2000 ---
    natura_status: str = "NICHT_GEPRÜFT"
    natura_in_protected_area: bool = False
    # Jeder Eintrag: {"label": str, "location_text": str, "lat": float,
    #   "lng": float, "ffh": list[dict[str, object]], "spa": list[dict[str, object]]}
    natura_checks: list[dict[str, object]] = field(default_factory=list)

    # Aggregierte Listen (Vereinigung aller Checks, für Abwärtskompatibilität)
    natura_ffh_nearby: list[dict[str, object]] = field(default_factory=list)
    natura_spa_nearby: list[dict[str, object]] = field(default_factory=list)
    # Koordinaten des ersten erfolgreichen Checks (Kompatibilität)
    natura_lat: float = 0.0
    natura_lng: float = 0.0

    # --- Kohesio ---
    kohesio_status: str = "NICHT_GEPRÜFT"
    kohesio_total: int = 0
    kohesio_total_budget: float = 0.0
    kohesio_total_eu: float = 0.0
    kohesio_results: list[dict[str, object]] = field(default_factory=list)

    # --- TED ---
    ted_status: str = "NICHT_GEPRÜFT"
    ted_total: int = 0
    ted_total_value: float = 0.0
    ted_notices: list[TEDNotice] = field(default_factory=list)

    # --- HAD ---
    had_status: str = "NICHT_GEPRÜFT"
    had_total: int = 0
    had_notices: list[HADNotice] = field(default_factory=list)

    # --- Sanktionslisten (EU CFSP) ---
    sanctions_status: str = "NICHT_GEPRÜFT"
    sanctions_matches: list[dict[str, object]] = field(default_factory=list)
    sanctions_checked_at: str = ""  # Stichtag der Sanktionsliste

    # --- Insolvenzbekanntmachungen ---
    insolvency_status: str = "NICHT_GEPRÜFT"
    insolvency_matches: list[dict[str, object]] = field(default_factory=list)
    insolvency_checked_at: str = ""

    # --- GLEIF (Global Legal Entity Identifier) ---
    gleif_status: str = "NICHT_GEPRÜFT"
    lei_data: list[dict[str, object]] = field(default_factory=list)

    # --- Lobbyregister (Bundestag) ---
    lobby_status: str = "NICHT_GEPRÜFT"
    lobby_data: list[dict[str, object]] = field(default_factory=list)

    # --- EU-Transparenzregister (aus dem geernteten Bestand) ---
    #: ``TREFFER`` | ``KEIN_TREFFER`` | ``NICHT_ERHOBEN`` (Bestand leer oder
    #: nie vollständig geerntet — dann ist ein fehlender Treffer kein Befund)
    #: | ``FEHLER`` | ``NICHT_GEPRÜFT``
    eu_transparency_status: str = "NICHT_GEPRÜFT"
    eu_transparency_data: list[dict[str, object]] = field(default_factory=list)
    #: Stand des Bestands (Exportdatum, Zahl der Eintragungen).
    eu_transparency_stand: dict[str, object] = field(default_factory=dict)
    eu_transparency_vorbehalte: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        d = asdict(self)
        return d
