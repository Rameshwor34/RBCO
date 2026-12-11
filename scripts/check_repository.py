"""Structural repository checks.

Reads only files tracked by Git, compiles the Python sources in memory, and
prints one PASS/INFO line per check. Exit status is non-zero when any check
fails. It never contacts the network, never modifies files, and never reads
ignored paths such as the local dataset or the virtual environment.

These checks do not replace the test suite; they catch the classes of
mistake a test suite cannot see, such as a committed cache directory,
a published dataset file, or a credential pasted into a source file.
"""

from __future__ import annotations

import importlib
import importlib.util
import re
import subprocess
import sys
import tomllib
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
MAX_TRACKED_BYTES = 2 * 1024 * 1024
FORBIDDEN_DIRECTORY_NAMES = {
    "__pycache__",
    ".venv",
    "venv",
    "build",
    "dist",
    ".pytest_cache",
    ".mypy_cache",
}
FORBIDDEN_SUFFIXES = {".pyc", ".pyo", ".npy", ".npz", ".pkl", ".parquet"}
DATASET_DIRECTORY = "MachineLearningCVE"
TEXT_SUFFIXES = {
    ".py",
    ".md",
    ".toml",
    ".txt",
    ".yml",
    ".yaml",
    ".json",
    ".cfg",
    ".ini",
    ".gitignore",
}
SECRET_PATTERNS = (
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key id"),
    (
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
        "private key block",
    ),
    (re.compile(r"\bghp_[A-Za-z0-9]{30,}"), "GitHub personal access token"),
    (re.compile(r"\bsk-[A-Za-z0-9]{32,}"), "API secret key"),
)


def tracked_files() -> list[str]:
    completed = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=REPOSITORY,
        capture_output=True,
        check=True,
    )
    return [
        name
        for name in completed.stdout.decode("utf-8").split("\0")
        if name and (REPOSITORY / name).is_file()
    ]


def _report(passed: bool, message: str) -> bool:
    print(f"{'PASS' if passed else 'FAIL'} {message}")
    return passed


def check_no_cache_artefacts(files: list[str]) -> bool:
    offenders = []
    for name in files:
        parts = Path(name).parts
        if FORBIDDEN_DIRECTORY_NAMES.intersection(parts):
            offenders.append(name)
        elif Path(name).suffix in FORBIDDEN_SUFFIXES:
            offenders.append(name)
        elif ".egg-info" in name:
            offenders.append(name)

    return _report(
        not offenders,
        f"no cache, build, or binary artefacts are tracked ({len(offenders)} found"
        + (f": {offenders[:3]}" if offenders else "")
        + ")",
    )


def check_no_dataset_files(files: list[str]) -> bool:
    offenders = [
        name
        for name in files
        if DATASET_DIRECTORY in Path(name).parts
        and Path(name).suffix.lower() in {".csv", ".parquet", ".npy"}
    ]

    return _report(
        not offenders,
        "no local dataset files are tracked"
        + (f": {offenders}" if offenders else ""),
    )


def check_file_sizes(files: list[str]) -> bool:
    offenders = []
    for name in files:
        path = REPOSITORY / name
        if path.is_file() and path.stat().st_size > MAX_TRACKED_BYTES:
            offenders.append(name)

    return _report(
        not offenders,
        f"every tracked file is at most {MAX_TRACKED_BYTES // (1024 * 1024)} MiB"
        + (f"; oversized: {offenders}" if offenders else ""),
    )


def check_python_sources_compile(files: list[str]) -> bool:
    failures = []
    for name in files:
        if not name.endswith(".py"):
            continue

        path = REPOSITORY / name
        source = path.read_text(encoding="utf-8")
        try:
            compile(source, name, "exec")
        except SyntaxError as error:
            failures.append(f"{name}: {error}")

    return _report(
        not failures,
        f"every tracked Python source compiles ({failures[:2]})"
        if failures
        else "every tracked Python source compiles",
    )


def check_no_credentials(files: list[str]) -> bool:
    findings = []
    for name in files:
        path = REPOSITORY / name
        if path.suffix not in TEXT_SUFFIXES and path.name != ".gitignore":
            continue
        if not path.is_file():
            continue

        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(f"{name}: {label}")

    return _report(
        not findings,
        "no credential-like patterns in tracked text files"
        + (f": {findings}" if findings else ""),
    )


MARKDOWN_LINK = re.compile(r"\]\(([^)\s]+)\)")
BACKTICKED_PATH = re.compile(r"`([A-Za-z0-9_./-]+\.[a-z]{2,4})`")
PATH_PREFIXES = (
    "docs/",
    "src/",
    "tests/",
    "scripts/",
)


def check_documentation_paths(files: list[str]) -> bool:
    """Every repository path named in a tracked Markdown file must exist."""

    missing = []
    for name in files:
        if not name.endswith(".md"):
            continue

        path = REPOSITORY / name
        if not path.is_file():
            continue

        text = path.read_text(encoding="utf-8", errors="replace")
        candidates = {match for match in MARKDOWN_LINK.findall(text)}
        candidates |= {match for match in BACKTICKED_PATH.findall(text)}

        for candidate in sorted(candidates):
            if candidate.startswith(("http://", "https://", "#", "mailto:")):
                continue
            if any(token in candidate for token in ("<", ">", "*", "...")):
                continue
            if not candidate.startswith(PATH_PREFIXES):
                continue

            if not (REPOSITORY / candidate).exists():
                missing.append(f"{name} -> {candidate}")

    return _report(
        not missing,
        "every repository path named in tracked Markdown exists"
        + (f"; missing: {missing[:5]}" if missing else ""),
    )


STRUCTURE_HEADING = "## 4. Repository structure"
RUNTIME_DEPENDENCY_SENTENCE = re.compile(
    r"[^.\n]*runtime dependenc[^.\n]*[.]", re.IGNORECASE
)


def _read_text(root: Path, relative: str) -> str:
    path = root / relative
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def _project_dependencies(root: Path) -> list[str] | None:
    text = _read_text(root, "pyproject.toml")
    if not text:
        return None

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None

    dependencies = data.get("project", {}).get("dependencies", [])
    return [str(item) for item in dependencies]


def _distribution_name(requirement: str) -> str:
    match = re.match(r"\s*([A-Za-z0-9_.-]+)", requirement)
    return match.group(1) if match else requirement


def check_readme_dependencies(root: Path = REPOSITORY) -> bool:
    """The README dependency sentence must match ``pyproject.toml``."""

    dependencies = _project_dependencies(root)
    if dependencies is None:
        return _report(False, "pyproject.toml declares a readable dependency list")

    readme = _read_text(root, "README.md")
    match = RUNTIME_DEPENDENCY_SENTENCE.search(readme)
    if match is None:
        return _report(False, "README.md states one runtime dependency sentence")

    sentence = match.group(0).lower()
    problems = []
    claims_none = "no runtime dependencies" in sentence
    if not dependencies and not claims_none:
        problems.append("README.md claims dependencies that pyproject.toml does not")
    if dependencies and claims_none:
        problems.append("README.md says there are no runtime dependencies")
    for requirement in dependencies:
        name = _distribution_name(requirement)
        if name.lower() not in sentence:
            problems.append(f"README.md does not name {name}")

    return _report(
        not problems,
        "the README runtime dependency sentence matches pyproject.toml"
        + (f"; problems: {problems[:4]}" if problems else ""),
    )


def _structure_entries(readme: str) -> list[str]:
    """Return the repository paths listed in the README structure block."""

    start = readme.find(STRUCTURE_HEADING)
    if start < 0:
        return []

    opening = readme.find("```", start)
    if opening < 0:
        return []

    body_start = readme.find("\n", opening)
    closing = readme.find("```", body_start)
    if body_start < 0 or closing < 0:
        return []

    entries = []
    prefix = ""
    for line in readme[body_start + 1 : closing].splitlines():
        if not line.strip():
            continue

        token = line.strip().split()[0]
        if len(line) - len(line.lstrip()) == 0:
            prefix = token
            continue

        entries.append(prefix + token)

    return entries


def _module_target(entry: str) -> tuple[str, str] | None:
    if entry.startswith("src/rbco/") and entry.endswith(".py"):
        return "module", entry[len("src/") : -len(".py")].replace("/", ".")
    if entry.startswith("src/rbco/") and entry.endswith("/"):
        return "module", entry[len("src/") : -1].replace("/", ".")
    if entry.startswith("scripts/") and entry.endswith(".py"):
        return "file", entry
    return None


def _import_target(kind: str, name: str, root: Path) -> None:
    source_root = str(root / "src")
    added = source_root not in sys.path and (root / "src").is_dir()
    if added:
        sys.path.insert(0, source_root)
        importlib.invalidate_caches()

    try:
        if kind == "module":
            importlib.import_module(name)
            return

        path = root / name
        spec = importlib.util.spec_from_file_location(
            f"_readme_check_{Path(name).stem}", path
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {name}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        try:
            spec.loader.exec_module(module)
        finally:
            sys.modules.pop(spec.name, None)
    finally:
        if added:
            sys.path.remove(source_root)


def check_readme_structure_imports(root: Path = REPOSITORY) -> bool:
    """Every module named in the README structure section must import."""

    entries = _structure_entries(_read_text(root, "README.md"))
    targets = [
        target for target in (_module_target(entry) for entry in entries) if target
    ]
    if not targets:
        return _report(False, "the README structure section names modules")

    failures = []
    for kind, name in targets:
        try:
            _import_target(kind, name, root)
        except Exception as error:  # any failure at import time is a finding
            failures.append(f"{name}: {type(error).__name__}")

    return _report(
        not failures,
        f"all {len(targets)} modules named in the README structure section import"
        + (f"; failures: {failures[:4]}" if failures else ""),
    )


def check_gitignore_covers_local_state() -> bool:
    path = REPOSITORY / ".gitignore"
    if not path.is_file():
        return _report(False, ".gitignore is missing")

    entries = {
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    required = {".venv/", "__pycache__/", "*.egg-info/", "/MachineLearningCVE/*.csv"}
    missing = sorted(required - entries)

    return _report(
        not missing,
        ".gitignore covers the virtual environment, caches, egg-info, and "
        "the local dataset" + (f"; missing: {missing}" if missing else ""),
    )


def check_generated_status_is_current() -> bool:
    """Generated status/backlog must be bound to the current source tree."""
    try:
        from project_status import check_generated_status

        current = check_generated_status()
    except Exception as error:
        return _report(False, f"generated status check runs ({type(error).__name__})")

    return _report(
        current,
        "generated status and backlog match the current source snapshot",
    )


def main() -> int:
    files = tracked_files()
    print(f"INFO {len(files)} tracked files")

    results = [
        check_no_cache_artefacts(files),
        check_no_dataset_files(files),
        check_file_sizes(files),
        check_python_sources_compile(files),
        check_no_credentials(files),
        check_documentation_paths(files),
        check_readme_dependencies(),
        check_readme_structure_imports(),
        check_gitignore_covers_local_state(),
        check_generated_status_is_current(),
    ]

    failed = results.count(False)
    print(f"INFO {len(results) - failed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
