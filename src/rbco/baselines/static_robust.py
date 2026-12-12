"""One-shot robust allocation baseline (B5).

B5 chooses a single allocation for the full planning horizon. It does not
adapt the allocation at intermediate steps. Only allocations feasible at
every transition are considered, and every candidate's horizon-wide risk is
evaluated over the same uncertainty set and certified with the robust-risk
oracle. If certificate intervals overlap, the selected allocation is still
reported, but the comparator does not claim that its selection is optimal.
"""

from __future__ import annotations

from fractions import Fraction

from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.baselines.comparison import BaselineResult, _nominal_risk
from rbco.exact import exact_fraction
from rbco.reallocation.search import DEFAULT_MAX_SCHEDULES, ReallocationProblem
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.risk.robust_optimizer import (
    DEFAULT_MAX_BNB_COORDINATES,
    DEFAULT_MAX_BNB_NODES,
    maximize_robust_risk,
)

BASELINE_NAME = "static-robust"


def _allocation_key(allocation: CapabilityAllocation) -> tuple[tuple[str, str], ...]:
    return tuple(sorted(allocation.grants))


def static_robust_candidates(
    problem: ReallocationProblem,
) -> tuple[CapabilityAllocation, ...]:
    """Return the deterministic intersection of per-step feasible allocations."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    if problem.static_candidates is not None:
        common = set(problem.static_candidates)
    else:
        common = set(problem.candidates[0])
        for group in problem.candidates[1:]:
            common.intersection_update(group)

    if not common:
        raise ValueError(
            "B5 has no allocation feasible at every transition; a static "
            "allocation cannot satisfy this problem's candidate constraints."
        )

    return tuple(sorted(common, key=_allocation_key))


def static_robust_result(
    problem: ReallocationProblem,
    absolute_tolerance: Fraction = Fraction(1, 64),
    *,
    max_nodes: int = DEFAULT_MAX_BNB_NODES,
    max_coordinates: int = DEFAULT_MAX_BNB_COORDINATES,
    max_schedules: int = DEFAULT_MAX_SCHEDULES,
) -> BaselineResult:
    """Choose and certify one robust allocation held fixed over the horizon.

    Selection minimizes the certified upper bound among common feasible
    allocations. ``selection_proven`` is true only when the selected upper
    bound is no larger than every competing certified lower bound.
    """

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")
    tolerance = exact_fraction(absolute_tolerance, "absolute_tolerance")
    if tolerance <= 0:
        raise ValueError("absolute_tolerance must be positive.")
    if isinstance(max_schedules, bool) or not isinstance(max_schedules, int):
        raise TypeError("max_schedules must be an integer and cannot be Boolean.")
    if max_schedules < 1:
        raise ValueError("max_schedules must be at least one.")

    candidates = static_robust_candidates(problem)
    if len(candidates) > max_schedules:
        raise ValueError(
            f"B5 has {len(candidates)} common allocations, exceeding the "
            f"enumeration limit of {max_schedules}."
        )

    assessed: list[BaselineResult] = []
    for allocation in candidates:
        schedule = CapabilityAllocationSchedule(
            (allocation,) * problem.graph.horizon
        )
        polynomial = build_robust_risk_polynomial(
            problem.graph,
            schedule,
            problem.protected_node_ids,
            problem.uncertainty,
            problem.initial_compromised_node_ids,
            max_coordinates=max(max_coordinates, len(problem.uncertainty.coordinates)),
        )
        certificate = maximize_robust_risk(
            polynomial,
            tolerance,
            max_nodes=max_nodes,
            max_coordinates=max_coordinates,
        )
        assessed.append(
            BaselineResult(
                name=BASELINE_NAME,
                schedule=schedule,
                polynomial=polynomial,
                certificate=certificate,
                nominal_risk=_nominal_risk(problem, schedule),
                selection_objective="worst-case-risk-upper-bound",
            )
        )

    chosen = min(
        assessed,
        key=lambda result: (
            result.upper_bound,
            result.lower_bound,
            _allocation_key(result.schedule.allocations[0]),
        ),
    )
    proven = all(
        other is chosen or other.lower_bound >= chosen.upper_bound
        for other in assessed
    )
    return BaselineResult(
        name=chosen.name,
        schedule=chosen.schedule,
        polynomial=chosen.polynomial,
        certificate=chosen.certificate,
        nominal_risk=chosen.nominal_risk,
        selection_objective=chosen.selection_objective,
        selection_score=chosen.upper_bound,
        selection_proven=proven,
    )


def static_robust_schedule(
    problem: ReallocationProblem,
    absolute_tolerance: Fraction = Fraction(1, 64),
    **limits: int,
) -> CapabilityAllocationSchedule:
    """Return B5's selected fixed allocation schedule."""

    return static_robust_result(
        problem,
        absolute_tolerance,
        **limits,
    ).schedule
