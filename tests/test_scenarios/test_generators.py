"""Seeded scenario generators: determinism, structure, and model validity.

Each family is checked against the graph it is documented to produce (node
and coordinate counts), and every scenario is checked against the model
contract, so a generator that silently produced an invalid input could not
be used by an experiment.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.graphs.types import NodeType, PropagationEdge
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.scenarios import (
    SCENARIO_FAMILIES,
    Scenario,
    build_scenario,
    chain_scenario,
    default_scenarios,
    fanout_scenario,
    layered_scenario,
    mesh_scenario,
)
from rbco.uncertainty.types import EdgeTimeCoordinate


class TestFamilyShapes(unittest.TestCase):

    def test_chain(self):
        scenario = chain_scenario(length=4, seed=0)

        self.assertEqual(scenario.family, "chain")
        self.assertEqual(scenario.horizon, 4)
        self.assertEqual(scenario.coordinate_count, 4)

        for time_index, snapshot in enumerate(
            scenario.graph.transition_snapshots
        ):
            self.assertEqual(len(snapshot.propagation_edges), 1)
            self.assertEqual(
                snapshot.propagation_edges[0].edge_id,
                f"e{time_index}",
            )

        self.assertEqual(
            scenario.graph.terminal_snapshot.propagation_edges,
            (),
        )

    def test_fanout(self):
        scenario = fanout_scenario(width=3, seed=0)

        self.assertEqual(scenario.horizon, 2)
        self.assertEqual(scenario.coordinate_count, 6)

        first, second = scenario.graph.transition_snapshots
        self.assertEqual(
            [edge.target_id for edge in first.propagation_edges],
            ["tool-0", "tool-1", "tool-2"],
        )
        self.assertEqual(
            [edge.target_id for edge in second.propagation_edges],
            ["vault", "vault", "vault"],
        )

    def test_layered(self):
        scenario = layered_scenario(width=2, layers=2, seed=0)

        self.assertEqual(scenario.horizon, 3)
        self.assertEqual(
            scenario.coordinate_count,
            2 + 4 + 2,
        )

        widths = [
            len(snapshot.propagation_edges)
            for snapshot in scenario.graph.transition_snapshots
        ]
        self.assertEqual(widths, [2, 4, 2])

    def test_mesh(self):
        scenario = mesh_scenario(agents=3, horizon=2, seed=0)

        self.assertEqual(scenario.horizon, 2)
        self.assertEqual(scenario.coordinate_count, 6 + 3)

        first, second = scenario.graph.transition_snapshots
        self.assertTrue(
            all(
                isinstance(edge, PropagationEdge)
                for edge in first.propagation_edges
            )
        )
        self.assertNotIn(
            ("agent-0", "agent-0"),
            [
                (edge.source_id, edge.target_id)
                for edge in first.propagation_edges
            ],
        )
        self.assertEqual(
            {edge.target_id for edge in second.propagation_edges},
            {"vault"},
        )

    def test_every_family_validates_against_the_model_contract(self):
        for scenario in default_scenarios():
            with self.subTest(family=scenario.family):
                report = scenario.validate()
                self.assertTrue(report.is_valid, report.errors)
                self.assertEqual(report.error_count, 0)

    def test_every_family_declares_its_protected_resource(self):
        for scenario in default_scenarios():
            with self.subTest(family=scenario.family):
                node = scenario.graph.terminal_snapshot.node_by_id["vault"]
                self.assertIs(node.node_type, NodeType.PROTECTED_RESOURCE)
                self.assertTrue(node.compromise_eligible)
                self.assertEqual(
                    scenario.protected_node_ids,
                    frozenset({"vault"}),
                )

    def test_every_family_starts_with_its_first_agent_compromised(self):
        for scenario in default_scenarios():
            with self.subTest(family=scenario.family):
                self.assertEqual(
                    scenario.initial_compromised_node_ids,
                    frozenset({"agent-0"}),
                )
                node = scenario.graph.initial_snapshot.node_by_id["agent-0"]
                self.assertTrue(node.compromise_eligible)


class TestDeterminism(unittest.TestCase):

    def test_the_same_request_produces_an_equal_scenario(self):
        for family in SCENARIO_FAMILIES:
            with self.subTest(family=family):
                first = build_scenario(family, seed=11)
                second = build_scenario(family, seed=11)
                self.assertEqual(first, second)
                self.assertEqual(
                    first.graph.transition_snapshots[0]
                    .propagation_probabilities,
                    second.graph.transition_snapshots[0]
                    .propagation_probabilities,
                )

    def test_a_different_seed_changes_the_probabilities(self):
        first = fanout_scenario(width=3, seed=0)
        second = fanout_scenario(width=3, seed=1)

        self.assertNotEqual(first, second)
        self.assertNotEqual(
            dict(
                first.graph.transition_snapshots[0].propagation_probabilities
            ),
            dict(
                second.graph.transition_snapshots[0].propagation_probabilities
            ),
        )

    def test_probabilities_are_deterministic_per_coordinate(self):
        scenario = chain_scenario(length=3, seed=7)
        expected = [0.0, 0.0, 0.0]

        for coordinate in scenario.uncertainty.coordinates:
            expected[coordinate.time_index] = (
                scenario.uncertainty.nominal_probabilities[coordinate]
            )

        rebuilt = chain_scenario(length=3, seed=7)

        for coordinate in rebuilt.uncertainty.coordinates:
            with self.subTest(coordinate=coordinate):
                self.assertEqual(
                    rebuilt.uncertainty.nominal_probabilities[coordinate],
                    expected[coordinate.time_index],
                )


class TestUncertaintySet(unittest.TestCase):

    def test_budget_is_exact_and_within_the_coordinate_count(self):
        for scenario in default_scenarios():
            with self.subTest(family=scenario.family):
                budget = scenario.uncertainty.exact_gamma_u
                self.assertIsInstance(budget, Fraction)
                self.assertGreaterEqual(budget, 0)
                self.assertLessEqual(
                    budget,
                    scenario.coordinate_count,
                )
                self.assertEqual(
                    budget,
                    Fraction(
                        max(1, scenario.coordinate_count // 4),
                        1,
                    ),
                )

    def test_nominal_probabilities_match_the_stored_graph(self):
        for scenario in default_scenarios():
            with self.subTest(family=scenario.family):
                for snapshot in scenario.graph.transition_snapshots:
                    for edge in snapshot.propagation_edges:
                        coordinate = EdgeTimeCoordinate(
                            edge.edge_id,
                            snapshot.time_index,
                        )
                        self.assertEqual(
                            scenario.uncertainty.nominal_probabilities[
                                coordinate
                            ],
                            snapshot.propagation_probabilities[edge.edge_id],
                        )
                        self.assertGreaterEqual(
                            scenario.uncertainty.upper_probabilities[
                                coordinate
                            ],
                            scenario.uncertainty.nominal_probabilities[
                                coordinate
                            ],
                        )

    def test_coordinate_count_equals_the_propagation_edge_count(self):
        for scenario in default_scenarios():
            with self.subTest(family=scenario.family):
                edges = sum(
                    len(snapshot.propagation_edges)
                    for snapshot in scenario.graph.transition_snapshots
                )
                self.assertEqual(edges, scenario.coordinate_count)
                self.assertEqual(
                    edges,
                    len(scenario.uncertainty.coordinates),
                )


class TestRequestValidation(unittest.TestCase):

    def test_unknown_family_is_rejected(self):
        with self.assertRaises(ValueError):
            build_scenario("hypercube", seed=0)

    def test_unknown_parameter_is_rejected(self):
        with self.assertRaises(TypeError):
            build_scenario("chain", seed=0, width=2)

    def test_non_integer_parameter_is_rejected(self):
        with self.assertRaises(TypeError):
            chain_scenario(length=2.5, seed=0)

        with self.assertRaises(TypeError):
            fanout_scenario(width=True, seed=0)

    def test_parameter_below_minimum_is_rejected(self):
        with self.assertRaises(ValueError):
            chain_scenario(length=1, seed=0)

        with self.assertRaises(ValueError):
            mesh_scenario(agents=1, seed=0)

        with self.assertRaises(ValueError):
            mesh_scenario(horizon=1, seed=0)

    def test_scenario_over_the_exact_limit_is_rejected(self):
        # 2 transitions of 4*3 edges plus 4 vault edges: 28 coordinates.
        with self.assertRaises(ValueError):
            mesh_scenario(agents=4, horizon=3, seed=0)

    def test_seed_is_recorded_and_cannot_be_boolean(self):
        self.assertEqual(chain_scenario(seed=5).seed, 5)

        with self.assertRaises(TypeError):
            chain_scenario(seed=True)


class TestProvenance(unittest.TestCase):

    def test_provenance_names_the_inputs_and_their_counts(self):
        scenario = layered_scenario(width=2, layers=2, seed=9)
        record = scenario.provenance()

        self.assertEqual(record["family"], "layered")
        self.assertEqual(record["seed"], 9)
        self.assertEqual(
            record["parameters"],
            {"layers": 2, "width": 2},
        )
        self.assertEqual(record["horizon"], 3)
        self.assertEqual(record["coordinate_count"], 8)
        self.assertEqual(record["gamma_u"], [2, 1])
        self.assertEqual(record["protected_node_ids"], ["vault"])
        self.assertEqual(
            record["initial_compromised_node_ids"],
            ["agent-0"],
        )

    def test_provenance_is_json_ready(self):
        import json

        for scenario in default_scenarios():
            with self.subTest(family=scenario.family):
                encoded = json.dumps(scenario.provenance())
                self.assertIn(scenario.family, encoded)


class TestPipelineIntegration(unittest.TestCase):

    def test_a_scenario_drives_the_exact_and_robust_paths(self):
        scenario = fanout_scenario(width=2, seed=0)
        coordinate = scenario.uncertainty.coordinates[0]

        polynomial = build_robust_risk_polynomial(
            scenario.graph,
            scenario.schedule,
            scenario.protected_node_ids,
            scenario.uncertainty,
            scenario.initial_compromised_node_ids,
        )

        zero_point = {
            item: Fraction(0) for item in polynomial.coordinates
        }
        nominal = {
            item: scenario.uncertainty.nominal_probabilities[item]
            for item in polynomial.coordinates
        }

        self.assertEqual(
            polynomial.evaluate_deviations(zero_point),
            evaluate_fixed_tensor_risk_exact(
                scenario.graph,
                scenario.schedule,
                scenario.protected_node_ids,
                nominal,
                scenario.initial_compromised_node_ids,
            ),
        )

        certificate = maximize_robust_risk(polynomial, Fraction(1, 8))
        verify_robust_risk_certificate(polynomial, certificate)
        self.assertGreaterEqual(certificate.lower_bound, Fraction(0))
        self.assertIn(coordinate, scenario.uncertainty.coordinates)

    def test_the_default_grid_has_one_scenario_per_family(self):
        grid = default_scenarios()

        self.assertEqual(
            tuple(scenario.family for scenario in grid),
            SCENARIO_FAMILIES,
        )
        self.assertTrue(
            all(isinstance(scenario, Scenario) for scenario in grid)
        )


if __name__ == "__main__":
    unittest.main()
