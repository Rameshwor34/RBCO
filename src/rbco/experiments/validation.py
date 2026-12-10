"""Validate the schema and the values of a stored results file.

``read_results`` checks the header and stops there. Downstream code then
assumes that every risk column holds a rational, that every status is one
the certificate can produce, and that each (cell, method) pair appears once.
A malformed file that passed the header check used to fail much later, in
statistics or in a figure, with a message that named no row.

This module reports every problem with its row number, so one run of the
check finds all of them. It reads the file and returns issues; it never
edits, repairs or rewrites anything.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from rbco.attackers import ATTACKER_MODES
from rbco.experiments.runner import CSV_FIELDS, SCHEMA_VERSION, GridConfig

CERTIFICATE_STATUSES = (
    "exact_optimum",
    "epsilon_optimal",
    "resource_limit",
)
RISK_FIELDS = ("nominal_risk", "lower_bound", "upper_bound")


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """One problem in a results or manifest file."""

    row: int | None
    field: str
    message: str
    location: str = ""

    def as_dict(self) -> dict[str, object]:
        return {
            "row": self.row,
            "field": self.field,
            "message": self.message,
            "location": self.location,
        }

    def __str__(self) -> str:
        if self.location:
            label = self.location
        else:
            label = "header" if self.row is None else f"row {self.row}"

        return f"{label}: {self.field}: {self.message}"


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """What validation found, and how much it looked at."""

    path: Path
    rows: int
    issues: tuple[ValidationIssue, ...]

    @property
    def ok(self) -> bool:
        return not self.issues


def _fraction_issue(value: str) -> str | None:
    try:
        parsed = Fraction(value)
    except (ValueError, ZeroDivisionError):
        return f"not a rational: {value!r}"

    if not 0 <= parsed <= 1:
        return f"outside [0, 1]: {value!r}"

    return None


def _grants_issue(value: str) -> str | None:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return f"not JSON: {value!r}"

    if not isinstance(parsed, list) or not parsed:
        return f"not a nonempty list: {value!r}"

    for item in parsed:
        if type(item) is not int or item < 0:
            return f"not a list of nonnegative integers: {value!r}"

    return None


def _parameters_issue(value: str) -> str | None:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return f"not JSON: {value!r}"

    if not isinstance(parsed, dict):
        return f"not an object: {value!r}"

    for key, item in parsed.items():
        if not isinstance(key, str) or type(item) is not int:
            return f"not a mapping of names to integers: {value!r}"

    return None


MANIFEST_REQUIRED_FIELDS = (
    "schema_version",
    "config",
    "cells",
    "cell_count",
    "commit",
    "package_version",
    "python",
    "platform",
    "created_at",
    "results_path",
    "manifest_path",
)


def _manifest_issue(field: str, message: str) -> ValidationIssue:
    return ValidationIssue(None, field, message, location="manifest")


def _cell_issue(index: int, field: str, message: str) -> ValidationIssue:
    return ValidationIssue(
        index,
        field,
        message,
        location=f"manifest cell {index}",
    )


def _validate_manifest_cells(cells: object) -> list[ValidationIssue]:
    if not isinstance(cells, list):
        return [_manifest_issue("cells", "must be a list of cell requests")]

    issues = []

    for index, cell in enumerate(cells, start=1):
        if not isinstance(cell, dict):
            issues.append(_cell_issue(index, "cell", "must be an object"))
            continue

        family = cell.get("family")
        if not isinstance(family, str) or not family:
            issues.append(_cell_issue(index, "family", "must be a nonempty string"))

        seed = cell.get("seed")
        if isinstance(seed, bool) or not isinstance(seed, int):
            issues.append(_cell_issue(index, "seed", "must be an integer"))

        parameters = cell.get("parameters")
        if not isinstance(parameters, dict):
            issues.append(_cell_issue(index, "parameters", "must be an object"))
            continue

        for name, value in parameters.items():
            if not isinstance(name, str) or type(value) is not int:
                issues.append(
                    _cell_issue(
                        index,
                        "parameters",
                        "must map names to integers",
                    )
                )
                break

        if cell.get("attacker", "none") not in ATTACKER_MODES:
            issues.append(
                _cell_issue(
                    index,
                    "attacker",
                    f"unknown attacker: {cell.get('attacker')!r}",
                )
            )

        for name in ("attacker_size", "attacker_seed"):
            if name in cell and type(cell[name]) is not int:
                issues.append(
                    _cell_issue(index, name, "must be an integer")
                )

    return issues


def _validate_manifest_config(
    config: object,
    cells: object,
) -> list[ValidationIssue]:
    if not isinstance(config, dict):
        return [_manifest_issue("config", "must be an object")]

    try:
        grid = GridConfig(
            families=tuple(config["families"]),
            seeds=tuple(config["seeds"]),
            family_parameters=config.get("family_parameters", {}),
            absolute_tolerance=Fraction(*config["absolute_tolerance"]),
            attacker=config.get("attacker", "none"),
            attacker_size=config.get("attacker_size", 1),
            attacker_seed=config.get("attacker_seed", 0),
        )
    except (KeyError, TypeError, ValueError) as error:
        return [_manifest_issue("config", f"cannot be read: {error}")]

    if not isinstance(cells, list):
        return []

    if [cell.request() for cell in grid.cells()] != cells:
        return [
            _manifest_issue(
                "config",
                "the declared config does not reproduce the declared cells",
            )
        ]

    return []


def validate_manifest(manifest_path: str | Path) -> ValidationReport:
    """Return every problem in a run manifest, with its field name.

    The manifest says what a run intended to do; the rows say what it did.
    A manifest that disagrees with its own cell list, or one a reader cannot
    rebuild the grid from, is reported here instead of during a replay.
    """

    path = Path(manifest_path)

    if not path.is_file():
        raise FileNotFoundError(f"No manifest file at {path}.")

    text = path.read_text(encoding="utf-8", errors="replace")

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        return ValidationReport(
            path,
            0,
            (_manifest_issue("json", f"invalid JSON: {error}"),),
        )

    if not isinstance(payload, dict):
        return ValidationReport(
            path,
            0,
            (_manifest_issue("json", "must be a JSON object"),),
        )

    issues: list[ValidationIssue] = []

    for name in MANIFEST_REQUIRED_FIELDS:
        if name not in payload:
            issues.append(_manifest_issue(name, "missing field"))

    if (
        "schema_version" in payload
        and payload["schema_version"] != SCHEMA_VERSION
    ):
        issues.append(
            _manifest_issue(
                "schema_version",
                f"expected {SCHEMA_VERSION!r}, "
                f"found {payload['schema_version']!r}",
            )
        )

    cells = payload.get("cells")
    issues.extend(_validate_manifest_cells(cells))
    cell_rows = len(cells) if isinstance(cells, list) else 0

    if "cell_count" in payload and payload["cell_count"] != cell_rows:
        issues.append(
            _manifest_issue(
                "cell_count",
                f"{payload['cell_count']!r} does not match {cell_rows} cells",
            )
        )

    if "config" in payload:
        issues.extend(_validate_manifest_config(payload["config"], cells))

    commit = payload.get("commit")

    if "commit" in payload and not (
        isinstance(commit, str) and commit.strip()
    ):
        issues.append(_manifest_issue("commit", "must be a nonempty string"))

    return ValidationReport(path, cell_rows, tuple(issues))


def validate_results(results_path: str | Path) -> ValidationReport:
    """Return every problem in a results file, with its row number."""

    path = Path(results_path)

    if not path.is_file():
        raise FileNotFoundError(f"No results file at {path}.")

    issues: list[ValidationIssue] = []

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames

        if header != list(CSV_FIELDS):
            issues.append(
                ValidationIssue(
                    None,
                    "header",
                    f"expected {list(CSV_FIELDS)!r}, found {header!r}",
                )
            )
            return ValidationReport(path, 0, tuple(issues))

        seen: set[tuple[str, str]] = set()
        rows = list(reader)

    for index, row in enumerate(rows, start=1):
        for field in RISK_FIELDS:
            problem = _fraction_issue(row.get(field, ""))

            if problem is not None:
                issues.append(ValidationIssue(index, field, problem))

        status = row.get("status", "")

        if status not in CERTIFICATE_STATUSES:
            issues.append(
                ValidationIssue(
                    index,
                    "status",
                    f"unknown certificate status: {status!r}",
                )
            )

        for field, check in (
            ("grants_per_transition", _grants_issue),
            ("parameters", _parameters_issue),
        ):
            problem = check(row.get(field, ""))

            if problem is not None:
                issues.append(ValidationIssue(index, field, problem))

        for field in ("cell_fingerprint", "family", "method"):
            if not row.get(field, "").strip():
                issues.append(
                    ValidationIssue(index, field, "empty value")
                )

        key = (row.get("cell_fingerprint", ""), row.get("method", ""))

        if key in seen:
            issues.append(
                ValidationIssue(
                    index,
                    "method",
                    f"duplicate row for cell {key[0]!r} "
                    f"and method {key[1]!r}",
                )
            )

        seen.add(key)

    return ValidationReport(path, len(rows), tuple(issues))
