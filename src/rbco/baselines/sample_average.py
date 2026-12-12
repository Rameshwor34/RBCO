"""Seeded sample-average CVaR baseline (B4).

The baseline draws feasible deviation vectors from a declared stress
distribution: independent U[0, 1] coordinates, radially scaled only when
their sum exceeds the uncertainty budget. It selects the candidate schedule
with the smallest empirical upper-tail CVaR of horizon risk. This is a
simulation estimate conditional on that sampling design, not a guarantee
about a real probability distribution or the robust risk. The selected
schedule is separately given the usual robust-risk certificate for reporting.
"""

from __future__ import annotations

import random
from fractions import Fraction
from itertools import product

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.baselines.comparison import (
    BaselineResult,
    _nominal_risk,
)
from rbco.exact import exact_fraction
from rbco.reallocation.search import DEFAULT_MAX_SCHEDULES, ReallocationProblem
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.risk.robust_optimizer import (
    DEFAULT_MAX_BNB_COORDINATES,
    DEFAULT_MAX_BNB_NODES,
    maximize_robust_risk,
)
from rbco.risk.robust_objective import RobustRiskPolynomial

BASELINE_NAME = "sample-average-cvar"
SAMPLER_VERSION = "uniform-radial-budget-v1"


def draw_budget_deviations(
    problem: ReallocationProblem,
    *,
    sample_count: int,
    seed: int,
) -> tuple[tuple[Fraction, ...], ...]:
    """Draw deterministic feasible points in canonical coordinate order."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")
    if isinstance(sample_count, bool) or not isinstance(sample_count, int):
        raise TypeError("sample_count must be an integer and cannot be Boolean.")
    if sample_count < 1:
        raise ValueError("sample_count must be at least one.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and cannot be Boolean.")

    rng = random.Random(seed)
    budget = problem.uncertainty.exact_gamma_u
    coordinate_count = len(problem.uncertainty.coordinates)
    draws: list[tuple[Fraction, ...]] = []
    for _ in range(sample_count):
        raw = tuple(
            Fraction.from_float(rng.random())
            for _ in range(coordinate_count)
        )
        total = sum(raw, Fraction(0))
        scale = min(Fraction(1), budget / total) if total else Fraction(1)
        deviations = tuple(value * scale for value in raw)
        if sum(deviations, Fraction(0)) > budget:  # pragma: no cover - invariant
            raise RuntimeError("The sampler produced an infeasible deviation vector.")
        draws.append(deviations)
    return tuple(draws)


def empirical_upper_cvar(
    values: tuple[Fraction, ...],
    alpha: Fraction = Fraction(9, 10),
) -> Fraction:
    """Return the exact empirical upper-tail CVaR at confidence ``alpha``.

    Fractional tail weights handle sample sizes where ``n * (1-alpha)`` is
    not an integer. At alpha zero this is the sample mean; as alpha approaches
    one it approaches the maximum observation.
    """

    if not values:
        raise ValueError("values must contain at least one observation.")
    if any(not isinstance(value, Fraction) for value in values):
        raise TypeError("every value must be a Fraction.")
    exact_alpha = exact_fraction(alpha, "alpha")
    if not 0 <= exact_alpha < 1:
        raise ValueError("alpha must satisfy 0 <= alpha < 1.")

    tail_mass = len(values) * (1 - exact_alpha)
    remaining = tail_mass
    weighted_sum = Fraction(0)
    for value in sorted(values, reverse=True):
        weight = min(Fraction(1), remaining)
        weighted_sum += value * weight
        remaining -= weight
        if remaining == 0:
            break
    return weighted_sum / tail_mass


def _schedule_key(
    schedule: CapabilityAllocationSchedule,
) -> tuple[tuple[tuple[str, str], ...], ...]:
    return tuple(tuple(sorted(allocation.grants)) for allocation in schedule.allocations)


def sample_average_cvar_result(
    problem: ReallocationProblem,
    absolute_tolerance: Fraction = Fraction(1, 64),
    *,
    sample_count: int = 32,
    seed: int = 0,
    alpha: Fraction = Fraction(9, 10),
    max_nodes: int = DEFAULT_MAX_BNB_NODES,
    max_coordinates: int = DEFAULT_MAX_BNB_COORDINATES,
    max_schedules: int = DEFAULT_MAX_SCHEDULES,
) -> BaselineResult:
    """Select a schedule by common-random-number empirical CVaR (B4)."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")
    tolerance = exact_fraction(absolute_tolerance, "absolute_tolerance")
    if tolerance <= 0:
        raise ValueError("absolute_tolerance must be positive.")
    if isinstance(sample_count, bool) or not isinstance(sample_count, int):
        raise TypeError("sample_count must be an integer and cannot be Boolean.")
    if sample_count < 1:
        raise ValueError("sample_count must be at least one.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and cannot be Boolean.")
    if isinstance(max_schedules, bool) or not isinstance(max_schedules, int):
        raise TypeError("max_schedules must be an integer and cannot be Boolean.")
    if max_schedules < 1:
        raise ValueError("max_schedules must be at least one.")
    exact_alpha = exact_fraction(alpha, "alpha")
    if not 0 <= exact_alpha < 1:
        raise ValueError("alpha must satisfy 0 <= alpha < 1.")
    if problem.schedule_count > max_schedules:
        raise ValueError(
            f"B4 has {problem.schedule_count} schedules, exceeding the "
            f"enumeration limit of {max_schedules}."
        )

    coordinates = problem.uncertainty.coordinates
    deviations = draw_budget_deviations(
        problem,
        sample_count=sample_count,
        seed=seed,
    )
    scored: list[
        tuple[
            Fraction,
            tuple[tuple[tuple[str, str], ...], ...],
            CapabilityAllocationSchedule,
            RobustRiskPolynomial,
        ]
    ] = []
    for allocations in product(*problem.candidates):
        schedule = CapabilityAllocationSchedule(allocations)
        polynomial = build_robust_risk_polynomial(
            problem.graph,
            schedule,
            problem.protected_node_ids,
            problem.uncertainty,
            problem.initial_compromised_node_ids,
            max_coordinates=max(max_coordinates, len(coordinates)),
        )
        values = tuple(
            polynomial.evaluate_deviations(dict(zip(coordinates, point)))
            for point in deviations
        )
        score = empirical_upper_cvar(values, exact_alpha)
        scored.append((score, _schedule_key(schedule), schedule, polynomial))

    score, _, schedule, polynomial = min(scored, key=lambda row: (row[0], row[1]))
    certificate = maximize_robust_risk(
        polynomial,
        tolerance,
        max_nodes=max_nodes,
        max_coordinates=max_coordinates,
    )
    return BaselineResult(
        name=BASELINE_NAME,
        schedule=schedule,
        polynomial=polynomial,
        certificate=certificate,
        nominal_risk=_nominal_risk(problem, schedule),
        selection_objective=f"empirical-upper-cvar:{exact_alpha}",
        selection_score=score,
        selection_proven=True,
        selection_sample_count=sample_count,
        selection_seed=seed,
        selection_alpha=exact_alpha,
        selection_sampling=SAMPLER_VERSION,
    )


def sample_average_cvar_schedule(
    problem: ReallocationProblem,
    absolute_tolerance: Fraction = Fraction(1, 64),
    **parameters: int | Fraction,
) -> CapabilityAllocationSchedule:
    """Return B4's sample-average CVaR-selected schedule."""

    return sample_average_cvar_result(
        problem,
        absolute_tolerance,
        **parameters,
    ).schedule
