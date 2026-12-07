"""Tests for explicit state-space accounting.

Every expected count is a hand-computed literal for the fixture.
"""

from __future__ import annotations

import unittest

from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.propagation.state_space import (
    CompromiseStateSpace,
    require_state_space,
    state_space_size,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
MIDDLE = NetworkNode("middle", NodeType.TOOL, True)
INELIGIBLE = NetworkNode("ineligible", NodeType.TOOL, False)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
BASE = (OWNER, SOURCE, MIDDLE, INELIGIBLE, VAULT)


def edge(
    edge_id: str,
    source_id: str = "source",
    target_id: str = "middle",
) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, "invoke", "owner"
    )


def transition(time_index: int, edges, nodes=BASE) -> GraphSnapshot:
    return GraphSnapshot(
        time_index,
        nodes,
        tuple(edges),
        {item.edge_id: 0.5 for item in edges},
    )


def terminal(time_index: int, nodes=BASE) -> GraphSnapshot:
    return GraphSnapshot(time_index, nodes, (), None)


class TestBound(unittest.TestCase):
    def test_single_transition_bound(self):
        sequence = GraphSequence(
            (transition(0, (edge("e0"),)), terminal(1))
        )

        space = state_space_size(sequence)

        # Four eligible nodes: owner, source, middle, vault.
        self.assertEqual(space.eligible_node_count, 4)
        self.assertEqual(space.maximum_state_count, 16)
        self.assertEqual(space.bits_per_state, 4)
        self.assertEqual(space.horizon, 1)
        self.assertEqual(space.coordinate_count, 1)

    def test_ineligible_nodes_do_not_count(self):
        nodes = (OWNER, INELIGIBLE)
        sequence = GraphSequence(
            (
                GraphSnapshot(0, nodes, (), {}),
                GraphSnapshot(1, nodes, (), None),
            )
        )

        space = state_space_size(sequence)

        self.assertEqual(space.eligible_node_count, 1)
        self.assertEqual(space.maximum_state_count, 2)

    def test_eligibility_is_pooled_across_snapshots(self):
        late = NetworkNode("late", NodeType.MEMORY, True)
        first_nodes = (OWNER, SOURCE)
        later_nodes = (OWNER, SOURCE, late)
        sequence = GraphSequence(
            (
                GraphSnapshot(0, first_nodes, (), {}),
                GraphSnapshot(
                    1,
                    later_nodes,
                    (edge("e1", "source", "late"),),
                    {"e1": 0.5},
                ),
                GraphSnapshot(2, later_nodes, (), None),
            )
        )

        space = state_space_size(sequence)

        self.assertEqual(space.eligible_node_count, 3)
        self.assertEqual(space.maximum_state_count, 8)

    def test_terminal_eligibility_counts_but_terminal_edges_do_not(self):
        terminal_nodes = (OWNER, SOURCE, MIDDLE, VAULT)
        sequence = GraphSequence(
            (
                transition(
                    0,
                    (edge("e0"),),
                    nodes=(OWNER, SOURCE, MIDDLE),
                ),
                GraphSnapshot(
                    1,
                    terminal_nodes,
                    (edge("terminal-edge", "middle", "vault"),),
                    None,
                ),
            )
        )

        space = state_space_size(sequence)

        self.assertEqual(space.eligible_node_count, 4)
        self.assertEqual(space.coordinate_count, 1)

    def test_bound_is_two_to_the_eligible_count(self):
        for count in range(0, 5):
            with self.subTest(count=count):
                nodes = tuple(
                    NetworkNode(
                        f"node-{index}", NodeType.TOOL, True
                    )
                    for index in range(count)
                )
                sequence = GraphSequence(
                    (
                        GraphSnapshot(0, nodes, (), {}),
                        GraphSnapshot(1, nodes, (), None),
                    )
                )

                self.assertEqual(
                    state_space_size(sequence).maximum_state_count,
                    2**count,
                )

    def test_coordinate_count_sums_transition_edges(self):
        sequence = GraphSequence(
            (
                transition(
                    0, (edge("a"), edge("b", target_id="vault"))
                ),
                transition(1, (edge("c"),)),
                terminal(2),
            )
        )

        self.assertEqual(state_space_size(sequence).coordinate_count, 3)

    def test_non_graph_sequence_is_rejected(self):
        with self.assertRaises(TypeError):
            state_space_size(object())


class TestExceeds(unittest.TestCase):
    def setUp(self):
        self.space = CompromiseStateSpace(
            eligible_node_count=4,
            maximum_state_count=16,
            horizon=2,
            coordinate_count=3,
        )

    def test_no_limits_never_exceeds(self):
        self.assertFalse(self.space.exceeds())

    def test_state_limit_equal_to_bound_is_allowed(self):
        self.assertFalse(self.space.exceeds(max_states=16))

    def test_state_limit_below_bound_exceeds(self):
        self.assertTrue(self.space.exceeds(max_states=15))

    def test_node_limit_below_count_exceeds(self):
        self.assertTrue(self.space.exceeds(max_eligible_nodes=3))

    def test_node_limit_equal_to_count_is_allowed(self):
        self.assertFalse(self.space.exceeds(max_eligible_nodes=4))

    def test_negative_limits_exceed(self):
        self.assertTrue(self.space.exceeds(max_states=-1))
        self.assertTrue(self.space.exceeds(max_eligible_nodes=-1))


class TestRequireStateSpace(unittest.TestCase):
    def setUp(self):
        self.sequence = GraphSequence(
            (transition(0, (edge("e0"),)), terminal(1))
        )

    def test_within_limits_returns_the_bound(self):
        space = require_state_space(
            self.sequence, max_states=16, max_eligible_nodes=4
        )

        self.assertEqual(space.maximum_state_count, 16)

    def test_exceeded_state_limit_raises_and_names_counts(self):
        with self.assertRaises(ValueError) as context:
            require_state_space(self.sequence, max_states=15)

        message = str(context.exception)
        self.assertIn("15", message)
        self.assertIn("16", message)

    def test_exceeded_node_limit_raises(self):
        with self.assertRaises(ValueError):
            require_state_space(self.sequence, max_eligible_nodes=3)

    def test_boolean_limit_is_rejected(self):
        with self.assertRaises(TypeError):
            require_state_space(self.sequence, max_states=True)

    def test_non_integer_limit_is_rejected(self):
        with self.assertRaises(TypeError):
            require_state_space(self.sequence, max_states=1.5)

    def test_negative_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            require_state_space(self.sequence, max_eligible_nodes=-1)

    def test_zero_limit_admits_only_the_empty_state_space(self):
        nodes = (INELIGIBLE,)
        empty_sequence = GraphSequence(
            (
                GraphSnapshot(0, nodes, (), {}),
                GraphSnapshot(1, nodes, (), None),
            )
        )

        space = require_state_space(empty_sequence, max_states=1)

        self.assertEqual(space.maximum_state_count, 1)


class TestResultShape(unittest.TestCase):
    def test_result_is_frozen(self):
        space = state_space_size(
            GraphSequence((transition(0, ()), terminal(1)))
        )

        with self.assertRaises(AttributeError):
            space.horizon = 9

    def test_as_dict_reports_the_bound(self):
        payload = state_space_size(
            GraphSequence((transition(0, (edge("e0"),)), terminal(1)))
        ).as_dict()

        self.assertEqual(payload["eligible_node_count"], 4)
        self.assertEqual(payload["maximum_state_count"], 16)
        self.assertEqual(payload["coordinate_count"], 1)


if __name__ == "__main__":
    unittest.main()
