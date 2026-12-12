"""Installed Command Center serving command and explicit bind policy."""

from contextlib import redirect_stdout
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rbco.cli import main


class TestServeCommand(unittest.TestCase):
    def test_server_is_closed_cleanly_and_remote_binding_is_explicit(self):
        class FakeServer:
            closed = False

            def serve_forever(self):
                raise KeyboardInterrupt

            def server_close(self):
                self.closed = True

        server = FakeServer()
        with tempfile.TemporaryDirectory() as directory:
            output = StringIO()
            with patch("rbco.command_center.serve", return_value=server) as serve:
                with redirect_stdout(output):
                    result = main([
                        "serve", "--results", str(Path(directory)),
                        "--host", "0.0.0.0",
                    ])

        self.assertEqual(result, 0)
        self.assertTrue(server.closed)
        self.assertIn("0.0.0.0", output.getvalue())
        self.assertEqual(serve.call_args.kwargs["host"], "0.0.0.0")
        self.assertTrue(serve.call_args.kwargs["allow_remote"])

    def test_missing_results_root_returns_a_usage_error(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing"
            output = StringIO()
            with redirect_stderr(output):
                result = main(["serve", "--results", str(missing)])

        self.assertEqual(result, 2)
        self.assertIn("No results directory", output.getvalue())


if __name__ == "__main__":
    unittest.main()
