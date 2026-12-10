"""The random graph families are seeded, symmetric and within the limit."""

from __future__ import annotations

import unittest

from rbco.scenarios import (
    SCENARIO_FAMILIES,
    barabasi_albert_scenario,
    build_scenario,
    default_scenarios,
    erdos_renyi_scenario,
)


def directed_pairs(scenario) -> set[tuple[str, str]]:
    """Return the directed propagation pairs of the base topology step."""

    snapshot = scenario.graph.transition_snapshots[0]
    return {
        (edge.source_id, edge.target_id)
        for edge in snapshot.propagation_edges
    }


class TestRequestAndDeterminism(unittest.TestCase):
    def test_both_families_are_registered(self):
        self.assertIn("erdos-renyi", SCENARIO_FAMILIES)
        self.assertIn("barabasi-albert", SCENARIO_FAMILIES)

        self.assertEqual(
            [scenario.family for scenario in default_scenarios()],
            list(SCENARIO_FAMILIES),
        )

    def test_the_same_seed_gives_an_equal_scenario(self):
        for family in ("erdos-renyi", "barabasi-albert"):
            with self.subTest(family=family):
                self.assertEqual(
                    build_scenario(family, seed=7),
                    build_scenario(family, seed=7),
                )

    def test_build_scenario_forwards_the_parameters(self):
        scenario = build_scenario(
            "erdos-renyi",
            seed=2,
            nodes=4,
            probability_percent=100,
        )

        self.assertEqual(scenario.parameters["nodes"], 4)
        self.assertEqual(scenario.parameters["probability_percent"], 100)

    def test_an_unknown_parameter_is_rejected(self):
        with self.assertRaises(TypeError):
            build_scenario("erdos-renyi", seed=0, width=2)


class TestErdosRenyi(unittest.TestCase):
    def test_zero_probability_leaves_only_the_vault_edges(self):
        scenario = erdos_renyi_scenario(nodes=3, probability_percent=0, seed=0)

        self.assertEqual(directed_pairs(scenario), set())
        self.assertEqual(scenario.coordinate_count, 3)
        self.assertEqual(
            {edge.target_id for edge in
             scenario.graph.transition_snapshots[1].propagation_edges},
            {"vault"},
        )

    def test_full_probability_is_complete_in_both_directions(self):
        scenario = erdos_renyi_scenario(
            nodes=3,
            probability_percent=100,
            seed=0,
        )
        expected = {
            (f"agent-{source}", f"agent-{target}")
            for source in range(3)
            for target in range(3)
            if source != target
        }

        self.assertEqual(directed_pairs(scenario), expected)
        self.assertEqual(scenario.coordinate_count, 3 * 2 + 3)

    def test_a_percentage_outside_the_range_is_rejected(self):
        with self.assertRaises(ValueError):
            erdos_renyi_scenario(nodes=3, probability_percent=101, seed=0)

    def test_a_graph_over_the_coordinate_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            erdos_renyi_scenario(
                nodes=6,
                probability_percent=100,
                seed=0,
            )


class TestBarabasiAlbert(unittest.TestCase):
    def test_one_attachment_edge_per_new_agent(self):
        scenario = barabasi_albert_scenario(nodes=4, seed=0)
        pairs = directed_pairs(scenario)

        self.assertEqual(len(pairs), 2 * (4 - 1))

        for source, target in pairs:
            self.assertIn(("agent-0", "agent-1"), pairs)
            self.assertNotEqual(source, target)
            self.assertIn((target, source), pairs)

    def test_the_walk_keeps_a_seeded_order(self):
        first = barabasi_albert_scenario(nodes=5, seed=3)
        second = barabasi_albert_scenario(nodes=5, seed=3)
        other = barabasi_albert_scenario(nodes=5, seed=4)

        self.assertEqual(directed_pairs(first), directed_pairs(second))
        self.assertNotEqual(directed_pairs(first), directed_pairs(other))

    def test_too_few_nodes_are_rejected(self):
        with self.assertRaises(ValueError):
            barabasi_albert_scenario(nodes=2, seed=0)


if __name__ == "__main__":
    unittest.main()
