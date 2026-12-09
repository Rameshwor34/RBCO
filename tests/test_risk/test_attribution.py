"""Attribution: the split is an exact identity, and it is honest.

Two hand-built polynomials make the arithmetic checkable:

- a linear one, where each coordinate carries its own share and the
  interaction must be exactly zero;
- the bilinear fixture, where each single-coordinate marginal is zero and
  the whole increase is the interaction.

One real chain scenario then checks the identity on a polynomial the model
built, not one a test wrote.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.risk.attribution import (
    CoordinateContribution,
    WorstCaseDecomposition,
    attribute_worst_case,
)
from rbco.risk.robust_objective import (
    RobustRiskPolynomial,
    build_robust_risk_polynomial,
)
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.scenarios import chain_scenario
from rbco.uncertainty import EdgeTimeCoordinate


def two_coordinates() -> tuple[EdgeTimeCoordinate, ...]:
    return (
        EdgeTimeCoordinate("a->b", 0),
        EdgeTimeCoordinate("b->c", 1),
    )


def linear_polynomial() -> RobustRiskPolynomial:
    coordinates = two_coordinates()

    return RobustRiskPolynomial(
        coordinates=coordinates,
        probability_coefficients=(
            Fraction(0),
            Fraction(1),
            Fraction(1),
            Fraction(0),
        ),
        deviation_coefficients=(
            Fraction(0),
            Fraction(1, 5),
            Fraction(3, 10),
            Fraction(0),
        ),
        gamma_u=Fraction(2),
    )


def bilinear_polynomial() -> RobustRiskPolynomial:
    coordinates = two_coordinates()

    return RobustRiskPolynomial(
        coordinates=coordinates,
        probability_coefficients=(
            Fraction(0),
            Fraction(0),
            Fraction(0),
            Fraction(1),
        ),
        deviation_coefficients=(
            Fraction(0),
            Fraction(0),
            Fraction(0),
            Fraction(1),
        ),
        gamma_u=Fraction(1),
    )


class TestLinearSplit(unittest.TestCase):

    def setUp(self):
        self.polynomial = linear_polynomial()
        self.certificate = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 128),
        )
        self.decomposition = attribute_worst_case(
            self.polynomial,
            self.certificate,
        )

    def test_the_witness_is_both_coordinates_raised(self):
        deviations = [item.deviation for item in self.decomposition.contributions]

        self.assertEqual(deviations, [Fraction(1), Fraction(1)])

    def test_each_coordinate_carries_its_own_share(self):
        marginals = [item.marginal for item in self.decomposition.contributions]

        self.assertEqual(marginals, [Fraction(1, 5), Fraction(3, 10)])

    def test_the_interaction_is_zero_for_a_linear_polynomial(self):
        self.assertEqual(self.decomposition.interaction, Fraction(0))

    def test_the_parts_sum_to_the_increase(self):
        split = self.decomposition

        self.assertEqual(split.total, Fraction(1, 2))
        self.assertEqual(split.nominal, Fraction(0))
        self.assertEqual(split.marginal_sum, split.increase)

    def test_the_ranking_puts_the_larger_share_first(self):
        ranked = self.decomposition.ranked

        self.assertEqual(ranked[0].coordinate.edge_id, "b->c")
        self.assertEqual(ranked[1].coordinate.edge_id, "a->b")


class TestBilinearSplit(unittest.TestCase):

    def setUp(self):
        self.polynomial = bilinear_polynomial()
        self.decomposition = attribute_worst_case(
            self.polynomial,
            maximize_robust_risk(self.polynomial, Fraction(1, 64)),
        )

    def test_no_coordinate_explains_the_worst_case_alone(self):
        self.assertEqual(
            [item.marginal for item in self.decomposition.contributions],
            [Fraction(0), Fraction(0)],
        )

    def test_the_increase_is_all_interaction(self):
        split = self.decomposition

        self.assertAlmostEqual(
            float(split.total),
            float(Fraction(1, 4)),
            places=3,
        )
        self.assertGreater(split.interaction, Fraction(1, 4) - Fraction(1, 64))
        self.assertEqual(split.interaction, split.increase)

    def test_the_bounds_bracket_the_reported_point(self):
        certificate = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 64),
        )

        self.assertLessEqual(
            certificate.lower_bound,
            self.decomposition.total,
        )
        self.assertGreaterEqual(
            certificate.upper_bound,
            self.decomposition.total,
        )


class TestRealScenario(unittest.TestCase):

    def test_the_identity_holds_on_a_generated_scenario(self):
        scenario = chain_scenario(length=3, seed=0)
        polynomial = build_robust_risk_polynomial(
            scenario.graph,
            scenario.schedule,
            scenario.protected_node_ids,
            scenario.uncertainty,
            scenario.initial_compromised_node_ids,
        )
        certificate = maximize_robust_risk(polynomial, Fraction(1, 64))
        split = attribute_worst_case(polynomial, certificate)

        self.assertEqual(split.total, certificate.lower_bound)
        self.assertEqual(
            split.total,
            split.nominal + split.marginal_sum + split.interaction,
        )
        self.assertTrue(all(
            Fraction(0) <= item.deviation <= Fraction(1)
            for item in split.contributions
        ))
        self.assertEqual(
            len(split.contributions),
            len(polynomial.coordinates),
        )


class TestRejections(unittest.TestCase):

    def test_a_foreign_coordinate_order_is_rejected(self):
        polynomial = linear_polynomial()
        certificate = maximize_robust_risk(polynomial, Fraction(1, 64))

        swapped = RobustRiskPolynomial(
            coordinates=tuple(reversed(polynomial.coordinates)),
            probability_coefficients=polynomial.probability_coefficients,
            deviation_coefficients=polynomial.deviation_coefficients,
            gamma_u=polynomial.gamma_u,
        )

        with self.assertRaises(ValueError):
            attribute_worst_case(swapped, certificate)

    def test_wrong_types_are_rejected(self):
        polynomial = linear_polynomial()
        certificate = maximize_robust_risk(polynomial, Fraction(1, 64))

        with self.assertRaises(TypeError):
            attribute_worst_case(certificate, certificate)

        with self.assertRaises(TypeError):
            attribute_worst_case(polynomial, polynomial)

    def test_the_value_objects_are_immutable_and_serialisable(self):
        polynomial = linear_polynomial()
        split = attribute_worst_case(
            polynomial,
            maximize_robust_risk(polynomial, Fraction(1, 64)),
        )

        self.assertIsInstance(split, WorstCaseDecomposition)
        self.assertIsInstance(split.contributions[0], CoordinateContribution)

        with self.assertRaises(Exception):
            split.total = Fraction(1)

        payload = split.contributions[0].as_dict()
        self.assertEqual(payload["edge_id"], "a->b")
        self.assertEqual(payload["marginal"], [1, 5])


if __name__ == "__main__":
    unittest.main()
