"""EB-40: the walk union bound is valid, and the tests show where it is loose.

Every fixture here is small enough for the exact rational engine, so the
bound is compared against the certified robust risk and against the exact
risk at the all-upper probability tensor on the same inputs.
"""

from __future__ import annotations

from fractions import Fraction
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
from rbco.risk import (
    build_robust_risk_polynomial,
    maximize_robust_risk,
    walk_union_bound,
)
from rbco.scenarios import (
    chain_scenario,
    fanout_scenario,
    layered_scenario,
)
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)


def single_edge(probability: float, upper: float = None):
    """One granted attempt from the initial foothold to the vault."""

    if upper is None:
        upper = probability

    edge = PropagationEdge("e0", "source", "vault", "invoke", "owner")
    graph = GraphSequence(
        (
            GraphSnapshot(
                0,
                (OWNER, SOURCE, VAULT),
                (edge,),
                {"e0": probability},
            ),
            GraphSnapshot(1, (OWNER, SOURCE, VAULT), (), None),
        )
    )
    schedule = CapabilityAllocationSchedule(
        (CapabilityAllocation({("owner", "invoke")}),)
    )
    coordinate = EdgeTimeCoordinate("e0", 0)
    uncertainty = BudgetedProbabilityUncertaintySet(
        {coordinate: probability},
        {coordinate: upper},
        0.0,
    )
    return graph, schedule, uncertainty


def parallel_edges(upper: float = 0.9):
    """Three independent one-edge walks into the vault in one transition."""

    edges = tuple(
        PropagationEdge(f"e{index}", "source", "vault", "invoke", "owner")
        for index in range(3)
    )
    graph = GraphSequence(
        (
            GraphSnapshot(
                0,
                (OWNER, SOURCE, VAULT),
                edges,
                {edge.edge_id: upper for edge in edges},
            ),
            GraphSnapshot(1, (OWNER, SOURCE, VAULT), (), None),
        )
    )
    schedule = CapabilityAllocationSchedule(
        (CapabilityAllocation({("owner", "invoke")}),)
    )
    uncertainty = BudgetedProbabilityUncertaintySet(
        {
            EdgeTimeCoordinate(edge.edge_id, 0): upper
            for edge in edges
        },
        {
            EdgeTimeCoordinate(edge.edge_id, 0): upper
            for edge in edges
        },
        0.0,
    )
    return graph, schedule, uncertainty


def exact_values(graph, schedule, protected, initial, uncertainty):
    """Return nominal risk, all-upper risk and the certified maximum."""

    polynomial = build_robust_risk_polynomial(
        graph,
        schedule,
        protected,
        uncertainty,
        initial,
    )
    coordinates = polynomial.coordinates
    nominal = polynomial.evaluate_probabilities(
        {coordinate: uncertainty.nominal_probabilities[coordinate]
         for coordinate in coordinates}
    )
    at_upper = polynomial.evaluate_probabilities(
        {coordinate: uncertainty.upper_probabilities[coordinate]
         for coordinate in coordinates}
    )
    certificate = maximize_robust_risk(polynomial, Fraction(1, 64))
    return polynomial, nominal, at_upper, certificate


class TestSingleWalk(unittest.TestCase):
    def test_one_walk_gives_exactly_its_probability(self):
        graph, schedule, uncertainty = single_edge(0.25)

        result = walk_union_bound(
            graph,
            schedule,
            {"vault"},
            {"source"},
            uncertainty,
        )

        self.assertEqual(result.walk_count, 1)
        self.assertEqual(result.total, Fraction(1, 4))
        self.assertEqual(result.bound, Fraction(1, 4))
        self.assertFalse(result.initial_hit)

        _, nominal, _, certificate = exact_values(
            graph, schedule, {"vault"}, {"source"}, uncertainty
        )
        self.assertEqual(nominal, Fraction(1, 4))
        self.assertEqual(result.bound, nominal)
        self.assertEqual(certificate.lower_bound, Fraction(1, 4))

    def test_an_initial_hit_makes_the_bound_one(self):
        graph, schedule, uncertainty = single_edge(0.25)

        result = walk_union_bound(
            graph,
            schedule,
            {"vault"},
            {"source", "vault"},
            uncertainty,
        )

        self.assertTrue(result.initial_hit)
        self.assertEqual(result.walk_count, 0)
        self.assertEqual(result.bound, Fraction(1))

    def test_a_revoked_grant_removes_the_walk(self):
        graph, schedule, uncertainty = single_edge(0.25)
        revoked = CapabilityAllocationSchedule((CapabilityAllocation(set()),))

        result = walk_union_bound(
            graph,
            revoked,
            {"vault"},
            {"source"},
            uncertainty,
        )

        self.assertEqual(result.walk_count, 0)
        self.assertEqual(result.bound, Fraction(0))

    def test_a_cycle_terminates_and_never_reuses_a_transition(self):
        agent = NetworkNode("a", NodeType.AGENT, True, frozenset({"invoke"}))
        tool = NetworkNode("b", NodeType.TOOL, True)
        edges = (
            (
                PropagationEdge("e0", "a", "b", "invoke", "a"),
                PropagationEdge("e1", "b", "a", "invoke", "a"),
            ),
            (PropagationEdge("e2", "a", "b", "invoke", "a"),),
            (PropagationEdge("e3", "b", "a", "invoke", "a"),),
            (PropagationEdge("e4", "a", "vault", "invoke", "a"),),
        )
        snapshots = tuple(
            GraphSnapshot(
                index,
                (agent, tool, VAULT),
                items,
                {edge.edge_id: 0.5 for edge in items},
            )
            for index, items in enumerate(edges)
        ) + (GraphSnapshot(4, (agent, tool, VAULT), (), None),)
        graph = GraphSequence(snapshots)
        schedule = CapabilityAllocationSchedule(
            tuple(
                CapabilityAllocation({("a", "invoke")}) for _ in range(4)
            )
        )
        uncertainty = BudgetedProbabilityUncertaintySet(
            {
                EdgeTimeCoordinate(edge.edge_id, index): 0.5
                for index, items in enumerate(edges)
                for edge in items
            },
            {
                EdgeTimeCoordinate(edge.edge_id, index): 0.5
                for index, items in enumerate(edges)
                for edge in items
            },
            0.0,
        )

        result = walk_union_bound(
            graph,
            schedule,
            {"vault"},
            {"a"},
            uncertainty,
            walk_limit=64,
        )

        self.assertGreater(result.walk_count, 0)

        for walk in result.walks:
            self.assertEqual(
                list(walk.time_indices),
                sorted(set(walk.time_indices)),
            )
            self.assertEqual(walk.node_ids[0], "a")
            self.assertEqual(walk.node_ids[-1], "vault")

        _, nominal, at_upper, certificate = exact_values(
            graph, schedule, {"vault"}, {"a"}, uncertainty
        )
        self.assertGreaterEqual(result.bound, nominal)
        self.assertGreaterEqual(result.bound, at_upper)
        self.assertGreaterEqual(result.bound, certificate.lower_bound)


class TestClamp(unittest.TestCase):
    def test_parallel_walks_are_summed_and_clamped(self):
        graph, schedule, uncertainty = parallel_edges(0.9)

        result = walk_union_bound(
            graph,
            schedule,
            {"vault"},
            {"source"},
            uncertainty,
        )

        # The upper probabilities are stored as floats, so the exact
        # arithmetic uses their exact binary values.
        p = Fraction(0.9)

        self.assertEqual(result.walk_count, 3)
        self.assertEqual(result.total, 3 * p)
        self.assertGreater(result.total, 1)
        self.assertEqual(result.bound, Fraction(1))

        _, nominal, at_upper, _ = exact_values(
            graph, schedule, {"vault"}, {"source"}, uncertainty
        )
        self.assertEqual(nominal, 1 - (1 - p) ** 3)
        self.assertEqual(at_upper, nominal)
        self.assertGreaterEqual(result.bound, at_upper)


class TestSmallFixtures(unittest.TestCase):
    """The bound must dominate exact risk on every small family fixture."""

    FAMILIES = (
        ("chain", lambda: chain_scenario(length=2)),
        ("chain", lambda: chain_scenario(length=3)),
        ("fanout", lambda: fanout_scenario(width=1)),
        ("fanout", lambda: fanout_scenario(width=2)),
        ("layered", lambda: layered_scenario(width=1, layers=2)),
    )

    def test_bound_is_at_least_the_exact_risk(self):
        for label, build in self.FAMILIES:
            with self.subTest(family=label):
                scenario = build()

                self.assertLessEqual(
                    scenario.coordinate_count,
                    8,
                    "the fixture must fit the exact optimizer",
                )

                result = walk_union_bound(
                    scenario.graph,
                    scenario.schedule,
                    scenario.protected_node_ids,
                    scenario.initial_compromised_node_ids,
                    scenario.uncertainty,
                )
                _, nominal, at_upper, certificate = exact_values(
                    scenario.graph,
                    scenario.schedule,
                    scenario.protected_node_ids,
                    scenario.initial_compromised_node_ids,
                    scenario.uncertainty,
                )

                self.assertGreaterEqual(result.bound, nominal)
                self.assertGreaterEqual(result.bound, at_upper)
                self.assertGreaterEqual(
                    result.bound,
                    certificate.lower_bound,
                )
                self.assertLessEqual(result.bound, 1)


class TestLimits(unittest.TestCase):
    def test_a_walk_set_above_the_limit_raises(self):
        scenario = fanout_scenario(width=2)

        with self.assertRaises(ValueError) as caught:
            walk_union_bound(
                scenario.graph,
                scenario.schedule,
                scenario.protected_node_ids,
                scenario.initial_compromised_node_ids,
                scenario.uncertainty,
                walk_limit=1,
            )

        self.assertIn("walk_limit", str(caught.exception))

    def test_a_bad_limit_is_rejected(self):
        graph, schedule, uncertainty = single_edge(0.5)

        with self.assertRaises(ValueError):
            walk_union_bound(
                graph, schedule, {"vault"}, {"source"}, uncertainty,
                walk_limit=0,
            )

        with self.assertRaises(TypeError):
            walk_union_bound(
                graph, schedule, {"vault"}, {"source"}, uncertainty,
                walk_limit=True,
            )

    def test_the_result_is_json_ready(self):
        scenario = chain_scenario(length=2)
        result = walk_union_bound(
            scenario.graph,
            scenario.schedule,
            scenario.protected_node_ids,
            scenario.initial_compromised_node_ids,
            scenario.uncertainty,
        )

        record = result.as_dict()
        self.assertEqual(record["walk_count"], len(result.walks))
        self.assertEqual(len(record["bound"]), 2)
        self.assertFalse(record["initial_hit"])


if __name__ == "__main__":
    unittest.main()
