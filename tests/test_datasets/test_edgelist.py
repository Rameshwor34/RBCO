"""Edge-list loading: derived nodes, determinism, and loud failures.

The fixture table is small enough to check by hand: two transitions, three
attempts, one protected resource, one compromised owner.
"""

from __future__ import annotations

from fractions import Fraction
import tempfile
from pathlib import Path
import unittest

from rbco.datasets import read_edge_list, scenario_from_edge_list
from rbco.graphs.types import NodeType

HEADER = (
    "time_index,source_id,target_id,capability_id,owner_id,probability\n"
)

TABLE = (
    "0,agent-0,tool-0,invoke,agent-0,0.10\n"
    "0,agent-0,tool-1,invoke,agent-0,0.20\n"
    "1,tool-0,vault,invoke,agent-0,0.30\n"
    "1,tool-1,vault,invoke,agent-0,0.40\n"
)


def write(directory: str, text: str, name: str = "edges.csv") -> Path:
    path = Path(directory) / name
    path.write_text(text, encoding="utf-8")
    return path


class TestReadEdgeList(unittest.TestCase):

    def test_rows_are_read_and_sorted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write(directory, HEADER + TABLE)
            rows = read_edge_list(path)

        self.assertEqual(len(rows), 4)
        self.assertEqual(
            [row["time_index"] for row in rows],
            [0, 0, 1, 1],
        )
        self.assertEqual(
            [row["target_id"] for row in rows],
            ["tool-0", "tool-1", "vault", "vault"],
        )
        self.assertEqual(rows[0]["probability"], 0.10)

    def test_row_order_does_not_change_the_result(self):
        # The header stays first; only the data rows are reversed.
        reversed_table = HEADER + "".join(
            reversed(TABLE.splitlines(keepends=True))
        )

        with tempfile.TemporaryDirectory() as directory:
            forward = read_edge_list(write(directory, HEADER + TABLE, "a.csv"))
            backward = read_edge_list(
                write(directory, reversed_table, "b.csv")
            )

        self.assertEqual(forward, backward)

    def test_a_missing_column_is_named(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write(
                directory,
                "time_index,source_id,target_id,capability_id,owner_id\n"
                "0,a,b,invoke,a\n",
            )

            with self.assertRaisesRegex(ValueError, "probability"):
                read_edge_list(path)

    def test_bad_time_indices_are_rejected(self):
        cases = {
            "not an integer": "x,a,b,invoke,a,0.1\n",
            "does not start at zero": "1,a,b,invoke,a,0.1\n",
            "not consecutive": (
                "0,a,b,invoke,a,0.1\n2,a,b,invoke,a,0.1\n"
            ),
        }

        with tempfile.TemporaryDirectory() as directory:
            for label, body in cases.items():
                with self.subTest(label=label):
                    path = write(
                        directory,
                        HEADER + body,
                        f"{len(label)}.csv",
                    )

                    with self.assertRaises(ValueError):
                        read_edge_list(path)

    def test_probabilities_outside_the_unit_interval_are_rejected(self):
        for value in ("1.5", "-0.1", "high"):
            with self.subTest(value=value):
                with tempfile.TemporaryDirectory() as directory:
                    path = write(
                        directory,
                        HEADER + f"0,a,tool,invoke,a,{value}\n",
                    )

                    with self.assertRaises(ValueError):
                        read_edge_list(path)

    def test_an_empty_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = write(directory, HEADER)

            with self.assertRaises(ValueError):
                read_edge_list(path)

    def test_a_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            read_edge_list("no-such-file.csv")


class TestScenarioFromEdgeList(unittest.TestCase):

    def build(self, **overrides):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = write(directory.name, HEADER + TABLE)

        arguments = {
            "protected_node_ids": ("vault",),
            "initial_compromised_node_ids": ("agent-0",),
        }
        arguments.update(overrides)

        return scenario_from_edge_list(path, **arguments)

    def test_nodes_are_derived_from_the_table(self):
        scenario = self.build()
        nodes = scenario.graph.initial_snapshot.node_by_id

        self.assertIs(nodes["agent-0"].node_type, NodeType.AGENT)
        self.assertEqual(
            nodes["agent-0"].capabilities,
            frozenset({"invoke"}),
        )
        self.assertIs(nodes["tool-0"].node_type, NodeType.TOOL)
        self.assertIs(nodes["vault"].node_type, NodeType.PROTECTED_RESOURCE)
        self.assertTrue(nodes["vault"].compromise_eligible)

    def test_structure_matches_the_table(self):
        scenario = self.build()

        self.assertEqual(scenario.family, "edgelist")
        self.assertEqual(scenario.horizon, 2)
        self.assertEqual(scenario.coordinate_count, 4)
        self.assertEqual(
            scenario.parameters,
            {"rows": 4, "transitions": 2},
        )
        self.assertEqual(
            [len(snapshot.propagation_edges) for snapshot
             in scenario.graph.transition_snapshots],
            [2, 2],
        )
        self.assertIsNone(
            scenario.graph.terminal_snapshot.propagation_probabilities
        )

    def test_probabilities_and_grants_come_from_the_rows(self):
        scenario = self.build()
        first = scenario.graph.transition_snapshots[0]

        self.assertEqual(
            dict(first.propagation_probabilities),
            {"t0-000": 0.10, "t0-001": 0.20},
        )
        self.assertEqual(
            scenario.schedule.allocations[0].grants,
            frozenset({("agent-0", "invoke")}),
        )
        self.assertEqual(
            scenario.uncertainty.exact_gamma_u,
            Fraction(1, 1),
        )

    def test_the_scenario_is_inside_the_model_contract(self):
        scenario = self.build()
        report = scenario.validate()

        self.assertTrue(report.is_valid, report.errors)

    def test_an_unknown_protected_identifier_is_rejected(self):
        with self.assertRaises(ValueError):
            self.build(protected_node_ids=("absent",))

    def test_an_empty_protected_set_is_rejected_by_the_adapter(self):
        with self.assertRaises(ValueError):
            self.build(protected_node_ids=())

    def test_a_budget_can_be_supplied_exactly(self):
        scenario = self.build(gamma_u=Fraction(3, 2))

        self.assertEqual(
            scenario.uncertainty.exact_gamma_u,
            Fraction(3, 2),
        )


if __name__ == "__main__":
    unittest.main()
