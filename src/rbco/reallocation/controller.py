"""Finite-candidate receding-horizon capability controller.

This controller is an executable, bounded prototype of the PDF's step 6.
It replans against the currently supplied compromise state, certifies the
remaining finite horizon over the caller's candidate set, applies only the
first allocation, and then observes one seeded transition. It is not the
PDF's proposed MILP/cut implementation and it makes no recursive-feasibility
claim.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import combinations
from typing import Literal

from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.graphs.types import GraphSequence
from rbco.propagation.engine import sample_attempt_outcomes, transition
from rbco.propagation.types import CompromiseState
from rbco.reallocation.search import (
    DEFAULT_MAX_SCHEDULES,
    ReallocationProblem,
    ScheduleAssessment,
    schedule_reconfiguration_cost,
    solve_reallocation,
)
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

ControllerStatus = Literal[
    "accepted",
    "fallback_budget",
    "fallback_resource",
    "infeasible",
]


@dataclass(frozen=True, slots=True)
class RecedingHorizonStep:
    """One plan, applied allocation, and observed model transition."""

    time_index: int
    allocation: CapabilityAllocation | None
    applied_allocation: CapabilityAllocation
    grants_added: tuple[tuple[str, str], ...]
    grants_revoked: tuple[tuple[str, str], ...]
    risk_lower_bound: Fraction | None
    risk_upper_bound: Fraction | None
    risk_bound_horizon: int
    risk_evidence_class: str
    certificate_status: str | None
    controller_status: ControllerStatus
    selection_proven: bool
    risk_budget: Fraction
    risk_budget_violated: bool | None
    fallback_reason: str | None
    task_utility: Fraction | None
    reconfiguration_cost: int | None
    compromised_before: tuple[str, ...]
    compromised_after: tuple[str, ...]
    edge_outcomes: tuple[tuple[str, bool], ...]
    protected_event_observed: bool
    critical_task: tuple[tuple[str, str], ...] | None = None
    critical_task_fallback: bool = False


@dataclass(frozen=True, slots=True)
class RecedingHorizonResult:
    """Immutable observed trajectory and all rolling planning decisions."""

    steps: tuple[RecedingHorizonStep, ...]
    states: tuple[CompromiseState, ...]
    seed: int
    risk_budget: Fraction
    evidence_class: str = "simulation_estimate"
    controller_version: str = "finite-candidate-receding-horizon-v1"

    @property
    def protected_event_observed(self) -> bool:
        return any(step.protected_event_observed for step in self.steps)


def _minimal_static_candidates(
    task_options: tuple[frozenset[tuple[str, str]], ...],
) -> tuple[CapabilityAllocation, ...] | None:
    grants = tuple(sorted(set().union(*task_options)))
    if len(grants) > 12:
        return None
    feasible = []
    for size in range(1, len(grants) + 1):
        for subset in combinations(grants, size):
            chosen = frozenset(subset)
            if all(chosen.intersection(options) for options in task_options):
                feasible.append(CapabilityAllocation(chosen))
    return tuple(
        candidate
        for candidate in feasible
        if not any(other.grants < candidate.grants for other in feasible)
    )


def _remaining_problem(
    problem: ReallocationProblem,
    start: int,
    observed: CompromiseState,
    previous_allocation: CapabilityAllocation,
    *,
    horizon_steps: int | None = None,
) -> ReallocationProblem:
    end = problem.graph.horizon
    if horizon_steps is not None:
        end = min(end, start + horizon_steps)

    old_coordinates = tuple(problem.uncertainty.coordinates)
    nominal = {
        EdgeTimeCoordinate(item.edge_id, item.time_index - start):
        problem.uncertainty.nominal_probabilities[item]
        for item in old_coordinates
        if start <= item.time_index < end
    }
    upper = {
        EdgeTimeCoordinate(item.edge_id, item.time_index - start):
        problem.uncertainty.upper_probabilities[item]
        for item in old_coordinates
        if start <= item.time_index < end
    }
    uncertainty = BudgetedProbabilityUncertaintySet(
        nominal,
        upper,
        problem.uncertainty.gamma_u,
    )
    snapshots = tuple(
        replace(snapshot, time_index=index - start)
        for index, snapshot in enumerate(problem.graph.snapshots[start : end + 1], start)
    )
    if end < problem.graph.horizon:
        snapshots = snapshots[:-1] + (
            replace(snapshots[-1], propagation_probabilities=None),
        )
    graph = GraphSequence(
        snapshots,
        require_stable_channel_identity=(
            problem.graph.require_stable_channel_identity
        ),
    )
    task_options = (
        None
        if problem.task_grant_options is None
        else problem.task_grant_options[start:end]
    )
    return ReallocationProblem(
        graph=graph,
        uncertainty=uncertainty,
        protected_node_ids=problem.protected_node_ids,
        initial_compromised_node_ids=frozenset(
            observed.compromised_node_ids.intersection(
                node.node_id
                for node in graph.initial_snapshot.nodes
                if node.compromise_eligible
            )
        ),
        candidates=problem.candidates[start:end],
        task_grant_options=task_options,
        static_candidates=(
            None
            if task_options is None
            else _minimal_static_candidates(task_options)
        ),
        initial_allocation=previous_allocation,
    )


def _schedule_key(
    schedule: CapabilityAllocationSchedule,
) -> tuple[tuple[tuple[str, str], ...], ...]:
    return tuple(
        tuple(sorted(allocation.grants))
        for allocation in schedule.allocations
    )


def _first_step_utility(
    problem: ReallocationProblem,
    allocation: CapabilityAllocation,
) -> Fraction | None:
    if problem.task_grant_options is None:
        return None
    if not problem.task_grant_options:
        return Fraction(0)
    return Fraction(
        bool(allocation.grants.intersection(problem.task_grant_options[0]))
    )


def _first_step_score(
    problem: ReallocationProblem,
    allocation: CapabilityAllocation,
    previous: CapabilityAllocation,
    churn_penalty: Fraction,
) -> tuple[Fraction, int, tuple[tuple[str, str], ...]]:
    utility = _first_step_utility(problem, allocation) or Fraction(0)
    churn = len(previous.grants.symmetric_difference(allocation.grants))
    return (
        utility - churn_penalty * churn,
        -churn,
        tuple(sorted(allocation.grants)),
    )


def _critical_task(problem: ReallocationProblem) -> frozenset[tuple[str, str]] | None:
    if problem.critical_task_options is None:
        return None
    return problem.critical_task_options[0]


def _critical_task_fallback(
    problem: ReallocationProblem,
    allocation: CapabilityAllocation,
    status: str,
) -> bool:
    critical = _critical_task(problem)
    return (
        status == "fallback_budget"
        and critical is not None
        and bool(allocation.grants.intersection(critical))
    )


def _fallback_assessment(
    assessments: tuple[ScheduleAssessment, ...],
    problem: ReallocationProblem,
    previous: CapabilityAllocation,
    churn_penalty: Fraction,
) -> ScheduleAssessment:
    lowest_upper = min(item.upper_bound for item in assessments)
    candidates = [
        item for item in assessments if item.upper_bound == lowest_upper
    ]
    return max(
        candidates,
        key=lambda item: _first_step_score(
            problem,
            item.schedule.allocations[0],
            previous,
            churn_penalty,
        ),
    )


def _plan_one_step(
    problem: ReallocationProblem,
    *,
    previous: CapabilityAllocation,
    risk_budget: Fraction,
    churn_penalty: Fraction,
    absolute_tolerance: Fraction,
    max_nodes: int,
    max_coordinates: int,
    max_schedules: int,
) -> tuple[
    ScheduleAssessment | None,
    ControllerStatus,
    bool,
    bool | None,
    str | None,
    int,
]:
    """Return the selected assessment, status, proof, budget flag and horizon."""

    full_horizon = problem.graph.horizon
    resource_reason = None
    if problem.schedule_count <= max_schedules:
        try:
            result = solve_reallocation(
                problem,
                absolute_tolerance,
                max_nodes=max_nodes,
                max_coordinates=max_coordinates,
                max_schedules=max_schedules,
            )
        except ValueError as error:
            resource_reason = str(error)
        else:
            chosen = result.assessments[
                next(
                    index
                    for index, item in enumerate(result.assessments)
                    if item.schedule == result.best_schedule
                )
            ]
            if chosen.upper_bound <= risk_budget:
                return (
                    chosen,
                    "accepted",
                    result.is_proven_optimal,
                    False,
                    None,
                    full_horizon,
                )
            fallback = _fallback_assessment(
                result.assessments,
                problem,
                previous,
                churn_penalty,
            )
            return (
                fallback,
                "fallback_budget",
                result.is_proven_optimal,
                fallback.upper_bound > risk_budget,
                "no candidate schedule met the risk budget",
                full_horizon,
            )
    else:
        resource_reason = (
            f"candidate schedule count {problem.schedule_count} exceeds "
            f"the configured limit {max_schedules}"
        )

    one_step = _remaining_problem(
        problem,
        0,
        CompromiseState.initial(
            problem.graph.initial_snapshot,
            problem.initial_compromised_node_ids,
        ),
        previous,
        horizon_steps=1,
    )
    try:
        result = solve_reallocation(
            one_step,
            absolute_tolerance,
            max_nodes=max_nodes,
            max_coordinates=max_coordinates,
            max_schedules=max(max_schedules, len(one_step.candidates[0])),
        )
    except (ValueError, IndexError) as error:
        reason = resource_reason or str(error)
        return None, "infeasible", False, None, reason, 1
    fallback = _fallback_assessment(
        result.assessments,
        one_step,
        previous,
        churn_penalty,
    )
    return (
        fallback,
        "fallback_resource",
        result.is_proven_optimal,
        None,
        resource_reason or "full-horizon search did not return a usable plan",
        1,
    )


def run_receding_horizon(
    problem: ReallocationProblem,
    *,
    risk_budget: Fraction = Fraction(1, 10),
    seed: int = 0,
    churn_penalty: Fraction = Fraction(1),
    absolute_tolerance: Fraction = Fraction(1, 64),
    max_nodes: int = 4096,
    max_coordinates: int = 8,
    max_schedules: int = DEFAULT_MAX_SCHEDULES,
) -> RecedingHorizonResult:
    """Plan, apply and observe one grant choice at each current time.

    Risk bounds cover only the indicated finite look-ahead and its fixed
    modeled uncertainty set. They do not guarantee future feasibility or
    protection over an indefinitely repeated process. If full-horizon
    enumeration exceeds a configured limit, the controller minimizes the
    one-step risk upper bound and marks that limited fallback explicitly.
    """

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")
    if not isinstance(risk_budget, Fraction) or not 0 <= risk_budget <= 1:
        raise ValueError("risk_budget must be a Fraction in [0, 1].")
    if not isinstance(churn_penalty, Fraction) or churn_penalty < 0:
        raise ValueError("churn_penalty must be a nonnegative Fraction.")
    if not isinstance(absolute_tolerance, Fraction) or absolute_tolerance <= 0:
        raise ValueError("absolute_tolerance must be a positive Fraction.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and cannot be Boolean.")
    for name, value in (
        ("max_nodes", max_nodes),
        ("max_coordinates", max_coordinates),
        ("max_schedules", max_schedules),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be a positive integer.")

    state = CompromiseState.initial(
        problem.graph.initial_snapshot,
        problem.initial_compromised_node_ids,
    )
    previous = problem.initial_allocation or problem.candidates[0][0]
    rng = random.Random(seed)
    states = [state]
    steps: list[RecedingHorizonStep] = []

    for time_index, snapshot in enumerate(problem.graph.transition_snapshots):
        current_problem = _remaining_problem(
            problem,
            time_index,
            state,
            previous,
        )
        assessment, status, selection_proven, budget_violated, reason, risk_horizon = (
            _plan_one_step(
                current_problem,
                previous=previous,
                risk_budget=risk_budget,
                churn_penalty=churn_penalty,
                absolute_tolerance=absolute_tolerance,
                max_nodes=max_nodes,
                max_coordinates=max_coordinates,
                max_schedules=max_schedules,
            )
        )

        allocation = (
            assessment.schedule.allocations[0]
            if assessment is not None
            else previous
        )
        outcomes = sample_attempt_outcomes(snapshot, rng)
        after = transition(snapshot, allocation, state, outcomes)
        added = tuple(sorted(allocation.grants - previous.grants))
        revoked = tuple(sorted(previous.grants - allocation.grants))
        observed = bool(
            problem.protected_node_ids.intersection(
                after.compromised_node_ids
            )
        )
        step_utility = _first_step_utility(current_problem, allocation)
        churn = len(previous.grants.symmetric_difference(allocation.grants))
        steps.append(
            RecedingHorizonStep(
                time_index=time_index,
                allocation=assessment.schedule.allocations[0]
                if assessment is not None
                else None,
                applied_allocation=allocation,
                grants_added=added,
                grants_revoked=revoked,
                risk_lower_bound=(
                    assessment.lower_bound if assessment is not None else None
                ),
                risk_upper_bound=(
                    assessment.upper_bound if assessment is not None else None
                ),
                risk_bound_horizon=risk_horizon,
                risk_evidence_class="analytical_bound",
                certificate_status=(
                    assessment.certificate.status
                    if assessment is not None
                    else None
                ),
                controller_status=status,
                selection_proven=selection_proven,
                risk_budget=risk_budget,
                risk_budget_violated=budget_violated,
                fallback_reason=reason,
                critical_task=(
                    tuple(problem.critical_task_options[0])
                    if problem.critical_task_options is not None
                    else None
                ),
                critical_task_fallback=_critical_task_fallback(
                    problem, allocation, status
                ),
                task_utility=step_utility,
                reconfiguration_cost=churn,
                compromised_before=state.sorted_compromised_node_ids,
                compromised_after=after.sorted_compromised_node_ids,
                edge_outcomes=tuple(sorted(outcomes.items())),
                protected_event_observed=observed,
            )
        )
        previous = allocation
        state = after
        states.append(state)

    return RecedingHorizonResult(
        steps=tuple(steps),
        states=tuple(states),
        seed=seed,
        risk_budget=risk_budget,
    )
