"""The static page: served, self-contained, and wired to the API.

These fixtures check the served bytes, not a rendered page. No browser was
opened, so nothing here claims that the drawing looks right; it claims that
the page exists, needs no network, and calls the routes this server has.
"""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from rbco.command_center import ApiError, RunStore, handle
from rbco.command_center.api import text_asset


class TestServedAssets(unittest.TestCase):

    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.store = RunStore(Path(self._temporary.name))

    def tearDown(self):
        self._temporary.cleanup()

    def get(self, path):
        return handle(self.store, "GET", path)

    def test_the_index_is_html(self):
        status, payload = self.get("/")

        self.assertEqual(status, 200)
        self.assertEqual(payload["content_type"], "text/html; charset=utf-8")
        self.assertTrue(payload["text"].lstrip().startswith("<!doctype html>"))
        self.assertIn("<title>RBCO Command Center</title>", payload["text"])

    def test_the_index_has_the_drawing_surfaces(self):
        _, payload = self.get("/")

        for identifier in (
            "network", "timeline", "probabilities", "grants", "risk",
            "utility", "decision", "provenance", "step", "event-log",
        ):
            with self.subTest(identifier=identifier):
                self.assertIn(f'id="{identifier}"', payload["text"])

    def test_the_script_is_served(self):
        status, payload = self.get("/app.js")

        self.assertEqual(status, 200)
        self.assertEqual(
            payload["content_type"],
            "text/javascript; charset=utf-8",
        )
        self.assertIn("use strict", payload["text"])

    def test_the_page_calls_only_routes_this_server_offers(self):
        _, page = self.get("/")
        _, script = self.get("/app.js")

        self.assertIn("/app.js", page["text"])
        self.assertIn("/api/event-logs", script["text"])
        self.assertIn("/projection?step=", script["text"])
        self.assertNotIn("/api/scenarios", script["text"])
        self.assertNotIn("seededRandom", script["text"])

    def test_nothing_is_loaded_from_the_network(self):
        for path in ("/", "/app.js"):
            with self.subTest(path=path):
                _, payload = self.get(path)
                text = payload["text"]
                self.assertNotIn("http://", text)
                self.assertNotIn("https://", text)
                self.assertNotIn("cdn", text.lower())

    def test_the_script_is_balanced_and_replays_stored_outcomes(self):
        _, payload = self.get("/app.js")
        text = payload["text"]

        self.assertEqual(text.count("{"), text.count("}"))
        self.assertEqual(text.count("("), text.count(")"))
        self.assertIn("event.edge_outcomes", text)
        self.assertIn("event.compromised_after", text)
        self.assertIn("No transition is generated in the browser", self.get("/")[1]["text"])

    def test_index_html_is_an_alias(self):
        status, payload = self.get("/index.html")

        self.assertEqual(status, 200)
        self.assertIn("<!doctype html>", payload["text"])

    def test_an_unknown_asset_is_not_served(self):
        with self.assertRaises(ApiError):
            text_asset("/missing.js")


if __name__ == "__main__":
    unittest.main()
