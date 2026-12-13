import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from scripts.service_run import checkpoint, load, OUT, ARCHIVE


class ArchiveTests(unittest.TestCase):
    def test_complete_replay(self):
        self.assertEqual(len(load(replay=True)), 800)

    def test_resume_does_not_compute_twice_and_rejects_corruption(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'cell.json'
            k = ('erdos-renyi', 3, 'degree', 0)
            cell = checkpoint(p, k, 'test')
            with patch('scripts.service_run.compute', side_effect=AssertionError):
                self.assertEqual(checkpoint(p, k, 'test'), cell)
                with self.assertRaises(ValueError):
                    checkpoint(p, k, 'other')
                obj = json.loads(p.read_bytes())
                obj['cell']['rows'].pop()
                p.write_text(json.dumps(obj))
                with self.assertRaises(ValueError):
                    checkpoint(p, k, 'test')

    def test_archive_hash_gate(self):
        with TemporaryDirectory() as d:
            path = Path(d)
            (path/'manifest.json').write_bytes((OUT/'manifest.json').read_bytes())
            (path/ARCHIVE).write_bytes((OUT/ARCHIVE).read_bytes()[:-1])
            with self.assertRaises(ValueError):
                load(path)
