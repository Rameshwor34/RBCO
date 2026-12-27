"""Recompute a stored experiment cell and compare it to the stored rows.

A results file is only evidence if the numbers in it can be reproduced. This
module rebuilds one cell from the manifest, runs the same comparison, and
reports every field that differs between the stored row and the fresh
result: the risk bounds as stored rational strings, the status, and the
grant counts.

It does not repair the file, and it does not decide that a difference is
harmless. A stored run either reproduces or it does not.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, Mapping

from rbco.attackers import DEFAULT_ATTACKER
from rbco.baselines import compare_baselines, compare_registered_baselines
from rbco.experiments.runner import (
    MANIFEST_NAME,
    RESULTS_NAME,
    Cell,
    SCHEMA_VERSION,
    baseline_sample_seed,
    git_commit,
    problem_for_scenario,
    read_results,
)

COMPARED_FIELDS_V2 = (
    "nominal_risk",
    "lower_bound",
    "upper_bound",
    "status",
    "grants_per_transition",
)
COMPARED_FIELDS_V3 = COMPARED_FIELDS_V2 + (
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


@dataclass(frozen=True, slots=True)
class FieldMismatch:
    """One stored value that a recomputation does not reproduce."""

    method: str
    field: str
    stored: str
    recomputed: str

    def as_dict(self) -> dict[str, str]:
        return {
            "method": self.method,
            "field": self.field,
            "stored": self.stored,
            "recomputed": self.recomputed,
        }


@dataclass(frozen=True, slots=True)
class ReplayReport:
    """The outcome of replaying one cell."""

    fingerprint: str
    family: str
    seed: int
    methods: tuple[str, ...]
    mismatches: tuple[FieldMismatch, ...]

    @property
    def matches(self) -> bool:
        return not self.mismatches


def _pair(value: Fraction) -> str:
    """Format a fraction exactly as the runner stores it."""

    return f"{value.numerator}/{value.denominator}"


def _manifest(directory: Path) -> dict[str, Any]:
    path = directory / MANIFEST_NAME

    if not path.is_file():
        raise FileNotFoundError(f"No manifest at {path}.")

    return json.loads(path.read_text(encoding="utf-8"))


def _tolerance(manifest: Mapping[str, Any]) -> Fraction:
    pair = manifest.get("config", {}).get("absolute_tolerance")

    if not isinstance(pair, list) or len(pair) != 2:
        raise ValueError("The manifest has no usable absolute_tolerance.")

    numerator, denominator = pair

    if not isinstance(numerator, int) or not isinstance(denominator, int):
        raise ValueError("The manifest tolerance must be two integers.")

    if denominator == 0 or numerator <= 0:
        raise ValueError("The manifest tolerance must be a positive ratio.")

    return Fraction(numerator, denominator)


@dataclass(frozen=True, slots=True)
class RunVerification:
    """The outcome of replaying every cell of one stored run."""

    directory: Path
    recorded_commit: str
    current_commit: str
    cells: tuple[ReplayReport, ...]

    @property
    def matches(self) -> bool:
        return all(report.matches for report in self.cells)

    @property
    def mismatched_cells(self) -> tuple[ReplayReport, ...]:
        return tuple(report for report in self.cells if not report.matches)



def _cells(manifest: Mapping[str, Any]) -> list[Cell]:
    entries = manifest.get("cells")

    if not isinstance(entries, list) or not entries:
        raise ValueError("The manifest lists no cells.")

    cells = []

    for entry in entries:
        family = entry.get("family")
        seed = entry.get("seed")
        parameters = entry.get("parameters", {})

        if not isinstance(family, str) or not isinstance(seed, int):
            raise ValueError(
                "A manifest cell has no usable family and seed."
            )

        cells.append(
            Cell(
                family,
                seed,
                dict(parameters),
                entry.get("attacker", DEFAULT_ATTACKER),
                entry.get("attacker_size", 1),
                entry.get("attacker_seed", 0),
            )
        )

    return cells


def _cell(
    manifest: Mapping[str, Any],
    fingerprint: str | None,
) -> Cell:
    cells = _cells(manifest)

    if fingerprint is None:
        return cells[0]

    for cell in cells:
        if cell.fingerprint == fingerprint:
            return cell

    raise ValueError(f"No cell with fingerprint {fingerprint!r}.")


def replay_cell(
    run_directory: str | Path,
    fingerprint: str | None = None,
) -> ReplayReport:
    """Recompute one stored cell, or the first cell when none is named."""

    directory = Path(run_directory)
    manifest = _manifest(directory)
    cell = _cell(manifest, fingerprint)
    scenario, _ = cell.build_with_attacker()
    problem = problem_for_scenario(scenario)
    if manifest.get("schema_version") == SCHEMA_VERSION:
        config = manifest.get("config", {})
        alpha_pair = config.get("baseline_cvar_alpha", [9, 10])
        comparison = compare_registered_baselines(
            problem,
            _tolerance(manifest),
            seed=cell.seed,
            sample_seed=baseline_sample_seed(
                cell,
                config.get("baseline_seed", 0),
            ),
            sample_count=config.get("baseline_sample_count", 30),
            cvar_alpha=Fraction(*alpha_pair),
        )
        compared_fields = COMPARED_FIELDS_V3
    else:
        comparison = compare_baselines(problem, _tolerance(manifest))
        compared_fields = COMPARED_FIELDS_V2

    results_path = directory / RESULTS_NAME
    stored_rows = read_results(results_path)

    stored_rows = [
        row for row in stored_rows
        if row["cell_fingerprint"] == cell.fingerprint
    ]
    if not stored_rows:
        raise ValueError(f"The results file has no rows for cell {cell.fingerprint!r}.")
    stored = {row["method"]: row for row in stored_rows}
    expected_methods = tuple(result.name for result in comparison.results)

    if "methods" in manifest:
        declared = manifest["methods"]
        if not isinstance(declared, list) or declared != list(expected_methods):
            raise ValueError(
                "Manifest method list differs from the registered method count/order."
            )

    duplicates = sorted(
        method for method in set(row["method"] for row in stored_rows)
        if sum(row["method"] == method for row in stored_rows) != 1
    )
    if duplicates:
        raise ValueError(f"Results contain duplicate method rows: {duplicates}")

    mismatches: list[FieldMismatch] = []
    if set(stored) != set(expected_methods):
        extra = sorted(set(stored) - set(expected_methods))
        if extra:
            mismatches.append(
                FieldMismatch(extra[0], "method", "unexpected", "absent")
            )

    methods: list[str] = []

    for result in comparison.results:
        methods.append(result.name)
        row = stored.get(result.name)

        if row is None:
            mismatches.append(
                FieldMismatch(result.name, "method", "absent", "present")
            )
            continue

        expected = {
            "nominal_risk": _pair(result.nominal_risk),
            "lower_bound": _pair(result.lower_bound),
            "upper_bound": _pair(result.upper_bound),
            "status": result.certificate.status,
            "grants_per_transition": json.dumps(
                [
                    len(allocation.grants)
                    for allocation in result.schedule.allocations
                ]
            ),
        }

        if manifest.get("schema_version") == SCHEMA_VERSION:
            expected.update(
                {
                    "selection_objective": (
                        result.selection_objective
                        if result.selection_score is not None
                        else ""
                    ),
                    "selection_score": (
                        _pair(result.selection_score)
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
                        _pair(result.selection_alpha)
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
                        _pair(result.task_utility)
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

        for field in compared_fields:
            if row.get(field) != expected[field]:
                mismatches.append(
                    FieldMismatch(
                        result.name,
                        field,
                        str(row.get(field)),
                        expected[field],
                    )
                )

    return ReplayReport(
        fingerprint=cell.fingerprint,
        family=cell.family,
        seed=cell.seed,
        methods=tuple(methods),
        mismatches=tuple(mismatches),
    )


def verify_run(run_directory: str | Path) -> RunVerification:
    """Replay every cell of a stored run and report what reproduces.

    One cell at a time is not enough to answer "is this run honest?". This
    walks the manifest's cell list in order, so the count of verified cells
    is the count the manifest declares, not the count the results file
    happens to hold.
    """

    directory = Path(run_directory)
    manifest = _manifest(directory)
    cells = _cells(manifest)
    recorded = manifest.get("commit", "unknown")

    return RunVerification(
        directory=directory,
        recorded_commit=recorded if isinstance(recorded, str) else "unknown",
        current_commit=git_commit(),
        cells=tuple(
            replay_cell(directory, cell.fingerprint) for cell in cells
        ),
    )
