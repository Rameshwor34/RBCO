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

import re
import subprocess
import sys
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
        if name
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
        check_gitignore_covers_local_state(),
    ]

    failed = results.count(False)
    print(f"INFO {len(results) - failed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
