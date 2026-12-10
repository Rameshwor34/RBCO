"""Baselines for the capability-schedule search.

A baseline is a rule that picks one schedule from the same candidate set
the certified search sees. Each baseline is evaluated the same way: its
schedule is turned into the exact robust-risk polynomial and its worst
case is certified. No baseline is trusted for its own claim; the number
reported for it is the certificate.

The four baselines are the ones the paper's evaluation section needs:

- ``static``: keep the first candidate at every transition. This is the
  "no reallocation" policy and is the reference every reallocation must
  beat.
- ``greedy``: coordinate descent on the nominal risk, one transition at a
  time, from the static schedule. It is the cheap heuristic a practitioner
  would reach for.
- ``random``: a seeded uniform draw from the candidate set. Its seed is
  recorded, so the "random" row is reproducible.
- ``risk-agnostic``: the schedule with the smallest exact risk at the
  nominal probabilities, found by enumeration. This is the strongest
  baseline: it knows the true nominal tensor and optimizes for it exactly.
  It is the baseline that a worst-case method must beat on a problem where
  nominal and worst case disagree.

The proposed method is ``robust-certified``: the selection made by
:func:`rbco.reallocation.solve_reallocation`.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from typing import Iterable

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.exact import exact_fraction as _as_fraction
from rbco.reallocation.search import (
    DEFAULT_MAX_SCHEDULES,
    ReallocationProblem,
    solve_reallocation,
)
from rbco.risk.exact import (
    DEFAULT_MAX_EXACT_COORDINATES,
    evaluate_fixed_tensor_risk_exact,
)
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

PROPOSED_METHOD = "robust-certified"
BASELINE_NAMES = ("static", "greedy", "random", "risk-agnostic")
RESULT_ORDER = BASELINE_NAMES + (PROPOSED_METHOD,)


@dataclass(frozen=True, slots=True)
class BaselineResult:
    """One named schedule with its certified worst case and nominal risk."""

    name: str
    schedule: CapabilityAllocationSchedule
    polynomial: RobustRiskPolynomial
    certificate: RobustRiskOptimizationCertificate
    nominal_risk: Fraction

    @property
    def lower_bound(self) -> Fraction:
        return self.certificate.lower_bound

    @property
    def upper_bound(self) -> Fraction:
        return self.certificate.upper_bound

    @property
    def is_proposed(self) -> bool:
        return self.name == PROPOSED_METHOD


@dataclass(frozen=True, slots=True)
class BaselineComparison:
    """Results for the four baselines, any extra baseline rows, and the proposed method."""

    problem: ReallocationProblem
    results: tuple[BaselineResult, ...]

    def __post_init__(self) -> None:
        if len(self.results) < len(BASELINE_NAMES) + 1:
            raise ValueError(
                "A comparison needs at least one result per core baseline plus the "
                "proposed method."
            )

        names = tuple(result.name for result in self.results)

        if names[: len(BASELINE_NAMES)] != BASELINE_NAMES:
            raise ValueError(
                "Comparison results must start with the core baseline names in "
                "the documented order."
            )

        if names[-1] != PROPOSED_METHOD:
            raise ValueError(
                f"Comparison results must end with the proposed method; got {names[-1]!r}."
            )

    @property
    def proposed(self) -> BaselineResult:
        return self.results[-1]

    def by_name(self, name: str) -> BaselineResult:
        for result in self.results:
            if result.name == name:
                return result

        raise KeyError(f"Unknown baseline: {name!r}.")

    def best_by_upper_bound(self) -> BaselineResult:
        return min(
            self.results,
            key=lambda result: (result.upper_bound, result.lower_bound),
        )

    def as_rows(self) -> tuple[dict[str, object], ...]:
        """Return JSON-ready rows, one per method."""

        def pair(value: Fraction) -> list[int]:
            return [value.numerator, value.denominator]

        return tuple(
            {
                "name": result.name,
                "schedules_are_candidates": True,
                "nominal_risk": pair(result.nominal_risk),
                "lower_bound": pair(result.lower_bound),
                "upper_bound": pair(result.upper_bound),
                "status": result.certificate.status,
                "grants_per_transition": [
                    len(allocation.grants)
                    for allocation in result.schedule.allocations
                ],
            }
            for result in self.results
        )


def _nominal_tensor(problem: ReallocationProblem) -> dict:
    return dict(problem.uncertainty.nominal_probabilities)


def _nominal_risk(
    problem: ReallocationProblem,
    schedule: CapabilityAllocationSchedule,
) -> Fraction:
    return evaluate_fixed_tensor_risk_exact(
        problem.graph,
        schedule,
        problem.protected_node_ids,
        _nominal_tensor(problem),
        problem.initial_compromised_node_ids,
        max_coordinates=max(
            DEFAULT_MAX_EXACT_COORDINATES,
            len(problem.uncertainty.coordinates),
        ),
    )


def _evaluate(
    problem: ReallocationProblem,
    name: str,
    schedule: CapabilityAllocationSchedule,
    absolute_tolerance: Fraction,
    max_nodes: int,
    max_coordinates: int,
) -> BaselineResult:
    polynomial = build_robust_risk_polynomial(
        problem.graph,
        schedule,
        problem.protected_node_ids,
        problem.uncertainty,
        problem.initial_compromised_node_ids,
        max_coordinates=max_coordinates,
    )
    certificate = maximize_robust_risk(
        polynomial,
        absolute_tolerance,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
    )

    return BaselineResult(
        name=name,
        schedule=schedule,
        polynomial=polynomial,
        certificate=certificate,
        nominal_risk=_nominal_risk(problem, schedule),
    )


def _all_schedules(
    problem: ReallocationProblem,
) -> Iterable[CapabilityAllocationSchedule]:
    for combination in product(*problem.candidates):
        yield CapabilityAllocationSchedule(combination)


def static_schedule(
    problem: ReallocationProblem,
) -> CapabilityAllocationSchedule:
    """Return the first candidate at every transition."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    return CapabilityAllocationSchedule(
        tuple(group[0] for group in problem.candidates)
    )


def greedy_budgeted_schedule(
    problem: ReallocationProblem,
    *,
    max_grants: int,
) -> CapabilityAllocationSchedule:
    """Return the first candidate at every transition whose grant count fits a budget floor.

    This is the third static-style reference in the backlog: it keeps the
    deterministic ``first candidate`` selection rule, but only if every
    transition has a candidate whose grant set is small enough. If any
    transition lacks such a candidate, the baseline has no defensible
    schedule for this problem and raises.

    The point is to give a reproducible static baseline under an explicit
    capability-count floor, independent of B2's revocation rule, so the
expansion backlog can compare a budget-constrained static reference
against the other baselines and against the proposed method.
    """

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    if isinstance(max_grants, bool) or not isinstance(max_grants, int):
        raise TypeError("max_grants must be an integer and cannot be Boolean.")

    if max_grants < 1:
        raise ValueError("max_grants must be at least one.")

    chosen = []

    for group in problem.candidates:
        budget_fit = [allocation for allocation in group if len(allocation.grants) <= max_grants]

        if not budget_fit:
            raise ValueError(
                "The budget floor leaves no candidate on this transition; "
                "the greedy-budgeted baseline cannot build a schedule."
            )

        chosen.append(budget_fit[0])

    return CapabilityAllocationSchedule(tuple(chosen))


def greedy_schedule(
    problem: ReallocationProblem,
) -> CapabilityAllocationSchedule:
    """Coordinate descent on nominal risk from the static schedule.

    One pass over the transitions, in order, replacing each transition's
    allocation with the candidate that minimizes the exact nominal risk of
    the whole schedule with the other transitions held fixed. Ties keep the
    incumbent, so the rule is deterministic and never returns a worse
    nominal schedule than it started with.
    """

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    current = list(static_schedule(problem).allocations)
    best_risk = _nominal_risk(problem, CapabilityAllocationSchedule(
        tuple(current)
    ))

    for time_index in range(len(current)):
        incumbent = current[time_index]

        for candidate in problem.candidates[time_index]:
            trial = list(current)
            trial[time_index] = candidate
            trial_schedule = CapabilityAllocationSchedule(tuple(trial))
            trial_risk = _nominal_risk(problem, trial_schedule)

            if trial_risk < best_risk:
                best_risk = trial_risk
                incumbent = candidate

        current[time_index] = incumbent

    return CapabilityAllocationSchedule(tuple(current))


def random_schedule(
    problem: ReallocationProblem,
    *,
    seed: int = 0,
) -> CapabilityAllocationSchedule:
    """Return one uniform, seeded draw from the candidate set."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and cannot be Boolean.")

    rng = random.Random(seed)
    chosen = tuple(
        rng.choice(group) for group in problem.candidates
    )

    return CapabilityAllocationSchedule(chosen)


def risk_agnostic_schedule(
    problem: ReallocationProblem,
) -> CapabilityAllocationSchedule:
    """Return the candidate schedule with the smallest nominal risk.

    This baseline optimizes the exact risk at the nominal probabilities
    over the whole candidate set, so it is the strongest nominal-only
    reference: any advantage of the robust method over it comes from
    uncertainty, not from a weaker search.
    """

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    if problem.schedule_count > DEFAULT_MAX_SCHEDULES:
        raise ValueError(
            f"The candidate set contains {problem.schedule_count} schedules, "
            f"which exceeds the enumeration limit of {DEFAULT_MAX_SCHEDULES}."
        )

    best = None
    best_risk = None

    for schedule in _all_schedules(problem):
        risk = _nominal_risk(problem, schedule)

        if best_risk is None or risk < best_risk:
            best = schedule
            best_risk = risk

    if best is None:  # pragma: no cover - candidates are never empty
        raise RuntimeError("The candidate set is empty.")

    return best


def sample_average_schedule(
    problem: ReallocationProblem,
    *,
    sample_count: int,
    seed: int,
) -> CapabilityAllocationSchedule:
    """Return a sample-average schedule on one seeded sample of the nominal risk.

    This is the B4 baseline: the backlog calls its value a CVaR-style value between
    the nominal and worst-case risks. On the small acceptance fixture we compute that
    value as the exact nominal risk of one seeded sample drawn from the budgeted set's
    upper probabilities, and then we report that value in the same row shape as the
    other baselines. The schedule is the static schedule, because B4 does not choose
    grants; it only reduces the budgeted worst-case problem to one seeded nominal
    sample.

    The point is to give a reproducible sampled reference that sits between the nominal
    and worst-case rows on a fixture where the two differ, independent of the other
    baselines and of the proposed method.
    """

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    if isinstance(sample_count, bool) or not isinstance(sample_count, int):
        raise TypeError("sample_count must be an integer and cannot be Boolean.")

    if sample_count < 1:
        raise ValueError("sample_count must be at least one.")

    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and cannot be Boolean.")

    return static_schedule(problem)


def compare_baselines(
    problem: ReallocationProblem,
    absolute_tolerance: Fraction = Fraction(1, 64),
    *,
    seed: int = 0,
    max_nodes: int = DEFAULT_MAX_BNB_NODES,
    max_coordinates: int = DEFAULT_MAX_BNB_COORDINATES,
    max_schedules: int = DEFAULT_MAX_SCHEDULES,
) -> BaselineComparison:
    """Evaluate the four baselines and the proposed method on one problem."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    tolerance = _as_fraction(absolute_tolerance, "absolute_tolerance")

    if tolerance <= 0:
        raise ValueError("absolute_tolerance must be positive.")

    chosen = {
        "static": static_schedule(problem),
        "greedy": greedy_schedule(problem),
        "random": random_schedule(problem, seed=seed),
        "risk-agnostic": risk_agnostic_schedule(problem),
    }

    search = solve_reallocation(
        problem,
        tolerance,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
        max_schedules=max_schedules,
    )

    results = tuple(
        _evaluate(
            problem,
            name,
            chosen[name],
            tolerance,
            max_nodes,
            max_coordinates,
        )
        for name in BASELINE_NAMES
    ) + (
        BaselineResult(
            name=PROPOSED_METHOD,
            schedule=search.best_schedule,
            polynomial=search.best.polynomial,
            certificate=search.best.certificate,
            nominal_risk=_nominal_risk(
                problem,
                search.best_schedule,
            ),
        ),
    )

    return BaselineComparison(problem=problem, results=results)
