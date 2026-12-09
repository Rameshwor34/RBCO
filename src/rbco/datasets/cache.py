"""A checksummed, size-accounted view of a local data directory.

Datasets stay out of git and count against a storage budget. This module
answers three questions about a directory without touching the network:
what is in it, what is each file's SHA-256 and size, and does the total fit
under the budget.

The ceiling is the programme's 120 GB hard limit; the warning threshold is
the 110 GB working limit. Both are byte counts of the files that were
scanned, not of the volume they sit on, so unrelated disk use cannot move
the answer.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

GIB = 1024**3
STORAGE_CEILING_BYTES = 120 * GIB
STORAGE_WARNING_BYTES = 110 * GIB
CHUNK_BYTES = 1024 * 1024


def checksum_file(path: str | Path) -> str:
    """Return the SHA-256 hex digest of a file, read in chunks."""

    source = Path(path)

    if not source.is_file():
        raise FileNotFoundError(f"No file at {source}.")

    digest = hashlib.sha256()

    with source.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_BYTES)

            if not chunk:
                break

            digest.update(chunk)

    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class CacheEntry:
    """One scanned file: its path, digest and size."""

    relative_path: str
    sha256: str
    bytes: int

    def __post_init__(self) -> None:
        if not self.relative_path:
            raise ValueError("relative_path must not be empty.")

        if len(self.sha256) != 64:
            raise ValueError("sha256 must be a SHA-256 hex digest.")

        if self.bytes < 0:
            raise ValueError("bytes must be non-negative.")


@dataclass(frozen=True, slots=True)
class CacheReport:
    """The scan result and its relation to the storage budget."""

    root: Path
    entries: tuple[CacheEntry, ...]
    total_bytes: int
    ceiling_bytes: int = STORAGE_CEILING_BYTES
    warning_bytes: int = STORAGE_WARNING_BYTES

    def __post_init__(self) -> None:
        if self.total_bytes < 0:
            raise ValueError("total_bytes must be non-negative.")

        if not 0 < self.warning_bytes <= self.ceiling_bytes:
            raise ValueError(
                "The warning threshold must lie between zero and the "
                "ceiling."
            )

        if self.total_bytes != sum(entry.bytes for entry in self.entries):
            raise ValueError(
                "total_bytes must equal the sum of the entry sizes."
            )

    @property
    def within_ceiling(self) -> bool:
        return self.total_bytes <= self.ceiling_bytes

    @property
    def within_warning(self) -> bool:
        return self.total_bytes <= self.warning_bytes

    @property
    def file_count(self) -> int:
        return len(self.entries)

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-ready summary, without per-file rows."""

        return {
            "root": str(self.root),
            "file_count": self.file_count,
            "total_bytes": self.total_bytes,
            "ceiling_bytes": self.ceiling_bytes,
            "warning_bytes": self.warning_bytes,
            "within_ceiling": self.within_ceiling,
            "within_warning": self.within_warning,
            "entries": [
                {
                    "relative_path": entry.relative_path,
                    "sha256": entry.sha256,
                    "bytes": entry.bytes,
                }
                for entry in self.entries
            ],
        }


def scan_directory(
    root: str | Path,
    *,
    ceiling_bytes: int = STORAGE_CEILING_BYTES,
    warning_bytes: int = STORAGE_WARNING_BYTES,
) -> CacheReport:
    """Checksum every regular file under ``root`` and total its size."""

    directory = Path(root)

    if not directory.is_dir():
        raise FileNotFoundError(f"No directory at {directory}.")

    if not 0 < warning_bytes <= ceiling_bytes:
        raise ValueError(
            "warning_bytes must lie between zero and ceiling_bytes."
        )

    entries = []

    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue

        entries.append(
            CacheEntry(
                relative_path=path.relative_to(directory).as_posix(),
                sha256=checksum_file(path),
                bytes=path.stat().st_size,
            )
        )

    return CacheReport(
        root=directory,
        entries=tuple(entries),
        total_bytes=sum(entry.bytes for entry in entries),
        ceiling_bytes=ceiling_bytes,
        warning_bytes=warning_bytes,
    )
