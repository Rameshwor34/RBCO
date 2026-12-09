"""The empty protected set is a zero-risk model, on every path.

The model contract states the protected-event rules as "every protected
identifier ...". For an empty protected set that rule is satisfied
vacuously, so the event cannot occur and the worst-case risk is exactly
zero. Three modules make that claim in three different ways: the canonical
walk returns ``False`` early, the fixed-tensor evaluator sums the empty
event indicator, and the estimator and the polynomial builder branch before
doing any work. Nothing pinned that the branches agree.

These fixtures pin the identity: with no protected node the canonical walk,
the exact fixed-tensor evaluator, the robust polynomial, the certificate
search and the sampled estimator all report exactly zero, on a graph where
the same inputs with a protected node report a positive risk.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.model import assert_model_domain
from rbco.model_validation import validate_model_domain
from rbco.risk.estimator import RiskEstimate, estimate_risk
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.protected_event import (
    iter_compromised_states,
    protected_event_occurs,
)
from rbco.risk.result_validation import validate_optimizer_result
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
AGENT = NetworkNode("agent", NodeType.AGENT, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, AGENT, VAULT)
EDGE = PropagationEdge("edge", "agent", "vault", "invoke", "owner")
COORDINATE = EdgeTimeCoordinate("edge", 0)
GRANTED = CapabilityAllocation({("owner", "invoke")})
SCHEDULE = CapabilityAllocationSchedule((GRANTED,))


def graph() -> GraphSequence:
    return GraphSequence(
        (
            GraphSnapshot(0, NODES, (EDGE,), {"edge": 0.5}),
            GraphSnapshot(1, NODES, (), None),
        )
    )


def uncertainty() -> BudgetedProbabilityUncertaintySet:
    return BudgetedProbabilityUncertaintySet(
        {COORDINATE: 0.5},
        {COORDINATE: 1.0},
        1.0,
    )


def state_lists() -> list[frozenset[str]]:
    """Return the compromised set after each state for both assignments."""

    positions = {COORDINATE: 0}
    states = []

    for assignment in (0, 1):
        states.append(
            tuple(
                iter_compromised_states(
                    graph(),
                    SCHEDULE,
                    frozenset({"agent"}),
                    positions,
                    assignment,
                )
            )
        )

    return states


class TestEmptyProtectedSetOnTheCanonicalWalk(unittest.TestCase):

    def test_walk_reports_no_event_for_every_assignment(self):
        positions = {COORDINATE: 0}

        for assignment in (0, 1):
            with self.subTest(assignment=assignment):
                self.assertFalse(
                    protected_event_occurs(
                        graph(),
                        SCHEDULE,
                        (),
                        frozenset({"agent"}),
                        positions,
                        assignment,
                    )
                )

    def test_same_trajectory_does_report_the_event_for_a_named_resource(self):
        # The trajectory really does reach the vault when the attempt
        # succeeds, so the zero above comes from the empty protected set and
        # not from a trajectory that never arrives.
        failed, succeeded = state_lists()

        self.assertEqual(len(failed), 2)
        self.assertEqual(len(succeeded), 2)
        self.assertNotIn("vault", failed[1])
        self.assertIn("vault", succeeded[1])
        self.assertTrue(
            protected_event_occurs(
                graph(),
                SCHEDULE,
                {"vault"},
                frozenset({"agent"}),
                {COORDINATE: 0},
                1,
            )
        )


class TestEmptyProtectedSetInTheExactEvaluator(unittest.TestCase):

    def test_exact_risk_is_zero(self):
        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                graph(),
                SCHEDULE,
                (),
                {COORDINATE: Fraction(1, 2)},
            ),
            Fraction(0),
        )

    def test_exact_risk_is_the_attempt_probability_for_a_named_resource(self):
        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                graph(),
                SCHEDULE,
                {"vault"},
                {COORDINATE: Fraction(1, 2)},
                {"agent"},
            ),
            Fraction(1, 2),
        )

    def test_empty_protected_set_is_inside_the_model_domain(self):
        assert_model_domain(graph(), SCHEDULE, uncertainty(), ())

        result = validate_model_domain(
            graph(),
            SCHEDULE,
            uncertainty(),
            (),
        )

        self.assertTrue(result.is_valid)
        self.assertEqual(result.error_count, 0)


class TestEmptyProtectedSetInTheRobustPolynomial(unittest.TestCase):

    def test_every_coefficient_is_zero(self):
        polynomial = build_robust_risk_polynomial(
            graph(),
            SCHEDULE,
            (),
            uncertainty(),
        )

        self.assertEqual(polynomial.coordinates, (COORDINATE,))
        self.assertEqual(
            polynomial.probability_coefficients,
            (Fraction(0), Fraction(0)),
        )
        self.assertEqual(
            polynomial.deviation_coefficients,
            (Fraction(0), Fraction(0)),
        )

    def test_polynomial_is_zero_wherever_it_is_evaluated(self):
        polynomial = build_robust_risk_polynomial(
            graph(),
            SCHEDULE,
            (),
            uncertainty(),
        )

        for deviation in (Fraction(0), Fraction(1, 2), Fraction(1)):
            with self.subTest(deviation=deviation):
                self.assertEqual(
                    polynomial.evaluate_deviations(
                        {COORDINATE: deviation}
                    ),
                    Fraction(0),
                )

    def test_search_certifies_an_exact_zero_optimum(self):
        polynomial = build_robust_risk_polynomial(
            graph(),
            SCHEDULE,
            (),
            uncertainty(),
        )

        certificate = maximize_robust_risk(polynomial, Fraction(1, 4))

        self.assertEqual(certificate.status, "exact_optimum")
        self.assertEqual(certificate.termination_reason, "bounds_equal")
        self.assertEqual(certificate.lower_bound, Fraction(0))
        self.assertEqual(certificate.upper_bound, Fraction(0))
        self.assertEqual(certificate.witness_deviations, (Fraction(0),))

        verify_robust_risk_certificate(polynomial, certificate)

        validation = validate_optimizer_result(polynomial, certificate)
        self.assertTrue(validation.is_valid)


class TestEmptyProtectedSetInTheEstimator(unittest.TestCase):

    def test_estimate_is_exact_zero_with_a_zero_width_interval(self):
        estimate = estimate_risk(
            graph(),
            SCHEDULE,
            (),
            trials=7,
            seed=3,
        )

        self.assertIsInstance(estimate, RiskEstimate)
        self.assertTrue(estimate.is_exact)
        self.assertEqual(estimate.events, 0)
        self.assertEqual(estimate.trials, 7)
        self.assertEqual(estimate.hoeffding_radius, 0.0)
        self.assertEqual(estimate.confidence_interval, (0.0, 0.0))

    def test_estimate_is_not_exact_zero_for_a_named_resource(self):
        estimate = estimate_risk(
            graph(),
            SCHEDULE,
            {"vault"},
            {"agent"},
            trials=7,
            seed=3,
        )

        self.assertFalse(estimate.is_exact)
        self.assertGreater(estimate.estimate, 0.0)


if __name__ == "__main__":
    unittest.main()
