"""Strict JSON grid configuration loading and byte-level provenance."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from rbco.experiments.config import load_grid_config




class TestLoadGridConfig(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.path = Path(self._temporary.name) / "grid.json"

    def tearDown(self):
        self._temporary.cleanup()

    def test_valid_grid_is_loaded_and_raw_file_digest_is_returned(self):
        content = (
            b'{"families":["chain"],"seeds":[0],'
            b'"family_parameters":{"chain":{"length":2}},'
            b'"absolute_tolerance":"1/32",'
            b'"baseline_sample_count":16,"baseline_seed":42,'
            b'"baseline_cvar_alpha":"4/5"}'
        )
        self.path.write_bytes(content)

        config, digest = load_grid_config(self.path)

        self.assertEqual(config.families, ("chain",))
        self.assertEqual(config.seeds, (0,))
        self.assertEqual(config.absolute_tolerance.numerator, 1)
        self.assertEqual(config.absolute_tolerance.denominator, 32)
        self.assertEqual(config.baseline_sample_count, 16)
        self.assertEqual(config.baseline_seed, 42)
        self.assertEqual(config.baseline_cvar_alpha.numerator, 4)
        self.assertEqual(config.baseline_cvar_alpha.denominator, 5)
        self.assertEqual(config.task_model, "one-active-grant-per-transition-v1")
        self.assertEqual(digest, hashlib.sha256(content).hexdigest())

    def test_unknown_root_and_family_parameter_keys_are_rejected(self):
        self.path.write_text(
            '{"families":["chain"],"seeds":[0],"mystery":1}',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "unknown grid config key"):
            load_grid_config(self.path)

        self.path.write_text(
            '{"families":["chain"],"seeds":[0],'
            '"family_parameters":{"chain":{"depth":2}}}',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "unknown parameter"):
            load_grid_config(self.path)

    def test_duplicate_keys_and_non_integer_seeds_are_rejected(self):
        self.path.write_text(
            '{"families":["chain"],"families":["mesh"],"seeds":[0]}',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            load_grid_config(self.path)

        self.path.write_text(
            '{"families":["chain"],"seeds":[true]}', encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "integers"):
            load_grid_config(self.path)

    def test_unknown_family_and_missing_required_key_are_rejected(self):
        self.path.write_text(
            '{"families":["unknown"],"seeds":[0]}', encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "unknown scenario family"):
            load_grid_config(self.path)

        self.path.write_text('{"families":["chain"]}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing grid config key"):
            load_grid_config(self.path)

    def test_invalid_baseline_sampling_parameters_are_rejected(self):
        for key, value in (
            ("baseline_sample_count", 0),
            ("baseline_sample_count", True),
            ("baseline_seed", True),
            ("baseline_cvar_alpha", "1"),
            ("baseline_cvar_alpha", "bad"),
            ("task_model", "unverified-task-model"),
        ):
            self.path.write_text(
                json.dumps({"families": ["chain"], "seeds": [0], key: value}),
                encoding="utf-8",
            )
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                load_grid_config(self.path)


if __name__ == "__main__":
    unittest.main()
