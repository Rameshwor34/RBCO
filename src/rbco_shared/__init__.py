"""Finite shared-strength scenarios for small RBCO placement studies."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.risk.robust_certificate import (
    RobustRiskOptimizationCertificate,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.risk.robust_optimizer import maximize_robust_risk


@dataclass(frozen=True)
class Plan:
    models: tuple[str, ...]
    grants: CapabilityAllocationSchedule
    utility: Fraction


@dataclass(frozen=True)
class Assessment:
    plan: Plan
    proofs: tuple[RobustRiskOptimizationCertificate, ...]
    state_order: tuple[str, ...]
    law: tuple[Fraction, ...] | None

    @property
    def upper(self):
        return max(c.upper_bound for c in self.proofs)

    @property
    def lower(self):
        return max(c.lower_bound for c in self.proofs)


@dataclass(frozen=True)
class Search:
    assessments: tuple[Assessment, ...]
    winner: Assessment | None
    unresolved: tuple[Assessment, ...]


def objectives(
    states: Mapping[str, RobustRiskPolynomial],
    weights: Mapping[str, Fraction] | None = None,
):
    """Worst finite state by default. Weights fix a law before optimizing d."""
    if not states:
        raise ValueError("Missing shared states")
    first = next(iter(states.values()))
    for p in states.values():
        if (p.coordinates, p.gamma_u, p.probability_coefficients) != (
            first.coordinates,
            first.gamma_u,
            first.probability_coefficients,
        ):
            raise ValueError("States must share event, coordinate order and budget")
    if weights is None:
        return tuple(states.values())
    if (
        weights.keys() != states.keys()
        or any(type(w) is not Fraction or w < 0 for w in weights.values())
        or sum(weights.values()) != 1
    ):
        raise ValueError("Specify one exact probability per shared state")
    coefficients = tuple(
        sum(weights[z] * p.deviation_coefficients[i] for z, p in states.items())
        for i in range(len(first.deviation_coefficients))
    )
    return (
        RobustRiskPolynomial(
            first.coordinates,
            first.probability_coefficients,
            coefficients,
            first.gamma_u,
        ),
    )


def search(
    choices: tuple[tuple[str, ...], ...],
    schedules: tuple[CapabilityAllocationSchedule, ...],
    utility: Callable[[tuple[str, ...], CapabilityAllocationSchedule], Fraction | None],
    scenarios: Callable[[Plan], Mapping[str, RobustRiskPolynomial]],
    limit: Fraction,
    *,
    weights: Mapping[str, Fraction] | None = None,
    tolerance: Fraction = Fraction(1, 1000),
    max_nodes: int = 4096,
) -> Search:
    """Enumerate joint assignments. Utility None excludes a nonfunctional plan."""
    if type(limit) is not Fraction or not 0 <= limit <= 1:
        raise ValueError("Expected an exact risk limit in [0,1]")
    if not choices or not all(choices) or not schedules:
        raise ValueError("Empty model or grant domain")
    results = []
    reference = None
    for placement in product(*choices):
        for grants in schedules:
            score = utility(placement, grants)
            if score is None:
                continue
            if type(score) is not Fraction:
                raise TypeError("Expected exact utility")
            plan = Plan(placement, grants, score)
            states = scenarios(plan)
            first = next(iter(states.values()), None)
            if first is None:
                raise ValueError("Missing shared states")
            domain = (frozenset(states), first.coordinates, first.gamma_u)
            if reference is not None and reference != domain:
                raise ValueError("Scenario domain changed across plans")
            reference = domain
            proofs = []
            for objective in objectives(states, weights):
                proof = maximize_robust_risk(objective, tolerance, max_nodes=max_nodes)
                verify_robust_risk_certificate(objective, proof)
                proofs.append(proof)
            results.append(
                Assessment(
                    plan,
                    tuple(proofs),
                    tuple(states),
                    None if weights is None else tuple(weights[z] for z in states),
                )
            )
    winner = max(
        (r for r in results if r.upper <= limit),
        key=lambda r: (r.plan.utility, -r.upper),
        default=None,
    )
    unresolved = tuple(r for r in results if r.lower <= limit < r.upper)
    return Search(tuple(results), winner, unresolved)
