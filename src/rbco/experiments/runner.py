"""Resumable experiment grid over the scenario and baseline stack.

An experiment is a grid of cells, one cell per (scenario family, seed,
parameters) request. Each cell runs the baseline comparison and writes one
CSV row per method. Two files describe a run:

- ``manifest.json``: the configuration, the seed list, the repository
  commit, package and solver identifiers, interpreter, host/hardware probe,
  canonical configuration/provenance hashes, creation time, and output paths.
  It is written before the first cell runs, so a crashed run still leaves an
  account of what it was trying to do.
- ``results.csv``: the rows. Each row carries the cell fingerprint, so a
  resumed run can skip cells that are already present.

The fingerprint is a SHA-256 over the canonical cell request, not over the
output. Resuming therefore completes the grid as configured; changing a
parameter changes the fingerprint and the cell is run again rather than
silently reused.

Results are written outside git. Nothing here writes a dataset or a
binary artifact.
"""

from __future__ import annotations

import csv
import hashlib
from itertools import combinations
import json
import os
import platform
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from rbco.attackers import (
    ATTACKER_MODES,
    DEFAULT_ATTACKER,
    FootholdChoice,
    apply_attacker,
)
from rbco.baselines import compare_registered_baselines
from rbco.baselines.sample_average import SAMPLER_VERSION
from rbco.allocations.types import CapabilityAllocation
from rbco.reallocation.search import ReallocationProblem
from rbco.scenarios.generators import Scenario, build_scenario

SCHEMA_VERSION_V1 = "rbco-experiment-v1"
SCHEMA_VERSION_V2 = "rbco-experiment-v2"
SCHEMA_VERSION = "rbco-experiment-v3"
MANIFEST_NAME = "manifest.json"
RESULTS_NAME = "results.csv"

CSV_FIELDS_V2 = (
    "cell_fingerprint",
    "family",
    "seed",
    "parameters",
    "method",
    "nominal_risk",
    "lower_bound",
    "upper_bound",
    "status",
    "grants_per_transition",
    "commit",
    "recorded_at",
)
CSV_FIELDS = CSV_FIELDS_V2 + (
    "selection_objective",
    "selection_score",
    "selection_proven",
    "selection_sample_count",
    "selection_seed",
    "selection_alpha",
    "selection_sampling",
    "risk_evidence_class",
    "selection_evidence_class",
    "task_utility",
    "task_utility_evidence_class",
    "reconfiguration_cost",
)

DEFAULT_BASELINE_SAMPLE_COUNT = 30
DEFAULT_BASELINE_SEED = 0
DEFAULT_BASELINE_CVAR_ALPHA = Fraction(9, 10)
TASK_MODEL_VERSION = "one-active-grant-per-transition-v1"

PROVENANCE_FIELDS = (
    "config_sha256",
    "seeds",
    "commit",
    "package_version",
    "python",
    "platform",
    "solver_versions",
    "hardware",
)


def _validate_attacker(strategy: object, size: object, seed: object) -> None:
    """Check one attacker selection, allowing the neutral default."""

    if not isinstance(strategy, str):
        raise TypeError("attacker must be a string.")

    if strategy not in ATTACKER_MODES:
        raise ValueError(
            f"Unknown attacker strategy: {strategy!r}. "
            f"Known strategies: {list(ATTACKER_MODES)!r}."
        )

    if isinstance(size, bool) or not isinstance(size, int):
        raise TypeError("attacker_size must be an integer.")

    if size < 1:
        raise ValueError("attacker_size must be positive.")

    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("attacker_seed must be an integer.")


@dataclass(frozen=True, slots=True)
class Cell:
    """One (family, seed, parameters, attacker) request in the grid."""

    family: str
    seed: int
    parameters: Mapping[str, int] = field(default_factory=dict)
    attacker: str = DEFAULT_ATTACKER
    attacker_size: int = 1
    attacker_seed: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.family, str):
            raise TypeError("family must be a string.")

        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise TypeError("seed must be an integer and cannot be Boolean.")

        _validate_attacker(self.attacker, self.attacker_size, self.attacker_seed)

        object.__setattr__(
            self,
            "parameters",
            MappingProxyType(dict(self.parameters)),
        )

    def request(self) -> dict[str, Any]:
        request: dict[str, Any] = {
            "family": self.family,
            "seed": self.seed,
            "parameters": dict(sorted(self.parameters.items())),
        }

        # Omitted for the neutral default so that manifests written before
        # the attacker layer existed keep the same fingerprint and validate.
        if self.attacker != DEFAULT_ATTACKER:
            request["attacker"] = self.attacker
            request["attacker_size"] = self.attacker_size
            request["attacker_seed"] = self.attacker_seed

        return request

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(
            json.dumps(
                self.request(),
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()

    def build(self) -> Scenario:
        return self.build_with_attacker()[0]

    def build_with_attacker(
        self,
    ) -> tuple[Scenario, FootholdChoice | None]:
        """Build the scenario and apply this cell's attacker, if any."""

        scenario = build_scenario(
            self.family,
            seed=self.seed,
            **dict(self.parameters),
        )
        return apply_attacker(
            scenario,
            self.attacker,
            self.attacker_size,
            seed=self.attacker_seed,
        )


@dataclass(frozen=True, slots=True)
class GridConfig:
    """The declared grid: families, seeds, per-family parameters, tolerance."""

    families: tuple[str, ...]
    seeds: tuple[int, ...]
    family_parameters: Mapping[str, Mapping[str, int]] = field(
        default_factory=dict
    )
    absolute_tolerance: Fraction = Fraction(1, 64)
    attacker: str = DEFAULT_ATTACKER
    attacker_size: int = 1
    attacker_seed: int = 0
    baseline_sample_count: int = DEFAULT_BASELINE_SAMPLE_COUNT
    baseline_seed: int = DEFAULT_BASELINE_SEED
    baseline_cvar_alpha: Fraction = DEFAULT_BASELINE_CVAR_ALPHA
    task_model: str = TASK_MODEL_VERSION

    def __post_init__(self) -> None:
        families = tuple(self.families)
        seeds = tuple(self.seeds)

        if not families:
            raise ValueError("families must not be empty.")

        if not seeds:
            raise ValueError("seeds must not be empty.")

        for name in families:
            if not isinstance(name, str):
                raise TypeError("Every family must be a string.")

        for seed in seeds:
            if isinstance(seed, bool) or not isinstance(seed, int):
                raise TypeError(
                    "Every seed must be an integer and cannot be Boolean."
                )

        parameters = {
            name: MappingProxyType(dict(values))
            for name, values in self.family_parameters.items()
        }

        unknown = set(parameters) - set(families)

        if unknown:
            raise ValueError(
                "family_parameters names families that are not in the grid: "
                f"{sorted(unknown)!r}."
            )

        if not isinstance(self.absolute_tolerance, Fraction):
            raise TypeError("absolute_tolerance must be a Fraction.")

        if self.absolute_tolerance <= 0:
            raise ValueError("absolute_tolerance must be positive.")

        _validate_attacker(self.attacker, self.attacker_size, self.attacker_seed)

        if (
            isinstance(self.baseline_sample_count, bool)
            or not isinstance(self.baseline_sample_count, int)
        ):
            raise TypeError(
                "baseline_sample_count must be an integer and cannot be Boolean."
            )
        if self.baseline_sample_count < 1:
            raise ValueError("baseline_sample_count must be at least one.")
        if isinstance(self.baseline_seed, bool) or not isinstance(self.baseline_seed, int):
            raise TypeError("baseline_seed must be an integer and cannot be Boolean.")
        if not isinstance(self.baseline_cvar_alpha, Fraction):
            raise TypeError("baseline_cvar_alpha must be a Fraction.")
        if not 0 <= self.baseline_cvar_alpha < 1:
            raise ValueError("baseline_cvar_alpha must satisfy 0 <= alpha < 1.")
        if not isinstance(self.task_model, str):
            raise TypeError("task_model must be a string.")
        if self.task_model != TASK_MODEL_VERSION:
            raise ValueError(
                f"task_model must be {TASK_MODEL_VERSION!r} for this runner."
            )

        object.__setattr__(self, "families", families)
        object.__setattr__(self, "seeds", seeds)
        object.__setattr__(self, "family_parameters", parameters)

    def cells(self) -> tuple[Cell, ...]:
        return tuple(
            Cell(
                name,
                seed,
                self.family_parameters.get(name, {}),
                self.attacker,
                self.attacker_size,
                self.attacker_seed,
            )
            for name in self.families
            for seed in self.seeds
        )

    def as_dict(self) -> dict[str, Any]:
        config: dict[str, Any] = {
            "families": list(self.families),
            "seeds": list(self.seeds),
            "family_parameters": {
                name: dict(values)
                for name, values in sorted(self.family_parameters.items())
            },
            "absolute_tolerance": [
                self.absolute_tolerance.numerator,
                self.absolute_tolerance.denominator,
            ],
            "baseline_sample_count": self.baseline_sample_count,
            "baseline_seed": self.baseline_seed,
            "baseline_cvar_alpha": [
                self.baseline_cvar_alpha.numerator,
                self.baseline_cvar_alpha.denominator,
            ],
            "task_model": self.task_model,
        }

        if self.attacker != DEFAULT_ATTACKER:
            config["attacker"] = self.attacker
            config["attacker_size"] = self.attacker_size
            config["attacker_seed"] = self.attacker_seed

        return config


@dataclass(frozen=True, slots=True)
class RunSummary:
    """What one call actually did."""

    manifest: Mapping[str, Any]
    manifest_path: Path
    results_path: Path
    cells_total: int
    cells_run: int
    cells_skipped: int
    rows_written: int
    footholds: Mapping[str, Any] = field(default_factory=dict)


def git_commit() -> str:
    """Return the current commit, or ``"unavailable"`` outside a repository."""

    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "unavailable"

    return completed.stdout.strip() or "unavailable"


def _fraction_pair(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}"


def _canonical_sha256(value: object) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def baseline_sample_seed(cell: Cell, base_seed: int) -> int:
    """Derive a distinct reproducible seed for B4 from the cell identity."""

    if not isinstance(cell, Cell):
        raise TypeError("cell must be a Cell.")
    if isinstance(base_seed, bool) or not isinstance(base_seed, int):
        raise TypeError("base_seed must be an integer and cannot be Boolean.")
    identity = {
        "schema": "rbco-b4-sampler-seed-v1",
        "base_seed": base_seed,
        "cell_fingerprint": cell.fingerprint,
    }
    return int(_canonical_sha256(identity)[:16], 16)


def config_sha256(config: Mapping[str, Any]) -> str:
    """Hash a canonical grid configuration for run provenance."""
    return _canonical_sha256(config)


def provenance_sha256(manifest: Mapping[str, Any]) -> str:
    """Hash the run identity and runtime details bound to its result rows."""
    fields = {key: manifest[key] for key in PROVENANCE_FIELDS}
    if "config_file_sha256" in manifest:
        fields["config_file_sha256"] = manifest["config_file_sha256"]
    return _canonical_sha256(fields)


def solver_versions(package_version: str) -> dict[str, Any]:
    """Describe in-package solvers and make external-solver absence explicit."""
    return {
        "in_package": {
            "allocation": {
                "implementation": "rbco.reallocation.search.solve_reallocation",
                "package_version": package_version,
            },
            "risk": {
                "implementation": "rbco.risk.robust_optimizer.maximize_robust_risk",
                "package_version": package_version,
            },
            "baseline_B4": {
                "implementation": "rbco.baselines.sample_average.sample_average_cvar_result",
                "package_version": package_version,
                "sampler": SAMPLER_VERSION,
            },
            "baseline_B5": {
                "implementation": "rbco.baselines.static_robust.static_robust_result",
                "package_version": package_version,
            },
        },
        "external": {},
    }


def hardware_provenance() -> dict[str, Any]:
    """Capture available host details without claiming unobserved devices."""
    gpu_probe: dict[str, Any] = {
        "tool": "nvidia-smi",
        "status": "unavailable",
        "devices": [],
    }
    try:
        completed = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.total",
                "--format=csv,noheader",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=3,
        )
        if completed.returncode == 0:
            devices = []
            for line in completed.stdout.splitlines():
                fields = next(csv.reader([line], skipinitialspace=True))
                if fields:
                    devices.append({
                        "name": fields[0].strip(),
                        "driver_version": fields[1].strip() if len(fields) > 1 else "unknown",
                        "memory_total": fields[2].strip() if len(fields) > 2 else "unknown",
                    })
            gpu_probe = {
                "tool": "nvidia-smi",
                "status": "reported" if devices else "empty",
                "devices": devices,
            }
        else:
            gpu_probe["status"] = "failed"
    except subprocess.TimeoutExpired:
        gpu_probe["status"] = "timeout"
    except OSError:
        pass

    return {
        "platform": platform.platform(),
        "machine": platform.machine() or "unknown",
        "processor": platform.processor() or "unknown",
        "logical_cpu_count": os.cpu_count(),
        "gpu_probe": gpu_probe,
    }


def _read_completed(
    results_path: Path,
) -> tuple[set[str], list[dict[str, str]]]:
    if not results_path.is_file():
        return set(), []

    with results_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)

        if reader.fieldnames != list(CSV_FIELDS):
            raise ValueError(
                "The results file has an unexpected schema: "
                f"{reader.fieldnames!r}."
            )

        rows = list(reader)

    return {row["cell_fingerprint"] for row in rows}, rows


def problem_for_scenario(scenario: Scenario) -> ReallocationProblem:
    """Return the synthetic task-constrained outer problem for one scenario.

    Public so that a replay can rebuild exactly the problem a run used,
    instead of copying the candidate construction and letting the two
    drift apart.
    """

    return _problem_for(scenario)


def _problem_for(scenario: Scenario) -> ReallocationProblem:
    """Build a synthetic task-constrained allocation problem.

    The current generated scenarios lack task dependency and utility tables.
    For reproducible smoke comparisons, this adapter uses the explicit proxy
    that one active capability grant at each transition completes that
    transition's task. Dynamic choices contain one active grant; fixed
    allocations are the inclusion-minimal grant sets covering every
    transition. This proxy is recorded in the run config and is not a claim
    about real workflow utility.
    """

    task_options = []
    candidates = []
    for snapshot in scenario.graph.transition_snapshots:
        available = frozenset(
            (edge.capability_owner_id, edge.capability_id)
            for edge in snapshot.propagation_edges
        )
        if not available:
            raise ValueError(
                f"Transition {snapshot.time_index} has no active task grant."
            )
        task_options.append(available)
        candidates.append(
            tuple(
                CapabilityAllocation({grant})
                for grant in sorted(available)
            )
        )

    grant_universe = tuple(sorted(set().union(*task_options)))
    if len(grant_universe) > 12:
        raise ValueError(
            "The current synthetic fixed-task candidate generator supports "
            "at most 12 distinct grants."
        )

    feasible_fixed = []
    for size in range(1, len(grant_universe) + 1):
        for subset in combinations(grant_universe, size):
            grants = frozenset(subset)
            if all(grants.intersection(options) for options in task_options):
                feasible_fixed.append(CapabilityAllocation(grants))
    static_candidates = tuple(
        candidate
        for candidate in feasible_fixed
        if not any(
            other.grants < candidate.grants
            for other in feasible_fixed
        )
    )

    return ReallocationProblem(
        graph=scenario.graph,
        uncertainty=scenario.uncertainty,
        protected_node_ids=scenario.protected_node_ids,
        initial_compromised_node_ids=scenario.initial_compromised_node_ids,
        candidates=tuple(candidates),
        task_grant_options=tuple(task_options),
        critical_task_options=tuple(frozenset(options) for options in task_options),
        static_candidates=static_candidates,
        initial_allocation=scenario.schedule.allocations[0],
    )


def execute(
    config: GridConfig,
    output_directory: str | Path,
    *,
    config_file_sha256: str | None = None,
) -> RunSummary:
    """Run every unfinished cell of the grid and return what happened."""

    if not isinstance(config, GridConfig):
        raise TypeError("config must be a GridConfig.")
    if config_file_sha256 is not None and (
        not isinstance(config_file_sha256, str)
        or len(config_file_sha256) != 64
        or any(
            character not in "0123456789abcdef"
            for character in config_file_sha256
        )
    ):
        raise ValueError("config_file_sha256 must be a SHA-256 hex digest.")

    directory = Path(output_directory)
    directory.mkdir(parents=True, exist_ok=True)

    manifest_path = directory / MANIFEST_NAME
    results_path = directory / RESULTS_NAME

    completed, existing_rows = _read_completed(results_path)
    created_at = datetime.now(timezone.utc).isoformat()
    commit = git_commit()
    config_data = config.as_dict()
    package_version = _package_version()

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "config": config_data,
        "config_sha256": config_sha256(config_data),
        "cells": [cell.request() for cell in config.cells()],
        "cell_count": len(config.cells()),
        "seeds": list(config.seeds),
        "commit": commit,
        "package_version": package_version,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "solver_versions": solver_versions(package_version),
        "hardware": hardware_provenance(),
        "created_at": created_at,
        "results_path": str(results_path),
        "manifest_path": str(manifest_path),
    }
    if config_file_sha256 is not None:
        manifest["config_file_sha256"] = config_file_sha256
    manifest["provenance_sha256"] = provenance_sha256(manifest)

    previous_footholds: dict[str, Any] = {}

    if manifest_path.is_file():
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))

        if previous.get("schema_version") != SCHEMA_VERSION:
            raise ValueError(
                "The output directory uses a different manifest schema; "
                "use a new directory for this provenance version."
            )

        if previous.get("config") != manifest["config"]:
            raise ValueError(
                "The output directory already holds a manifest for a "
                "different configuration. Use a new directory."
            )

        if previous.get("cells") != manifest["cells"] or previous.get("cell_count") != manifest["cell_count"]:
            raise ValueError(
                "The output directory manifest has cells that do not match "
                "its declared configuration. Use a new directory."
            )

        provenance_fields = [*PROVENANCE_FIELDS, "provenance_sha256"]
        if "config_file_sha256" in previous or "config_file_sha256" in manifest:
            provenance_fields.append("config_file_sha256")
        changed_provenance = [
            key
            for key in provenance_fields
            if previous.get(key) != manifest.get(key)
        ]
        if changed_provenance:
            raise ValueError(
                "The output directory has different run provenance for "
                f"{changed_provenance!r}. Use a new directory."
            )

        expected_fingerprints = {cell.fingerprint for cell in config.cells()}
        for row_number, row in enumerate(existing_rows, start=2):
            if row["commit"] != previous.get("commit"):
                raise ValueError(
                    f"Results row {row_number} has a commit that differs "
                    "from the run manifest. Use a new directory."
                )
            if row["cell_fingerprint"] not in expected_fingerprints:
                raise ValueError(
                    f"Results row {row_number} names a cell outside the "
                    "run manifest. Use a new directory."
                )

        manifest["created_at"] = previous.get("created_at", created_at)
        stored_footholds = previous.get("footholds", {})

        if isinstance(stored_footholds, dict):
            previous_footholds = dict(stored_footholds)
    else:
        if results_path.exists():
            raise ValueError(
                "The output directory has results but no manifest to bind "
                "their provenance. Use a new directory."
            )
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    cells_run = 0
    cells_skipped = 0
    rows_written = 0
    footholds: dict[str, Any] = {}

    for cell in config.cells():
        if cell.fingerprint in completed:
            cells_skipped += 1
            continue

        scenario, choice = cell.build_with_attacker()

        if choice is not None:
            footholds[cell.fingerprint] = choice.as_dict()

        problem = _problem_for(scenario)
        sample_seed = baseline_sample_seed(cell, config.baseline_seed)
        comparison = compare_registered_baselines(
            problem,
            config.absolute_tolerance,
            seed=cell.seed,
            sample_seed=sample_seed,
            sample_count=config.baseline_sample_count,
            cvar_alpha=config.baseline_cvar_alpha,
        )

        recorded_at = datetime.now(timezone.utc).isoformat()

        for result in comparison.results:
            existing_rows.append(
                {
                    "cell_fingerprint": cell.fingerprint,
                    "family": cell.family,
                    "seed": str(cell.seed),
                    "parameters": json.dumps(
                        dict(sorted(cell.parameters.items())),
                        sort_keys=True,
                    ),
                    "method": result.name,
                    "nominal_risk": _fraction_pair(result.nominal_risk),
                    "lower_bound": _fraction_pair(result.lower_bound),
                    "upper_bound": _fraction_pair(result.upper_bound),
                    "status": result.certificate.status,
                    "grants_per_transition": json.dumps(
                        [
                            len(allocation.grants)
                            for allocation in result.schedule.allocations
                        ]
                    ),
                    "commit": commit,
                    "recorded_at": recorded_at,
                    "selection_objective": (
                        result.selection_objective
                        if result.selection_score is not None
                        else ""
                    ),
                    "selection_score": (
                        _fraction_pair(result.selection_score)
                        if result.selection_score is not None
                        else ""
                    ),
                    "selection_proven": (
                        str(result.selection_proven).lower()
                        if result.selection_proven is not None
                        else ""
                    ),
                    "selection_sample_count": (
                        str(result.selection_sample_count)
                        if result.selection_sample_count is not None
                        else ""
                    ),
                    "selection_seed": (
                        str(result.selection_seed)
                        if result.selection_seed is not None
                        else ""
                    ),
                    "selection_alpha": (
                        _fraction_pair(result.selection_alpha)
                        if result.selection_alpha is not None
                        else ""
                    ),
                    "selection_sampling": result.selection_sampling or "",
                    "risk_evidence_class": "analytical_bound",
                    "selection_evidence_class": (
                        "simulation_estimate"
                        if result.selection_sampling is not None
                        else "analytical_bound"
                        if result.selection_score is not None
                        else ""
                    ),
                    "task_utility": (
                        _fraction_pair(result.task_utility)
                        if result.task_utility is not None
                        else ""
                    ),
                    "task_utility_evidence_class": (
                        "analytical_bound"
                        if result.task_utility is not None
                        else ""
                    ),
                    "reconfiguration_cost": (
                        str(result.reconfiguration_cost)
                        if result.reconfiguration_cost is not None
                        else ""
                    ),
                }
            )
            rows_written += 1

        completed.add(cell.fingerprint)
        cells_run += 1

    if rows_written or not results_path.is_file():
        with results_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(existing_rows)

    footholds = {**previous_footholds, **footholds}

    if footholds:
        manifest["footholds"] = footholds
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    return RunSummary(
        manifest=manifest,
        manifest_path=manifest_path,
        results_path=results_path,
        cells_total=len(config.cells()),
        cells_run=cells_run,
        cells_skipped=cells_skipped,
        rows_written=rows_written,
        footholds=footholds,
    )


def _package_version() -> str:
    try:
        from rbco import __version__
    except ImportError:  # pragma: no cover - the package is installed
        return "unknown"

    return str(__version__)


def read_results(results_path: str | Path) -> tuple[dict[str, str], ...]:
    """Return the stored rows, validating the header."""

    path = Path(results_path)

    if not path.is_file():
        raise FileNotFoundError(f"No results file at {path}.")

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)

        if reader.fieldnames not in (list(CSV_FIELDS), list(CSV_FIELDS_V2)):
            raise ValueError(
                "The results file has an unexpected schema: "
                f"{reader.fieldnames!r}."
            )

        rows = tuple(reader)
        if reader.fieldnames == list(CSV_FIELDS_V2):
            optional_fields = CSV_FIELDS[len(CSV_FIELDS_V2):]
            for row in rows:
                row.update({field: "" for field in optional_fields})
        return rows


def cell_requests(config: GridConfig) -> Iterable[dict[str, Any]]:
    """Return the declared requests, for a dry run."""

    if not isinstance(config, GridConfig):
        raise TypeError("config must be a GridConfig.")

    return (cell.request() for cell in config.cells())
