"""Centrality matches hand-computed values on small fixtures."""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.graphs.centrality import (
    betweenness_centrality,
    centrality_rows,
    degree_centrality,
    normalized_degree,
    pagerank,
)
from rbco.graphs.types import (
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)


def agent(node_id: str) -> NetworkNode:
    return NetworkNode(
        node_id,
        NodeType.AGENT,
        True,
        frozenset({"invoke"}),
    )


def snapshot(node_ids, pairs) -> GraphSnapshot:
    edges = tuple(
        PropagationEdge(
            f"e-{source}-{target}",
            source,
            target,
            "invoke",
            source,
        )
        for source, target in pairs
    )
    return GraphSnapshot(0, tuple(agent(name) for name in node_ids), edges)


def path() -> GraphSnapshot:
    return snapshot(("a", "b", "c"), (("a", "b"), ("b", "c")))


def triangle() -> GraphSnapshot:
    return snapshot(
        ("a", "b", "c"),
        (("a", "b"), ("b", "c"), ("c", "a")),
    )


class TestDegree(unittest.TestCase):
    def test_a_path_has_one_end_and_one_middle(self):
        self.assertEqual(
            degree_centrality(path()),
            {"a": 1, "b": 2, "c": 1},
        )

    def test_normalized_degree_uses_the_largest_possible_value(self):
        self.assertEqual(
            normalized_degree(path()),
            {"a": Fraction(1, 2), "b": Fraction(1), "c": Fraction(1, 2)},
        )

    def test_a_triangle_is_complete(self):
        self.assertEqual(
            normalized_degree(triangle()),
            {"a": Fraction(1), "b": Fraction(1), "c": Fraction(1)},
        )


class TestBetweenness(unittest.TestCase):
    def test_only_the_middle_of_a_path_lies_between_two_nodes(self):
        self.assertEqual(
            betweenness_centrality(path()),
            {"a": Fraction(0), "b": Fraction(1), "c": Fraction(0)},
        )

    def test_a_triangle_has_no_intermediate_node(self):
        self.assertEqual(
            betweenness_centrality(triangle()),
            {"a": Fraction(0), "b": Fraction(0), "c": Fraction(0)},
        )

    def test_a_two_node_graph_reports_zero(self):
        graph = snapshot(("a", "b"), (("a", "b"),))

        self.assertEqual(
            betweenness_centrality(graph),
            {"a": Fraction(0), "b": Fraction(0)},
        )


class TestPageRank(unittest.TestCase):
    def test_ranks_sum_to_one(self):
        ranks = pagerank(path())

        self.assertAlmostEqual(sum(ranks.values()), 1.0, places=12)

    def test_the_sink_of_a_directed_path_is_the_most_important(self):
        # PageRank keeps edge direction: a -> b -> c, so c holds the mass.
        ranks = pagerank(path())

        self.assertGreater(ranks["c"], ranks["b"])
        self.assertGreater(ranks["b"], ranks["a"])

    def test_the_same_snapshot_gives_the_same_ranks(self):
        self.assertEqual(pagerank(path()), pagerank(path()))

    def test_damping_outside_the_open_interval_is_rejected(self):
        with self.assertRaises(ValueError):
            pagerank(path(), damping=1.0)


class TestRows(unittest.TestCase):
    def test_rows_are_ordered_by_node_identifier(self):
        rows = centrality_rows(triangle())

        self.assertEqual([row.node_id for row in rows], ["a", "b", "c"])
        self.assertEqual(rows[0].degree, 2)
        self.assertEqual(
            rows[0].as_dict()["degree_normalized"],
            [1, 1],
        )

    def test_a_snapshot_without_nodes_is_rejected(self):
        empty = GraphSnapshot(0, (), ())

        with self.assertRaises(ValueError):
            degree_centrality(empty)

    def test_a_plain_object_is_rejected(self):
        with self.assertRaises(TypeError):
            degree_centrality(object())


if __name__ == "__main__":
    unittest.main()
