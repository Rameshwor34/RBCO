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

from rbco.experiments.runner import CSV_FIELDS

CERTIFICATE_STATUSES = (
    "exact_optimum",
    "epsilon_optimal",
    "resource_limit",
)
RISK_FIELDS = ("nominal_risk", "lower_bound", "upper_bound")


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """One problem in a results file."""

    row: int | None
    field: str
    message: str

    def as_dict(self) -> dict[str, object]:
        return {
            "row": self.row,
            "field": self.field,
            "message": self.message,
        }

    def __str__(self) -> str:
        location = "header" if self.row is None else f"row {self.row}"

        return f"{location}: {self.field}: {self.message}"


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
