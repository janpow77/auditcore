"""Reusable company research across public registers and award sources."""

from .clients.natura import _NaturaClient
from .company_records import CompanyRecords
from .models import CompanyResult, HADNotice, TAMAward, TEDNotice

__all__ = [
    "CompanyRecords",
    "CompanyResult",
    "HADNotice",
    "TAMAward",
    "TEDNotice",
    "_NaturaClient",
]
__version__ = "0.1.0"
