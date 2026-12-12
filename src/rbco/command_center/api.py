"""A dependency-free JSON API over stored experiment runs.

The command centre needs the same data in a browser that the experiment
files already hold on disk. This module exposes run data as JSON and reports
as Markdown without adding a web framework: a small request router with no
sockets in it, and a thin HTTP server wrapper around the standard library.

Every run is a directory that holds ``manifest.json`` and ``results.csv``,
as written by :mod:`rbco.experiments`. A run identifier is the directory
name, and it is checked against the discovered set, so a crafted path
cannot escape the results root.

The router is a pure function of ``(method, path)``: tests drive it
directly, and the HTTP layer only parses and serialises.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import parse_qs, urlparse

from rbco.attackers import ATTACKER_MODES, DEFAULT_ATTACKER, apply_attacker
from rbco.command_center.frontend import ASSETS
from rbco.command_center.scenarios import (
    available_families,
    diagnostics_payload,
    scenario_payload,
)
from rbco.experiments.runner import MANIFEST_NAME, RESULTS_NAME, read_results
from rbco.reallocation.events import EVENT_LOG_NAME, read_event_log
from rbco.experiments.statistics import summarize_methods
from rbco.scenarios.generators import (
    SCENARIO_FAMILIES,
    build_scenario,
)

API_PREFIX = "/api"


class ApiError(Exception):
    """A request that cannot be answered, with its HTTP status."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True, slots=True)
class RunStore:
    """Read-only view of stored experiment runs and controller event logs."""

    root: Path

    def __post_init__(self) -> None:
        root = Path(self.root)

        if not root.is_dir():
            raise FileNotFoundError(f"No results directory at {root}.")

        object.__setattr__(self, "root", root)

    def run_ids(self) -> tuple[str, ...]:
        return tuple(
            sorted(
                path.name
                for path in self.root.iterdir()
                if path.is_dir()
                and (path / MANIFEST_NAME).is_file()
                and (path / RESULTS_NAME).is_file()
            )
        )

    def event_log_ids(self) -> tuple[str, ...]:
        """Return child directories containing a controller event log."""

        return tuple(
            sorted(
                path.name
                for path in self.root.iterdir()
                if path.is_dir() and (path / EVENT_LOG_NAME).is_file()
            )
        )

    def event_log(self, event_id: str) -> dict[str, Any]:
        """Return a checksummed and validated controller trace."""

        if not isinstance(event_id, str) or event_id not in self.event_log_ids():
            raise ApiError(404, f"Unknown event log: {event_id!r}.")
        try:
            event_log = read_event_log(self.root / event_id / EVENT_LOG_NAME)
        except (FileNotFoundError, TypeError, ValueError) as error:
            raise ApiError(422, f"Invalid event log {event_id!r}: {error}") from error
        return {
            "event_id": event_id,
            "header": dict(event_log.header),
            "events": [dict(event) for event in event_log.events],
        }

    def _run_directory(self, run_id: str) -> Path:
        if not isinstance(run_id, str) or run_id not in self.run_ids():
            raise ApiError(404, f"Unknown run: {run_id!r}.")

        return self.root / run_id

    def manifest(self, run_id: str) -> dict[str, Any]:
        directory = self._run_directory(run_id)
        return json.loads(
            (directory / MANIFEST_NAME).read_text(encoding="utf-8")
        )

    def results(self, run_id: str) -> tuple[dict[str, str], ...]:
        directory = self._run_directory(run_id)
        return read_results(directory / RESULTS_NAME)

    def runs(self) -> list[dict[str, Any]]:
        """Return one summary row per stored run."""

        summaries = []

        for run_id in self.run_ids():
            manifest = self.manifest(run_id)
            config = manifest.get("config", {})

            summaries.append(
                {
                    "run_id": run_id,
                    "families": config.get("families", []),
                    "seeds": config.get("seeds", []),
                    "cell_count": manifest.get("cell_count", 0),
                    "commit": manifest.get("commit", "unknown"),
                    "created_at": manifest.get("created_at", ""),
                    "results_path": manifest.get("results_path", ""),
                }
            )

        return summaries


def _json_ready(row: Mapping[str, Any]) -> dict[str, Any]:
    return {str(key): value for key, value in row.items()}


def run_summary(store: RunStore, run_id: str) -> dict[str, Any]:
    """Return per-method means, intervals and the paired comparison."""

    rows = store.results(run_id)
    methods = summarize_methods(rows)

    return {
        "run_id": run_id,
        "rows": len(rows),
        "methods": [_json_ready(entry) for entry in methods],
    }


def compare_runs(
    store: RunStore,
    run_ids: Sequence[str],
    only_common_cells: bool = False,
) -> dict[str, Any]:
    """Align two or more stored runs by method for side-by-side reading.

    Each run keeps its own commit and cell count, because two runs of the
    same grid on different commits are not the same experiment. The method
    list is the union in first-seen order, and a method that a run does not
    hold reports ``None`` rather than a zero, which would look like a
    measured risk of zero.

    ``only_common_cells`` restricts every mean to the cells that all runs
    share, so one run with an extra cell cannot shift the comparison. Each
    run then also reports ``cells_used``, the number of cells behind its
    mean, and the payload reports the flag.
    """

    if not isinstance(only_common_cells, bool):
        raise TypeError("only_common_cells must be a bool.")

    if len(run_ids) < 2:
        raise ApiError(400, "At least two runs are required to compare.")

    if len(set(run_ids)) != len(run_ids):
        raise ApiError(400, "A run cannot be compared with itself.")

    rows_by_run = {run_id: store.results(run_id) for run_id in run_ids}
    cell_sets = [
        {row["cell_fingerprint"] for row in rows_by_run[run_id]}
        for run_id in run_ids
    ]
    common = set.intersection(*cell_sets) if cell_sets else set()

    summaries = []
    per_run: dict[str, dict[str, float]] = {}

    for run_id in run_ids:
        rows = rows_by_run[run_id]
        manifest = store.manifest(run_id)
        used = [
            row
            for row in rows
            if not only_common_cells or row["cell_fingerprint"] in common
        ]
        methods = summarize_methods(used)
        per_run[run_id] = {
            str(entry["method"]): float(entry["mean"])
            for entry in methods
        }
        summaries.append(
            {
                "run_id": run_id,
                "commit": manifest.get("commit", "unknown"),
                "cells": len({row["cell_fingerprint"] for row in rows}),
                "rows": len(rows),
                "cells_used": len({row["cell_fingerprint"] for row in used}),
                "rows_used": len(used),
            }
        )

    order: list[str] = []

    for run_id in run_ids:
        for name in per_run[run_id]:
            if name not in order:
                order.append(name)

    return {
        "runs": summaries,
        "common_cells": len(common),
        "only_common_cells": only_common_cells,
        "methods": [
            {
                "method": name,
                "mean_upper_bound": {
                    run_id: per_run[run_id].get(name)
                    for run_id in run_ids
                },
            }
            for name in order
        ],
    }


def handle(store: RunStore, method: str, target: str) -> tuple[int, Any]:
    """Route one request and return its status and JSON-ready payload."""

    if not isinstance(store, RunStore):
        raise TypeError("store must be a RunStore.")

    if not isinstance(method, str):
        raise TypeError("method must be a string.")

    parsed = urlparse(target)
    path = parsed.path.rstrip("/") or "/"
    query = parse_qs(parsed.query)

    if method != "GET":
        return 405, {"error": "Only GET is supported."}

    try:
        if path in ASSETS:
            content_type, text = ASSETS[path]
            return 200, {"content_type": content_type, "text": text}

        if path == "/index.html":
            content_type, text = ASSETS["/"]
            return 200, {"content_type": content_type, "text": text}

        if path == f"{API_PREFIX}/health":
            return 200, {"status": "ok", "runs": len(store.run_ids())}

        if path == f"{API_PREFIX}/runs":
            return 200, {"runs": store.runs()}

        if path == f"{API_PREFIX}/event-logs":
            logs = []
            for event_id in store.event_log_ids():
                payload = store.event_log(event_id)
                header = payload["header"]
                run_metadata = header["run_metadata"]
                logs.append({
                    "event_id": event_id,
                    "family": run_metadata.get("family", "unknown"),
                    "seed": run_metadata.get("seed", header.get("seed")),
                    "steps": len(payload["events"]),
                    "source_commit": run_metadata.get("source_commit", "unknown"),
                    "config_sha256": run_metadata.get("config_sha256", ""),
                })
            return 200, {"event_logs": logs}

        if path.startswith(f"{API_PREFIX}/event-logs/"):
            suffix = path[len(f"{API_PREFIX}/event-logs/"):]
            event_id, _, action = suffix.partition("/")
            if not event_id or action not in ("", "projection"):
                raise ApiError(404, f"Unknown event log: {event_id!r}.")
            payload = store.event_log(event_id)
            if action == "projection":
                from rbco.command_center.projection import project_event_nodes

                try:
                    step = _page_value(query, "step")
                    step = 0 if step is None else step
                    width = _page_value(query, "width") or 800
                    height = _page_value(query, "height") or 400
                except ValueError as error:
                    raise ApiError(400, str(error)) from error
                graph = payload["header"]["graph"]
                if step < 0 or step >= len(graph) - 1:
                    raise ApiError(400, "step is outside the stored transition horizon.")
                node_ids = {
                    node["node_id"]
                    for snapshot in graph
                    for node in snapshot["nodes"]
                }
                points = project_event_nodes(
                    node_ids,
                    width=width,
                    height=height,
                    rotation=step * 0.17,
                )
                return 200, {
                    "event_id": event_id,
                    "step": step,
                    "width": width,
                    "height": height,
                    "projection": "golden-angle-perspective-v1",
                    "points": list(points),
                }
            return 200, payload

        if path == f"{API_PREFIX}/compare":
            text = fixtures_query(query, "runs")

            if text is None:
                raise ApiError(
                    400,
                    "The compare route needs a runs parameter, "
                    "for example ?runs=run-a,run-b.",
                )

            run_ids = [
                name.strip() for name in text.split(",") if name.strip()
            ]
            common = fixtures_query(query, "common")

            if common not in (None, "0", "1"):
                raise ApiError(400, "common must be 0 or 1.")

            return 200, compare_runs(
                store,
                run_ids,
                only_common_cells=common == "1",
            )

        if path == f"{API_PREFIX}/scenarios":
            return 200, {"families": available_families()}

        scenario_prefix = f"{API_PREFIX}/scenarios/"

        if path.startswith(scenario_prefix):
            family, _, action = path[len(scenario_prefix):].partition("/")

            if family not in SCENARIO_FAMILIES:
                raise ApiError(404, f"Unknown scenario family: {family!r}.")

            if action not in ("", "diagnostics"):
                raise ApiError(404, f"No route for {path!r}.")

            attacker = query.get("attacker", [DEFAULT_ATTACKER])[0]
            if attacker not in ATTACKER_MODES:
                raise ApiError(
                    400,
                    f"Unknown attacker strategy: {attacker!r}.",
                )

            integer_values = {}
            for name, default in (
                ("seed", "0"),
                ("attacker_size", "1"),
                ("attacker_seed", "0"),
            ):
                try:
                    integer_values[name] = int(
                        query.get(name, [default])[0]
                    )
                except (TypeError, ValueError) as exc:
                    raise ApiError(
                        400,
                        f"{name} must be an integer.",
                    ) from exc

            seed = integer_values["seed"]
            attacker_size = integer_values["attacker_size"]
            attacker_seed = integer_values["attacker_seed"]

            arguments = {}

            for name, values in query.items():
                if name in (
                    "seed",
                    "attacker",
                    "attacker_size",
                    "attacker_seed",
                ):
                    continue

                try:
                    arguments[name] = int(values[0])
                except (TypeError, ValueError) as exc:
                    raise ApiError(
                        400,
                        f"Parameter {name!r} must be an integer.",
                    ) from exc

            try:
                scenario = build_scenario(
                    family,
                    seed=seed,
                    **arguments,
                )
            except (TypeError, ValueError) as exc:
                raise ApiError(
                    400,
                    f"Cannot build scenario: {exc}",
                ) from exc

            try:
                scenario, choice = apply_attacker(
                    scenario,
                    attacker,
                    attacker_size,
                    seed=attacker_seed,
                )
            except (TypeError, ValueError) as exc:
                raise ApiError(
                    400,
                    f"Cannot choose attacker footholds: {exc}",
                ) from exc

            if action == "diagnostics":
                payload = diagnostics_payload(scenario)
                if choice is not None:
                    payload["initial_compromised_node_ids"] = sorted(
                        scenario.initial_compromised_node_ids
                    )
                    payload["attacker_choice"] = choice.as_dict()

                return 200, payload

            payload = scenario_payload(scenario)
            if choice is not None:
                payload["attacker_choice"] = choice.as_dict()

            return 200, payload

        parts = path.split("/")

        if len(parts) >= 4 and parts[1] == "api" and parts[2] == "runs":
            run_id = parts[3]

            if len(parts) == 4:
                return 200, {
                    "run_id": run_id,
                    "manifest": store.manifest(run_id),
                }

            if len(parts) == 5 and parts[4] == "report":
                directory = store._run_directory(run_id)
                from rbco.figures.report import run_report_markdown

                return 200, {
                    "content_type": "text/markdown; charset=utf-8",
                    "text": run_report_markdown(directory / RESULTS_NAME),
                }

            if len(parts) == 5 and parts[4] == "validation":
                directory = store._run_directory(run_id)
                from rbco.experiments.validation import (
                    validate_manifest,
                    validate_results,
                )

                manifest_report = validate_manifest(directory / MANIFEST_NAME)
                results_report = validate_results(directory / RESULTS_NAME)
                issues = []

                for source, report in (
                    ("manifest", manifest_report),
                    ("results", results_report),
                ):
                    for issue in report.issues:
                        item = issue.as_dict()
                        item["source"] = source
                        issues.append(item)

                return 200, {
                    "run_id": run_id,
                    "valid": not issues,
                    "manifest_cells": manifest_report.rows,
                    "result_rows": results_report.rows,
                    "issues": issues,
                }

            if len(parts) == 5 and parts[4] == "results":
                rows = store.results(run_id)
                limit = _page_value(query, "limit")
                offset = _page_value(query, "offset")
                window = rows[offset:]

                if limit is not None:
                    window = window[:limit]

                return 200, {
                    "run_id": run_id,
                    "total": len(rows),
                    "limit": limit,
                    "offset": offset,
                    "rows": [_json_ready(row) for row in window],
                }

            if len(parts) == 5 and parts[4] == "summary":
                return 200, run_summary(store, run_id)

        raise ApiError(404, f"No route for {path!r}.")

    except ApiError as error:
        return error.status, {"error": error.message}

    except (FileNotFoundError, ValueError, json.JSONDecodeError) as error:
        return 500, {"error": str(error)}


def text_asset(path: str) -> tuple[str, str]:
    """Return ``(content_type, text)`` for a served static asset."""

    try:
        return ASSETS[path]
    except KeyError as exc:
        raise ApiError(404, f"No static asset at {path!r}.") from exc


def _make_handler(store: RunStore):
    from http.server import BaseHTTPRequestHandler

    class Handler(BaseHTTPRequestHandler):
        server_version = "RBCOCommandCenter/1"

        def do_GET(self) -> None:  # noqa: N802 - stdlib naming
            status, payload = handle(store, "GET", self.path)

            if (
                status == 200
                and isinstance(payload, dict)
                and "content_type" in payload
                and "text" in payload
            ):
                body = str(payload["text"]).encode("utf-8")
                content_type = str(payload["content_type"])
            else:
                body = json.dumps(payload, indent=2, sort_keys=True).encode(
                    "utf-8"
                )
                content_type = "application/json; charset=utf-8"

            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:  # noqa: N802 - stdlib naming
            status, payload = handle(store, "POST", self.path)
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: Any) -> None:
            return

    return Handler


def serve(
    store: RunStore,
    host: str = "127.0.0.1",
    port: int = 8765,
    *,
    allow_remote: bool = False,
):
    """Start the HTTP server; binding beyond loopback requires opt-in."""

    from http.server import ThreadingHTTPServer

    if not isinstance(host, str):
        raise TypeError("host must be a string.")
    if type(allow_remote) is not bool:
        raise TypeError("allow_remote must be a bool.")
    if host != "127.0.0.1" and not (host == "0.0.0.0" and allow_remote):
        raise ValueError(
            "The command centre binds to loopback by default; binding to "
            "0.0.0.0 requires allow_remote=True."
        )

    if not 1 <= port <= 65_535:
        raise ValueError("port must be between 1 and 65535.")

    server = ThreadingHTTPServer((host, port), _make_handler(store))
    return server


def _page_value(query: Mapping[str, list[str]], name: str) -> int | None:
    """Read one paging value; absent means "no limit, start at zero"."""

    values = query.get(name)

    if not values:
        return None if name == "limit" else 0

    try:
        value = int(values[0])
    except (TypeError, ValueError) as error:
        raise ApiError(400, f"{name} must be an integer.") from error

    if value < 0:
        raise ApiError(400, f"{name} must be nonnegative.")

    return value


def fixtures_query(query: Mapping[str, list[str]], name: str) -> str | None:
    """Return the first value of a query parameter, or ``None``."""

    values = query.get(name)

    if not values:
        return None

    return values[0]
