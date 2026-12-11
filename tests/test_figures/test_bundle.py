"""Checksummed bundles preserve provenance and detect file changes."""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

from rbco.experiments import GridConfig, execute
from rbco.figures.bundle import build_bundle, verify_bundle


class TestBundle(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.root = Path(self._temporary.name)
        self.run = self.root / "results" / "run-a"
        execute(
            GridConfig(
                families=("chain",),
                seeds=(0,),
                family_parameters={"chain": {"length": 2}},
                absolute_tolerance=Fraction(1, 64),
            ),
            self.run,
        )
        self.bundle = self.root / "bundle"

    def tearDown(self):
        self._temporary.cleanup()

    def test_bundle_contains_manifest_report_figures_and_verified_checksums(self):
        report = build_bundle(self.run, self.bundle)

        self.assertEqual(report["source_run"], "run-a")
        self.assertEqual(report["files"], 5)
        self.assertEqual(verify_bundle(self.bundle)["files"], 5)
        self.assertTrue(
            verify_bundle(self.bundle, source_run=self.run)["source_verified"]
        )
        self.assertEqual(
            (self.bundle / "manifest.json").read_bytes(),
            (self.run / "manifest.json").read_bytes(),
        )
        self.assertTrue(
            (self.bundle / "report.md")
            .read_text(encoding="utf-8")
            .startswith("# Run report: run-a")
        )
        self.assertTrue(
            (self.bundle / "figures" / "baseline-comparison.svg").is_file()
        )
        self.assertTrue(
            (self.bundle / "figures" / "baseline-comparison.tex").is_file()
        )

        provenance = json.loads(
            (self.bundle / "bundle.json").read_text(encoding="utf-8")
        )
        self.assertEqual(provenance["source_run"], "run-a")
        source_digest = hashlib.sha256(
            (self.run / "results.csv").read_bytes()
        ).hexdigest()
        self.assertEqual(provenance["source_results"]["sha256"], source_digest)
        self.assertEqual(
            provenance["source_manifest_sha256"],
            hashlib.sha256((self.run / "manifest.json").read_bytes()).hexdigest(),
        )
        self.assertNotIn(
            "results.csv", {path.name for path in self.bundle.rglob("*")}
        )

        indexed = {}
        lines = (self.bundle / "checksums.sha256").read_text(
            encoding="ascii"
        ).splitlines()
        for line in lines:
            digest, name = line.split("  ", 1)
            indexed[name] = digest
        bundle_files = {
            path.relative_to(self.bundle).as_posix()
            for path in self.bundle.rglob("*")
            if path.is_file() and path.name != "checksums.sha256"
        }
        self.assertEqual(set(indexed), bundle_files)
        for name, digest in indexed.items():
            with self.subTest(file=name):
                self.assertEqual(
                    digest,
                    hashlib.sha256((self.bundle / Path(name)).read_bytes()).hexdigest(),
                )

    def test_verification_rejects_tampering_and_unindexed_files(self):
        build_bundle(self.run, self.bundle)
        figure = self.bundle / "figures" / "baseline-comparison.svg"
        original = figure.read_text(encoding="utf-8")
        figure.write_text(original + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
            verify_bundle(self.bundle)

        figure.write_text(original, encoding="utf-8")
        (self.bundle / "extra.txt").write_text("unexpected", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "inventory"):
            verify_bundle(self.bundle)

    def test_missing_run_and_overlapping_paths_are_rejected(self):
        with self.assertRaises(FileNotFoundError):
            build_bundle(self.root / "missing", self.bundle)
        with self.assertRaisesRegex(ValueError, "must be separate"):
            build_bundle(self.run, self.run / "bundle")

    def test_existing_output_is_not_overwritten(self):
        self.bundle.mkdir()
        marker = self.bundle / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            build_bundle(self.run, self.bundle)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

    def test_source_bound_verification_rejects_changed_source_data(self):
        build_bundle(self.run, self.bundle)
        results = self.run / "results.csv"
        results.write_text(
            results.read_text(encoding="utf-8") + "\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "results do not match"):
            verify_bundle(self.bundle, source_run=self.run)

    def test_verifier_rejects_malformed_provenance_with_a_matching_index(self):
        build_bundle(self.run, self.bundle)
        provenance = self.bundle / "bundle.json"
        provenance.write_text("[]\n", encoding="utf-8")
        index = self.bundle / "checksums.sha256"
        lines = index.read_text(encoding="ascii").splitlines()
        updated_lines = []
        digest = hashlib.sha256(provenance.read_bytes()).hexdigest()
        for line in lines:
            _, name = line.split("  ", 1)
            updated_lines.append(
                f"{digest}  bundle.json" if name == "bundle.json" else line
            )
        index.write_text(
            "\n".join(updated_lines) + "\n",
            encoding="ascii",
        )
        with self.assertRaisesRegex(ValueError, "JSON object"):
            verify_bundle(self.bundle)


if __name__ == "__main__":
    unittest.main()
