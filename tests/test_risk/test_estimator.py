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
from rbco.propagation.types import CompromiseState
from rbco.risk import (
    RiskEstimate,
    estimate_risk,
    protected_event_occurred,
)


def make_case(probability=1.0):
    agent = NetworkNode(
        "agent-A",
        NodeType.AGENT,
        True,
        frozenset({"invoke"}),
    )
    protected = NetworkNode(
        "vault",
        NodeType.PROTECTED_RESOURCE,
        True,
    )

    edge = PropagationEdge(
        "edge-A-vault",
        "agent-A",
        "vault",
        "invoke",
        "agent-A",
    )

    first = GraphSnapshot(
        0,
        (agent, protected),
        (edge,),
        {"edge-A-vault": probability},
    )

    terminal = GraphSnapshot(
        1,
        (agent, protected),
        (),
        None,
    )

    sequence = GraphSequence((first, terminal))

    allocation = CapabilityAllocation(
        {("agent-A", "invoke")}
    )
    schedule = CapabilityAllocationSchedule((allocation,))

    return sequence, schedule


class TestRiskEstimate(unittest.TestCase):
    def test_valid_result(self):
        result = RiskEstimate(100, 25, 0.95)

        self.assertEqual(result.estimate, 0.25)
        self.assertEqual(result.trials, 100)
        self.assertEqual(result.events, 25)
        self.assertLessEqual(result.lower_bound, result.estimate)
        self.assertGreaterEqual(result.upper_bound, result.estimate)

    def test_confidence_interval_is_bounded(self):
        result = RiskEstimate(10, 10, 0.95)

        self.assertEqual(result.upper_bound, 1.0)
        self.assertGreaterEqual(result.lower_bound, 0.0)

    def test_invalid_trials_rejected(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    RiskEstimate(value, 0)

    def test_invalid_event_count_rejected(self):
        for value in (-1, 11, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    RiskEstimate(10, value)

    def test_invalid_confidence_rejected(self):
        for value in (0, 1, -0.1, 1.1, float("nan"), True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    RiskEstimate(10, 2, value)

    def test_exact_result_has_zero_width_interval(self):
        for events in (0, 10):
            with self.subTest(events=events):
                result = RiskEstimate(10, events, is_exact=True)
                expected = events / 10

                self.assertTrue(result.is_exact)
                self.assertEqual(result.hoeffding_radius, 0.0)
                self.assertEqual(result.lower_bound, expected)
                self.assertEqual(result.upper_bound, expected)
                self.assertEqual(
                    result.confidence_interval,
                    (expected, expected),
                )

    def test_sampled_result_retains_hoeffding_interval(self):
        result = RiskEstimate(100, 25)

        self.assertFalse(result.is_exact)
        self.assertGreater(result.hoeffding_radius, 0.0)
        self.assertLessEqual(result.lower_bound, result.estimate)
        self.assertGreaterEqual(result.upper_bound, result.estimate)

    def test_is_exact_must_be_boolean(self):
        for value in (0, 1, None, "true"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    RiskEstimate(10, 0, is_exact=value)

    def test_exact_result_requires_deterministic_event_count(self):
        with self.assertRaises(ValueError):
            RiskEstimate(10, 1, is_exact=True)

    def test_result_is_immutable(self):
        result = RiskEstimate(10, 2)

        with self.assertRaises(AttributeError):
            result.events = 3


class TestProtectedEvent(unittest.TestCase):
    def test_initial_state_is_included(self):
        state = CompromiseState(
            frozenset({"vault"}),
            frozenset({"vault"}),
        )

        self.assertTrue(
            protected_event_occurred((state,), {"vault"})
        )

    def test_no_protected_compromise(self):
        state = CompromiseState(
            frozenset({"agent-A"}),
            frozenset({"agent-A", "vault"}),
        )

        self.assertFalse(
            protected_event_occurred((state,), {"vault"})
        )

    def test_absent_identity_still_counts(self):
        first = CompromiseState(
            frozenset({"vault"}),
            frozenset({"vault"}),
        )
        second = CompromiseState(
            frozenset({"vault"}),
            frozenset({"vault"}),
        )

        self.assertTrue(
            protected_event_occurred((first, second), {"vault"})
        )

    def test_empty_protected_set_is_false(self):
        state = CompromiseState(
            frozenset({"vault"}),
            frozenset({"vault"}),
        )

        self.assertFalse(
            protected_event_occurred((state,), ())
        )

    def test_empty_trajectory_rejected(self):
        with self.assertRaises(ValueError):
            protected_event_occurred((), {"vault"})

    def test_wrong_state_type_rejected(self):
        with self.assertRaises(TypeError):
            protected_event_occurred((object(),), {"vault"})

    def test_string_protected_input_rejected(self):
        state = CompromiseState(frozenset(), frozenset())

        with self.assertRaises(TypeError):
            protected_event_occurred((state,), "vault")


class TestMonteCarloRisk(unittest.TestCase):
    def test_probability_one_always_causes_event(self):
        sequence, schedule = make_case(1.0)

        result = estimate_risk(
            sequence,
            schedule,
            {"vault"},
            {"agent-A"},
            trials=100,
            seed=7,
        )

        self.assertEqual(result.events, 100)
        self.assertEqual(result.estimate, 1.0)

    def test_probability_zero_never_causes_event(self):
        sequence, schedule = make_case(0.0)

        result = estimate_risk(
            sequence,
            schedule,
            {"vault"},
            {"agent-A"},
            trials=100,
            seed=7,
        )

        self.assertEqual(result.events, 0)
        self.assertEqual(result.estimate, 0.0)

    def test_seeded_replay_is_identical(self):
        sequence, schedule = make_case(0.35)

        first = estimate_risk(
            sequence,
            schedule,
            {"vault"},
            {"agent-A"},
            trials=1000,
            seed=12345,
        )
        second = estimate_risk(
            sequence,
            schedule,
            {"vault"},
            {"agent-A"},
            trials=1000,
            seed=12345,
        )

        self.assertEqual(first, second)

    def test_initial_protected_compromise_has_risk_one(self):
        sequence, schedule = make_case(0.0)

        result = estimate_risk(
            sequence,
            schedule,
            {"vault"},
            {"vault"},
            trials=50,
            seed=9,
        )
        self.assertTrue(result.is_exact)

        self.assertEqual(result.events, 50)
        self.assertEqual(result.estimate, 1.0)

    def test_empty_protected_set_has_zero_risk(self):
        sequence, schedule = make_case(1.0)

        result = estimate_risk(
            sequence,
            schedule,
            (),
            {"agent-A"},
            trials=50,
            seed=9,
        )
        self.assertTrue(result.is_exact)

        self.assertEqual(result.events, 0)
        self.assertEqual(result.estimate, 0.0)

    def test_non_protected_node_rejected(self):
        sequence, schedule = make_case(1.0)

        with self.assertRaises(ValueError):
            estimate_risk(
                sequence,
                schedule,
                {"agent-A"},
                {"agent-A"},
                trials=10,
            )

    def test_unknown_protected_node_rejected(self):
        sequence, schedule = make_case(1.0)

        with self.assertRaises(ValueError):
            estimate_risk(
                sequence,
                schedule,
                {"missing"},
                {"agent-A"},
                trials=10,
            )

    def test_invalid_seed_rejected(self):
        sequence, schedule = make_case(1.0)

        with self.assertRaises(TypeError):
            estimate_risk(
                sequence,
                schedule,
                {"vault"},
                {"agent-A"},
                trials=10,
                seed=True,
            )

    def test_invalid_trial_count_rejected(self):
        sequence, schedule = make_case(1.0)

        with self.assertRaises(ValueError):
            estimate_risk(
                sequence,
                schedule,
                {"vault"},
                {"agent-A"},
                trials=0,
            )

    def test_invalid_confidence_level_rejected(self):
        sequence, schedule = make_case(1.0)

        with self.assertRaises(ValueError):
            estimate_risk(
                sequence,
                schedule,
                {"vault"},
                {"agent-A"},
                trials=10,
                confidence_level=1.0,
            )

    def test_schedule_validation_is_preserved(self):
        sequence, _ = make_case(1.0)

        wrong_schedule = CapabilityAllocationSchedule(
            (CapabilityAllocation(()),)
        )

        # An empty allocation is valid; it simply blocks the edge.
        result = estimate_risk(
            sequence,
            wrong_schedule,
            {"vault"},
            {"agent-A"},
            trials=20,
            seed=4,
        )

        self.assertEqual(result.events, 0)


if __name__ == "__main__":
    unittest.main()
