"""Branchensuche auf bereits vorliegenden Belegen, ohne Netz- oder Datenbankzugriff.

Die Anbindung einer Firmendatenbank und die lokale Ablage stehen getrennt im Unterpaket
``database`` und werden nur bei ausdrücklichem Import geladen.
"""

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
from .periods import Event, History, Proof, Snapshot, period_compare
from .quality import StepCheck, run_funnel, sample_result, step_quality
from .regions import Population
from .rules import BranchRules, Hit, load_rules, match_row
from .sheet import Profile, profile
from .state_aid import state_aid_candidates
from .summary import Unit, network_summary, sector_summary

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
    "History",
    "Hit",
    "Identity",
    "Measure",
    "Method",
    "NetworkCandidate",
    "Organisation",
    "Paragraph",
    "Population",
    "Profile",
    "Proof",
    "Reference",
    "ReviewSample",
    "Snapshot",
    "StepCheck",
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
    "run_funnel",
    "sample_result",
    "sector_summary",
    "similar_names",
    "state_aid_candidates",
    "step_quality",
    "structured_identity",
]
