"""Independent validation of robust-risk optimizer results.

The certificate verifier checks a partition proof. This module answers a
different, narrower question: does the *reported result* make sense on its
own terms? It recomputes the witness risk with a separate multilinear
evaluator, re-derives the reported gap, and checks that the claimed
optimality status is supported by that gap and not merely by the
optimizer's label.

The checks here are deliberately necessary conditions, not a proof of
global optimality. Soundness of the upper bound still relies on the
partition, which ``verify_robust_risk_certificate`` and
``audit_partition_coverage`` handle separately.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from rbco.risk.robust_certificate import (
    RobustRiskOptimizationCertificate,
    robust_polynomial_sha256,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.budget import (
    box_budget_infeasible,
    deviation_budget_sum,
)


def independent_multilinear_value(
    coefficients: tuple[Fraction, ...],
    point: tuple[Fraction, ...],
) -> Fraction:
    """Evaluate a multilinear polynomial from subset masks.

    Written as a direct mask loop rather than the production Horner-style
    sweep so that a defect in one implementation does not hide in the
    other.
    """

    total = Fraction(0)

    for mask, coefficient in enumerate(coefficients):
        if coefficient == 0:
            continue

        term = coefficient

        for index, value in enumerate(point):
            if (mask >> index) & 1:
                term *= value

        total += term

    return total


@dataclass(frozen=True, slots=True)
class OptimizerResultValidation:
    """Reported problems and independently recomputed quantities."""

    problems: tuple[str, ...]
    witness_risk: Fraction | None
    reported_gap: Fraction | None

    @property
    def is_valid(self) -> bool:
        """Return whether every necessary condition held."""

        return not self.problems


def _sampled_feasible_points(
    coordinate_count: int,
    gamma_u: Fraction,
) -> tuple[tuple[Fraction, ...], ...]:
    """Return deterministic cheap feasible sample points."""

    zero = tuple(Fraction(0) for _ in range(coordinate_count))
    points = [zero]

    # Single-coordinate saturation, in coordinate order.
    for index in range(coordinate_count):
        point = list(zero)
        point[index] = min(Fraction(1), gamma_u)
        points.append(tuple(point))

    # Greedy budget saturation.
    saturated = list(zero)
    remaining = gamma_u

    for index in range(coordinate_count):
        increase = min(Fraction(1), remaining)
        saturated[index] = increase
        remaining -= increase

    points.append(tuple(saturated))

    return tuple(dict.fromkeys(points))


def validate_optimizer_result(
    polynomial: Any,
    certificate: Any,
) -> OptimizerResultValidation:
    """Check an optimizer result without trusting its own report.

    Returns a report instead of raising, so callers can collect several
    problems from a deliberately corrupted certificate.
    """

    problems: list[str] = []

    if not isinstance(polynomial, RobustRiskPolynomial):
        raise TypeError("polynomial must be a RobustRiskPolynomial.")

    if not isinstance(
        certificate,
        RobustRiskOptimizationCertificate,
    ):
        raise TypeError(
            "certificate must be a RobustRiskOptimizationCertificate."
        )

    coordinate_count = len(polynomial.coordinates)

    if certificate.coordinate_order != polynomial.coordinates:
        problems.append(
            "Certificate coordinate order does not match the polynomial."
        )

    try:
        expected_digest = robust_polynomial_sha256(polynomial)
    except (TypeError, ValueError) as error:
        problems.append(f"Polynomial payload is invalid: {error}")
        expected_digest = None

    if (
        expected_digest is not None
        and certificate.polynomial_sha256 != expected_digest
    ):
        problems.append(
            "Certificate polynomial digest does not bind this polynomial."
        )

    witness = certificate.witness_deviations

    if not isinstance(witness, tuple) or len(witness) != coordinate_count:
        problems.append(
            "Witness does not contain one deviation per coordinate."
        )
        return OptimizerResultValidation(tuple(problems), None, None)

    if any(not isinstance(value, Fraction) for value in witness):
        problems.append("Witness deviations are not exact Fractions.")
        return OptimizerResultValidation(tuple(problems), None, None)

    if any(not Fraction(0) <= value <= Fraction(1) for value in witness):
        problems.append("Witness lies outside the unit box.")

    witness_total = deviation_budget_sum(witness)

    if witness_total > polynomial.gamma_u:
        problems.append(
            "Witness exceeds the global budget: "
            f"{witness_total!r} > {polynomial.gamma_u!r}."
        )

    witness_risk = independent_multilinear_value(
        polynomial.deviation_coefficients,
        witness,
    )

    if certificate.lower_bound != witness_risk:
        problems.append(
            "Reported lower bound is not the witness risk: "
            f"{certificate.lower_bound!r} != {witness_risk!r}."
        )

    reported_gap = certificate.upper_bound - certificate.lower_bound

    if reported_gap < 0:
        problems.append("Reported gap is negative.")
    elif reported_gap != certificate.optimality_gap:
        problems.append(
            "Reported optimality gap disagrees with the bounds."
        )

    tolerance = certificate.absolute_tolerance

    if tolerance <= 0:
        problems.append("Absolute tolerance is not positive.")

    if reported_gap >= 0 and tolerance > 0:
        if reported_gap == 0:
            expected_status = "exact_optimum"
            expected_reason = "bounds_equal"
        elif reported_gap <= tolerance:
            expected_status = "epsilon_optimal"
            expected_reason = "gap_tolerance"
        else:
            expected_status = "resource_limit"
            expected_reason = "max_nodes"

        if certificate.status != expected_status:
            problems.append(
                "Status is not implied by the certified gap: "
                f"gap={reported_gap!r}, tolerance={tolerance!r}, "
                f"status={certificate.status!r}, "
                f"expected={expected_status!r}."
            )

        if certificate.termination_reason != expected_reason:
            problems.append(
                "Termination reason does not match the certified gap."
            )

    # The upper bound must dominate every feasible sample. This is a
    # necessary condition only; it does not prove the bound.
    if coordinate_count <= 12:
        for point in _sampled_feasible_points(
            coordinate_count,
            polynomial.gamma_u,
        ):
            value = independent_multilinear_value(
                polynomial.deviation_coefficients,
                point,
            )
            if value > certificate.upper_bound:
                problems.append(
                    "Upper bound is below a feasible sample value: "
                    f"{certificate.upper_bound!r} < {value!r}."
                )
                break

    # A crude but independent global bound on [0, 1]**N.
    crude_bound = sum(
        (abs(coefficient) for coefficient in polynomial.deviation_coefficients),
        Fraction(0),
    )

    if certificate.upper_bound > crude_bound:
        problems.append(
            "Upper bound exceeds the trivial global coefficient bound: "
            f"{certificate.upper_bound!r} > {crude_bound!r}."
        )

    if box_budget_infeasible(witness, polynomial.gamma_u) and not problems:
        problems.append("Witness is infeasible under the global budget.")

    return OptimizerResultValidation(
        problems=tuple(problems),
        witness_risk=witness_risk,
        reported_gap=reported_gap,
    )
