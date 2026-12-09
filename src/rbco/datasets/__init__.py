"""Dataset adapters and a checksummed, size-accounted local cache.

Datasets stay outside git. This package reads a documented edge-list
table into a validated scenario and reports what a local data directory
contains, with a digest per file and a total checked against the storage
ceiling.
"""

from rbco.datasets.cache import (
    GIB,
    STORAGE_CEILING_BYTES,
    STORAGE_WARNING_BYTES,
    CacheEntry,
    CacheReport,
    checksum_file,
    scan_directory,
)
from rbco.datasets.edgelist import (
    REQUIRED_COLUMNS,
    read_edge_list,
    scenario_from_edge_list,
)

__all__ = [
    "GIB",
    "STORAGE_CEILING_BYTES",
    "STORAGE_WARNING_BYTES",
    "CacheEntry",
    "CacheReport",
    "REQUIRED_COLUMNS",
    "checksum_file",
    "read_edge_list",
    "scenario_from_edge_list",
    "scan_directory",
]
