"""Attribute the worst case to edge-time coordinates.

The certificate names one admissible deviation vector ``d*`` and the risk at
that point. A reader of a paper usually asks the next question: which edges
cause it? This module answers that for the *reported point*, exactly, and
without claiming more than the arithmetic supports.

For a multilinear ``R`` and a witness ``d*``:

    R(d*) - R(0) = sum_i [R(d*_i e_i) - R(0)] + interaction

The bracketed term is a coordinate's *single-coordinate marginal*: the
increase if only that coordinate were raised to its own witness value. The
remainder is the *interaction*: what the coordinates produce together and
none produces alone. For the bilinear fixture each marginal is zero and the
whole increase is interaction, which is exactly the point of the fixture.

So the decomposition is an accounting identity, not a causal claim. A large
interaction term means the worst case is produced jointly and no single edge
explains it.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Mapping

from rbco.risk.robust_certificate import (
    RobustRiskOptimizationCertificate,
)
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.types import EdgeTimeCoordinate


@dataclass(frozen=True, slots=True)
class CoordinateContribution:
    """One coordinate's share of the increase at the witness point."""

    coordinate: EdgeTimeCoordinate
    deviation: Fraction
    marginal: Fraction

    def as_dict(self) -> dict[str, object]:
        return {
            "edge_id": self.coordinate.edge_id,
            "time_index": self.coordinate.time_index,
            "deviation": [
                self.deviation.numerator,
                self.deviation.denominator,
            ],
            "marginal": [
                self.marginal.numerator,
                self.marginal.denominator,
            ],
        }


@dataclass(frozen=True, slots=True)
class WorstCaseDecomposition:
    """The exact split of the increase at the witness point."""

    total: Fraction
    nominal: Fraction
    contributions: tuple[CoordinateContribution, ...]
    interaction: Fraction

    @property
    def increase(self) -> Fraction:
        return self.total - self.nominal

    @property
    def marginal_sum(self) -> Fraction:
        return sum(
            (item.marginal for item in self.contributions),
            Fraction(0),
        )

    @property
    def ranked(self) -> tuple[CoordinateContribution, ...]:
        """Contributions from largest marginal to smallest, then by key."""

        return tuple(
            sorted(
                self.contributions,
                key=lambda item: (
                    -item.marginal,
                    item.coordinate.time_index,
                    item.coordinate.edge_id,
                ),
            )
        )


def attribute_worst_case(
    polynomial: RobustRiskPolynomial,
    certificate: RobustRiskOptimizationCertificate,
) -> WorstCaseDecomposition:
    """Decompose the risk increase at the certificate's witness point.

    The certificate must describe this polynomial: its coordinate order has
    to match, or the deviations would be attached to the wrong edges.
    """

    if not isinstance(polynomial, RobustRiskPolynomial):
        raise TypeError("polynomial must be a RobustRiskPolynomial.")

    if not isinstance(certificate, RobustRiskOptimizationCertificate):
        raise TypeError(
            "certificate must be a RobustRiskOptimizationCertificate."
        )

    if certificate.coordinate_order != polynomial.coordinates:
        raise ValueError(
            "The certificate coordinate order does not match the polynomial; "
            "its witness belongs to different edges."
        )

    zero: Mapping[EdgeTimeCoordinate, Fraction] = {
        coordinate: Fraction(0) for coordinate in polynomial.coordinates
    }
    witness = {
        coordinate: deviation
        for coordinate, deviation in zip(
            certificate.coordinate_order,
            certificate.witness_deviations,
        )
    }

    if set(witness) != set(polynomial.coordinates):
        raise ValueError("The witness does not cover every coordinate.")

    nominal = polynomial.evaluate_deviations(zero)
    total = polynomial.evaluate_deviations(witness)

    contributions = []
    budget_used = Fraction(0)

    for coordinate in polynomial.coordinates:
        deviation = witness[coordinate]
        budget_used += deviation

        if deviation == 0:
            contributions.append(
                CoordinateContribution(coordinate, deviation, Fraction(0))
            )
            continue

        single = dict(zero)
        single[coordinate] = deviation
        marginal = polynomial.evaluate_deviations(single) - nominal
        contributions.append(
            CoordinateContribution(coordinate, deviation, marginal)
        )

    if budget_used > polynomial.gamma_u:
        raise ValueError(
            "The witness exceeds the polynomial budget; the certificate "
            "does not belong to this uncertainty set."
        )

    interaction = (total - nominal) - sum(
        (item.marginal for item in contributions),
        Fraction(0),
    )

    return WorstCaseDecomposition(
        total=total,
        nominal=nominal,
        contributions=tuple(contributions),
        interaction=interaction,
    )
