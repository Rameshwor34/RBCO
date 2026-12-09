"""A portable certificate for one chosen capability schedule.

The inner certificate proves "this schedule's worst case is at most u".
The outer answer adds two claims: the schedule is one the caller allowed,
and it was selected against a stated set of competitors. This module binds
those claims into one object that can be verified without rerunning the
search.

Scope, stated plainly: verification re-proves the chosen schedule's robust
bound from the polynomial, checks that the schedule is member
``chosen_index`` of the candidate product, checks that the stored bounds
agree with the robust certificate, and checks the selection arithmetic. It
does not independently re-derive a competitor's lower bound; those numbers
travel as part of the certificate and are the issuer's claim. Tampering
with them is caught only when it contradicts the chosen bounds, so the
selection is checkable for consistency, not for truth. The robust bound
itself is fully re-verified.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.reallocation.search import (
    ReallocationProblem,
    ReallocationResult,
)
from rbco.risk.robust_certificate import (
    RobustRiskOptimizationCertificate,
    certificate_sha256,
    verify_robust_risk_certificate,
)
from rbco.risk.robust_objective import build_robust_risk_polynomial

SCOPE = "schedule-feasibility-and-robust-bound"


def candidate_set_sha256(problem: ReallocationProblem) -> str:
    """Return a digest over the candidate product in enumeration order."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    payload = [
        [
            sorted(allocation.grants)
            for allocation in group
        ]
        for group in problem.candidates
    ]

    return hashlib.sha256(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


@dataclass(frozen=True, slots=True)
class ScheduleCertificate:
    """A chosen schedule, its robust certificate, and the selection row."""

    candidate_set_sha256: str
    chosen_index: int
    schedule: CapabilityAllocationSchedule
    robust_certificate: RobustRiskOptimizationCertificate
    competitor_lower_bounds: tuple[Fraction, ...]
    competitor_upper_bounds: tuple[Fraction, ...]
    is_proven_optimal: bool
    scope: str = SCOPE

    def __post_init__(self) -> None:
        if len(self.candidate_set_sha256) != 64:
            raise ValueError(
                "candidate_set_sha256 must be a SHA-256 digest."
            )

        if self.chosen_index < 0:
            raise ValueError("chosen_index must be non-negative.")

        if not isinstance(
            self.schedule,
            CapabilityAllocationSchedule,
        ):
            raise TypeError(
                "schedule must be a CapabilityAllocationSchedule."
            )

        if not isinstance(
            self.robust_certificate,
            RobustRiskOptimizationCertificate,
        ):
            raise TypeError(
                "robust_certificate must be a "
                "RobustRiskOptimizationCertificate."
            )

        if len(self.competitor_lower_bounds) != len(
            self.competitor_upper_bounds
        ):
            raise ValueError(
                "Competitor bound lists must have equal length."
            )

        if not 0 <= self.chosen_index < len(self.competitor_upper_bounds):
            raise ValueError("chosen_index is outside the competitor table.")

        for value in (
            self.competitor_lower_bounds
            + self.competitor_upper_bounds
        ):
            if not isinstance(value, Fraction):
                raise TypeError("Competitor bounds must be Fractions.")

        if not isinstance(self.is_proven_optimal, bool):
            raise TypeError("is_proven_optimal must be a bool.")

        if self.scope != SCOPE:
            raise ValueError(f"Unsupported certificate scope: {self.scope!r}.")


def issue_schedule_certificate(
    result: ReallocationResult,
) -> ScheduleCertificate:
    """Bind one solved reallocation result into a portable certificate."""

    if not isinstance(result, ReallocationResult):
        raise TypeError("result must be a ReallocationResult.")

    assessments = result.assessments

    return ScheduleCertificate(
        candidate_set_sha256=candidate_set_sha256(result.problem),
        chosen_index=result.best_index,
        schedule=result.best_schedule,
        robust_certificate=result.best.certificate,
        competitor_lower_bounds=tuple(
            assessment.lower_bound for assessment in assessments
        ),
        competitor_upper_bounds=tuple(
            assessment.upper_bound for assessment in assessments
        ),
        is_proven_optimal=result.is_proven_optimal,
    )


def _schedule_at(
    problem: ReallocationProblem,
    index: int,
) -> CapabilityAllocationSchedule:
    for position, combination in enumerate(product(*problem.candidates)):
        if position == index:
            return CapabilityAllocationSchedule(combination)

    raise ValueError(
        f"chosen_index {index} is outside the candidate product."
    )


def verify_schedule_certificate(
    problem: ReallocationProblem,
    certificate: ScheduleCertificate,
    *,
    max_certificate_nodes: int = 100_000,
) -> None:
    """Verify a schedule certificate or raise on the first failed check."""

    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")

    if not isinstance(certificate, ScheduleCertificate):
        raise TypeError("certificate must be a ScheduleCertificate.")

    expected_digest = candidate_set_sha256(problem)

    if certificate.candidate_set_sha256 != expected_digest:
        raise ValueError(
            "The certificate was issued for a different candidate set."
        )

    if len(certificate.competitor_upper_bounds) != problem.schedule_count:
        raise ValueError(
            "The competitor table does not match the candidate count."
        )

    expected_schedule = _schedule_at(problem, certificate.chosen_index)

    if certificate.schedule != expected_schedule:
        raise ValueError(
            "The certified schedule is not the candidate at chosen_index."
        )

    polynomial = build_robust_risk_polynomial(
        problem.graph,
        certificate.schedule,
        problem.protected_node_ids,
        problem.uncertainty,
        problem.initial_compromised_node_ids,
    )

    verify_robust_risk_certificate(
        polynomial,
        certificate.robust_certificate,
        max_certificate_nodes=max_certificate_nodes,
    )

    robust = certificate.robust_certificate

    if (
        certificate.competitor_lower_bounds[certificate.chosen_index]
        != robust.lower_bound
        or certificate.competitor_upper_bounds[certificate.chosen_index]
        != robust.upper_bound
    ):
        raise ValueError(
            "The competitor table does not agree with the robust "
            "certificate on the chosen schedule."
        )

    others_lower = [
        lower
        for index, lower in enumerate(certificate.competitor_lower_bounds)
        if index != certificate.chosen_index
    ]

    if any(
        upper < robust.upper_bound
        for index, upper in enumerate(
            certificate.competitor_upper_bounds
        )
        if index != certificate.chosen_index
    ):
        raise ValueError(
            "A competitor is certified strictly better than the chosen "
            "schedule; the selection is not consistent with its table."
        )

    implied_proven = all(
        lower >= robust.upper_bound for lower in others_lower
    )

    if certificate.is_proven_optimal and not implied_proven:
        raise ValueError(
            "The certificate claims proven optimality that its own "
            "competitor bounds do not support."
        )


def certificate_digest(certificate: ScheduleCertificate) -> str:
    """Return a digest over the certificate's checkable fields."""

    if not isinstance(certificate, ScheduleCertificate):
        raise TypeError("certificate must be a ScheduleCertificate.")

    payload = {
        "candidate_set_sha256": certificate.candidate_set_sha256,
        "chosen_index": certificate.chosen_index,
        "schedule": [
            sorted(allocation.grants)
            for allocation in certificate.schedule.allocations
        ],
        "robust_certificate_sha256": certificate_sha256(
            certificate.robust_certificate
        ),
        "competitor_lower_bounds": [
            [value.numerator, value.denominator]
            for value in certificate.competitor_lower_bounds
        ],
        "competitor_upper_bounds": [
            [value.numerator, value.denominator]
            for value in certificate.competitor_upper_bounds
        ],
        "is_proven_optimal": certificate.is_proven_optimal,
        "scope": certificate.scope,
    }

    return hashlib.sha256(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode(
            "utf-8"
        )
    ).hexdigest()
