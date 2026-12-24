"""Datenquellen der Unternehmenssuche: Firmendatenbank, eigene Funde und direkter Abruf.

Der Baustein enthält keinen Datenbestand. Ohne verknüpfte Firmendatenbank legt er am
übergebenen Pfad eine kleine lokale Datenbank an.
"""

from .contract import interface_contract
from .local import LocalDatabase
from .model import (
    INTERFACE_VERSION,
    Amount,
    Answer,
    BranchHit,
    BranchQuery,
    CheckStep,
    Company,
    CompanyHit,
    CompanyQuery,
    CompanySource,
    FieldValue,
    Limitation,
    LocalDatabaseError,
    Origin,
    OtherValue,
    Proposal,
    ProposalEvidence,
    Receipt,
    SourceError,
    SourceRecord,
    SourceState,
    Withheld,
)
from .remote import DatabaseInfo, RemoteDatabase
from .search import CompanySearch, DirectFetch, DirectResult
from .settings import Settings
from .tables import Decision
from .transfer import Preview, preview, send
from .transport import Connection, Secret

__all__ = [
    "INTERFACE_VERSION",
    "Amount",
    "Answer",
    "BranchHit",
    "BranchQuery",
    "CheckStep",
    "Company",
    "CompanyHit",
    "CompanyQuery",
    "CompanySearch",
    "CompanySource",
    "Connection",
    "DatabaseInfo",
    "Decision",
    "DirectFetch",
    "DirectResult",
    "FieldValue",
    "Limitation",
    "LocalDatabase",
    "LocalDatabaseError",
    "Origin",
    "OtherValue",
    "Preview",
    "Proposal",
    "ProposalEvidence",
    "Receipt",
    "RemoteDatabase",
    "Secret",
    "Settings",
    "SourceError",
    "SourceRecord",
    "SourceState",
    "Withheld",
    "interface_contract",
    "preview",
    "send",
]
