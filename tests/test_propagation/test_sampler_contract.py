"""Contract tests for Bernoulli attempt sampling.

RBCO-091 pins the reproducibility contract that the seed-replay tests rely
on but do not state: the sampler consumes exactly one draw per propagation
edge in edge-identifier order, so the outcomes depend on the identifiers and
the seed, not on the declaration order. It also pins the read-only result
and the endpoint behaviour.
"""

import random
import unittest

from rbco.propagation.engine import sample_attempt_outcomes
from rbco.graphs.types import (
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)


def node(node_id: str) -> NetworkNode:
    return NetworkNode(
        node_id,
        NodeType.AGENT,
        True,
        frozenset({"invoke"}),
    )


OWNER = node("owner")


def edge(edge_id: str, target: str) -> PropagationEdge:
    return PropagationEdge(edge_id, "source", target, "invoke", "owner")


NODES = (OWNER, node("source"), node("target-a"), node("target-b"))


def snapshot(edges, probabilities) -> GraphSnapshot:
    return GraphSnapshot(0, NODES, tuple(edges), probabilities)


def reference_outcomes(edges, probabilities, seed: int) -> dict[str, bool]:
    """Recompute the documented rule: one draw per edge, edge-id order."""

    rng = random.Random(seed)
    outcomes = {}

    for item in sorted(edges, key=lambda entry: entry.edge_id):
        outcomes[item.edge_id] = rng.random() < probabilities[item.edge_id]

    return outcomes


class TestSamplerContract(unittest.TestCase):
    def setUp(self) -> None:
        self.first = edge("edge-a", "target-a")
        self.second = edge("edge-b", "target-b")
        self.probabilities = {"edge-a": 0.5, "edge-b": 0.25}

    def test_sampled_outcomes_are_read_only(self):
        graph = snapshot((self.first, self.second), self.probabilities)

        outcomes = random_sample(graph, 11)

        with self.assertRaises(TypeError):
            outcomes["edge-a"] = True

    def test_draw_sequence_matches_one_draw_per_edge_in_identifier_order(self):
        graph = snapshot((self.first, self.second), self.probabilities)

        for seed in (0, 1, 7, 12345, 2**40):
            with self.subTest(seed=seed):
                self.assertEqual(
                    dict(random_sample(graph, seed)),
                    reference_outcomes(
                        (self.first, self.second),
                        self.probabilities,
                        seed,
                    ),
                )

    def test_outcomes_do_not_depend_on_edge_declaration_order(self):
        forward = snapshot((self.first, self.second), self.probabilities)
        reversed_order = snapshot((self.second, self.first), self.probabilities)

        for seed in (0, 3, 99):
            with self.subTest(seed=seed):
                self.assertEqual(
                    dict(random_sample(forward, seed)),
                    dict(random_sample(reversed_order, seed)),
                )

    def test_endpoint_probabilities_never_flip(self):
        graph = snapshot(
            (self.first, self.second),
            {"edge-a": 0.0, "edge-b": 1.0},
        )

        for seed in range(200):
            outcomes = random_sample(graph, seed)

            self.assertFalse(outcomes["edge-a"])
            self.assertTrue(outcomes["edge-b"])

    def test_missing_probabilities_are_rejected(self):
        graph = GraphSnapshot(0, NODES, (self.first,), None)

        with self.assertRaises(ValueError):
            random_sample(graph, 5)


def random_sample(graph, seed: int):
    return sample_attempt_outcomes(graph, random.Random(seed))


if __name__ == "__main__":
    unittest.main()
