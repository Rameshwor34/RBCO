"""End-to-end integration across every stage of the certified path.

One model is taken from description to verified certificate, and each
hand-off is checked against the previous stage rather than against itself:
the exact evaluator against closed-form probabilities, the polynomial
against the evaluator at a deviation vertex, the optimizer against the
polynomial, and the four verifiers against the certificate.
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
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.interval_bounds import check_leaf_bounds
from rbco.risk.partition_audit import audit_partition_coverage
from rbco.risk.result_validation import validate_optimizer_result
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.uncertainty.serialization import (
    canonical_sha256,
    from_canonical_json,
    to_canonical_json,
)
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
API = NetworkNode("api", NodeType.API, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, API, VAULT)
NOMINAL = 0.2
UPPER = 0.6
GAMMA_U = 1.0
EDGE_IDS = ("e0", "e1", "e2")


def model() -> GraphSequence:
    chain = (("e0", "source", "tool"), ("e1", "tool", "api"), ("e2", "api", "vault"))
    snapshots = []
    for index, (edge_id, source_id, target_id) in enumerate(chain):
        snapshots.append(
            GraphSnapshot(
                index,
                NODES,
                (
                    PropagationEdge(
                        edge_id, source_id, target_id, "invoke", "owner"
                    ),
                ),
                {edge_id: NOMINAL},
            )
        )
    snapshots.append(GraphSnapshot(len(chain), NODES, (), None))
    return GraphSequence(tuple(snapshots))


def schedule() -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule(
        tuple(
            CapabilityAllocation({("owner", "invoke")})
            for _ in EDGE_IDS
        )
    )


def tensor(probability) -> dict[EdgeTimeCoordinate, Fraction]:
    return {
        EdgeTimeCoordinate(edge_id, index): probability
        for index, edge_id in enumerate(EDGE_IDS)
    }


def uncertainty(gamma_u: float = GAMMA_U) -> BudgetedProbabilityUncertaintySet:
    return BudgetedProbabilityUncertaintySet(
        {coordinate: NOMINAL for coordinate in tensor(Fraction(0))},
        {coordinate: UPPER for coordinate in tensor(Fraction(0))},
        gamma_u,
    )


class TestEndToEndPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.graph = model()
        cls.schedule = schedule()
        cls.uncertainty = uncertainty()
        cls.polynomial = build_robust_risk_polynomial(
            cls.graph,
            cls.schedule,
            ("vault",),
            cls.uncertainty,
            ("source",),
        )
        cls.certificate = maximize_robust_risk(
            cls.polynomial,
            Fraction(1, 100),
            max_nodes=2048,
        )

    def test_nominal_risk_is_the_closed_form_product(self):
        expected = Fraction(NOMINAL) ** 3

        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                self.graph,
                self.schedule,
                ("vault",),
                tensor(Fraction(NOMINAL)),
                ("source",),
            ),
            expected,
        )
        self.assertEqual(
            self.polynomial.evaluate_deviations(
                {coordinate: Fraction(0) for coordinate in self.polynomial.coordinates}
            ),
            expected,
        )

    def test_polynomial_matches_the_evaluator_at_a_deviation_vertex(self):
        # d = (1, 0, 0) saturates the first coordinate only, so the tensor is
        # (upper, nominal, nominal).
        deviations = {
            coordinate: Fraction(1) if coordinate.time_index == 0 else Fraction(0)
            for coordinate in self.polynomial.coordinates
        }
        probabilities = {
            EdgeTimeCoordinate(edge_id, index): (
                Fraction(UPPER) if index == 0 else Fraction(NOMINAL)
            )
            for index, edge_id in enumerate(EDGE_IDS)
        }

        self.assertEqual(
            self.polynomial.evaluate_deviations(deviations),
            evaluate_fixed_tensor_risk_exact(
                self.graph,
                self.schedule,
                ("vault",),
                probabilities,
                ("source",),
            ),
        )

    def test_certificate_is_sound_and_verified_by_every_layer(self):
        certificate = self.certificate

        verify_robust_risk_certificate(self.polynomial, certificate)

        coverage = audit_partition_coverage(certificate)
        self.assertTrue(coverage.is_complete_partition)
        self.assertEqual(coverage.total_volume, Fraction(1))

        leaf_check = check_leaf_bounds(self.polynomial, certificate)
        self.assertTrue(leaf_check.is_sound)

        validation = validate_optimizer_result(self.polynomial, certificate)
        self.assertTrue(validation.is_valid, validation.problems)

        self.assertLessEqual(certificate.lower_bound, certificate.upper_bound)
        self.assertEqual(
            certificate.optimality_gap,
            certificate.upper_bound - certificate.lower_bound,
        )

    def test_uncertainty_budget_is_respected_by_the_certificate_bounds(self):
        # With gamma_u = 1 the worst case concentrates the budget, so the
        # worst-case risk must exceed the nominal risk strictly.
        self.assertGreater(
            self.certificate.lower_bound,
            Fraction(NOMINAL) ** 3,
        )
        self.assertGreaterEqual(
            self.certificate.upper_bound,
            Fraction(NOMINAL + (UPPER - NOMINAL)) * Fraction(NOMINAL) ** 2,
        )

    def test_optimization_is_deterministic(self):
        repeat = maximize_robust_risk(
            self.polynomial,
            Fraction(1, 100),
            max_nodes=2048,
        )

        self.assertEqual(repeat.lower_bound, self.certificate.lower_bound)
        self.assertEqual(repeat.upper_bound, self.certificate.upper_bound)
        self.assertEqual(repeat.explored_boxes, self.certificate.explored_boxes)
        self.assertEqual(repeat.status, self.certificate.status)

    def test_serialization_round_trip_preserves_identity(self):
        payload = to_canonical_json(self.uncertainty)
        restored = from_canonical_json(payload)

        self.assertEqual(restored, self.uncertainty)
        self.assertEqual(canonical_sha256(restored), canonical_sha256(self.uncertainty))

        rebuilt = build_robust_risk_polynomial(
            self.graph,
            self.schedule,
            ("vault",),
            restored,
            ("source",),
        )
        self.assertEqual(
            rebuilt.deviation_coefficients,
            self.polynomial.deviation_coefficients,
        )

    def test_protected_event_includes_the_initial_state(self):
        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                self.graph,
                self.schedule,
                ("vault",),
                tensor(Fraction(NOMINAL)),
                ("vault",),
            ),
            Fraction(1),
        )

    def test_zero_budget_collapses_the_set_to_the_nominal_tensor(self):
        polynomial = build_robust_risk_polynomial(
            self.graph,
            self.schedule,
            ("vault",),
            uncertainty(gamma_u=0.0),
            ("source",),
        )
        certificate = maximize_robust_risk(polynomial, Fraction(1, 1000))

        # A zero budget forces every deviation to 0, so the risk is the
        # nominal value. The lower bound attains it exactly; the upper bound
        # is a sound enclosure and therefore not required to be tight, only
        # to be above it and within the requested tolerance.
        nominal = Fraction(NOMINAL) ** 3
        self.assertEqual(certificate.lower_bound, nominal)
        self.assertGreaterEqual(certificate.upper_bound, nominal)
        self.assertLessEqual(certificate.optimality_gap, Fraction(1, 1000))


if __name__ == "__main__":
    unittest.main()
