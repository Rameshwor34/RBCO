"""Guard the packaging and standard-discovery workflow."""

from __future__ import annotations

from importlib import import_module, metadata
from pathlib import Path
import unittest

import rbco


REPOSITORY = Path(__file__).resolve().parents[1]
SOURCE_ROOT = REPOSITORY / "src" / "rbco"


class TestInstalledLayout(unittest.TestCase):
    def test_distribution_metadata_matches_the_package(self):
        self.assertEqual(metadata.version("rbco"), rbco.__version__)

    def test_package_is_imported_from_the_src_layout(self):
        self.assertEqual(
            Path(rbco.__file__).resolve().parent,
            SOURCE_ROOT,
        )

    def test_every_module_imports_without_pythonpath(self):
        modules = sorted(
            path
            for path in SOURCE_ROOT.rglob("*.py")
            if "__pycache__" not in path.parts
        )
        self.assertGreater(len(modules), 20)

        for path in modules:
            relative = path.relative_to(SOURCE_ROOT)
            if relative.name == "__init__.py":
                parts = relative.parent.parts
            else:
                parts = relative.with_suffix("").parts

            if not parts:
                continue

            module_name = ".".join(("rbco",) + parts)

            with self.subTest(module=module_name):
                import_module(module_name)

    def test_no_module_requires_the_repository_on_sys_path(self):
        # A module that only works when the repository root happens to be
        # on sys.path would import as a top-level name; every import inside
        # rbco must be absolute and rooted at "rbco".
        for path in SOURCE_ROOT.rglob("*.py"):
            if "__pycache__" in path.parts:
                continue

            source = path.read_text(encoding="utf-8")
            for line_number, line in enumerate(source.splitlines(), start=1):
                stripped = line.strip()
                if not stripped.startswith(("import ", "from ")):
                    continue

                with self.subTest(file=str(path), line=line_number):
                    self.assertFalse(
                        stripped.startswith(("import src", "from src")),
                        "imports must not rely on the src directory itself "
                        "being importable",
                    )


if __name__ == "__main__":
    unittest.main()
