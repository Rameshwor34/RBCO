"""The README consistency check passes here and fails on a doctored copy."""

from __future__ import annotations

import contextlib
import importlib.util
import io
from pathlib import Path
import shutil
import tempfile
import unittest

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPT = REPOSITORY / "scripts" / "check_repository.py"


def _quiet(function, *arguments):
    with contextlib.redirect_stdout(io.StringIO()):
        return function(*arguments)


def _load_checks():
    spec = importlib.util.spec_from_file_location("check_repository", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestReadmeConsistency(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.checks = _load_checks()

    def setUp(self) -> None:
        self.addCleanup(self._cleanup)
        self.temporary = Path(tempfile.mkdtemp(prefix="rbco-readme-"))
        shutil.copy(REPOSITORY / "pyproject.toml", self.temporary / "pyproject.toml")
        shutil.copytree(REPOSITORY / "scripts", self.temporary / "scripts")
        self.readme = (REPOSITORY / "README.md").read_text(
            encoding="utf-8", errors="replace"
        )

    def _cleanup(self) -> None:
        shutil.rmtree(self.temporary, ignore_errors=True)

    def _write_readme(self, text: str) -> Path:
        (self.temporary / "README.md").write_text(text, encoding="utf-8")
        return self.temporary

    def test_dependency_sentence_matches_packaging(self):
        self.assertTrue(self.checks.check_readme_dependencies(REPOSITORY))

    def test_dependency_check_fails_when_readme_hides_a_dependency(self):
        doctored = self.readme.replace(
            "one runtime dependency, `numpy>=2.0,<3`, for the batched "
            "Monte Carlo estimator.",
            "no runtime dependencies.",
        )
        self.assertNotEqual(doctored, self.readme)
        self.assertFalse(
            _quiet(
                self.checks.check_readme_dependencies,
                self._write_readme(doctored),
            )
        )

    def test_structure_modules_import(self):
        self.assertTrue(self.checks.check_readme_structure_imports(REPOSITORY))

    def test_structure_check_fails_for_a_missing_module(self):
        doctored = self.readme.replace("  cli.py              ", "  ghost.py            ")
        self.assertNotEqual(doctored, self.readme)
        self.assertFalse(
            _quiet(
                self.checks.check_readme_structure_imports,
                self._write_readme(doctored),
            )
        )

    def test_both_checks_fail_on_one_doctored_copy(self):
        doctored = self.readme.replace(
            "one runtime dependency, `numpy>=2.0,<3`, for the batched "
            "Monte Carlo estimator.",
            "no runtime dependencies.",
        ).replace("  cli.py              ", "  ghost.py            ")
        root = self._write_readme(doctored)

        self.assertFalse(_quiet(self.checks.check_readme_dependencies, root))
        self.assertFalse(_quiet(self.checks.check_readme_structure_imports, root))


if __name__ == "__main__":
    unittest.main()
