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
    static_schedule,
)
from rbco.baselines.centrality_hardening import (
    BASELINE_NAME,
    BRIEF_LABELS,
    BRIEF_TO_NAME,
    centrality_hardening_candidates,
    centrality_hardening_schedule,
    centrality_hardening_result,
    compare_with_hardening,
)
from rbco.baselines.static_robust import (
    BASELINE_NAME as STATIC_ROBUST_BASELINE_NAME,
    static_robust_candidates,
    static_robust_result,
    static_robust_schedule,
)
from rbco.baselines.sample_average import (
    BASELINE_NAME as SAMPLE_AVERAGE_BASELINE_NAME,
    draw_budget_deviations,
    empirical_upper_cvar,
    sample_average_cvar_result,
    sample_average_cvar_schedule,
)
from rbco.baselines.registered import (
    REGISTERED_BASELINE_NAMES,
    REGISTERED_METHOD_ORDER,
    compare_registered_baselines,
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
    "static_schedule",
    "BASELINE_NAME",
    "BRIEF_LABELS",
    "BRIEF_TO_NAME",
    "centrality_hardening_candidates",
    "centrality_hardening_schedule",
    "centrality_hardening_result",
    "compare_with_hardening",
    "STATIC_ROBUST_BASELINE_NAME",
    "static_robust_candidates",
    "static_robust_result",
    "static_robust_schedule",
    "SAMPLE_AVERAGE_BASELINE_NAME",
    "draw_budget_deviations",
    "empirical_upper_cvar",
    "sample_average_cvar_result",
    "sample_average_cvar_schedule",
    "REGISTERED_BASELINE_NAMES",
    "REGISTERED_METHOD_ORDER",
    "compare_registered_baselines",
]
