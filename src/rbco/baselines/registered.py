"""Full B1-B6 plus proposed-method comparison in brief order."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

from rbco.baselines.centrality_hardening import centrality_hardening_result
from rbco.baselines.comparison import (
    BaselineComparison,
    compare_baselines,
)
from rbco.baselines.sample_average import sample_average_cvar_result
from rbco.baselines.static_robust import static_robust_result
from rbco.reallocation.search import (
    DEFAULT_MAX_SCHEDULES,
    ReallocationProblem,
    schedule_reconfiguration_cost,
    schedule_task_utility,
)
from rbco.risk.robust_optimizer import (
    DEFAULT_MAX_BNB_COORDINATES,
    DEFAULT_MAX_BNB_NODES,
)

REGISTERED_BASELINE_NAMES = (
    "static",
    "centrality-hardening",
    "greedy",
    "sample-average-cvar",
    "static-robust",
    "risk-agnostic",
)
REGISTERED_METHOD_ORDER = REGISTERED_BASELINE_NAMES + ("robust-certified",)


def compare_registered_baselines(
    problem: ReallocationProblem,
    absolute_tolerance: Fraction = Fraction(1, 64),
    *,
    seed: int = 0,
    sample_seed: int = 0,
    sample_count: int = 30,
    cvar_alpha: Fraction = Fraction(9, 10),
    max_nodes: int = DEFAULT_MAX_BNB_NODES,
    max_coordinates: int = DEFAULT_MAX_BNB_COORDINATES,
    max_schedules: int = DEFAULT_MAX_SCHEDULES,
) -> BaselineComparison:
    """Evaluate the six PDF baselines and proposed method on one problem.

    ``seed`` is retained for the legacy supplementary random row's internal
    construction; the returned rows contain only B1-B6 and the proposed
    method. B4 uses its own recorded ``sample_seed``.
    """

    common = compare_baselines(
        problem,
        absolute_tolerance,
        seed=seed,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
        max_schedules=max_schedules,
    )
    b2 = centrality_hardening_result(
        problem,
        absolute_tolerance,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
    )
    b4 = sample_average_cvar_result(
        problem,
        absolute_tolerance,
        sample_count=sample_count,
        seed=sample_seed,
        alpha=cvar_alpha,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
        max_schedules=max_schedules,
    )
    b5 = static_robust_result(
        problem,
        absolute_tolerance,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
        max_schedules=max_schedules,
    )
    by_name = {result.name: result for result in common.results}
    raw_results = (
        by_name["static"],
        b2,
        by_name["greedy"],
        b4,
        b5,
        by_name["risk-agnostic"],
        by_name["robust-certified"],
    )
    results = tuple(
        replace(
            result,
            task_utility=schedule_task_utility(problem, result.schedule),
            reconfiguration_cost=schedule_reconfiguration_cost(
                problem,
                result.schedule,
            ),
        )
        for result in raw_results
    )
    return BaselineComparison(problem=problem, results=results)
