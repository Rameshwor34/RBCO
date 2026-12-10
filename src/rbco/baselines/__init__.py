"""Baselines for the capability-schedule search.

Each baseline is a rule for choosing one candidate schedule; each is then
evaluated by the same exact polynomial and certified branch-and-bound that
the proposed method uses, so the comparison is like for like.
"""

from rbco.baselines.comparison import (
    BASELINE_NAMES,
    PROPOSED_METHOD,
    BaselineComparison,
    BaselineResult,
    compare_baselines,
    greedy_budgeted_schedule,
    greedy_schedule,
    random_schedule,
    risk_agnostic_schedule,
    sample_average_schedule,
    static_schedule,
)
from rbco.baselines.centrality_hardening import (
    BASELINE_NAME,
    BRIEF_LABELS,
    BRIEF_TO_NAME,
    centrality_hardening_candidates,
    centrality_hardening_schedule,
    compare_with_hardening,
)

__all__ = [
    "BASELINE_NAMES",
    "PROPOSED_METHOD",
    "BaselineComparison",
    "BaselineResult",
    "compare_baselines",
    "greedy_budgeted_schedule",
    "greedy_schedule",
    "random_schedule",
    "risk_agnostic_schedule",
    "sample_average_schedule",
    "static_schedule",
    "BASELINE_NAME",
    "BRIEF_LABELS",
    "BRIEF_TO_NAME",
    "centrality_hardening_candidates",
    "centrality_hardening_schedule",
    "compare_with_hardening",
]
