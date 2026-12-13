"""Reference assets and generated project status stay bound to their inputs."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import project_status  # noqa: E402


class TestReferenceBundle(unittest.TestCase):
    def test_original_pdf_and_all_target_diagrams_match_manifest(self):
        state = project_status.reference_bundle_state()

        self.assertTrue(state["valid"], state["errors"])
        self.assertEqual(state["diagram_count"], 8)
        self.assertEqual(
            state["brief"]["sha256"],
            "656c062904f2e46129dd1150a3b8bb23adaaf37a9a8e67a0a8e18fc2cd0970fe",
        )

    def test_manifest_lists_exactly_the_eight_supplied_target_diagrams(self):
        manifest = json.loads(
            (ROOT / project_status.REFERENCE_MANIFEST_PATH).read_text(encoding="utf-8")
        )
        names = [Path(item["path"]).name for item in manifest["target_diagrams"]]

        self.assertEqual(len(names), 8)
        self.assertEqual(names, [
            "01_system_architecture.png",
            "02_math_model.png",
            "03_algorithm_loop.png",
            "04_experiment_program.png",
            "05_ui_live_ops.png",
            "06_ui_whatif_certificate.png",
            "07_data_storage_plan.png",
            "08_repo_milestones_gates.png",
        ])

    def test_generated_status_reports_verified_sources_and_open_review(self):
        snapshot = json.loads((ROOT / project_status.SNAPSHOT_PATH).read_text(encoding="utf-8"))
        report = project_status.render_status(snapshot)

        self.assertIn("original PDF verified in-tree", report)
        self.assertIn("8/8 target diagrams hash-verified", report)
        self.assertIn("SPECIFICATION_GAP_MAP.md", report)
        self.assertIn("source-verified WP1 proof-obligation review", report)
        self.assertNotIn("pending xhigh review", report)
        self.assertIn("Programme ledger (90)", report)
        self.assertIn("90 accepted in ledger; 0 reopened; 0 in progress; 0 queued", report)
        self.assertIn("does not rerun each historical milestone probe", report)
        self.assertIn("P3 Storage", report)
        self.assertIn("Last committed implementation revision", report)
        self.assertNotIn("Git HEAD at generation", report)
        self.assertNotIn("canonical project brief PDF was not found", report)

    def test_normalized_ledger_has_90_unique_rows_and_live_evidence_paths(self):
        snapshot = json.loads((ROOT / project_status.SNAPSHOT_PATH).read_text(encoding="utf-8"))
        state = project_status.milestone_ledger_state(snapshot)

        self.assertTrue(state["valid"], state.get("error"))
        self.assertEqual(state["counts"], {
            "accepted": 90,
            "reopened": 0,
            "in_progress": 0,
            "queued": 0,
            "needs_review": 0,
        })
        self.assertEqual(state["accepted_with_current_paths"], 90)

    def test_generated_status_gate_rejects_stale_test_snapshot(self):
        snapshot = json.loads((ROOT / project_status.SNAPSHOT_PATH).read_text(encoding="utf-8"))
        snapshot["source_digest"] = "stale"

        state = project_status.milestone_ledger_state(snapshot)

        self.assertFalse(state["suite_current"])
        self.assertEqual(state["currently_supported"], 0)

    def test_status_refresh_prefers_project_virtual_environment(self):
        command = project_status.suite_command()

        candidates = [ROOT / ".venv" / name for name in ("Scripts/python.exe", "bin/python")]
        preferred = next((path for path in candidates if path.is_file()), Path(sys.executable))
        self.assertEqual(Path(command[0]), preferred)
        self.assertEqual(command[1:4], ["-m", "unittest", "discover"])

    def test_baseline_status_is_read_from_the_current_registry(self):
        state = project_status.baseline_registry_state()
        snapshot = json.loads((ROOT / project_status.SNAPSHOT_PATH).read_text(encoding="utf-8"))
        report = project_status.render_status(snapshot)
        backlog = project_status.render_backlog(snapshot)

        self.assertNotIn("error", state)
        for label in state["missing"]:
            self.assertIn(label, report)
            self.assertIn(label, backlog)
        if not state["missing"]:
            self.assertIn("B1–B6 are registered", report)
            self.assertIn("B1–B6 are registered", backlog)


if __name__ == "__main__":
    unittest.main()
