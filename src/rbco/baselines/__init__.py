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
    greedy_schedule,
    random_schedule,
    risk_agnostic_schedule,
    static_schedule,
)

__all__ = [
    "BASELINE_NAMES",
    "PROPOSED_METHOD",
    "BaselineComparison",
    "BaselineResult",
    "compare_baselines",
    "greedy_schedule",
    "random_schedule",
    "risk_agnostic_schedule",
    "static_schedule",
]
