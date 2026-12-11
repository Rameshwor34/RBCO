"""The scenario data model and its routes.

A viewer needs every edge endpoint to name a node it was given, every
transition to carry a probability per attempt and a grant list, and the
whole payload to survive a JSON round trip. Those are the checks here.
"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from rbco.command_center import RunStore, handle, scenario_payload
from rbco.scenarios import SCENARIO_FAMILIES, build_scenario, chain_scenario


class TestPayload(unittest.TestCase):

    def setUp(self):
        self.scenario = chain_scenario(length=3, seed=2)
        self.payload = scenario_payload(self.scenario)

    def test_the_whole_payload_is_json(self):
        encoded = json.dumps(self.payload)
        self.assertIn("transitions", encoded)

    def test_top_level_counts_match_the_scenario(self):
        self.assertEqual(self.payload["family"], "chain")
        self.assertEqual(self.payload["seed"], 2)
        self.assertEqual(self.payload["horizon"], 3)
        self.assertEqual(self.payload["coordinate_count"], 3)
        self.assertEqual(self.payload["gamma_u"], [1, 1])
        self.assertEqual(self.payload["protected_node_ids"], ["vault"])
        self.assertEqual(
            self.payload["initial_compromised_node_ids"],
            ["agent-0"],
        )

    def test_nodes_carry_type_eligibility_and_capabilities(self):
        nodes = {node["node_id"]: node for node in self.payload["nodes"]}

        self.assertEqual(len(nodes), 4)
        self.assertEqual(nodes["agent-0"]["node_type"], "agent")
        self.assertEqual(nodes["agent-0"]["capabilities"], ["invoke"])
        self.assertTrue(nodes["agent-0"]["compromise_eligible"])
        self.assertEqual(nodes["vault"]["node_type"], "protected_resource")

    def test_every_edge_endpoint_is_a_declared_node(self):
        node_ids = {node["node_id"] for node in self.payload["nodes"]}

        for transition in self.payload["transitions"]:
            for edge in transition["edges"]:
                self.assertIn(edge["source_id"], node_ids)
                self.assertIn(edge["target_id"], node_ids)
                self.assertIn(edge["capability_owner_id"], node_ids)
                self.assertGreaterEqual(edge["probability"], 0.0)
                self.assertLessEqual(edge["probability"], 1.0)

    def test_transitions_carry_their_grants(self):
        first = self.payload["transitions"][0]

        self.assertEqual(first["time_index"], 0)
        self.assertEqual(first["grants"], [["agent-0", "invoke"]])
        self.assertEqual(len(first["edges"]), 1)

    def test_the_payload_matches_the_scenario_probabilities(self):
        edge = self.payload["transitions"][0]["edges"][0]
        stored = self.scenario.graph.transition_snapshots[0]

        self.assertEqual(
            edge["probability"],
            stored.propagation_probabilities["e0"],
        )

    def test_a_non_scenario_is_rejected(self):
        with self.assertRaises(TypeError):
            scenario_payload({"family": "chain"})


class TestRoutes(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.store = RunStore(Path(self._temporary.name))

    def tearDown(self):
        self._temporary.cleanup()

    def test_the_family_list_names_every_generator(self):
        status, payload = handle(self.store, "GET", "/api/scenarios")

        self.assertEqual(status, 200)
        self.assertEqual(
            [entry["family"] for entry in payload["families"]],
            list(SCENARIO_FAMILIES),
        )
        self.assertEqual(
            payload["families"][0]["defaults"],
            {"length": 4},
        )

    def test_a_family_builds_the_requested_scenario(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/fanout?seed=1&width=2",
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["family"], "fanout")
        self.assertEqual(payload["seed"], 1)
        self.assertEqual(payload["parameters"], {"width": 2})
        self.assertEqual(payload["coordinate_count"], 4)
        self.assertEqual(
            len(payload["transitions"]),
            payload["horizon"],
        )

    def test_the_default_request_is_reproducible(self):
        _, first = handle(self.store, "GET", "/api/scenarios/chain")
        _, second = handle(self.store, "GET", "/api/scenarios/chain")

        self.assertEqual(first, second)
        self.assertEqual(first["family"], "chain")
        self.assertEqual(first, scenario_payload(chain_scenario()))
        self.assertEqual(
            first["initial_compromised_node_ids"],
            ["agent-0"],
        )
        self.assertNotIn("attacker_choice", first)

    def test_random_attacker_returns_the_applied_foothold_set(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/fanout?attacker=random&attacker_size=2&attacker_seed=7",
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["attacker_choice"]["strategy"], "random")
        self.assertEqual(len(payload["attacker_choice"]["node_ids"]), 2)
        self.assertEqual(
            payload["initial_compromised_node_ids"],
            payload["attacker_choice"]["node_ids"],
        )
        json.dumps(payload)

    def test_random_attacker_uses_its_own_seed_reproducibly(self):
        target = "/api/scenarios/fanout?attacker=random&attacker_size=2&attacker_seed=7"
        _, first = handle(self.store, "GET", target)
        _, second = handle(self.store, "GET", target)

        self.assertEqual(first, second)

    def test_each_implemented_attacker_strategy_is_available(self):
        for strategy in ("random", "centrality", "worst-case"):
            with self.subTest(strategy=strategy):
                status, payload = handle(
                    self.store,
                    "GET",
                    f"/api/scenarios/chain?attacker={strategy}",
                )

                self.assertEqual(status, 200)
                self.assertEqual(
                    payload["attacker_choice"]["strategy"],
                    strategy,
                )
                self.assertEqual(
                    payload["initial_compromised_node_ids"],
                    payload["attacker_choice"]["node_ids"],
                )

    def test_attacker_selection_keeps_the_scenario_seed_separate(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/fanout?seed=3&attacker=random&attacker_seed=7",
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["seed"], 3)
        self.assertEqual(payload["attacker_choice"]["strategy"], "random")

    def test_an_unknown_attacker_is_a_400(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/chain?attacker=teleport",
        )

        self.assertEqual(status, 400)
        self.assertIn("Unknown attacker", payload["error"])

    def test_a_bad_attacker_size_is_a_400(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/chain?attacker=random&attacker_size=not-an-integer",
        )

        self.assertEqual(status, 400)
        self.assertIn("attacker_size must be an integer", payload["error"])

    def test_an_unknown_family_is_a_404(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/hypercube",
        )

        self.assertEqual(status, 404)
        self.assertIn("Unknown scenario family", payload["error"])

    def test_a_bad_parameter_is_a_400(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/chain?length=abc",
        )

        self.assertEqual(status, 400)
        self.assertIn("integer", payload["error"])

    def test_an_out_of_range_parameter_is_a_400(self):
        status, payload = handle(
            self.store,
            "GET",
            "/api/scenarios/chain?length=1",
        )

        self.assertEqual(status, 400)
        self.assertIn("Cannot build scenario", payload["error"])

    def test_an_unknown_parameter_is_a_400(self):
        status, _ = handle(
            self.store,
            "GET",
            "/api/scenarios/chain?width=2",
        )

        self.assertEqual(status, 400)

    def test_a_bad_seed_is_a_400(self):
        status, _ = handle(
            self.store,
            "GET",
            "/api/scenarios/chain?seed=x",
        )

        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
