"""Certified search over capability schedules.

The paper's title promises *risk-bounded capability reallocation*. The risk
stack in :mod:`rbco.risk` answers the inner question: given a schedule,
what is the worst-case protected-event probability, and can it be
certified? This module answers the outer question over a finite,
explicitly enumerated set of candidate schedules: which candidate has the
smallest certified worst case?

It is deliberately not a general combinatorial optimizer. The caller
supplies the candidates, one `CapabilityAllocation` per transition, and the
search evaluates every schedule in their Cartesian product. That keeps the
claim honest and checkable: "no schedule in the supplied candidate set has
a strictly lower worst-case risk than this one" is proven by the same
exact branch-and-bound that proves a single certificate, not by a heuristic
or a sampled estimate.

A candidate is only rejected as strictly worse when its certified lower
bound exceeds the chosen schedule's certified upper bound. When the
certified intervals overlap, the result says so: ``is_proven_optimal`` is
then ``False`` even though a schedule is still returned as the best
observed.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from numbers import Real
from typing import Iterable, Mapping, Sequence

from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.exact import exact_fraction as _as_fraction
from rbco.graphs.types import GraphSequence
from rbco.risk.exact import DEFAULT_MAX_EXACT_COORDINATES
from rbco.risk.robust_certificate import RobustRiskOptimizationCertificate
from rbco.risk.robust_objective import (
    RobustRiskPolynomial,
    build_robust_risk_polynomial,
)
from rbco.risk.robust_optimizer import (
    DEFAULT_MAX_BNB_COORDINATES,
    DEFAULT_MAX_BNB_NODES,
    maximize_robust_risk,
)
from rbco.uncertainty.types import BudgetedProbabilityUncertaintySet

DEFAULT_MAX_SCHEDULES = 256


@dataclass(frozen=True, slots=True)
class ReallocationProblem:
    """One outer-problem instance: inputs plus the candidate schedules.

    ``candidates[t]`` is the set of allocations allowed at transition
    ``t``. Its length must equal the horizon; the candidate schedules are
    the Cartesian product, so the caller controls the capability floor
    directly by never offering an allocation below it.
    """

    graph: GraphSequence
    uncertainty: BudgetedProbabilityUncertaintySet
    protected_node_ids: frozenset[str]
    initial_compromised_node_ids: frozenset[str]
    candidates: tuple[tuple[CapabilityAllocation, ...], ...]
    task_grant_options: tuple[frozenset[tuple[str, str]], ...] | None = None
    critical_task_options: tuple[frozenset[tuple[str, str]], ...] | None = None
    static_candidates: tuple[CapabilityAllocation, ...] | None = None
    initial_allocation: CapabilityAllocation | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.graph, GraphSequence):
            raise TypeError("graph must be a GraphSequence.")

        if not isinstance(
            self.uncertainty,
            BudgetedProbabilityUncertaintySet,
        ):
            raise TypeError(
                "uncertainty must be a BudgetedProbabilityUncertaintySet."
            )

        candidates = tuple(tuple(group) for group in self.candidates)

        if len(candidates) != self.graph.horizon:
            raise ValueError(
                "candidates must supply one group per transition: "
                f"{len(candidates)} groups for horizon {self.graph.horizon}."
            )

        for time_index, group in enumerate(candidates):
            if not group:
                raise ValueError(
                    "Every transition needs at least one candidate "
                    f"allocation; transition {time_index} has none."
                )

            for allocation in group:
                if not isinstance(allocation, CapabilityAllocation):
                    raise TypeError(
                        "Every candidate must be a CapabilityAllocation."
                    )

        task_options = self.task_grant_options
        if task_options is not None:
            task_options = tuple(frozenset(group) for group in task_options)
            if len(task_options) != self.graph.horizon:
                raise ValueError(
                    "task_grant_options must supply one requirement set "
                    "per transition."
                )
            for time_index, options in enumerate(task_options):
                if not options:
                    raise ValueError(
                        f"Transition {time_index} has no task grant options."
                    )
                for grant in options:
                    CapabilityAllocation({grant})
                if any(
                    not allocation.grants.intersection(options)
                    for allocation in candidates[time_index]
                ):
                    raise ValueError(
                        "Every dynamic candidate must meet the task grant "
                        f"requirement at transition {time_index}."
                    )

        critical_options = self.critical_task_options
        if critical_options is not None:
            critical_options = tuple(frozenset(group) for group in critical_options)
            if len(critical_options) != self.graph.horizon:
                raise ValueError(
                    "critical_task_options must supply one requirement set "
                    f"per transition; got {len(critical_options)} for horizon "
                    f"{self.graph.horizon}."
                )
            for time_index, options in enumerate(critical_options):
                if not options:
                    raise ValueError(
                        f"Transition {time_index} has no critical task grant options."
                    )

        fixed = self.static_candidates
        if fixed is not None:
            fixed = tuple(fixed)
            if not fixed:
                raise ValueError(
                    "static_candidates must not be empty when provided."
                )
            if any(
                not isinstance(allocation, CapabilityAllocation)
                for allocation in fixed
            ):
                raise TypeError(
                    "Every static candidate must be a CapabilityAllocation."
                )
            if len(set(fixed)) != len(fixed):
                raise ValueError("static_candidates must not contain duplicates.")
            if task_options is not None:
                for index, allocation in enumerate(fixed):
                    if any(
                        not allocation.grants.intersection(options)
                        for options in task_options
                    ):
                        raise ValueError(
                            f"Static candidate {index} does not meet every "
                            "task grant requirement."
                        )

        initial = self.initial_allocation
        if initial is not None and not isinstance(initial, CapabilityAllocation):
            raise TypeError("initial_allocation must be a CapabilityAllocation.")

        self.uncertainty.validate_against(self.graph)

        object.__setattr__(self, "candidates", candidates)
        object.__setattr__(self, "task_grant_options", task_options)
        object.__setattr__(self, "critical_task_options", critical_options)
        object.__setattr__(self, "static_candidates", fixed)
        object.__setattr__(self, "initial_allocation", initial)
        object.__setattr__(
            self,
            "protected_node_ids",
            frozenset(self.protected_node_ids),
        )
        object.__setattr__(
            self,
            "initial_compromised_node_ids",
            frozenset(self.initial_compromised_node_ids),
        )

    @property
    def schedule_count(self) -> int:
        total = 1

        for group in self.candidates:
            total *= len(group)

        return total


def schedule_task_utility(
    problem: ReallocationProblem,
    schedule: CapabilityAllocationSchedule,
) -> Fraction | None:
    """Return the fraction of modeled transition requirements satisfied."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")
    if not isinstance(schedule, CapabilityAllocationSchedule):
        raise TypeError("schedule must be a CapabilityAllocationSchedule.")
    if schedule.horizon != problem.graph.horizon:
        raise ValueError("schedule horizon must match the problem horizon.")
    if problem.task_grant_options is None:
        return None
    satisfied = sum(
        bool(allocation.grants.intersection(options))
        for allocation, options in zip(
            schedule.allocations,
            problem.task_grant_options,
        )
    )
    return Fraction(satisfied, problem.graph.horizon)


def schedule_reconfiguration_cost(
    problem: ReallocationProblem,
    schedule: CapabilityAllocationSchedule,
) -> int | None:
    """Count unit grant additions/removals from the initial set and between steps."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")
    if not isinstance(schedule, CapabilityAllocationSchedule):
        raise TypeError("schedule must be a CapabilityAllocationSchedule.")
    if schedule.horizon != problem.graph.horizon:
        raise ValueError("schedule horizon must match the problem horizon.")
    if problem.initial_allocation is None:
        return None
    previous = problem.initial_allocation.grants
    cost = 0
    for allocation in schedule.allocations:
        cost += len(previous.symmetric_difference(allocation.grants))
        previous = allocation.grants
    return cost


@dataclass(frozen=True, slots=True)
class ScheduleAssessment:
    """One candidate schedule and its certified robust-risk interval."""

    schedule: CapabilityAllocationSchedule
    polynomial: RobustRiskPolynomial
    certificate: RobustRiskOptimizationCertificate

    @property
    def lower_bound(self) -> Fraction:
        return self.certificate.lower_bound

    @property
    def upper_bound(self) -> Fraction:
        return self.certificate.upper_bound

    def __post_init__(self) -> None:
        if not isinstance(
            self.schedule,
            CapabilityAllocationSchedule,
        ):
            raise TypeError(
                "schedule must be a CapabilityAllocationSchedule."
            )

        if not isinstance(self.polynomial, RobustRiskPolynomial):
            raise TypeError(
                "polynomial must be a RobustRiskPolynomial."
            )

        if not isinstance(
            self.certificate,
            RobustRiskOptimizationCertificate,
        ):
            raise TypeError(
                "certificate must be a RobustRiskOptimizationCertificate."
            )


@dataclass(frozen=True, slots=True)
class ReallocationResult:
    """The chosen schedule and the evidence for choosing it."""

    problem: ReallocationProblem
    assessments: tuple[ScheduleAssessment, ...]
    best_index: int
    is_proven_optimal: bool

    def __post_init__(self) -> None:
        if not self.assessments:
            raise ValueError("A result must contain at least one assessment.")

        if not 0 <= self.best_index < len(self.assessments):
            raise ValueError("best_index is outside the assessment list.")

        if not isinstance(self.is_proven_optimal, bool):
            raise TypeError("is_proven_optimal must be a bool.")

    @property
    def best(self) -> ScheduleAssessment:
        return self.assessments[self.best_index]

    @property
    def best_schedule(self) -> CapabilityAllocationSchedule:
        return self.best.schedule

    @property
    def certificate(self) -> RobustRiskOptimizationCertificate:
        return self.best.certificate

    @property
    def lower_bound(self) -> Fraction:
        return self.best.lower_bound

    @property
    def upper_bound(self) -> Fraction:
        return self.best.upper_bound

    @property
    def ambiguous_pairs(self) -> tuple[tuple[int, int], ...]:
        """Return (best, other) index pairs whose intervals overlap.

        An empty tuple means every other candidate is certified unable to
        beat the chosen schedule, which is what ``is_proven_optimal``
        reports.
        """

        pairs = []

        for index, assessment in enumerate(self.assessments):
            if index == self.best_index:
                continue

            if assessment.lower_bound < self.best.upper_bound:
                pairs.append((self.best_index, index))

        return tuple(pairs)


def allocation_supersets(
    available_grants: Iterable[tuple[str, str]],
    required_grants: Iterable[tuple[str, str]] = (),
    *,
    max_grants: int = 12,
) -> tuple[CapabilityAllocation, ...]:
    """Enumerate every grant set containing ``required_grants``.

    The required grants are the capability floor: an allocation that drops
    one of them is not a candidate at all, so the search cannot trade away
    a capability the caller declared mandatory. Two allocations are
    returned per subset of the optional grants, in deterministic subset
    order, which keeps the search reproducible.
    """

    available = frozenset(available_grants)
    required = frozenset(required_grants)

    for grant in required:
        if not isinstance(grant, tuple) or len(grant) != 2:
            raise TypeError(
                "Every required grant must be an (owner, capability) pair."
            )

    unknown = required - available

    if unknown:
        raise ValueError(
            "Required grants must be available grants: "
            f"{sorted(unknown)!r}."
        )

    optional = tuple(sorted(available - required))

    if len(optional) > max_grants:
        raise ValueError(
            f"Superset enumeration supports at most {max_grants} optional "
            f"grants; {len(optional)} were supplied."
        )

    allocations = []

    for mask in range(1 << len(optional)):
        grants = set(required)

        for index, grant in enumerate(optional):
            if mask & (1 << index):
                grants.add(grant)

        allocations.append(CapabilityAllocation(frozenset(grants)))

    return tuple(allocations)


def _assess(
    problem: ReallocationProblem,
    schedule: CapabilityAllocationSchedule,
    absolute_tolerance: Fraction,
    max_nodes: int,
    max_coordinates: int,
) -> ScheduleAssessment:
    polynomial = build_robust_risk_polynomial(
        problem.graph,
        schedule,
        problem.protected_node_ids,
        problem.uncertainty,
        problem.initial_compromised_node_ids,
        max_coordinates=max(
            max_coordinates,
            len(problem.uncertainty.coordinates),
        ),
    )

    certificate = maximize_robust_risk(
        polynomial,
        absolute_tolerance,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
    )

    return ScheduleAssessment(
        schedule=schedule,
        polynomial=polynomial,
        certificate=certificate,
    )


def solve_reallocation(
    problem: ReallocationProblem,
    absolute_tolerance: Real = Fraction(1, 64),
    *,
    max_nodes: int = DEFAULT_MAX_BNB_NODES,
    max_coordinates: int = DEFAULT_MAX_BNB_COORDINATES,
    max_schedules: int = DEFAULT_MAX_SCHEDULES,
) -> ReallocationResult:
    """Evaluate every candidate schedule and return the certified best one.

    Selection is by the certified upper bound, so the chosen schedule is
    never worse than another candidate *as far as the certificates show*.
    ``is_proven_optimal`` is ``True`` only when the chosen lower bound is
    at least every other candidate's upper bound, which is the exact
    statement that no other candidate can be strictly better.
    """

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    tolerance = _as_fraction(absolute_tolerance, "absolute_tolerance")

    if tolerance <= 0:
        raise ValueError("absolute_tolerance must be positive.")

    if isinstance(max_schedules, bool) or not isinstance(
        max_schedules,
        int,
    ):
        raise TypeError("max_schedules must be an integer.")

    if max_schedules < 1:
        raise ValueError("max_schedules must be at least one.")

    if problem.schedule_count > max_schedules:
        raise ValueError(
            f"The candidate set contains {problem.schedule_count} schedules, "
            f"which exceeds max_schedules={max_schedules}."
        )

    coordinate_count = len(problem.uncertainty.coordinates)

    if coordinate_count > DEFAULT_MAX_EXACT_COORDINATES:
        raise ValueError(
            "Exact reallocation search cannot exceed the fixed-tensor "
            f"limit of {DEFAULT_MAX_EXACT_COORDINATES} coordinates."
        )

    assessments = []

    for combination in product(*problem.candidates):
        schedule = CapabilityAllocationSchedule(combination)
        assessments.append(
            _assess(
                problem,
                schedule,
                tolerance,
                max_nodes,
                max_coordinates,
            )
        )

    best_index = min(
        range(len(assessments)),
        key=lambda index: (
            assessments[index].upper_bound,
            assessments[index].lower_bound,
            tuple(
                tuple(sorted(allocation.grants))
                for allocation in assessments[index].schedule.allocations
            ),
        ),
    )

    best = assessments[best_index]

    # A competitor can only be strictly better than the chosen schedule if
    # its certified lower bound is below the chosen upper bound. Ties are
    # allowed: two schedules whose exact optima are equal are both optimal,
    # so equality does not make the choice unproven.
    is_proven_optimal = all(
        index == best_index
        or assessment.lower_bound >= best.upper_bound
        for index, assessment in enumerate(assessments)
    )

    return ReallocationResult(
        problem=problem,
        assessments=tuple(assessments),
        best_index=best_index,
        is_proven_optimal=is_proven_optimal,
    )


def result_summary(result: ReallocationResult) -> Mapping[str, object]:
    """Return a JSON-ready summary of one reallocation result."""

    if not isinstance(result, ReallocationResult):
        raise TypeError("result must be a ReallocationResult.")

    def pair(value: Fraction) -> list[int]:
        return [value.numerator, value.denominator]

    return {
        "schedules_evaluated": len(result.assessments),
        "is_proven_optimal": result.is_proven_optimal,
        "best_index": result.best_index,
        "lower_bound": pair(result.lower_bound),
        "upper_bound": pair(result.upper_bound),
        "status": result.certificate.status,
        "best_schedule": [
            sorted(allocation.grants)
            for allocation in result.best_schedule.allocations
        ],
        "rows": [
            {
                "index": index,
                "lower_bound": pair(assessment.lower_bound),
                "upper_bound": pair(assessment.upper_bound),
                "status": assessment.certificate.status,
                "grants_per_transition": [
                    len(allocation.grants)
                    for allocation in assessment.schedule.allocations
                ],
            }
            for index, assessment in enumerate(result.assessments)
        ],
    }
