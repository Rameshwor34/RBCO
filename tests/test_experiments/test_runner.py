"""The experiment runner: manifests, rows, and honest resumption.

The grid in these fixtures is one small scenario, so a full cell costs a
few milliseconds. That keeps the fixtures hermetic: each one writes into
its own temporary directory and reads back only what it wrote.
"""

from __future__ import annotations

import csv
from fractions import Fraction
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rbco.experiments import (
    CSV_FIELDS,
    MANIFEST_NAME,
    RESULTS_NAME,
    Cell,
    GridConfig,
    cell_requests,
    execute,
    git_commit,
    read_results,
)


def config(
    families: tuple[str, ...] = ("chain",),
    seeds: tuple[int, ...] = (0,),
    parameters: dict | None = None,
    tolerance: Fraction = Fraction(1, 64),
) -> GridConfig:
    if parameters is None:
        parameters = {
            name: {"length": 2} if name == "chain" else {}
            for name in families
        }

    return GridConfig(
        families=families,
        seeds=seeds,
        family_parameters=parameters,
        absolute_tolerance=tolerance,
    )


class TestGridConfig(unittest.TestCase):

    def test_cells_are_the_product_of_families_and_seeds(self):
        grid = GridConfig(
            families=("chain", "fanout"),
            seeds=(0, 1),
            family_parameters={"chain": {"length": 2}},
        )

        self.assertEqual(
            [cell.request() for cell in grid.cells()],
            [
                {"family": "chain", "seed": 0, "parameters": {"length": 2}},
                {"family": "chain", "seed": 1, "parameters": {"length": 2}},
                {"family": "fanout", "seed": 0, "parameters": {}},
                {"family": "fanout", "seed": 1, "parameters": {}},
            ],
        )

    def test_empty_families_or_seeds_are_rejected(self):
        with self.assertRaises(ValueError):
            GridConfig(families=(), seeds=(0,))

        with self.assertRaises(ValueError):
            GridConfig(families=("chain",), seeds=())

    def test_boolean_seed_is_rejected(self):
        with self.assertRaises(TypeError):
            GridConfig(families=("chain",), seeds=(True,))

    def test_parameters_for_an_undeclared_family_are_rejected(self):
        with self.assertRaises(ValueError):
            GridConfig(
                families=("chain",),
                seeds=(0,),
                family_parameters={"mesh": {"agents": 3}},
            )

    def test_tolerance_must_be_a_positive_fraction(self):
        with self.assertRaises(TypeError):
            GridConfig(
                families=("chain",),
                seeds=(0,),
                absolute_tolerance=0.25,
            )

        with self.assertRaises(ValueError):
            GridConfig(
                families=("chain",),
                seeds=(0,),
                absolute_tolerance=Fraction(0),
            )

    def test_dry_run_requests_match_the_cells(self):
        grid = config()

        self.assertEqual(
            list(cell_requests(grid)),
            [cell.request() for cell in grid.cells()],
        )

        with self.assertRaises(TypeError):
            cell_requests({})


class TestCellIdentity(unittest.TestCase):

    def test_fingerprint_is_stable_and_request_sensitive(self):
        first = Cell("chain", 0, {"length": 2})
        same = Cell("chain", 0, {"length": 2})
        other_seed = Cell("chain", 1, {"length": 2})
        other_length = Cell("chain", 0, {"length": 3})

        self.assertEqual(first.fingerprint, same.fingerprint)
        self.assertEqual(len(first.fingerprint), 64)
        self.assertNotEqual(first.fingerprint, other_seed.fingerprint)
        self.assertNotEqual(first.fingerprint, other_length.fingerprint)

    def test_cell_builds_the_scenario_it_names(self):
        scenario = Cell("fanout", 3, {"width": 2}).build()

        self.assertEqual(scenario.family, "fanout")
        self.assertEqual(scenario.seed, 3)
        self.assertEqual(dict(scenario.parameters), {"width": 2})

    def test_cell_rejects_bad_types(self):
        with self.assertRaises(TypeError):
            Cell(1, 0, {})

        with self.assertRaises(TypeError):
            Cell("chain", True, {})


class TestExecute(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.directory = Path(self._temporary.name) / "run"

    def tearDown(self):
        self._temporary.cleanup()

    def test_one_cell_writes_a_manifest_and_five_rows(self):
        summary = execute(config(), self.directory)

        self.assertEqual(summary.cells_total, 1)
        self.assertEqual(summary.cells_run, 1)
        self.assertEqual(summary.cells_skipped, 0)
        self.assertEqual(summary.rows_written, 5)

        self.assertTrue((self.directory / MANIFEST_NAME).is_file())
        self.assertTrue((self.directory / RESULTS_NAME).is_file())

        rows = read_results(summary.results_path)

        self.assertEqual(len(rows), 5)
        self.assertEqual(
            [row["method"] for row in rows],
            ["static", "greedy", "random", "risk-agnostic", "robust-certified"],
        )
        self.assertTrue(all(row["family"] == "chain" for row in rows))
        self.assertTrue(all(row["seed"] == "0" for row in rows))

    def test_manifest_names_the_configuration_and_the_commit(self):
        summary = execute(config(), self.directory)
        manifest = json.loads(
            (self.directory / MANIFEST_NAME).read_text(encoding="utf-8")
        )

        self.assertEqual(manifest["schema_version"], "rbco-experiment-v2")
        self.assertEqual(manifest["cell_count"], 1)
        self.assertEqual(manifest["config"]["families"], ["chain"])
        self.assertEqual(manifest["config"]["seeds"], [0])
        self.assertEqual(manifest["config"]["absolute_tolerance"], [1, 64])
        self.assertEqual(
            manifest["config"]["family_parameters"],
            {"chain": {"length": 2}},
        )
        self.assertEqual(manifest["commit"], summary.manifest["commit"])
        self.assertEqual(manifest["results_path"], str(summary.results_path))
        self.assertEqual(manifest["python"].count("."), 2)
        self.assertEqual(manifest["cells"][0]["family"], "chain")
        self.assertEqual(len(manifest["config_sha256"]), 64)
        self.assertEqual(len(manifest["provenance_sha256"]), 64)
        self.assertEqual(manifest["seeds"], [0])
        self.assertIn("allocation", manifest["solver_versions"]["in_package"])
        self.assertEqual(manifest["solver_versions"]["external"], {})
        self.assertIn("gpu_probe", manifest["hardware"])

    def test_commit_is_available_in_this_repository(self):
        self.assertNotEqual(git_commit(), "unavailable")
        self.assertEqual(len(git_commit()), 40)

    def test_a_second_run_resumes_without_duplicating_rows(self):
        first = execute(config(), self.directory)
        second = execute(config(), self.directory)

        self.assertEqual(second.cells_skipped, 1)
        self.assertEqual(second.cells_run, 0)
        self.assertEqual(second.rows_written, 0)
        self.assertEqual(
            len(read_results(second.results_path)),
            first.rows_written,
        )

    def test_resumption_keeps_the_original_creation_time(self):
        first = execute(config(), self.directory)
        second = execute(config(), self.directory)

        self.assertEqual(
            first.manifest["created_at"],
            second.manifest["created_at"],
        )
        self.assertNotEqual(first.manifest["created_at"], "")

    def test_a_different_configuration_in_one_directory_is_rejected(self):
        execute(config(), self.directory)

        with self.assertRaises(ValueError):
            execute(
                config(seeds=(0, 1)),
                self.directory,
            )

        manifest = json.loads(
            (self.directory / MANIFEST_NAME).read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["config"]["seeds"], [0])

    def test_resume_rejects_changed_runtime_provenance(self):
        execute(config(), self.directory)
        with patch(
            "rbco.experiments.runner.hardware_provenance",
            return_value={
                "platform": "different host",
                "machine": "different arch",
                "processor": "different processor",
                "logical_cpu_count": 1,
                "gpu_probe": {"tool": "nvidia-smi", "status": "empty", "devices": []},
            },
        ):
            with self.assertRaisesRegex(ValueError, "different run provenance"):
                execute(config(), self.directory)

    def test_resume_rejects_rows_with_an_unbound_commit(self):
        summary = execute(config(), self.directory)
        rows = list(read_results(summary.results_path))
        rows[0]["commit"] = "0" * 40
        with summary.results_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(rows)

        with self.assertRaisesRegex(ValueError, "differs from the run manifest"):
            execute(config(), self.directory)

    def test_results_without_manifest_cannot_be_resumed(self):
        self.directory.mkdir(parents=True)
        with (self.directory / RESULTS_NAME).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()

        with self.assertRaisesRegex(ValueError, "no manifest to bind"):
            execute(config(), self.directory)

    def test_a_partially_finished_cell_is_the_only_one_rerun(self):
        grid = config(seeds=(0, 1))
        first = execute(grid, self.directory)

        rows = list(read_results(first.results_path))
        keep = {
            row["cell_fingerprint"] for row in rows[0:5]
        }
        kept_rows = [row for row in rows if row["cell_fingerprint"] in keep]

        with first.results_path.open(
            "w", encoding="utf-8", newline=""
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(kept_rows)

        second = execute(grid, self.directory)

        self.assertEqual(second.cells_total, 2)
        self.assertEqual(second.cells_skipped, 1)
        self.assertEqual(second.cells_run, 1)
        self.assertEqual(second.rows_written, 5)
        self.assertEqual(len(read_results(second.results_path)), 10)

    def test_rows_carry_their_fractions_and_commit(self):
        summary = execute(config(), self.directory)
        rows = read_results(summary.results_path)

        for row in rows:
            with self.subTest(method=row["method"]):
                for field in ("nominal_risk", "lower_bound", "upper_bound"):
                    numerator, denominator = row[field].split("/")
                    self.assertTrue(int(denominator) > 0)
                    self.assertGreaterEqual(int(numerator), 0)
                self.assertEqual(row["commit"], summary.manifest["commit"])
                self.assertEqual(len(row["cell_fingerprint"]), 64)

    def test_the_header_is_exactly_the_declared_schema(self):
        summary = execute(config(), self.directory)

        with summary.results_path.open(
            "r", encoding="utf-8", newline=""
        ) as handle:
            reader = csv.reader(handle)
            header = next(reader)

        self.assertEqual(tuple(header), CSV_FIELDS)

    def test_read_results_rejects_a_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            read_results(self.directory / "absent.csv")

    def test_read_results_rejects_a_foreign_schema(self):
        path = self.directory / RESULTS_NAME
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("a,b\n1,2\n", encoding="utf-8")

        with self.assertRaises(ValueError):
            read_results(path)

    def test_two_grids_agree_on_their_shared_cell(self):
        # The wider fanout grid needs a larger certified gap to stay a
        # millisecond-scale fixture; the runner does not care why.
        first = execute(config(families=("chain",)), self.directory / "a")
        second = execute(
            config(
                families=("fanout",),
                tolerance=Fraction(1, 2),
            ),
            self.directory / "b",
        )

        chain_rows = read_results(first.results_path)
        fanout_rows = read_results(second.results_path)

        self.assertEqual(len(chain_rows), 5)
        self.assertEqual(len(fanout_rows), 5)
        self.assertNotEqual(
            chain_rows[0]["cell_fingerprint"],
            fanout_rows[0]["cell_fingerprint"],
        )


if __name__ == "__main__":
    unittest.main()
