"""Guard the curated public API surface."""

from __future__ import annotations

from importlib import import_module
import unittest


class TestPublicApi(unittest.TestCase):
    def test_public_api_is_importable_and_complete(self):
        api = import_module("rbco.api")

        self.assertGreaterEqual(len(api.__all__), 40)
        self.assertEqual(len(api.__all__), len(set(api.__all__)))
        for name in api.__all__:
            with self.subTest(name=name):
                self.assertTrue(hasattr(api, name))


if __name__ == "__main__":
    unittest.main()
