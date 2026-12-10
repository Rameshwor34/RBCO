"""The ring-lattice and block families keep their stated structure."""

from __future__ import annotations

import unittest

from rbco.scenarios import (
    SCENARIO_FAMILIES,
    build_scenario,
    default_scenarios,
    stochastic_block_scenario,
    watts_strogatz_scenario,
)


def undirected_pairs(scenario) -> set[frozenset[str]]:
    snapshot = scenario.graph.transition_snapshots[0]
    return {
        frozenset((edge.source_id, edge.target_id))
        for edge in snapshot.propagation_edges
    }


class TestRegistration(unittest.TestCase):
    def test_both_families_are_registered(self):
        self.assertIn("watts-strogatz", SCENARIO_FAMILIES)
        self.assertIn("stochastic-block", SCENARIO_FAMILIES)

        self.assertEqual(
            [scenario.family for scenario in default_scenarios()],
            list(SCENARIO_FAMILIES),
        )

    def test_both_families_are_repeatable(self):
        for family in ("watts-strogatz", "stochastic-block"):
            with self.subTest(family=family):
                self.assertEqual(
                    build_scenario(family, seed=5),
                    build_scenario(family, seed=5),
                )


class TestWattsStrogatz(unittest.TestCase):
    def test_zero_rewiring_keeps_the_ring(self):
        scenario = watts_strogatz_scenario(
            nodes=4,
            neighbours=2,
            rewire_percent=0,
            seed=0,
        )
        expected = {
            frozenset((f"agent-{index}", f"agent-{(index + 1) % 4}"))
            for index in range(4)
        }

        self.assertEqual(undirected_pairs(scenario), expected)
        self.assertEqual(scenario.coordinate_count, 2 * 4 + 4)

    def test_rewiring_keeps_the_edge_count_and_the_agents(self):
        base = watts_strogatz_scenario(
            nodes=5,
            neighbours=2,
            rewire_percent=0,
            seed=0,
        )
        rewired = watts_strogatz_scenario(
            nodes=5,
            neighbours=2,
            rewire_percent=100,
            seed=2,
        )

        self.assertEqual(
            len(undirected_pairs(base)),
            len(undirected_pairs(rewired)),
        )
        self.assertNotEqual(undirected_pairs(base), undirected_pairs(rewired))
        self.assertNotIn(frozenset(), undirected_pairs(rewired))
        self.assertEqual(
            {node for pair in undirected_pairs(rewired) for node in pair},
            {f"agent-{index}" for index in range(5)},
        )

    def test_an_odd_neighbour_count_is_rejected(self):
        with self.assertRaises(ValueError):
            watts_strogatz_scenario(nodes=4, neighbours=3, seed=0)

    def test_neighbours_cannot_reach_every_node(self):
        with self.assertRaises(ValueError):
            watts_strogatz_scenario(nodes=4, neighbours=4, seed=0)


class TestStochasticBlock(unittest.TestCase):
    def test_one_block_is_complete(self):
        scenario = stochastic_block_scenario(
            nodes=3,
            groups=1,
            within_percent=100,
            across_percent=0,
            seed=0,
        )
        expected = {
            frozenset((f"agent-{source}", f"agent-{target}"))
            for source in range(3)
            for target in range(source + 1, 3)
        }

        self.assertEqual(undirected_pairs(scenario), expected)
        self.assertEqual(scenario.coordinate_count, 2 * 3 + 3)

    def test_zero_probability_leaves_only_the_vault_edges(self):
        scenario = stochastic_block_scenario(
            nodes=4,
            groups=2,
            within_percent=0,
            across_percent=0,
            seed=0,
        )

        self.assertEqual(undirected_pairs(scenario), set())
        self.assertEqual(scenario.coordinate_count, 4)

    def test_more_groups_than_nodes_is_rejected(self):
        with self.assertRaises(ValueError):
            stochastic_block_scenario(nodes=2, groups=3, seed=0)


if __name__ == "__main__":
    unittest.main()
