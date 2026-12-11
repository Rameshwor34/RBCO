"""Build and verify a compact bundle from one stored experiment run.

The bundle contains the source manifest, a report and assets regenerated
from the stored results. It records the source result digest without copying
the potentially large results file. A standard SHA-256 index covers every
bundle file except the index itself.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile
from typing import Any, Mapping

from rbco.experiments.runner import MANIFEST_NAME, RESULTS_NAME
from rbco.figures.evidence import write_run_assets
from rbco.figures.report import write_run_report

CHECKSUMS_NAME = "checksums.sha256"
BUNDLE_MANIFEST_NAME = "bundle.json"
REQUIRED_FILES = frozenset(
    {
        MANIFEST_NAME,
        BUNDLE_MANIFEST_NAME,
        "report.md",
        "figures/baseline-comparison.svg",
        "figures/baseline-comparison.tex",
    }
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def _is_sha256(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)
    )


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


def _bundle_files(root: Path) -> list[Path]:
    files = []

    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Bundle contains a symlink: {path.relative_to(root)}.")
        if path.is_file() and path != root / CHECKSUMS_NAME:
            files.append(path)

    return files


def _write_checksums(root: Path) -> Path:
    index = root / CHECKSUMS_NAME
    lines = [
        f"{_sha256(path)}  {path.relative_to(root).as_posix()}"
        for path in _bundle_files(root)
    ]
    index.write_text("\n".join(lines) + "\n", encoding="ascii")
    return index


def verify_bundle(
    bundle_directory: str | Path,
    *,
    source_run: str | Path | None = None,
) -> Mapping[str, Any]:
    """Verify a bundle and optionally bind it to the original stored run."""

    root = Path(bundle_directory).resolve()

    if not root.is_dir():
        raise FileNotFoundError(f"No bundle directory at {root}.")

    index = root / CHECKSUMS_NAME

    if not index.is_file():
        raise FileNotFoundError(f"No checksum index at {index}.")

    expected: dict[str, str] = {}

    for line_number, line in enumerate(
        index.read_text(encoding="ascii").splitlines(), 1
    ):
        if not line:
            continue
        try:
            digest, name = line.split("  ", 1)
        except ValueError as error:
            raise ValueError(f"Malformed checksum entry on line {line_number}.") from error

        relative = PurePosixPath(name)
        if (
            not _is_sha256(digest)
            or relative.is_absolute()
            or "\\" in name
            or str(relative) != name
            or not relative.parts
            or any(part in ("", ".", "..") for part in relative.parts)
            or name == CHECKSUMS_NAME
        ):
            raise ValueError(f"Invalid checksum entry on line {line_number}.")
        if name in expected:
            raise ValueError(f"Duplicate checksum entry for {name}.")
        expected[name] = digest

    actual_files = _bundle_files(root)
    actual = {path.relative_to(root).as_posix() for path in actual_files}
    if actual != set(expected):
        missing = sorted(set(expected) - actual)
        unindexed = sorted(actual - set(expected))
        raise ValueError(
            f"Bundle inventory does not match checksums (missing={missing}, "
            f"unindexed={unindexed})."
        )
    if not REQUIRED_FILES.issubset(actual):
        missing = sorted(REQUIRED_FILES - actual)
        raise ValueError(f"Bundle is missing required files: {missing}.")

    for path in actual_files:
        name = path.relative_to(root).as_posix()
        resolved = path.resolve()
        if not _is_within(resolved, root):
            raise ValueError(f"Bundle file escapes its directory: {name}.")
        actual_digest = _sha256(path)
        if actual_digest != expected[name]:
            raise ValueError(f"Checksum mismatch for {name}.")

    provenance = json.loads(
        (root / BUNDLE_MANIFEST_NAME).read_text(encoding="utf-8")
    )
    if not isinstance(provenance, dict):
        raise ValueError("The bundle manifest must be a JSON object.")
    if provenance.get("schema_version") != 1:
        raise ValueError("Unsupported bundle manifest schema version.")
    if not _is_sha256(provenance.get("source_manifest_sha256")):
        raise ValueError("The bundle manifest has an invalid source manifest digest.")
    if _sha256(root / MANIFEST_NAME) != provenance["source_manifest_sha256"]:
        raise ValueError("The bundled run manifest does not match its provenance digest.")

    payload_files = provenance.get("payload_files")
    expected_payloads = actual - {BUNDLE_MANIFEST_NAME}
    if (
        not isinstance(payload_files, list)
        or any(not isinstance(name, str) for name in payload_files)
        or len(set(payload_files)) != len(payload_files)
        or set(payload_files) != expected_payloads
    ):
        raise ValueError("The bundle manifest payload inventory does not match its files.")

    source_results_record = provenance.get("source_results")
    if not isinstance(source_results_record, dict):
        raise ValueError("The bundle manifest has no source results record.")
    source_size = source_results_record.get("size_bytes")
    if (
        source_results_record.get("name") != RESULTS_NAME
        or not _is_sha256(source_results_record.get("sha256"))
        or not isinstance(source_size, int)
        or isinstance(source_size, bool)
        or source_size < 0
    ):
        raise ValueError("The bundle manifest source results record is invalid.")

    source_verified = False
    if source_run is not None:
        source = Path(source_run).resolve()
        source_manifest = source / MANIFEST_NAME
        source_results = source / RESULTS_NAME
        if (
            not source.is_dir()
            or not source_manifest.is_file()
            or not source_results.is_file()
        ):
            raise FileNotFoundError(
                f"No complete source run at {source}; expected manifest and results."
            )
        if _sha256(source_manifest) != provenance["source_manifest_sha256"]:
            raise ValueError("The source run manifest does not match the bundle.")
        if _sha256(source_results) != source_results_record["sha256"]:
            raise ValueError("The source run results do not match the bundle.")
        if source_results.stat().st_size != source_size:
            raise ValueError("The source run results size does not match the bundle.")
        source_verified = True

    return {
        "path": str(root),
        "files": len(actual_files),
        "source_verified": source_verified,
    }


def _build_contents(run: Path, destination: Path) -> Mapping[str, Any]:
    manifest = run / MANIFEST_NAME
    results = run / RESULTS_NAME
    if not manifest.is_file():
        raise FileNotFoundError(f"No run manifest at {manifest}.")
    if not results.is_file():
        raise FileNotFoundError(f"No stored results at {results}.")

    shutil.copyfile(manifest, destination / MANIFEST_NAME)
    write_run_report(results, destination / "report.md")
    assets = write_run_assets(results, destination / "figures")
    files = [
        MANIFEST_NAME,
        "report.md",
        *(f"figures/{path.name}" for path in assets.values()),
    ]
    provenance = {
        "schema_version": 1,
        "source_run": run.name,
        "source_manifest_sha256": _sha256(manifest),
        "source_results": {
            "name": RESULTS_NAME,
            "sha256": _sha256(results),
            "size_bytes": results.stat().st_size,
        },
        "payload_files": files,
        "checksums_file": CHECKSUMS_NAME,
    }
    (destination / BUNDLE_MANIFEST_NAME).write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    _write_checksums(destination)
    return provenance


def build_bundle(
    run_directory: str | Path,
    output_directory: str | Path,
) -> Mapping[str, Any]:
    """Create a new checksummed bundle from one existing stored run."""

    run = Path(run_directory).resolve()
    destination = Path(output_directory).resolve()
    if not run.is_dir():
        raise FileNotFoundError(f"No run directory at {run}.")
    if _is_within(destination, run) or _is_within(run, destination):
        raise ValueError("The bundle directory and source run must be separate.")
    if destination.exists():
        raise FileExistsError(f"Bundle output already exists: {destination}.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=f".{destination.name}.tmp-",
        dir=destination.parent,
    ) as temporary:
        temporary_path = Path(temporary)
        provenance = _build_contents(run, temporary_path)
        verification = verify_bundle(temporary_path, source_run=run)
        os.rename(temporary_path, destination)

    return {
        "path": str(destination),
        "files": verification["files"],
        "source_run": provenance["source_run"],
        "source_verified": verification["source_verified"],
    }
