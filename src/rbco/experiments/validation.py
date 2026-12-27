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
from rbco.experiments.runner import (
    CSV_FIELDS,
    CSV_FIELDS_V2,
    PROVENANCE_FIELDS,
    SCHEMA_VERSION,
    SCHEMA_VERSION_V1,
    SCHEMA_VERSION_V2,
    TASK_MODEL_VERSION,
    GridConfig,
    config_sha256,
    provenance_sha256,
)

CERTIFICATE_STATUSES = (
    "exact_optimum",
    "epsilon_optimal",
    "resource_limit",
)
RISK_FIELDS = ("nominal_risk", "lower_bound", "upper_bound")
EVIDENCE_CLASSES = (
    "formal_guarantee",
    "analytical_bound",
    "simulation_estimate",
    "observed_result",
)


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


MANIFEST_V1_REQUIRED_FIELDS = (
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
MANIFEST_REQUIRED_FIELDS = MANIFEST_V1_REQUIRED_FIELDS + (
    "config_sha256",
    "seeds",
    "solver_versions",
    "hardware",
    "provenance_sha256",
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
            baseline_sample_count=config.get("baseline_sample_count", 30),
            baseline_seed=config.get("baseline_seed", 0),
            baseline_cvar_alpha=Fraction(
                *config.get("baseline_cvar_alpha", [9, 10])
            ),
            task_model=config.get("task_model", TASK_MODEL_VERSION),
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

    schema_version = payload.get("schema_version")
    if schema_version == SCHEMA_VERSION_V1:
        required_fields = MANIFEST_V1_REQUIRED_FIELDS
    else:
        required_fields = MANIFEST_REQUIRED_FIELDS

    for name in required_fields:
        if name not in payload:
            issues.append(_manifest_issue(name, "missing field"))

    if schema_version not in (
        SCHEMA_VERSION_V1,
        SCHEMA_VERSION_V2,
        SCHEMA_VERSION,
    ):
        issues.append(
            _manifest_issue(
                "schema_version",
                f"expected {SCHEMA_VERSION_V1!r}, {SCHEMA_VERSION_V2!r}, "
                f"or {SCHEMA_VERSION!r}, "
                f"found {schema_version!r}",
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

    if schema_version in (SCHEMA_VERSION_V2, SCHEMA_VERSION):
        _validate_v2_provenance(payload, issues)

    commit = payload.get("commit")

    if "commit" in payload and not (
        isinstance(commit, str) and commit.strip()
    ):
        issues.append(_manifest_issue("commit", "must be a nonempty string"))

    return ValidationReport(path, cell_rows, tuple(issues))


def _validate_v2_provenance(
    payload: dict[str, object], issues: list[ValidationIssue]
) -> None:
    config = payload.get("config")
    recorded_config_hash = payload.get("config_sha256")
    if (
        not isinstance(recorded_config_hash, str)
        or len(recorded_config_hash) != 64
        or any(character not in "0123456789abcdef" for character in recorded_config_hash)
    ):
        issues.append(_manifest_issue("config_sha256", "must be a 64-character SHA-256 hex digest"))
    elif isinstance(config, dict) and config_sha256(config) != recorded_config_hash:
        issues.append(_manifest_issue("config_sha256", "does not match the canonical config"))

    if "config_file_sha256" in payload:
        config_file_hash = payload["config_file_sha256"]
        if (
            not isinstance(config_file_hash, str)
            or len(config_file_hash) != 64
            or any(character not in "0123456789abcdef" for character in config_file_hash)
        ):
            issues.append(
                _manifest_issue(
                    "config_file_sha256",
                    "must be a 64-character SHA-256 hex digest",
                )
            )

    seeds = payload.get("seeds")
    config_seeds = config.get("seeds") if isinstance(config, dict) else None
    valid_seeds = (
        isinstance(seeds, list)
        and all(type(seed) is int for seed in seeds)
        and seeds == config_seeds
    )
    if not valid_seeds:
        issues.append(_manifest_issue("seeds", "must match the integer seed list in config"))

    solver_data = payload.get("solver_versions")
    if not isinstance(solver_data, dict):
        issues.append(_manifest_issue("solver_versions", "must be an object"))
    else:
        in_package = solver_data.get("in_package")
        external = solver_data.get("external")
        if not isinstance(in_package, dict) or not in_package:
            issues.append(_manifest_issue("solver_versions.in_package", "must list the in-package solvers"))
        else:
            for name, entry in in_package.items():
                if (
                    not isinstance(name, str)
                    or not isinstance(entry, dict)
                    or not isinstance(entry.get("implementation"), str)
                    or not isinstance(entry.get("package_version"), str)
                ):
                    issues.append(_manifest_issue("solver_versions.in_package", "each solver needs implementation and package_version"))
                    break
        if not isinstance(external, dict):
            issues.append(_manifest_issue("solver_versions.external", "must be an object; empty means no external solver"))

    hardware = payload.get("hardware")
    if not isinstance(hardware, dict):
        issues.append(_manifest_issue("hardware", "must be an object"))
    else:
        for name in ("platform", "machine", "processor"):
            if not isinstance(hardware.get(name), str) or not hardware[name]:
                issues.append(_manifest_issue(f"hardware.{name}", "must be a nonempty string"))
        cpu_count = hardware.get("logical_cpu_count")
        if cpu_count is not None and (isinstance(cpu_count, bool) or not isinstance(cpu_count, int)):
            issues.append(_manifest_issue("hardware.logical_cpu_count", "must be an integer or null"))
        gpu_probe = hardware.get("gpu_probe")
        if (
            not isinstance(gpu_probe, dict)
            or not isinstance(gpu_probe.get("tool"), str)
            or not isinstance(gpu_probe.get("status"), str)
            or not isinstance(gpu_probe.get("devices"), list)
        ):
            issues.append(_manifest_issue("hardware.gpu_probe", "must record probe tool, status, and device list"))

    if all(name in payload for name in PROVENANCE_FIELDS):
        recorded_provenance_hash = payload.get("provenance_sha256")
        if (
            not isinstance(recorded_provenance_hash, str)
            or len(recorded_provenance_hash) != 64
            or any(character not in "0123456789abcdef" for character in recorded_provenance_hash)
        ):
            issues.append(_manifest_issue("provenance_sha256", "must be a 64-character SHA-256 hex digest"))
        elif provenance_sha256(payload) != recorded_provenance_hash:
            issues.append(_manifest_issue("provenance_sha256", "does not match the recorded run provenance"))


def validate_results(results_path: str | Path) -> ValidationReport:
    """Return every problem in a results file, with its row number."""

    path = Path(results_path)

    if not path.is_file():
        raise FileNotFoundError(f"No results file at {path}.")

    issues: list[ValidationIssue] = []

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames

        if header not in (list(CSV_FIELDS), list(CSV_FIELDS_V2)):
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

        if reader.fieldnames == list(CSV_FIELDS):
            issues.extend(_validate_method_evidence(index, row))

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


def _validate_method_evidence(
    row_number: int,
    row: dict[str, str],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    risk_class = row.get("risk_evidence_class", "")
    selection_class = row.get("selection_evidence_class", "")
    if risk_class != "analytical_bound":
        issues.append(
            ValidationIssue(
                row_number,
                "risk_evidence_class",
                "risk certificates must be labeled analytical_bound",
            )
        )
    if selection_class and selection_class not in EVIDENCE_CLASSES:
        issues.append(
            ValidationIssue(
                row_number,
                "selection_evidence_class",
                f"unknown evidence class: {selection_class!r}",
            )
        )

    task_utility = row.get("task_utility", "")
    if task_utility:
        problem = _fraction_issue(task_utility)
        if problem is not None:
            issues.append(
                ValidationIssue(row_number, "task_utility", problem)
            )
        if row.get("task_utility_evidence_class") not in (
            "analytical_bound",
            "simulation_estimate",
        ):
            issues.append(
                ValidationIssue(
                    row_number,
                    "task_utility_evidence_class",
                    "task utility must be labeled analytical_bound or "
                    "simulation_estimate",
                )
            )
    elif row.get("task_utility_evidence_class", ""):
        issues.append(
            ValidationIssue(
                row_number,
                "task_utility_evidence_class",
                "must be empty when task utility is unavailable",
            )
        )
    reconfiguration = row.get("reconfiguration_cost", "")
    if reconfiguration:
        try:
            if int(reconfiguration) < 0:
                raise ValueError
        except ValueError:
            issues.append(
                ValidationIssue(
                    row_number,
                    "reconfiguration_cost",
                    "must be a nonnegative integer",
                )
            )

    method = row.get("method", "")
    score_text = row.get("selection_score", "")
    if score_text:
        problem = _fraction_issue(score_text)
        if problem is not None:
            issues.append(
                ValidationIssue(row_number, "selection_score", problem)
            )

    proven = row.get("selection_proven", "")
    if proven not in ("", "true", "false"):
        issues.append(
            ValidationIssue(
                row_number,
                "selection_proven",
                "must be empty, 'true', or 'false'",
            )
        )

    if method == "sample-average-cvar":
        for field in (
            "selection_objective",
            "selection_sample_count",
            "selection_seed",
            "selection_alpha",
            "selection_sampling",
        ):
            if not row.get(field, ""):
                issues.append(
                    ValidationIssue(row_number, field, "required for B4")
                )
        if not score_text:
            issues.append(
                ValidationIssue(row_number, "selection_score", "required for B4")
            )
        if row.get("selection_evidence_class") != "simulation_estimate":
            issues.append(
                ValidationIssue(
                    row_number,
                    "selection_evidence_class",
                    "B4 selection must be labeled simulation_estimate",
                )
            )
        try:
            if int(row.get("selection_sample_count", "")) < 1:
                raise ValueError
        except ValueError:
            issues.append(
                ValidationIssue(
                    row_number,
                    "selection_sample_count",
                    "must be a positive integer",
                )
            )
        try:
            int(row.get("selection_seed", ""))
        except ValueError:
            issues.append(
                ValidationIssue(
                    row_number,
                    "selection_seed",
                    "must be an integer",
                )
            )
        try:
            alpha = Fraction(row.get("selection_alpha", ""))
            if not 0 <= alpha < 1:
                raise ValueError
        except (ValueError, ZeroDivisionError):
            issues.append(
                ValidationIssue(
                    row_number,
                    "selection_alpha",
                    "must be a rational in [0, 1)",
                )
            )
        if proven != "true":
            issues.append(
                ValidationIssue(
                    row_number,
                    "selection_proven",
                    "B4 must identify exact optimization over its finite sample",
                )
            )
    elif method == "static-robust":
        if not score_text:
            issues.append(
                ValidationIssue(row_number, "selection_score", "required for B5")
            )
        if not row.get("selection_objective", ""):
            issues.append(
                ValidationIssue(row_number, "selection_objective", "required for B5")
            )
        if proven not in ("true", "false"):
            issues.append(
                ValidationIssue(
                    row_number,
                    "selection_proven",
                    "B5 must report whether certificate intervals prove the selection",
                )
            )
        if row.get("selection_evidence_class") != "analytical_bound":
            issues.append(
                ValidationIssue(
                    row_number,
                    "selection_evidence_class",
                    "B5 selection must be labeled analytical_bound",
                )
            )
    else:
        for field in (
            "selection_score",
            "selection_proven",
            "selection_sample_count",
            "selection_seed",
            "selection_alpha",
            "selection_sampling",
            "selection_evidence_class",
        ):
            if row.get(field, ""):
                issues.append(
                    ValidationIssue(
                        row_number,
                        field,
                        f"must be empty for method {method!r}",
                    )
                )
    return issues
