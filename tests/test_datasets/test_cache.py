"""The checksummed cache: digests, sizes, and the storage ceiling."""

from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path
import unittest

from rbco.datasets import (
    GIB,
    STORAGE_CEILING_BYTES,
    STORAGE_WARNING_BYTES,
    CacheEntry,
    checksum_file,
    scan_directory,
)


class TestChecksum(unittest.TestCase):

    def test_the_digest_matches_hashlib(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.csv"
            path.write_bytes(b"a,b\n1,2\n")

            self.assertEqual(
                checksum_file(path),
                hashlib.sha256(b"a,b\n1,2\n").hexdigest(),
            )

    def test_a_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            checksum_file("absent.csv")


class TestScan(unittest.TestCase):

    def test_files_are_checksummed_and_totaled(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one.txt").write_bytes(b"one")
            nested = root / "nested"
            nested.mkdir()
            (nested / "two.txt").write_bytes(b"two-two")

            report = scan_directory(root)

        self.assertEqual(report.file_count, 2)
        self.assertEqual(report.total_bytes, 3 + 7)
        self.assertTrue(report.within_ceiling)
        self.assertTrue(report.within_warning)
        self.assertEqual(
            [entry.relative_path for entry in report.entries],
            ["nested/two.txt", "one.txt"],
        )
        self.assertEqual(
            report.entries[1].sha256,
            hashlib.sha256(b"one").hexdigest(),
        )

    def test_the_budget_thresholds_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "ten.bin").write_bytes(b"x" * 10)

            report = scan_directory(
                root,
                ceiling_bytes=20,
                warning_bytes=12,
            )

        self.assertTrue(report.within_ceiling)
        self.assertTrue(report.within_warning)
        self.assertEqual(report.ceiling_bytes, 20)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "ten.bin").write_bytes(b"x" * 10)

            tight = scan_directory(root, ceiling_bytes=5, warning_bytes=4)

        self.assertFalse(tight.within_ceiling)
        self.assertFalse(tight.within_warning)

    def test_the_warning_band_is_independent_of_the_ceiling(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "ten.bin").write_bytes(b"x" * 10)

            report = scan_directory(
                root,
                ceiling_bytes=20,
                warning_bytes=9,
            )

        self.assertTrue(report.within_ceiling)
        self.assertFalse(report.within_warning)

    def test_an_empty_directory_is_a_valid_report(self):
        with tempfile.TemporaryDirectory() as directory:
            report = scan_directory(directory)

        self.assertEqual(report.file_count, 0)
        self.assertEqual(report.total_bytes, 0)
        self.assertTrue(report.within_ceiling)

    def test_a_missing_directory_raises(self):
        with self.assertRaises(FileNotFoundError):
            scan_directory("no-such-directory")

    def test_thresholds_are_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                scan_directory(directory, ceiling_bytes=10, warning_bytes=11)

            with self.assertRaises(ValueError):
                scan_directory(directory, ceiling_bytes=0, warning_bytes=0)

    def test_the_summary_is_json_ready(self):
        import json

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a.csv"
            path.write_text("x", encoding="utf-8")
            summary = scan_directory(directory).as_dict()

        self.assertEqual(summary["file_count"], 1)
        self.assertEqual(summary["total_bytes"], 1)
        self.assertEqual(summary["entries"][0]["relative_path"], "a.csv")
        json.dumps(summary)

    def test_the_constants_match_the_programme_budget(self):
        self.assertEqual(STORAGE_CEILING_BYTES, 120 * GIB)
        self.assertEqual(STORAGE_WARNING_BYTES, 110 * GIB)
        self.assertLess(STORAGE_WARNING_BYTES, STORAGE_CEILING_BYTES)

    def test_entries_validate_their_fields(self):
        self.assertIn("a", CacheEntry("a.csv", "0" * 64, 0).relative_path)

        with self.assertRaises(ValueError):
            CacheEntry("", "0" * 64, 0)

        with self.assertRaises(ValueError):
            CacheEntry("a.csv", "short", 0)

        with self.assertRaises(ValueError):
            CacheEntry("a.csv", "0" * 64, -1)


if __name__ == "__main__":
    unittest.main()
