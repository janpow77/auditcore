"""Branchensuche auf bereits vorliegenden Belegen, ohne Netz- oder Datenbankzugriff."""

from .activity import Paragraph, activity_intensity
from .candidates import Candidate, group_candidates
from .changes import Change, compare, recheck
from .core import (
    Assessment,
    Branch,
    Evidence,
    Identity,
    assess,
    identity,
    matches_term,
    structured_identity,
)
from .coverage import Agreement, CoverageRow, ReviewSample, agreement, coverage, review_sample
from .funding import harvest_funding
from .indicators import evidence_strength, innovation_signals
from .methods import Measure, Method, Reference, method, methods
from .names import company_key, similar_names
from .network import NetworkCandidate, name_key, network
from .organisations import Organisation, missing, organisation
from .periods import Event, Snapshot, period_compare
from .rules import BranchRules, Hit, load_rules, match_row
from .sheet import Profile, profile
from .state_aid import state_aid_candidates
from .summary import Population, Unit, network_summary, sector_summary

__all__ = [
    "Agreement",
    "Assessment",
    "Branch",
    "BranchRules",
    "Candidate",
    "Change",
    "CoverageRow",
    "Event",
    "Evidence",
    "Hit",
    "Identity",
    "Measure",
    "Method",
    "NetworkCandidate",
    "Organisation",
    "Paragraph",
    "Population",
    "Profile",
    "Reference",
    "ReviewSample",
    "Snapshot",
    "Unit",
    "activity_intensity",
    "agreement",
    "assess",
    "company_key",
    "compare",
    "coverage",
    "evidence_strength",
    "group_candidates",
    "harvest_funding",
    "identity",
    "innovation_signals",
    "load_rules",
    "match_row",
    "matches_term",
    "method",
    "methods",
    "missing",
    "name_key",
    "network",
    "network_summary",
    "organisation",
    "period_compare",
    "profile",
    "recheck",
    "review_sample",
    "sector_summary",
    "similar_names",
    "state_aid_candidates",
    "structured_identity",
]
