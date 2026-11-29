"""Composed Handelsregister client."""

from .handelsregister_cache import _HandelsregisterCache
from .handelsregister_documents import _HandelsregisterDocumentMixin
from .handelsregister_search import _HandelsregisterSearchMixin


class _HandelsregisterClient(
    _HandelsregisterSearchMixin, _HandelsregisterDocumentMixin, _HandelsregisterCache
):
    """Search, cache and document operations for Handelsregister.ai."""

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
    DEFAULT_FEATURES = list(ALL_FEATURES.keys())
