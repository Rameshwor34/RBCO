"""Unit tests for RBCO typed graph structures."""

import sys
import unittest
from pathlib import Path

PROJECT_SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(PROJECT_SRC))

from rbco.graphs.types import (
    EdgeType,
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
    RelationshipEdge,
)


def make_valid_graph():
    agent = NetworkNode(
        "agent-1",
        NodeType.AGENT,
        True,
        {"read_db", "call_api"},
    )

    database = NetworkNode(
        "database-1",
        NodeType.DATABASE,
        True,
    )

    resource = NetworkNode(
        "resource-1",
        NodeType.PROTECTED_RESOURCE,
        True,
    )

    edge = PropagationEdge(
        "prop-1",
        "agent-1",
        "database-1",
        "read_db",
        "agent-1",
    )

    return GraphSnapshot(
        0,
        (agent, database, resource),
        (edge,),
        {"prop-1": 0.25},
    )


class TestNetworkNode(unittest.TestCase):

    def test_valid_agent(self):
        node = NetworkNode(
            "a1", NodeType.AGENT, True, {"read", "write"}
        )
        self.assertEqual(
            node.capabilities,
            frozenset({"read", "write"}),
        )

    def test_empty_identifier_rejected(self):
        with self.assertRaises(ValueError):
            NetworkNode("", NodeType.AGENT, True)

    def test_outer_whitespace_rejected(self):
        with self.assertRaises(ValueError):
            NetworkNode(" agent ", NodeType.AGENT, True)

    def test_wrong_node_type_rejected(self):
        with self.assertRaises(TypeError):
            NetworkNode("a1", "agent", True)

    def test_non_boolean_eligibility_rejected(self):
        with self.assertRaises(TypeError):
            NetworkNode("a1", NodeType.AGENT, 1)

    def test_non_agent_capabilities_rejected(self):
        with self.assertRaises(ValueError):
            NetworkNode(
                "tool-1",
                NodeType.TOOL,
                True,
                {"execute"},
            )

    def test_string_capability_collection_rejected(self):
        with self.assertRaises(TypeError):
            NetworkNode(
                "agent-1",
                NodeType.AGENT,
                True,
                "read",
            )

    def test_invalid_capability_identifier_rejected(self):
        with self.assertRaises(ValueError):
            NetworkNode(
                "agent-1",
                NodeType.AGENT,
                True,
                {" "},
            )


class TestEdgeTypes(unittest.TestCase):

    def test_access_edge(self):
        edge = RelationshipEdge(
            "e1", "a", "b", EdgeType.ACCESS
        )
        self.assertEqual(edge.edge_type, EdgeType.ACCESS)

    def test_dependency_edge(self):
        edge = RelationshipEdge(
            "e1", "a", "b", EdgeType.DEPENDENCY
        )
        self.assertEqual(edge.edge_type, EdgeType.DEPENDENCY)

    def test_string_edge_type_rejected(self):
        with self.assertRaises(TypeError):
            RelationshipEdge("e1", "a", "b", "access")

    def test_propagation_not_relationship_edge(self):
        with self.assertRaises(ValueError):
            RelationshipEdge(
                "e1", "a", "b", EdgeType.PROPAGATION
            )


class TestGraphSnapshot(unittest.TestCase):

    def test_valid_snapshot(self):
        graph = make_valid_graph()
        self.assertEqual(graph.time_index, 0)
        self.assertEqual(len(graph.propagation_edges), 1)
        self.assertEqual(
            graph.propagation_probabilities["prop-1"],
            0.25,
        )

    def test_negative_time_rejected(self):
        with self.assertRaises(ValueError):
            GraphSnapshot(-1, (), (), {})

    def test_boolean_time_rejected(self):
        with self.assertRaises(ValueError):
            GraphSnapshot(True, (), (), {})

    def test_duplicate_node_rejected(self):
        node = NetworkNode("a", NodeType.AGENT, True)
        with self.assertRaises(ValueError):
            GraphSnapshot(0, (node, node), (), {})

    def test_duplicate_edge_rejected(self):
        nodes = (
            NetworkNode("a", NodeType.AGENT, True),
            NetworkNode("b", NodeType.TOOL, True),
        )

        edges = (
            RelationshipEdge("same", "a", "b", EdgeType.ACCESS),
            RelationshipEdge("same", "a", "b", EdgeType.DEPENDENCY),
        )

        with self.assertRaises(ValueError):
            GraphSnapshot(0, nodes, edges, {})

    def test_unknown_source_rejected(self):
        node = NetworkNode("b", NodeType.TOOL, True)
        edge = RelationshipEdge(
            "e1", "missing", "b", EdgeType.ACCESS
        )

        with self.assertRaises(ValueError):
            GraphSnapshot(0, (node,), (edge,), {})

    def test_unknown_target_rejected(self):
        node = NetworkNode("a", NodeType.AGENT, True)
        edge = RelationshipEdge(
            "e1", "a", "missing", EdgeType.ACCESS
        )

        with self.assertRaises(ValueError):
            GraphSnapshot(0, (node,), (edge,), {})

    def test_ineligible_source_rejected(self):
        source = NetworkNode(
            "a", NodeType.AGENT, False, {"read"}
        )
        target = NetworkNode(
            "b", NodeType.DATABASE, True
        )
        edge = PropagationEdge(
            "p1", "a", "b", "read", "a"
        )

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0, (source, target), (edge,), {"p1": 0.1}
            )

    def test_ineligible_target_rejected(self):
        source = NetworkNode(
            "a", NodeType.AGENT, True, {"read"}
        )
        target = NetworkNode(
            "b", NodeType.DATABASE, False
        )
        edge = PropagationEdge(
            "p1", "a", "b", "read", "a"
        )

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0, (source, target), (edge,), {"p1": 0.1}
            )

    def test_missing_owner_rejected(self):
        source = NetworkNode(
            "a", NodeType.AGENT, True, {"read"}
        )
        target = NetworkNode(
            "b", NodeType.DATABASE, True
        )
        edge = PropagationEdge(
            "p1", "a", "b", "read", "missing"
        )

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0, (source, target), (edge,), {"p1": 0.1}
            )

    def test_non_agent_owner_rejected(self):
        source = NetworkNode(
            "a", NodeType.AGENT, True, {"read"}
        )
        target = NetworkNode(
            "b", NodeType.DATABASE, True
        )
        tool = NetworkNode(
            "tool", NodeType.TOOL, True
        )
        edge = PropagationEdge(
            "p1", "a", "b", "read", "tool"
        )

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0,
                (source, target, tool),
                (edge,),
                {"p1": 0.1},
            )

    def test_missing_capability_rejected(self):
        source = NetworkNode(
            "a", NodeType.AGENT, True, {"read"}
        )
        target = NetworkNode(
            "b", NodeType.DATABASE, True
        )
        edge = PropagationEdge(
            "p1", "a", "b", "write", "a"
        )

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0, (source, target), (edge,), {"p1": 0.1}
            )

    def test_missing_probability_rejected(self):
        graph = make_valid_graph()

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0, graph.nodes, graph.edges, {}
            )

    def test_unexpected_probability_rejected(self):
        graph = make_valid_graph()

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0,
                graph.nodes,
                graph.edges,
                {"prop-1": 0.25, "unknown": 0.5},
            )

    def test_non_string_probability_key_rejected(self):
        graph = make_valid_graph()

        with self.assertRaises(TypeError):
            GraphSnapshot(
                0,
                graph.nodes,
                graph.edges,
                {"prop-1": 0.25, 123: 0.5},
            )

    def test_probability_boundaries_accepted(self):
        graph = make_valid_graph()

        for probability in (0.0, 1.0):
            candidate = GraphSnapshot(
                0,
                graph.nodes,
                graph.edges,
                {"prop-1": probability},
            )

            self.assertEqual(
                candidate.propagation_probabilities["prop-1"],
                probability,
            )

    def test_nan_rejected(self):
        graph = make_valid_graph()

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0,
                graph.nodes,
                graph.edges,
                {"prop-1": float("nan")},
            )

    def test_infinity_rejected(self):
        graph = make_valid_graph()

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0,
                graph.nodes,
                graph.edges,
                {"prop-1": float("inf")},
            )

    def test_out_of_range_rejected(self):
        graph = make_valid_graph()

        for probability in (-0.01, 1.01):
            with self.subTest(probability=probability):
                with self.assertRaises(ValueError):
                    GraphSnapshot(
                        0,
                        graph.nodes,
                        graph.edges,
                        {"prop-1": probability},
                    )

    def test_boolean_probability_rejected(self):
        graph = make_valid_graph()

        with self.assertRaises(TypeError):
            GraphSnapshot(
                0,
                graph.nodes,
                graph.edges,
                {"prop-1": True},
            )

    def test_self_loop_rejected_by_default(self):
        agent = NetworkNode(
            "a", NodeType.AGENT, True, {"read"}
        )
        edge = PropagationEdge(
            "p1", "a", "a", "read", "a"
        )

        with self.assertRaises(ValueError):
            GraphSnapshot(
                0, (agent,), (edge,), {"p1": 0.1}
            )

    def test_explicit_self_loop_allowed(self):
        agent = NetworkNode(
            "a", NodeType.AGENT, True, {"read"}
        )
        edge = PropagationEdge(
            "p1", "a", "a", "read", "a"
        )

        graph = GraphSnapshot(
            0,
            (agent,),
            (edge,),
            {"p1": 0.1},
            allow_propagation_self_loops=True,
        )

        self.assertEqual(len(graph.propagation_edges), 1)

    def test_relationship_edge_has_no_probability(self):
        nodes = (
            NetworkNode("a", NodeType.AGENT, True),
            NetworkNode("b", NodeType.TOOL, True),
        )

        edge = RelationshipEdge(
            "access-1", "a", "b", EdgeType.ACCESS
        )

        graph = GraphSnapshot(
            0, nodes, (edge,), {}
        )

        self.assertEqual(graph.propagation_edges, ())

    def test_probability_mapping_copied(self):
        graph = make_valid_graph()
        probabilities = {"prop-1": 0.25}

        candidate = GraphSnapshot(
            0,
            graph.nodes,
            graph.edges,
            probabilities,
        )

        probabilities["prop-1"] = 0.9

        self.assertEqual(
            candidate.propagation_probabilities["prop-1"],
            0.25,
        )

    def test_probability_mapping_immutable(self):
        graph = make_valid_graph()

        with self.assertRaises(TypeError):
            graph.propagation_probabilities["prop-1"] = 0.5

    def test_node_lookup_immutable(self):
        graph = make_valid_graph()

        with self.assertRaises(TypeError):
            graph.node_by_id["new"] = graph.nodes[0]




class TestGraphSequence(unittest.TestCase):

    def make_valid_sequence(self):
        initial = make_valid_graph()

        transition = GraphSnapshot(
            1, initial.nodes, initial.edges, {"prop-1": 0.35}
        )

        terminal = GraphSnapshot(
            2, initial.nodes, initial.edges, None
        )

        return GraphSequence((initial, transition, terminal))

    def test_valid_sequence(self):
        sequence = self.make_valid_sequence()
        self.assertEqual(sequence.horizon, 2)
        self.assertEqual(len(sequence.snapshots), 3)
        self.assertEqual(sequence.initial_snapshot.time_index, 0)
        self.assertEqual(sequence.terminal_snapshot.time_index, 2)
        self.assertEqual(
            tuple(s.time_index for s in sequence.transition_snapshots),
            (0, 1),
        )

    def test_requires_at_least_two_snapshots(self):
        with self.assertRaises(ValueError):
            GraphSequence(())
        with self.assertRaises(ValueError):
            GraphSequence((make_valid_graph(),))

    def test_non_iterable_rejected(self):
        with self.assertRaises(TypeError):
            GraphSequence(None)

    def test_invalid_snapshot_type_rejected(self):
        with self.assertRaises(TypeError):
            GraphSequence((make_valid_graph(), object()))

    def test_nonconsecutive_time_indices_rejected(self):
        initial = make_valid_graph()
        terminal = GraphSnapshot(2, initial.nodes, initial.edges, None)
        with self.assertRaises(ValueError):
            GraphSequence((initial, terminal))

    def test_sequence_must_start_at_zero(self):
        first = GraphSnapshot(2, (), (), None)
        with self.assertRaises(ValueError):
            GraphSequence((first, make_valid_graph()))

    def test_transition_snapshot_requires_probabilities(self):
        initial = make_valid_graph()
        missing = GraphSnapshot(1, initial.nodes, initial.edges, None)
        terminal = GraphSnapshot(2, initial.nodes, initial.edges, None)
        with self.assertRaises(ValueError):
            GraphSequence((initial, missing, terminal))

    def test_terminal_snapshot_rejects_probability_mapping(self):
        initial = make_valid_graph()
        transition = GraphSnapshot(
            1, initial.nodes, initial.edges, {"prop-1": 0.2}
        )
        terminal = GraphSnapshot(
            2, initial.nodes, initial.edges, {"prop-1": 0.3}
        )
        with self.assertRaises(ValueError):
            GraphSequence((initial, transition, terminal))

    def test_terminal_snapshot_can_have_propagation_edges(self):
        terminal = self.make_valid_sequence().terminal_snapshot
        self.assertEqual(len(terminal.propagation_edges), 1)
        self.assertIsNone(terminal.propagation_probabilities)

    def test_empty_mapping_does_not_bypass_validation(self):
        initial = make_valid_graph()
        with self.assertRaises(ValueError):
            GraphSnapshot(2, initial.nodes, initial.edges, {})

    def test_variable_topology_is_allowed(self):
        initial = make_valid_graph()
        changed = GraphSnapshot(1, (), (), {})
        terminal = GraphSnapshot(
            2,
            (
                NetworkNode(
                    "new-agent",
                    NodeType.AGENT,
                    True,
                    {"new-capability"},
                ),
            ),
            (),
            None,
        )
        sequence = GraphSequence((initial, changed, terminal))
        self.assertEqual(sequence.horizon, 2)
        self.assertEqual(
            tuple(n.node_id for n in sequence.terminal_snapshot.nodes),
            ("new-agent",),
        )

    def test_same_node_id_cannot_change_node_type(self):
        from rbco.graphs.types import (
            GraphSequence,
            GraphSnapshot,
            NetworkNode,
            NodeType,
        )

        initial_node = NetworkNode(
            "stable-node",
            NodeType.AGENT,
            True,
            frozenset({"execute"}),
        )

        changed_node = NetworkNode(
            "stable-node",
            NodeType.TOOL,
            True,
            frozenset(),
        )

        initial = GraphSnapshot(
            0, (initial_node,), (), {}
        )
        terminal = GraphSnapshot(
            1, (changed_node,), (), None
        )

        with self.assertRaisesRegex(ValueError, "identity metadata"):
            GraphSequence((initial, terminal))

    def test_same_node_id_cannot_change_compromise_eligibility(self):
        from rbco.graphs.types import (
            GraphSequence,
            GraphSnapshot,
            NetworkNode,
            NodeType,
        )

        initial_node = NetworkNode(
            "stable-node",
            NodeType.AGENT,
            True,
            frozenset({"execute"}),
        )

        changed_node = NetworkNode(
            "stable-node",
            NodeType.AGENT,
            False,
            frozenset({"execute"}),
        )

        initial = GraphSnapshot(
            0, (initial_node,), (), {}
        )
        terminal = GraphSnapshot(
            1, (changed_node,), (), None
        )

        with self.assertRaisesRegex(ValueError, "identity metadata"):
            GraphSequence((initial, terminal))

    def test_identity_metadata_is_checked_after_disappearance(self):
        from rbco.graphs.types import (
            GraphSequence,
            GraphSnapshot,
            NetworkNode,
            NodeType,
        )

        original = NetworkNode(
            "stable-node",
            NodeType.AGENT,
            True,
            frozenset({"execute"}),
        )

        changed = NetworkNode(
            "stable-node",
            NodeType.AGENT,
            False,
            frozenset({"execute"}),
        )

        first = GraphSnapshot(0, (original,), (), {})
        absent = GraphSnapshot(1, (), (), {})
        reappeared = GraphSnapshot(2, (changed,), (), None)

        with self.assertRaisesRegex(ValueError, "identity metadata"):
            GraphSequence((first, absent, reappeared))

    def test_disappearance_and_reappearance_with_same_metadata_is_allowed(self):
        from rbco.graphs.types import (
            GraphSequence,
            GraphSnapshot,
            NetworkNode,
            NodeType,
        )

        original = NetworkNode(
            "stable-node",
            NodeType.AGENT,
            True,
            frozenset({"execute"}),
        )

        first = GraphSnapshot(0, (original,), (), {})
        absent = GraphSnapshot(1, (), (), {})
        reappeared = GraphSnapshot(2, (original,), (), None)

        sequence = GraphSequence((first, absent, reappeared))

        self.assertEqual(sequence.horizon, 2)
        self.assertEqual(
            sequence.snapshots[0].nodes[0].node_id,
            sequence.snapshots[2].nodes[0].node_id,
        )

    def test_distinct_new_identity_can_replace_disappeared_node(self):
        from rbco.graphs.types import (
            GraphSequence,
            GraphSnapshot,
            NetworkNode,
            NodeType,
        )

        original = NetworkNode(
            "old-node",
            NodeType.AGENT,
            True,
            frozenset({"execute"}),
        )

        replacement = NetworkNode(
            "new-node",
            NodeType.TOOL,
            True,
            frozenset(),
        )

        first = GraphSnapshot(0, (original,), (), {})
        terminal = GraphSnapshot(1, (replacement,), (), None)

        sequence = GraphSequence((first, terminal))

        self.assertEqual(
            tuple(node.node_id for node in sequence.terminal_snapshot.nodes),
            ("new-node",),
        )

    def test_snapshot_collection_is_frozen(self):
        initial = make_valid_graph()
        transition = GraphSnapshot(
            1, initial.nodes, initial.edges, {"prop-1": 0.2}
        )
        terminal = GraphSnapshot(2, initial.nodes, initial.edges, None)
        source = [initial, transition, terminal]
        sequence = GraphSequence(source)
        source.clear()
        self.assertEqual(len(sequence.snapshots), 3)

    def test_sequence_is_immutable(self):
        sequence = self.make_valid_sequence()
        with self.assertRaises(AttributeError):
            sequence.snapshots = ()

    def test_transition_snapshots_are_tuple(self):
        sequence = self.make_valid_sequence()
        self.assertIsInstance(sequence.transition_snapshots, tuple)


if __name__ == "__main__":
    unittest.main(verbosity=2)