"""Temporal propagation graph validation audit.

These tests cover the schema rules that protect the risk model from
instances whose interpretation would otherwise be ambiguous: duplicated
propagation channels, unstable node identity, time-index alignment, and
the terminal-snapshot probability rule.
"""

from __future__ import annotations

import unittest

from rbco.graphs.types import (
    EdgeType,
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
    RelationshipEdge,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, VAULT)


def edge(
    edge_id: str,
    source_id: str = "source",
    target_id: str = "vault",
    capability_id: str = "invoke",
) -> PropagationEdge:
    return PropagationEdge(
        edge_id,
        source_id,
        target_id,
        capability_id,
        "owner",
    )


def snapshot(
    time_index: int,
    edges,
    *,
    nodes=NODES,
    probabilities=None,
) -> GraphSnapshot:
    if probabilities is None:
        probabilities = {item.edge_id: 0.5 for item in edges}

    return GraphSnapshot(
        time_index,
        nodes,
        edges,
        probabilities if edges else None if probabilities is None else probabilities,
    )


class TestPropagationChannelUniqueness(unittest.TestCase):
    def test_parallel_attempts_are_allowed_by_default(self):
        graph = GraphSnapshot(
            0,
            NODES,
            (edge("first"), edge("second")),
            {"first": 0.5, "second": 0.5},
        )

        self.assertEqual(len(graph.propagation_edges), 2)

    def test_strict_mode_rejects_a_duplicate_channel(self):
        with self.assertRaisesRegex(
            ValueError,
            "Duplicate propagation channel",
        ):
            GraphSnapshot(
                0,
                NODES,
                (edge("first"), edge("second")),
                {"first": 0.5, "second": 0.5},
                allow_parallel_propagation_edges=False,
            )

    def test_strict_mode_names_both_edges(self):
        with self.assertRaises(ValueError) as context:
            GraphSnapshot(
                0,
                NODES,
                (edge("first"), edge("second")),
                {"first": 0.5, "second": 0.5},
                allow_parallel_propagation_edges=False,
            )

        message = str(context.exception)
        self.assertIn("first", message)
        self.assertIn("second", message)

    def test_strict_mode_requires_a_boolean_flag(self):
        with self.assertRaises(TypeError):
            GraphSnapshot(
                0,
                NODES,
                (edge("first"),),
                {"first": 0.5},
                allow_parallel_propagation_edges="no",
            )

    def test_distinct_capabilities_are_distinct_channels(self):
        two_capability_owner = NetworkNode(
            "owner",
            NodeType.AGENT,
            True,
            frozenset({"invoke", "read"}),
        )
        nodes = (two_capability_owner, SOURCE, TOOL, VAULT)
        graph = GraphSnapshot(
            0,
            nodes,
            (edge("invoke-edge"), edge("read-edge", capability_id="read")),
            {"invoke-edge": 0.5, "read-edge": 0.5},
        )

        self.assertEqual(len(graph.propagation_edges), 2)

    def test_distinct_targets_are_distinct_channels(self):
        graph = GraphSnapshot(
            0,
            NODES,
            (edge("to-vault"), edge("to-tool", target_id="tool")),
            {"to-vault": 0.5, "to-tool": 0.5},
        )

        self.assertEqual(len(graph.propagation_edges), 2)

    def test_distinct_sources_are_distinct_channels(self):
        nodes = (
            OWNER,
            SOURCE,
            NetworkNode("second-source", NodeType.AGENT, True),
            VAULT,
        )
        graph = GraphSnapshot(
            0,
            nodes,
            (edge("from-source"), edge("from-second", source_id="second-source")),
            {"from-source": 0.5, "from-second": 0.5},
        )

        self.assertEqual(len(graph.propagation_edges), 2)


class TestSnapshotSchema(unittest.TestCase):
    def test_unknown_endpoint_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown target node"):
            GraphSnapshot(
                0,
                NODES,
                (edge("bad", target_id="missing"),),
                {"bad": 0.5},
            )

    def test_ineligible_endpoint_is_rejected(self):
        ineligible = NetworkNode(
            "ineligible",
            NodeType.TOOL,
            False,
        )
        with self.assertRaisesRegex(
            ValueError,
            "not compromise-eligible",
        ):
            GraphSnapshot(
                0,
                NODES + (ineligible,),
                (edge("bad", target_id="ineligible"),),
                {"bad": 0.5},
            )

    def test_missing_and_extra_probabilities_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Missing propagation"):
            GraphSnapshot(0, NODES, (edge("a"),), {})

        with self.assertRaisesRegex(ValueError, "non-propagation"):
            GraphSnapshot(0, NODES, (edge("a"),), {"a": 0.5, "b": 0.5})

    def test_probability_for_relationship_edge_is_rejected(self):
        relationship = RelationshipEdge(
            "access",
            "source",
            "tool",
            EdgeType.ACCESS,
        )
        with self.assertRaisesRegex(ValueError, "non-propagation"):
            GraphSnapshot(
                0,
                NODES,
                (relationship,),
                {"access": 0.5},
            )

    def test_boolean_and_out_of_range_probabilities_are_rejected(self):
        for value in (True, 1.5, -0.1, float("nan")):
            with self.subTest(value=value):
                with self.assertRaises((TypeError, ValueError)):
                    GraphSnapshot(0, NODES, (edge("a"),), {"a": value})

    def test_duplicate_node_and_edge_identifiers_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate node"):
            GraphSnapshot(
                0,
                NODES + (NetworkNode("source", NodeType.AGENT, True),),
                (),
                None,
            )

        with self.assertRaisesRegex(ValueError, "Duplicate edge"):
            GraphSnapshot(
                0,
                NODES,
                (edge("a"), edge("a", target_id="tool")),
                {"a": 0.5},
            )

    def test_self_loop_requires_explicit_permission(self):
        with self.assertRaisesRegex(ValueError, "self-loop"):
            GraphSnapshot(
                0,
                NODES,
                (edge("loop", target_id="source"),),
                {"loop": 0.5},
            )

        allowed = GraphSnapshot(
            0,
            NODES,
            (edge("loop", target_id="source"),),
            {"loop": 0.5},
            allow_propagation_self_loops=True,
        )
        self.assertEqual(len(allowed.propagation_edges), 1)


class TestSequenceSchema(unittest.TestCase):
    def _graph(self, transitions):
        snapshots = [
            GraphSnapshot(
                index,
                NODES,
                edges,
                {item.edge_id: 0.5 for item in edges},
            )
            for index, edges in enumerate(transitions)
        ]
        snapshots.append(GraphSnapshot(len(transitions), NODES, (), None))
        return GraphSequence(tuple(snapshots))

    def test_time_indices_must_be_consecutive(self):
        with self.assertRaisesRegex(ValueError, "consecutive"):
            GraphSequence(
                (
                    GraphSnapshot(0, NODES, (edge("a"),), {"a": 0.5}),
                    GraphSnapshot(2, NODES, (), None),
                )
            )

    def test_terminal_snapshot_must_not_carry_probabilities(self):
        with self.assertRaisesRegex(ValueError, "Terminal snapshot"):
            GraphSequence(
                (
                    GraphSnapshot(0, NODES, (edge("a"),), {"a": 0.5}),
                    GraphSnapshot(1, NODES, (edge("b"),), {"b": 0.5}),
                )
            )

    def test_transition_snapshot_requires_probabilities(self):
        with self.assertRaisesRegex(ValueError, "requires a probability"):
            GraphSequence(
                (
                    GraphSnapshot(0, NODES, (edge("a"),), None),
                    GraphSnapshot(1, NODES, (), None),
                )
            )

    def test_node_identity_metadata_must_be_stable(self):
        with self.assertRaisesRegex(ValueError, "identity metadata"):
            GraphSequence(
                (
                    GraphSnapshot(0, NODES, (), {}),
                    GraphSnapshot(
                        1,
                        (
                            OWNER,
                            SOURCE,
                            NetworkNode("tool", NodeType.API, True),
                            VAULT,
                        ),
                        (),
                        None,
                    ),
                )
            )

    def test_horizon_and_transition_snapshots(self):
        graph = self._graph(((edge("a"),), (edge("b"),)))

        self.assertEqual(graph.horizon, 2)
        self.assertEqual(len(graph.transition_snapshots), 2)
        self.assertIs(graph.terminal_snapshot, graph.snapshots[-1])
        self.assertEqual(graph.initial_snapshot.time_index, 0)

    def test_sequence_requires_at_least_two_snapshots(self):
        with self.assertRaisesRegex(ValueError, "at least two"):
            GraphSequence((GraphSnapshot(0, NODES, (), None),))


if __name__ == "__main__":
    unittest.main()
