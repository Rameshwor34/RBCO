"""Tests for synchronous stochastic propagation."""

import random
import unittest

from rbco.graphs import (
    GraphSnapshot,
    GraphSequence,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.allocations import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.propagation import (
    CompromiseState,
    sample_attempt_outcomes,
    simulate_horizon,
    transition,
)


# Sentinel distinguishes omitted probabilities from explicit None.
_AUTO_PROBABILITIES = object()


def agent():
    return NetworkNode(
        node_id="agent-a",
        node_type=NodeType.AGENT,
        compromise_eligible=True,
        capabilities=frozenset({"execute"}),
    )


def tool(node_id="tool-b"):
    return NetworkNode(
        node_id=node_id,
        node_type=NodeType.TOOL,
        compromise_eligible=True,
        capabilities=frozenset(),
    )


def api(node_id="api-c"):
    return NetworkNode(
        node_id=node_id,
        node_type=NodeType.API,
        compromise_eligible=True,
        capabilities=frozenset(),
    )


def edge(edge_id, source, target):
    return PropagationEdge(
        edge_id=edge_id,
        source_id=source,
        target_id=target,
        capability_id="execute",
        capability_owner_id="agent-a",
    )


def snapshot(
    time_index,
    nodes,
    edges=(),
    probabilities=_AUTO_PROBABILITIES,
):
    if probabilities is _AUTO_PROBABILITIES:
        probabilities = {
            item.edge_id: 1.0
            for item in edges
        }

    return GraphSnapshot(
        time_index=time_index,
        nodes=tuple(nodes),
        edges=tuple(edges),
        propagation_probabilities=probabilities,
    )


def empty_allocation():
    return CapabilityAllocation(set())


def granted_allocation():
    return CapabilityAllocation({("agent-a", "execute")})


class TestCompromiseState(unittest.TestCase):

    def test_valid_initial_state(self):
        graph = snapshot(0, (agent(), tool()))
        state = CompromiseState.initial(graph, {"agent-a"})
        self.assertEqual(state.compromised_node_ids, frozenset({"agent-a"}))

    def test_unknown_initial_node_rejected(self):
        graph = snapshot(0, (agent(),))
        with self.assertRaises(ValueError):
            CompromiseState.initial(graph, {"missing"})

    def test_state_rejects_unknown_compromised_identity(self):
        with self.assertRaises(ValueError):
            CompromiseState(
                frozenset({"unknown"}),
                frozenset(),
            )

    def test_state_is_immutable(self):
        state = CompromiseState(
            frozenset({"agent-a"}),
            frozenset({"agent-a"}),
        )
        with self.assertRaises(AttributeError):
            state.compromised_node_ids = frozenset()


class TestDeterministicTransition(unittest.TestCase):

    def test_successful_attempt_compromises_target(self):
        e = edge("e1", "agent-a", "tool-b")
        graph = snapshot(0, (agent(), tool()), (e,))
        state = CompromiseState.initial(graph, {"agent-a"})
        result = transition(graph, granted_allocation(), state, {"e1": True})
        self.assertIn("tool-b", result.compromised_node_ids)

    def test_failed_attempt_does_not_compromise_target(self):
        e = edge("e1", "agent-a", "tool-b")
        graph = snapshot(0, (agent(), tool()), (e,))
        state = CompromiseState.initial(graph, {"agent-a"})
        result = transition(graph, granted_allocation(), state, {"e1": False})
        self.assertNotIn("tool-b", result.compromised_node_ids)

    def test_uncompromised_source_cannot_propagate(self):
        e = edge("e1", "agent-a", "tool-b")
        graph = snapshot(0, (agent(), tool()), (e,))
        state = CompromiseState.initial(graph)
        result = transition(graph, granted_allocation(), state, {"e1": True})
        self.assertNotIn("tool-b", result.compromised_node_ids)

    def test_missing_capability_blocks_propagation(self):
        e = edge("e1", "agent-a", "tool-b")
        graph = snapshot(0, (agent(), tool()), (e,))
        state = CompromiseState.initial(graph, {"agent-a"})
        result = transition(graph, empty_allocation(), state, {"e1": True})
        self.assertNotIn("tool-b", result.compromised_node_ids)

    def test_capability_owner_need_not_be_compromised(self):
        e = edge("e1", "tool-b", "api-c")
        graph = snapshot(0, (agent(), tool(), api()), (e,))
        state = CompromiseState.initial(graph, {"tool-b"})
        result = transition(graph, granted_allocation(), state, {"e1": True})
        self.assertIn("api-c", result.compromised_node_ids)
        self.assertNotIn("agent-a", result.compromised_node_ids)

    def test_synchronous_update_blocks_same_step_chain(self):
        e1 = edge("e1", "agent-a", "tool-b")
        e2 = edge("e2", "tool-b", "api-c")
        graph = snapshot(0, (agent(), tool(), api()), (e1, e2))
        state = CompromiseState.initial(graph, {"agent-a"})
        result = transition(
            graph,
            granted_allocation(),
            state,
            {"e1": True, "e2": True},
        )
        self.assertIn("tool-b", result.compromised_node_ids)
        self.assertNotIn("api-c", result.compromised_node_ids)

    def test_multiple_incoming_attempts_combine_by_or(self):
        e1 = edge("e1", "agent-a", "api-c")
        e2 = edge("e2", "tool-b", "api-c")
        graph = snapshot(0, (agent(), tool(), api()), (e1, e2))
        state = CompromiseState.initial(graph, {"agent-a", "tool-b"})
        result = transition(
            graph,
            granted_allocation(),
            state,
            {"e1": False, "e2": True},
        )
        self.assertIn("api-c", result.compromised_node_ids)

    def test_persistent_compromise_survives_no_attempt(self):
        graph = snapshot(0, (agent(), tool()))
        state = CompromiseState.initial(graph, {"agent-a", "tool-b"})
        result = transition(graph, empty_allocation(), state, {})
        self.assertIn("tool-b", result.compromised_node_ids)

    def test_absent_compromised_node_is_retained(self):
        graph = snapshot(0, (agent(),))
        state = CompromiseState(
            frozenset({"tool-b"}),
            frozenset({"agent-a", "tool-b"}),
        )
        result = transition(graph, empty_allocation(), state, {})
        self.assertIn("tool-b", result.compromised_node_ids)

    def test_new_node_is_not_automatically_compromised(self):
        graph = snapshot(0, (agent(), tool()))
        state = CompromiseState.initial(graph, {"agent-a"})
        result = transition(graph, empty_allocation(), state, {})
        self.assertNotIn("tool-b", result.compromised_node_ids)

    def test_outcome_mapping_must_cover_all_edges(self):
        e = edge("e1", "agent-a", "tool-b")
        graph = snapshot(0, (agent(), tool()), (e,))
        state = CompromiseState.initial(graph, {"agent-a"})
        with self.assertRaises(ValueError):
            transition(graph, granted_allocation(), state, {})

    def test_extra_outcome_rejected(self):
        graph = snapshot(0, (agent(),))
        state = CompromiseState.initial(graph)
        with self.assertRaises(ValueError):
            transition(graph, empty_allocation(), state, {"unknown": True})

    def test_non_boolean_outcome_rejected(self):
        e = edge("e1", "agent-a", "tool-b")
        graph = snapshot(0, (agent(), tool()), (e,))
        state = CompromiseState.initial(graph, {"agent-a"})
        with self.assertRaises(TypeError):
            transition(graph, granted_allocation(), state, {"e1": 1})


class TestStochasticHorizon(unittest.TestCase):

    def test_seeded_replay_is_identical(self):
        e = edge("e1", "agent-a", "tool-b")
        g0 = snapshot(0, (agent(), tool()), (e,), {"e1": 0.5})
        g1 = snapshot(1, (agent(), tool()), (), None)
        sequence = GraphSequence((g0, g1))
        schedule = CapabilityAllocationSchedule((granted_allocation(),))

        first = simulate_horizon(sequence, schedule, {"agent-a"}, seed=123)
        second = simulate_horizon(sequence, schedule, {"agent-a"}, seed=123)

        self.assertEqual(first, second)

    def test_horizon_returns_h_plus_one_states(self):
        g0 = snapshot(0, (agent(),))
        g1 = snapshot(1, (agent(),))
        g2 = snapshot(2, (agent(),))
        g3 = snapshot(3, (agent(),), (), None)

        sequence = GraphSequence((g0, g1, g2, g3))
        schedule = CapabilityAllocationSchedule((
            empty_allocation(),
            empty_allocation(),
            empty_allocation(),
        ))

        states = simulate_horizon(sequence, schedule, seed=5)
        self.assertEqual(len(states), sequence.horizon + 1)
        self.assertEqual(len(states), 4)

    def test_terminal_snapshot_does_not_propagate(self):
        terminal_edge = edge("terminal", "agent-a", "tool-b")
        g0 = snapshot(0, (agent(), tool()))
        g1 = snapshot(1, (agent(), tool()), (terminal_edge,), None)

        sequence = GraphSequence((g0, g1))
        schedule = CapabilityAllocationSchedule((granted_allocation(),))
        states = simulate_horizon(sequence, schedule, {"agent-a"}, seed=9)

        self.assertEqual(len(states), 2)
        self.assertNotIn("tool-b", states[-1].compromised_node_ids)

    def test_disappearance_and_reappearance_preserves_compromise(self):
        e = edge("e1", "agent-a", "tool-b")
        g0 = snapshot(0, (agent(), tool()), (e,), {"e1": 1.0})
        g1 = snapshot(1, (agent(),), ())
        g2 = snapshot(2, (agent(), tool()), (), None)

        sequence = GraphSequence((g0, g1, g2))
        schedule = CapabilityAllocationSchedule((
            granted_allocation(),
            empty_allocation(),
        ))

        states = simulate_horizon(sequence, schedule, {"agent-a"}, seed=44)

        self.assertIn("tool-b", states[1].compromised_node_ids)
        self.assertIn("tool-b", states[2].compromised_node_ids)

    def test_chain_propagates_across_two_transitions(self):
        e1 = edge("e1", "agent-a", "tool-b")
        e2 = edge("e2", "tool-b", "api-c")

        g0 = snapshot(0, (agent(), tool()), (e1,))
        g1 = snapshot(1, (agent(), tool(), api()), (e2,))
        g2 = snapshot(2, (agent(), tool(), api()), (), None)

        sequence = GraphSequence((g0, g1, g2))
        schedule = CapabilityAllocationSchedule((
            granted_allocation(),
            granted_allocation(),
        ))

        states = simulate_horizon(sequence, schedule, {"agent-a"}, seed=11)

        self.assertIn("tool-b", states[1].compromised_node_ids)
        self.assertNotIn("api-c", states[1].compromised_node_ids)
        self.assertIn("api-c", states[2].compromised_node_ids)

    def test_boolean_seed_rejected(self):
        g0 = snapshot(0, (agent(),))
        g1 = snapshot(1, (agent(),), (), None)
        sequence = GraphSequence((g0, g1))
        schedule = CapabilityAllocationSchedule((empty_allocation(),))

        with self.assertRaises(TypeError):
            simulate_horizon(sequence, schedule, seed=True)

    def test_schedule_horizon_mismatch_rejected(self):
        g0 = snapshot(0, (agent(),))
        g1 = snapshot(1, (agent(),), (), None)
        sequence = GraphSequence((g0, g1))
        schedule = CapabilityAllocationSchedule((
            empty_allocation(),
            empty_allocation(),
        ))

        with self.assertRaises(ValueError):
            simulate_horizon(sequence, schedule)

    def test_sampler_draws_all_edges(self):
        e1 = edge("e1", "agent-a", "tool-b")
        e2 = edge("e2", "tool-b", "api-c")
        graph = snapshot(
            0,
            (agent(), tool(), api()),
            (e1, e2),
            {"e1": 0.0, "e2": 1.0},
        )

        outcomes = sample_attempt_outcomes(graph, random.Random(123))

        self.assertEqual(set(outcomes), {"e1", "e2"})
        self.assertFalse(outcomes["e1"])
        self.assertTrue(outcomes["e2"])

    def test_sampler_rejects_wrong_rng(self):
        graph = snapshot(0, (agent(),))
        with self.assertRaises(TypeError):
            sample_attempt_outcomes(graph, object())


if __name__ == "__main__":
    unittest.main()