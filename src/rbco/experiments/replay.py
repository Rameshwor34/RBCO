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
from rbco.baselines import compare_baselines
from rbco.experiments.runner import (
    MANIFEST_NAME,
    RESULTS_NAME,
    Cell,
    git_commit,
    problem_for_scenario,
    read_results,
)

COMPARED_FIELDS = (
    "nominal_risk",
    "lower_bound",
    "upper_bound",
    "status",
    "grants_per_transition",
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
    scenario = cell.build()
    comparison = compare_baselines(
        problem_for_scenario(scenario),
        _tolerance(manifest),
    )

    results_path = directory / RESULTS_NAME
    stored_rows = read_results(results_path)

    stored = {
        row["method"]: row
        for row in stored_rows
        if row["cell_fingerprint"] == cell.fingerprint
    }

    if not stored:
        raise ValueError(
            f"The results file has no rows for cell {cell.fingerprint!r}."
        )

    mismatches: list[FieldMismatch] = []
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

        for field in COMPARED_FIELDS:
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
