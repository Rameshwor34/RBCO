"""The attacker layer picks a foothold set and certifies its own bound."""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.attackers import (
    ATTACKER_MODES,
    STRATEGIES,
    apply_attacker,
    centrality_footholds,
    choose_footholds,
    eligible_footholds,
    random_footholds,
    worst_case_footholds,
)
from rbco.experiments import Cell, GridConfig
from rbco.scenarios import chain_scenario, fanout_scenario


class TestEligibleSet(unittest.TestCase):
    def test_the_protected_resource_is_not_a_foothold(self):
        scenario = fanout_scenario(width=2, seed=0)
        eligible = eligible_footholds(scenario)

        self.assertNotIn("vault", eligible)
        self.assertIn("agent-0", eligible)
        self.assertEqual(list(eligible), sorted(eligible))

    def test_a_plain_object_is_rejected(self):
        with self.assertRaises(TypeError):
            eligible_footholds(object())


class TestRandom(unittest.TestCase):
    def test_the_same_seed_draws_the_same_set(self):
        scenario = fanout_scenario(width=2, seed=0)

        first = random_footholds(scenario, 2, seed=4)
        second = random_footholds(scenario, 2, seed=4)

        self.assertEqual(first.node_ids, second.node_ids)
        self.assertEqual(first.risk, second.risk)

    def test_the_size_is_respected(self):
        scenario = fanout_scenario(width=2, seed=0)

        for size in (1, 2):
            with self.subTest(size=size):
                choice = random_footholds(scenario, size, seed=0)
                self.assertEqual(len(choice.node_ids), size)

    def test_a_size_above_the_eligible_count_is_rejected(self):
        scenario = fanout_scenario(width=2, seed=0)

        with self.assertRaises(ValueError):
            random_footholds(scenario, 99)


class TestCentrality(unittest.TestCase):
    def test_the_star_centre_is_chosen_first(self):
        scenario = fanout_scenario(width=2, seed=0)
        choice = centrality_footholds(scenario, 1)

        self.assertEqual(choice.node_ids, ("agent-0",))
        self.assertGreaterEqual(choice.risk, Fraction(0))

    def test_the_choice_is_repeatable(self):
        scenario = fanout_scenario(width=2, seed=0)

        self.assertEqual(
            centrality_footholds(scenario, 2),
            centrality_footholds(scenario, 2),
        )


class TestWorstCase(unittest.TestCase):
    def test_the_worst_case_is_not_below_the_central_choice(self):
        scenario = fanout_scenario(width=2, seed=0)

        central = centrality_footholds(scenario, 1)
        worst = worst_case_footholds(scenario, 1)

        self.assertGreaterEqual(worst.risk, central.risk)

    def test_every_subset_is_counted(self):
        scenario = fanout_scenario(width=2, seed=0)
        eligible = len(eligible_footholds(scenario))
        choice = worst_case_footholds(scenario, 1)

        self.assertEqual(choice.candidates_checked, eligible)

    def test_too_many_subsets_is_an_error(self):
        scenario = fanout_scenario(width=2, seed=0)

        with self.assertRaises(ValueError):
            worst_case_footholds(scenario, 2, subset_limit=1)


class TestDispatch(unittest.TestCase):
    def test_every_strategy_is_reachable(self):
        scenario = fanout_scenario(width=2, seed=0)

        for strategy in STRATEGIES:
            with self.subTest(strategy=strategy):
                choice = choose_footholds(scenario, strategy, 1)
                self.assertEqual(choice.strategy, strategy)
                self.assertEqual(choice.node_ids, tuple(sorted(choice.node_ids)))

    def test_an_unknown_strategy_is_rejected(self):
        with self.assertRaises(ValueError):
            choose_footholds(fanout_scenario(width=2), "teleport", 1)

    def test_the_choice_is_json_ready(self):
        choice = choose_footholds(fanout_scenario(width=2), "random", 1)
        record = choice.as_dict()

        self.assertEqual(record["strategy"], "random")
        self.assertEqual(len(record["risk"]), 2)
        self.assertEqual(len(record["node_ids"]), 1)


class TestApplyAttacker(unittest.TestCase):
    def test_none_keeps_the_set_the_generator_declared(self):
        scenario = chain_scenario(length=4, seed=0)

        applied, choice = apply_attacker(scenario, "none")

        self.assertIs(applied, scenario)
        self.assertIsNone(choice)
        self.assertEqual(applied.initial_compromised_node_ids, {"agent-0"})

    def test_a_strategy_becomes_the_initial_compromised_set(self):
        scenario = chain_scenario(length=4, seed=0)

        applied, choice = apply_attacker(scenario, "centrality", 1)

        self.assertIsNotNone(choice)
        self.assertEqual(
            applied.initial_compromised_node_ids,
            frozenset(choice.node_ids),
        )
        self.assertNotEqual(
            applied.initial_compromised_node_ids,
            scenario.initial_compromised_node_ids,
        )
        self.assertEqual(applied.family, scenario.family)
        self.assertEqual(applied.graph, scenario.graph)

    def test_an_unknown_mode_is_rejected(self):
        scenario = chain_scenario(length=4, seed=0)

        with self.assertRaises(ValueError):
            apply_attacker(scenario, "teleport")


class TestRunnableConfiguration(unittest.TestCase):
    def test_a_cell_carries_the_attacker_into_its_request(self):
        plain = Cell("chain", 0, {"length": 4})
        chosen = Cell("chain", 0, {"length": 4}, "centrality", 1, 0)

        self.assertNotIn("attacker", plain.request())
        self.assertEqual(chosen.request()["attacker"], "centrality")
        self.assertNotEqual(plain.fingerprint, chosen.fingerprint)
        self.assertEqual(
            chosen.build().initial_compromised_node_ids,
            frozenset({"agent-1"}),
        )

    def test_the_grid_rejects_a_bad_selection(self):
        with self.assertRaises(ValueError):
            GridConfig(families=("chain",), seeds=(0,), attacker="teleport")

        with self.assertRaises(ValueError):
            GridConfig(families=("chain",), seeds=(0,), attacker="random", attacker_size=0)

        with self.assertRaises(TypeError):
            GridConfig(families=("chain",), seeds=(0,), attacker="random", attacker_seed=True)

    def test_the_default_grid_config_has_no_attacker_keys(self):
        grid = GridConfig(families=("chain",), seeds=(0,))

        self.assertNotIn("attacker", grid.as_dict())
        self.assertEqual(ATTACKER_MODES[0], "none")


if __name__ == "__main__":
    unittest.main()
