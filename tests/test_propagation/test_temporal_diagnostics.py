"""Tests for read-only temporal graph diagnostics.

Every expected value is a hand-written literal derived from the fixture
schema, not from the production helpers.
"""

from __future__ import annotations

import unittest

from rbco.graphs.diagnostics import (
    TemporalGraphDiagnostics,
    summarize_temporal_graph,
)
from rbco.graphs.types import (
    EdgeType,
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
    RelationshipEdge,
)
from rbco.model import expected_coordinates

OWNER = NetworkNode(
    "owner", NodeType.AGENT, True, frozenset({"invoke", "read"})
)
HUB = NetworkNode("hub", NodeType.AGENT, True, frozenset({"invoke"}))
LEAF = NetworkNode("leaf", NodeType.TOOL, True)
GONE = NetworkNode("gone", NodeType.MEMORY, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, HUB, LEAF, GONE, VAULT)


def edge(
    edge_id: str,
    source_id: str = "hub",
    target_id: str = "leaf",
    capability_id: str = "invoke",
) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, capability_id, "owner"
    )


def transition(time_index: int, edges, nodes=NODES) -> GraphSnapshot:
    return GraphSnapshot(
        time_index,
        nodes,
        tuple(edges),
        {
            item.edge_id: 0.5
            for item in edges
            if isinstance(item, PropagationEdge)
        },
    )


def terminal(time_index: int, edges=(), nodes=NODES) -> GraphSnapshot:
    return GraphSnapshot(time_index, nodes, tuple(edges), None)


class TestCounts(unittest.TestCase):
    def test_linear_chain_counts(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("e0"),)),
                transition(1, (edge("e1", "leaf", "vault"),)),
                terminal(2),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(diagnostics.horizon, 2)
        self.assertEqual(diagnostics.snapshot_count, 3)
        self.assertEqual(diagnostics.node_count_per_snapshot, (5, 5, 5))
        self.assertEqual(
            diagnostics.propagation_edge_count_per_snapshot, (1, 1, 0)
        )
        self.assertEqual(diagnostics.transition_propagation_counts, (1, 1))
        self.assertEqual(diagnostics.coordinate_count, 2)

    def test_empty_middle_snapshot_counts(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("e0"),)),
                transition(1, ()),
                transition(2, (edge("e2"),)),
                terminal(3),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(
            diagnostics.transition_propagation_counts, (1, 0, 1)
        )
        self.assertEqual(diagnostics.coordinate_count, 2)

    def test_coordinate_count_matches_the_production_coordinate_domain(self):
        sequence = GraphSequence(
            (
                transition(
                    0, (edge("a"), edge("b", target_id="vault"))
                ),
                transition(1, (edge("c", "leaf", "vault"),)),
                terminal(2, (edge("ignored", "leaf", "vault"),)),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(
            diagnostics.coordinate_count,
            len(expected_coordinates(sequence)),
        )

    def test_relationship_edges_are_counted_separately(self):
        access = RelationshipEdge("access", "hub", "leaf", EdgeType.ACCESS)
        sequence = GraphSequence(
            (
                transition(0, (edge("e0"), access)),
                terminal(1, (access,)),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(
            diagnostics.relationship_edge_count_per_snapshot, (1, 1)
        )
        self.assertEqual(
            diagnostics.propagation_edge_count_per_snapshot, (1, 0)
        )

    def test_distinct_node_ids_counts_every_snapshot_member_once(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("e0"),)),
                terminal(1, nodes=(OWNER, HUB, VAULT)),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(diagnostics.distinct_node_ids, 5)


class TestReviewFlags(unittest.TestCase):
    def test_ephemeral_node_is_reported(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("e0"),)),
                GraphSnapshot(1, (OWNER, HUB, VAULT), (), {}),
                GraphSnapshot(2, (OWNER, HUB, VAULT), (), None),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(diagnostics.ephemeral_node_ids, ("gone", "leaf"))
        self.assertEqual(
            diagnostics.unobserved_in_terminal_ids, ("gone", "leaf")
        )
        self.assertTrue(diagnostics.has_review_flags)

    def test_reappearing_node_is_not_ephemeral(self):
        first = transition(0, (edge("e0"),))
        absent = GraphSnapshot(1, (OWNER, HUB, VAULT), (), {})
        back = transition(2, (edge("e2"),))
        sequence = GraphSequence(
            (first, absent, back, terminal(3))
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(diagnostics.ephemeral_node_ids, ())
        self.assertEqual(diagnostics.unobserved_in_terminal_ids, ())

    def test_reused_propagation_identifier_is_reported(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("attempt"),)),
                transition(1, (edge("attempt"),)),
                terminal(2),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(diagnostics.reused_propagation_ids, ("attempt",))

    def test_parallel_channel_group_is_reported(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("first"), edge("second"))),
                terminal(1),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(diagnostics.parallel_channel_groups, 1)
        self.assertEqual(diagnostics.reused_propagation_ids, ())

    def test_clean_model_has_no_review_flags(self):
        sequence = GraphSequence(
            (
                transition(0, (edge("e0"),)),
                terminal(1),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertFalse(diagnostics.has_review_flags)

    def test_protected_resource_ids_are_sorted(self):
        second_vault = NetworkNode(
            "another-vault", NodeType.PROTECTED_RESOURCE, True
        )
        nodes = NODES + (second_vault,)
        sequence = GraphSequence(
            (
                transition(0, (edge("e0"),), nodes=nodes),
                terminal(1, nodes=nodes),
            )
        )

        diagnostics = summarize_temporal_graph(sequence)

        self.assertEqual(
            diagnostics.protected_resource_ids,
            ("another-vault", "vault"),
        )


class TestResultShape(unittest.TestCase):
    def test_result_is_frozen(self):
        sequence = GraphSequence((transition(0, ()), terminal(1)))
        diagnostics = summarize_temporal_graph(sequence)

        self.assertIsInstance(diagnostics, TemporalGraphDiagnostics)
        with self.assertRaises(AttributeError):
            diagnostics.horizon = 5

    def test_as_dict_is_json_friendly(self):
        sequence = GraphSequence((transition(0, (edge("e0"),)), terminal(1)))
        payload = summarize_temporal_graph(sequence).as_dict()

        self.assertEqual(payload["horizon"], 1)
        self.assertEqual(payload["node_count_per_snapshot"], [5, 5])
        self.assertEqual(payload["coordinate_count"], 1)
        self.assertFalse(payload["has_review_flags"])
        self.assertIsInstance(
            payload["reused_propagation_ids"], list
        )

    def test_non_graph_sequence_is_rejected(self):
        with self.assertRaises(TypeError):
            summarize_temporal_graph(("not", "a", "sequence"))


if __name__ == "__main__":
    unittest.main()
