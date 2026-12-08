"""Reference checks that tie the sampled estimator to the exact event walk.

``estimate_risk`` draws trajectories with ``simulate_horizon`` and decides
the protected event with its own trajectory test, while the exact risk paths
decide the same event with ``protected_event_occurs`` over an attempt
assignment. Nothing previously compared the two, so a divergence in sampling,
coordinate ordering, or horizon convention could survive every existing test.

The reference here enumerates all ``2**N`` attempt assignments, weights each
by its Bernoulli probability, and applies the canonical walk. Two closed-form
families (a serial chain and a parallel pair) anchor that enumeration before
it is used as a reference, and the estimator's interval must then bracket it.

Evidence classes: the closed-form checks are exact; the interval checks are
deterministic seeded observations of a probabilistic claim, not proofs; the
deterministic-configuration checks are exact because the configuration fixes
the single trajectory.
"""

from __future__ import annotations

from fractions import Fraction
import math
import unittest
from unittest import mock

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
from rbco.propagation.engine import simulate_horizon
from rbco.risk import estimator as estimator_module
from rbco.risk.estimator import (
    RiskEstimate,
    configuration_is_deterministic,
    estimate_risk,
)
from rbco.risk.protected_event import protected_event_occurs
from rbco.uncertainty.types import EdgeTimeCoordinate

AGENT = NetworkNode("agent", NodeType.AGENT, True, frozenset({"invoke"}))
MID = NetworkNode("mid", NodeType.AGENT, True, frozenset({"invoke"}))
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
PROTECTED = frozenset({"vault"})
INITIAL = ("agent",)


def edge(edge_id: str, source: str, target: str) -> PropagationEdge:
    return PropagationEdge(edge_id, source, target, "invoke", source)


def chain_case(
    direct: float,
    first_hop: float,
    second_hop: float,
) -> tuple[GraphSequence, CapabilityAllocationSchedule]:
    """agent -> vault directly at t=0, or agent -> mid -> vault."""

    first = GraphSnapshot(
        0,
        (AGENT, MID, VAULT),
        (edge("direct", "agent", "vault"), edge("hop-1", "agent", "mid")),
        {"direct": direct, "hop-1": first_hop},
    )
    second = GraphSnapshot(
        1,
        (AGENT, MID, VAULT),
        (edge("hop-2", "mid", "vault"),),
        {"hop-2": second_hop},
    )
    terminal = GraphSnapshot(2, (AGENT, MID, VAULT), (), None)

    schedule = CapabilityAllocationSchedule(
        (
            CapabilityAllocation({("agent", "invoke")}),
            CapabilityAllocation({("mid", "invoke")}),
        )
    )

    return GraphSequence((first, second, terminal)), schedule


def parallel_case(
    first: float,
    second: float,
) -> tuple[GraphSequence, CapabilityAllocationSchedule]:
    """Two independent edges from agent to vault in the same transition."""

    first_snapshot = GraphSnapshot(
        0,
        (AGENT, VAULT),
        (edge("left", "agent", "vault"), edge("right", "agent", "vault")),
        {"left": first, "right": second},
    )
    terminal = GraphSnapshot(1, (AGENT, VAULT), (), None)

    schedule = CapabilityAllocationSchedule(
        (CapabilityAllocation({("agent", "invoke")}),)
    )

    return GraphSequence((first_snapshot, terminal)), schedule


def enumerate_risk(
    sequence: GraphSequence,
    schedule: CapabilityAllocationSchedule,
    protected=frozenset({"vault"}),
    initial=INITIAL,
) -> Fraction:
    """Exact risk by weighting every attempt assignment with the canonical walk."""

    positions: dict[EdgeTimeCoordinate, int] = {}
    probabilities: list[Fraction] = []

    for time_index, snapshot in enumerate(sequence.transition_snapshots):
        for propagation_edge in sorted(
            snapshot.propagation_edges,
            key=lambda item: item.edge_id,
        ):
            coordinate = EdgeTimeCoordinate(
                propagation_edge.edge_id,
                time_index,
            )
            positions[coordinate] = len(probabilities)
            probabilities.append(
                Fraction.from_float(
                    float(
                        snapshot.propagation_probabilities[
                            propagation_edge.edge_id
                        ]
                    )
                )
            )

    total = Fraction(0)

    for assignment in range(1 << len(probabilities)):
        weight = Fraction(1)

        for index, probability in enumerate(probabilities):
            weight *= probability if assignment >> index & 1 else 1 - probability

        if protected_event_occurs(
            sequence,
            schedule,
            protected,
            initial,
            positions,
            assignment,
        ):
            total += weight

    return total


class TestEnumerationReference(unittest.TestCase):
    """Anchor the enumeration against values that are known in closed form."""

    def test_chain_risk_matches_the_serial_product(self):
        sequence, schedule = chain_case(0.0, Fraction(1, 2), Fraction(1, 2))

        # Reaching the vault requires the only path, so risk = p1 * p2.
        self.assertEqual(enumerate_risk(sequence, schedule), Fraction(1, 4))

    def test_chain_risk_adds_the_direct_edge_as_a_union(self):
        for direct, first_hop, second_hop in (
            (Fraction(1, 4), Fraction(1, 2), Fraction(1, 2)),
            (Fraction(1, 3), Fraction(2, 5), Fraction(3, 7)),
            (Fraction(1), Fraction(0), Fraction(0)),
        ):
            sequence, schedule = chain_case(
                float(direct),
                float(first_hop),
                float(second_hop),
            )
            # The graph stores normalized floats, so the closed form must
            # start from those exact binary values, not the input fractions.
            direct_value = Fraction.from_float(float(direct))
            first_value = Fraction.from_float(float(first_hop))
            second_value = Fraction.from_float(float(second_hop))
            expected = 1 - (1 - direct_value) * (
                1 - first_value * second_value
            )

            with self.subTest(direct=direct):
                self.assertEqual(
                    enumerate_risk(sequence, schedule),
                    expected,
                )

    def test_parallel_risk_matches_the_union_of_independent_edges(self):
        for first, second in (
            (Fraction(1, 4), Fraction(1, 4)),
            (Fraction(1, 2), Fraction(3, 5)),
            (Fraction(1), Fraction(0)),
        ):
            sequence, schedule = parallel_case(float(first), float(second))
            first_value = Fraction.from_float(float(first))
            second_value = Fraction.from_float(float(second))
            expected = 1 - (1 - first_value) * (1 - second_value)

            with self.subTest(first=first, second=second):
                self.assertEqual(
                    enumerate_risk(sequence, schedule),
                    expected,
                )

    def test_initial_foothold_makes_the_enumerated_risk_certain(self):
        sequence, schedule = chain_case(0.0, Fraction(1, 2), Fraction(1, 2))

        self.assertEqual(
            enumerate_risk(sequence, schedule, initial=("vault",)),
            Fraction(1),
        )


class TestSampledEstimatorAgainstExactReference(unittest.TestCase):
    def assert_interval_contains(self, result: RiskEstimate, exact: Fraction):
        self.assertTrue(result.is_exact is False)
        self.assertLessEqual(result.lower_bound, float(exact))
        self.assertGreaterEqual(result.upper_bound, float(exact))

    def test_interval_brackets_the_enumerated_chain_risk(self):
        sequence, schedule = chain_case(0.5, 0.5, 0.5)
        exact = enumerate_risk(sequence, schedule)

        self.assertEqual(exact, Fraction(5, 8))

        for seed in (0, 1, 7, 99):
            with self.subTest(seed=seed):
                result = estimate_risk(
                    sequence,
                    schedule,
                    PROTECTED,
                    INITIAL,
                    trials=2000,
                    seed=seed,
                    confidence_level=0.999,
                )

                self.assert_interval_contains(result, exact)

    def test_interval_brackets_the_enumerated_parallel_risk(self):
        sequence, schedule = parallel_case(0.25, 0.5)
        exact = enumerate_risk(sequence, schedule)

        self.assertEqual(exact, Fraction(5, 8))

        for seed in (2, 3, 5):
            with self.subTest(seed=seed):
                result = estimate_risk(
                    sequence,
                    schedule,
                    PROTECTED,
                    INITIAL,
                    trials=2000,
                    seed=seed,
                    confidence_level=0.999,
                )

                self.assert_interval_contains(result, exact)

    def test_a_certain_path_needs_no_sampling(self):
        sequence, schedule = chain_case(0.0, 1.0, 1.0)

        result = estimate_risk(
            sequence,
            schedule,
            PROTECTED,
            INITIAL,
            trials=100,
            seed=11,
        )

        self.assertTrue(result.is_exact)
        self.assertEqual(result.events, 100)


class TestDeterministicConfigurations(unittest.TestCase):
    """Every assignment of a deterministic configuration is reproducible."""

    def test_each_assignment_matches_the_canonical_walk(self):
        sequence, schedule = chain_case(0.0, 0.0, 0.0)
        positions = {
            EdgeTimeCoordinate("direct", 0): 0,
            EdgeTimeCoordinate("hop-1", 0): 1,
            EdgeTimeCoordinate("hop-2", 1): 2,
        }

        for assignment in range(8):
            direct = float(assignment & 1)
            first_hop = float((assignment >> 1) & 1)
            second_hop = float((assignment >> 2) & 1)
            configured, configured_schedule = chain_case(
                direct,
                first_hop,
                second_hop,
            )
            expected = protected_event_occurs(
                sequence,
                schedule,
                PROTECTED,
                INITIAL,
                positions,
                assignment,
            )
            result = estimate_risk(
                configured,
                configured_schedule,
                PROTECTED,
                INITIAL,
                trials=25,
                seed=assignment,
            )

            with self.subTest(assignment=assignment, expected=expected):
                self.assertTrue(configuration_is_deterministic(configured))
                self.assertTrue(result.is_exact)
                self.assertEqual(result.hoeffding_radius, 0.0)
                self.assertEqual(result.confidence_interval, (
                    float(expected),
                    float(expected),
                ))
                self.assertEqual(result.events, 25 if expected else 0)

    def test_a_fractional_probability_disables_determinism(self):
        deterministic, _ = parallel_case(0.0, 1.0)
        fractional, _ = parallel_case(0.0, 0.5)

        self.assertTrue(configuration_is_deterministic(deterministic))
        self.assertFalse(configuration_is_deterministic(fractional))

    def test_a_deterministic_configuration_runs_one_simulation(self):
        sequence, schedule = chain_case(1.0, 1.0, 1.0)

        with mock.patch.object(
            estimator_module,
            "simulate_horizon",
            wraps=simulate_horizon,
        ) as spy:
            result = estimate_risk(
                sequence,
                schedule,
                PROTECTED,
                INITIAL,
                trials=5000,
                seed=3,
            )

        self.assertEqual(spy.call_count, 1)
        self.assertTrue(result.is_exact)
        self.assertEqual(result.events, 5000)

    def test_a_sampled_configuration_still_runs_every_trial(self):
        sequence, schedule = chain_case(0.5, 0.5, 0.5)

        with mock.patch.object(
            estimator_module,
            "simulate_horizon",
            wraps=simulate_horizon,
        ) as spy:
            result = estimate_risk(
                sequence,
                schedule,
                PROTECTED,
                INITIAL,
                trials=40,
                seed=3,
            )

        self.assertEqual(spy.call_count, 40)
        self.assertFalse(result.is_exact)

    def test_configuration_predicate_rejects_non_sequences(self):
        with self.assertRaises(TypeError):
            configuration_is_deterministic(object())


class TestIntervalSemantics(unittest.TestCase):
    def test_radius_matches_the_two_sided_hoeffding_bound(self):
        for trials in (1, 10, 1000, 12345):
            for confidence in (0.5, 0.95, 0.999):
                result = RiskEstimate(trials, 0, confidence)
                expected = math.sqrt(
                    math.log(2.0 / (1.0 - confidence)) / (2.0 * trials)
                )

                with self.subTest(trials=trials, confidence=confidence):
                    self.assertAlmostEqual(
                        result.hoeffding_radius,
                        expected,
                        places=12,
                    )

    def test_radius_shrinks_as_trials_grow(self):
        previous = None

        for trials in (10, 100, 1000, 10000):
            radius = RiskEstimate(trials, 0).hoeffding_radius

            if previous is not None:
                self.assertLess(radius, previous)

            previous = radius

    def test_interval_stays_inside_the_unit_interval(self):
        for trials, events in ((1, 0), (1, 1), (7, 0), (7, 7), (100, 1)):
            result = RiskEstimate(trials, events)

            with self.subTest(trials=trials, events=events):
                self.assertGreaterEqual(result.lower_bound, 0.0)
                self.assertLessEqual(result.upper_bound, 1.0)

    def test_zero_events_clamp_the_lower_bound_to_zero(self):
        result = RiskEstimate(1000, 0)

        self.assertEqual(result.lower_bound, 0.0)
        self.assertGreater(result.upper_bound, 0.0)


if __name__ == "__main__":
    unittest.main()
