"""The batched estimator against the exact evaluator and the model rules.

A Monte Carlo estimate cannot be compared with an exact value by equality,
so each fixture states its tolerance: the reported Hoeffding radius for a
sampling comparison, or exact equality where the configuration decides the
answer without chance.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

import numpy as np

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
from rbco.risk.vectorized import (
    MAX_BATCH_SIZE,
    VectorizedRiskEstimate,
    estimate_risk_vectorized,
)
from rbco.uncertainty.types import EdgeTimeCoordinate

OWNER = NetworkNode("agent", NodeType.AGENT, True, frozenset({"invoke"}))
TOOL_0 = NetworkNode("tool-0", NodeType.TOOL, True)
TOOL_1 = NetworkNode("tool-1", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, TOOL_0, TOOL_1, VAULT)

E0 = PropagationEdge("e0-0", "agent", "tool-0", "invoke", "agent")
E1 = PropagationEdge("e0-1", "agent", "tool-1", "invoke", "agent")
F0 = PropagationEdge("e1-0", "tool-0", "vault", "invoke", "agent")
F1 = PropagationEdge("e1-1", "tool-1", "vault", "invoke", "agent")

GRANTED = CapabilityAllocation({("agent", "invoke")})
SCHEDULE = CapabilityAllocationSchedule((GRANTED, GRANTED))

C00 = EdgeTimeCoordinate("e0-0", 0)
C01 = EdgeTimeCoordinate("e0-1", 0)
C10 = EdgeTimeCoordinate("e1-0", 1)
C11 = EdgeTimeCoordinate("e1-1", 1)
COORDINATES = (C00, C01, C10, C11)


def graph(probability: float = 0.5) -> GraphSequence:
    return GraphSequence(
        (
            GraphSnapshot(0, NODES, (E0, E1), {"e0-0": probability, "e0-1": probability}),
            GraphSnapshot(1, NODES, (F0, F1), {"e1-0": probability, "e1-1": probability}),
            GraphSnapshot(2, NODES, (), None),
        )
    )


def tensor(probability: float) -> dict:
    return {coordinate: probability for coordinate in COORDINATES}


class TestAgreementWithTheExactEvaluator(unittest.TestCase):

    def test_half_probabilities_agree_within_the_sampling_radius(self):
        # Each tool reaches the vault with probability 1/4, and both edges
        # can fire in the same trial (the second attempt uses the state at
        # the beginning of the transition, not the updated one), so the
        # exact union is 1/4 + 1/4 - 1/16 = 7/16.
        exact = evaluate_fixed_tensor_risk_exact(
            graph(),
            SCHEDULE,
            {"vault"},
            {coordinate: Fraction(1, 2) for coordinate in COORDINATES},
            {"agent"},
        )
        self.assertEqual(exact, Fraction(7, 16))

        estimate = estimate_risk_vectorized(
            graph(),
            SCHEDULE,
            {"vault"},
            {"agent"},
            trials=50_000,
            seed=7,
        )

        self.assertLessEqual(
            abs(estimate.estimate - float(exact)),
            estimate.hoeffding_radius,
        )
        self.assertEqual(estimate.estimate, estimate.events / estimate.trials)

    def test_agreement_holds_across_seeds(self):
        exact = float(
            evaluate_fixed_tensor_risk_exact(
                graph(),
                SCHEDULE,
                {"vault"},
                {
                    coordinate: Fraction(1, 2)
                    for coordinate in COORDINATES
                },
                {"agent"},
            )
        )
        radius = None

        for seed in (0, 1, 2, 3, 4):
            with self.subTest(seed=seed):
                estimate = estimate_risk_vectorized(
                    graph(),
                    SCHEDULE,
                    {"vault"},
                    {"agent"},
                    trials=20_000,
                    seed=seed,
                    batch_size=4_096,
                )

                radius = estimate.hoeffding_radius
                self.assertLessEqual(
                    abs(estimate.estimate - exact),
                    4 * radius,
                )

        self.assertIsNotNone(radius)

    def test_a_probability_tensor_overrides_the_stored_probabilities(self):
        exact = evaluate_fixed_tensor_risk_exact(
            graph(),
            SCHEDULE,
            {"vault"},
            {C00: Fraction(1, 4), C01: Fraction(1, 4),
             C10: Fraction(3, 4), C11: Fraction(3, 4)},
            {"agent"},
        )

        estimate = estimate_risk_vectorized(
            graph(),
            SCHEDULE,
            {"vault"},
            {"agent"},
            trials=50_000,
            seed=11,
            probability_tensor={
                coordinate: float(value)
                for coordinate, value in {
                    C00: Fraction(1, 4), C01: Fraction(1, 4),
                    C10: Fraction(3, 4), C11: Fraction(3, 4),
                }.items()
            },
        )

        self.assertLessEqual(
            abs(estimate.estimate - float(exact)),
            estimate.hoeffding_radius,
        )


class TestDecidedConfigurations(unittest.TestCase):

    def test_certain_propagation_gives_every_trial_an_event(self):
        estimate = estimate_risk_vectorized(
            graph(1.0),
            SCHEDULE,
            {"vault"},
            {"agent"},
            trials=5_000,
            seed=0,
        )

        self.assertEqual(estimate.events, estimate.trials)
        self.assertEqual(estimate.hoeffding_radius > 0, True)

    def test_zero_propagation_gives_no_trial_an_event(self):
        estimate = estimate_risk_vectorized(
            graph(0.0),
            SCHEDULE,
            {"vault"},
            {"agent"},
            trials=5_000,
            seed=0,
        )

        self.assertEqual(estimate.events, 0)

    def test_no_protected_resource_gives_no_event(self):
        estimate = estimate_risk_vectorized(
            graph(0.5),
            SCHEDULE,
            (),
            {"agent"},
            trials=5_000,
            seed=0,
        )

        self.assertEqual(estimate.events, 0)

    def test_a_protected_foothold_is_an_event_in_every_trial(self):
        estimate = estimate_risk_vectorized(
            graph(0.5),
            SCHEDULE,
            {"vault"},
            {"vault"},
            trials=1_000,
            seed=0,
        )

        self.assertEqual(estimate.events, estimate.trials)

    def test_a_blocked_schedule_never_propagates(self):
        blocked = CapabilityAllocationSchedule(
            (CapabilityAllocation(()), CapabilityAllocation(()))
        )
        estimate = estimate_risk_vectorized(
            graph(1.0),
            blocked,
            {"vault"},
            {"agent"},
            trials=1_000,
            seed=0,
        )

        self.assertEqual(estimate.events, 0)


class TestBatching(unittest.TestCase):

    def test_the_batch_size_does_not_change_the_seeded_result(self):
        one_batch = estimate_risk_vectorized(
            graph(),
            SCHEDULE,
            {"vault"},
            {"agent"},
            trials=4_096,
            seed=3,
            batch_size=4_096,
        )
        many_batches = estimate_risk_vectorized(
            graph(),
            SCHEDULE,
            {"vault"},
            {"agent"},
            trials=4_096,
            seed=3,
            batch_size=17,
        )

        self.assertEqual(one_batch.events, many_batches.events)
        self.assertEqual(one_batch.estimate, many_batches.estimate)
        self.assertEqual(many_batches.batch_size, 17)

    def test_a_batch_larger_than_the_trial_count_is_one_batch(self):
        estimate = estimate_risk_vectorized(
            graph(),
            SCHEDULE,
            {"vault"},
            {"agent"},
            trials=10,
            seed=0,
            batch_size=MAX_BATCH_SIZE,
        )

        self.assertLessEqual(estimate.events, 10)
        self.assertEqual(estimate.trials, 10)

    def test_the_batch_size_is_bounded(self):
        with self.assertRaises(ValueError):
            estimate_risk_vectorized(
                graph(),
                SCHEDULE,
                {"vault"},
                {"agent"},
                trials=10,
                batch_size=MAX_BATCH_SIZE + 1,
            )

    def test_the_estimate_describes_its_interval(self):
        estimate = estimate_risk_vectorized(
            graph(),
            SCHEDULE,
            {"vault"},
            {"agent"},
            trials=10_000,
            seed=0,
        )

        lower, upper = estimate.confidence_interval
        self.assertLessEqual(lower, estimate.estimate)
        self.assertGreaterEqual(upper, estimate.estimate)
        self.assertAlmostEqual(
            estimate.hoeffding_radius,
            (upper - lower) / 2,
            places=12,
        )


class TestRejections(unittest.TestCase):

    def test_a_mismatched_tensor_is_rejected(self):
        with self.assertRaises(ValueError):
            estimate_risk_vectorized(
                graph(),
                SCHEDULE,
                {"vault"},
                {"agent"},
                trials=10,
                probability_tensor={C00: 0.5},
            )

    def test_probabilities_outside_the_unit_interval_are_rejected(self):
        with self.assertRaises(ValueError):
            estimate_risk_vectorized(
                graph(),
                SCHEDULE,
                {"vault"},
                {"agent"},
                trials=10,
                probability_tensor={
                    **tensor(0.5),
                    C00: 1.5,
                },
            )

    def test_bad_trial_counts_and_confidence_levels_are_rejected(self):
        for trials in (0, -1, True, 1.5):
            with self.subTest(trials=trials):
                with self.assertRaises(ValueError):
                    estimate_risk_vectorized(
                        graph(),
                        SCHEDULE,
                        {"vault"},
                        {"agent"},
                        trials=trials,
                    )

        for level in (0.0, 1.0, float("nan")):
            with self.subTest(level=level):
                with self.assertRaises(ValueError):
                    estimate_risk_vectorized(
                        graph(),
                        SCHEDULE,
                        {"vault"},
                        {"agent"},
                        trials=10,
                        confidence_level=level,
                    )

    def test_an_unknown_protected_identifier_is_rejected(self):
        with self.assertRaises(ValueError):
            estimate_risk_vectorized(
                graph(),
                SCHEDULE,
                {"absent"},
                {"agent"},
                trials=10,
            )

    def test_the_estimate_type_validates_its_fields(self):
        with self.assertRaises(ValueError):
            VectorizedRiskEstimate(trials=0, events=0)

        with self.assertRaises(ValueError):
            VectorizedRiskEstimate(trials=10, events=11)

        with self.assertRaises(TypeError):
            VectorizedRiskEstimate(trials=10, events=0, seed=True)


if __name__ == "__main__":
    unittest.main()
