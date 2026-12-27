"""Checksummed JSONL event logs for receding-horizon runs."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, Mapping

from rbco.graphs.types import PropagationEdge, RelationshipEdge
from rbco.reallocation.controller import RecedingHorizonResult
from rbco.reallocation.search import ReallocationProblem

EVENT_LOG_SCHEMA = "rbco-reallocation-events-v1"
EVENT_LOG_NAME = "events.jsonl"


@dataclass(frozen=True, slots=True)
class ReallocationEventLog:
    """A verified event-log header and its ordered step events."""

    path: Path
    header: Mapping[str, Any]
    events: tuple[Mapping[str, Any], ...]


def _canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def _hash(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _fraction(value: Fraction | None) -> list[int] | None:
    return None if value is None else [value.numerator, value.denominator]


def _graph(problem: ReallocationProblem) -> list[dict[str, Any]]:
    result = []
    for snapshot in problem.graph.snapshots:
        edges = []
        for edge in snapshot.edges:
            if isinstance(edge, PropagationEdge):
                edges.append({
                    "kind": "propagation", "edge_id": edge.edge_id,
                    "source_id": edge.source_id, "target_id": edge.target_id,
                    "capability_id": edge.capability_id,
                    "capability_owner_id": edge.capability_owner_id,
                    "probability": (
                        snapshot.propagation_probabilities[edge.edge_id]
                        if snapshot.propagation_probabilities is not None
                        else None
                    ),
                })
            elif isinstance(edge, RelationshipEdge):
                edges.append({
                    "kind": edge.edge_type.value, "edge_id": edge.edge_id,
                    "source_id": edge.source_id, "target_id": edge.target_id,
                })
            else:  # pragma: no cover
                raise TypeError(f"Unsupported edge type {type(edge).__name__}.")
        result.append({
            "time_index": snapshot.time_index,
            "nodes": [{
                "node_id": node.node_id,
                "node_type": node.node_type.value,
                "compromise_eligible": node.compromise_eligible,
                "capabilities": sorted(node.capabilities),
            } for node in snapshot.nodes],
            "edges": edges,
        })
    return result


def _event(step) -> dict[str, Any]:
    return {
        "record_type": "step", "step_index": step.time_index,
        "grants": [
            list(pair) for pair in sorted(step.applied_allocation.grants)
        ],
        "planned_grants": (
            None if step.allocation is None else [
                list(pair) for pair in sorted(step.allocation.grants)
            ]
        ),
        "grants_added": [list(pair) for pair in step.grants_added],
        "grants_revoked": [list(pair) for pair in step.grants_revoked],
        "risk_lower_bound": _fraction(step.risk_lower_bound),
        "risk_upper_bound": _fraction(step.risk_upper_bound),
        "risk_bound_horizon": step.risk_bound_horizon,
        "risk_evidence_class": step.risk_evidence_class,
        "certificate_status": step.certificate_status,
        "controller_status": step.controller_status,
        "selection_proven": step.selection_proven,
        "risk_budget": _fraction(step.risk_budget),
        "risk_budget_violated": step.risk_budget_violated,
        "fallback_reason": step.fallback_reason,
        "critical_task": (
            None if step.critical_task is None
            else [list(pair) for pair in step.critical_task]
        ),
        "critical_task_fallback": step.critical_task_fallback,
        "task_utility": _fraction(step.task_utility),
        "reconfiguration_cost": step.reconfiguration_cost,
        "compromised_before": list(step.compromised_before),
        "compromised_after": list(step.compromised_after),
        "edge_outcomes": dict(step.edge_outcomes),
        "protected_event_observed": step.protected_event_observed,
        "trajectory_evidence_class": "simulation_estimate",
    }


def _header(problem, result, metadata) -> dict[str, Any]:
    run = {} if metadata is None else dict(metadata)
    if not isinstance(run, dict) or any(not isinstance(key, str) for key in run):
        raise TypeError("metadata must be a mapping with string keys.")
    try:
        json.dumps(run, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise TypeError("metadata must contain JSON-safe values.") from error
    graph = _graph(problem)
    uncertainty = {
        "gamma_u": _fraction(problem.uncertainty.exact_gamma_u),
        "coordinates": [{
            "edge_id": item.edge_id, "time_index": item.time_index,
            "nominal": problem.uncertainty.nominal_probabilities[item],
            "upper": problem.uncertainty.upper_probabilities[item],
        } for item in problem.uncertainty.coordinates],
    }
    content = {
        "graph_sha256": _hash(graph), "uncertainty": uncertainty,
        "protected_node_ids": sorted(problem.protected_node_ids),
        "initial_compromised_node_ids": sorted(
            problem.initial_compromised_node_ids
        ),
        "task_grant_options": (
            None if problem.task_grant_options is None else [
                [list(grant) for grant in sorted(options)]
                for options in problem.task_grant_options
            ]
        ),
        "initial_allocation": (
            None if problem.initial_allocation is None else [
                list(grant) for grant in sorted(problem.initial_allocation.grants)
            ]
        ),
    }
    header = {
        "record_type": "header", "schema_version": EVENT_LOG_SCHEMA,
        "controller_version": result.controller_version,
        "trajectory_evidence_class": result.evidence_class,
        "risk_evidence_class": "analytical_bound", "seed": result.seed,
        "risk_budget": _fraction(result.risk_budget),
        "protected_event_observed": result.protected_event_observed,
        "protected_node_ids": sorted(problem.protected_node_ids),
        "initial_compromised_node_ids": sorted(
            problem.initial_compromised_node_ids
        ),
        "graph": graph, "uncertainty": uncertainty,
        "graph_sha256": content["graph_sha256"],
        "task_grant_options": content["task_grant_options"],
        "initial_allocation": content["initial_allocation"],
        "problem_sha256": _hash(content), "run_metadata": run,
    }
    header["header_sha256"] = _hash(header)
    return header


def write_event_log(
    path: str | Path,
    problem: ReallocationProblem,
    result: RecedingHorizonResult,
    *,
    metadata: Mapping[str, Any] | None = None,
) -> ReallocationEventLog:
    """Write a graph-complete, hash-chained JSONL trajectory."""
    if not isinstance(problem, ReallocationProblem):
        raise TypeError("problem must be a ReallocationProblem.")
    if not isinstance(result, RecedingHorizonResult):
        raise TypeError("result must be a RecedingHorizonResult.")
    if len(result.steps) != problem.graph.horizon:
        raise ValueError("result must contain one event per graph transition.")
    if len(result.states) != problem.graph.horizon + 1:
        raise ValueError("result state count must equal horizon plus one.")
    lines = [_header(problem, result, metadata)]
    previous = lines[0]["header_sha256"]
    for step in result.steps:
        event = _event(step)
        event["previous_sha256"] = previous
        event["event_sha256"] = _hash(event)
        previous = event["event_sha256"]
        lines.append(event)
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(
        "".join(_canonical(line).decode("utf-8") + "\n" for line in lines),
        encoding="utf-8", newline="\n",
    )
    os.replace(temporary, destination)
    return read_event_log(destination)


def _decode(line: str, number: int) -> dict[str, Any]:
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key {key!r}")
            result[key] = value
        return result
    try:
        value = json.loads(line, object_pairs_hook=unique)
    except (json.JSONDecodeError, ValueError) as error:
        raise ValueError(f"Invalid event-log JSON at line {number}: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"Event-log line {number} must be a JSON object.")
    return value


def _check_pair(value, field: str, optional: bool = False) -> None:
    if value is None and optional:
        return
    if (
        not isinstance(value, list) or len(value) != 2
        or any(type(part) is not int for part in value) or value[1] <= 0
    ):
        raise ValueError(f"{field} must be a rational integer pair.")


def _check_event(event, index, previous, header, expected_before) -> str:
    if event.get("record_type") != "step" or event.get("step_index") != index:
        raise ValueError(f"Expected step event {index}.")
    if event.get("previous_sha256") != previous:
        raise ValueError(f"Step {index} breaks the hash chain.")
    unsigned = dict(event)
    digest = unsigned.pop("event_sha256", None)
    if digest != _hash(unsigned):
        raise ValueError(f"Step {index} checksum does not match.")
    for field in ("risk_lower_bound", "risk_upper_bound", "task_utility"):
        _check_pair(event.get(field), field, optional=True)
    _check_pair(event.get("risk_budget"), "risk_budget")
    lower, upper = event.get("risk_lower_bound"), event.get("risk_upper_bound")
    if (lower is None) != (upper is None):
        raise ValueError(f"Step {index} has an incomplete risk interval.")
    if lower is not None and Fraction(*upper) < Fraction(*lower):
        raise ValueError(f"Step {index} has a reversed risk interval.")
    for field in ("grants", "grants_added", "grants_revoked"):
        values = event.get(field)
        if not isinstance(values, list) or any(
            not isinstance(pair, list) or len(pair) != 2
            or any(not isinstance(part, str) or not part for part in pair)
            for pair in values
        ):
            raise ValueError(f"Step {index} {field} contains an invalid pair.")
        if [tuple(pair) for pair in values] != sorted(set(map(tuple, values))):
            raise ValueError(f"Step {index} {field} must be sorted and unique.")
    planned = event.get("planned_grants")
    if planned is not None:
        if not isinstance(planned, list) or [tuple(pair) for pair in planned] != [
            tuple(pair) for pair in event["grants"]
        ]:
            raise ValueError(f"Step {index} planned and applied grants disagree.")
    expected = {
        edge["edge_id"] for edge in header["graph"][index]["edges"]
        if edge.get("kind") == "propagation"
    }
    outcomes = event.get("edge_outcomes")
    if (
        not isinstance(outcomes, dict) or set(outcomes) != expected
        or any(type(value) is not bool for value in outcomes.values())
    ):
        raise ValueError(f"Step {index} edge outcomes do not match the graph.")
    for field in ("compromised_before", "compromised_after"):
        values = event.get(field)
        if not isinstance(values, list) or values != sorted(set(values)):
            raise ValueError(f"Step {index} {field} must be sorted and unique.")
    before = set(event["compromised_before"])
    if before != expected_before:
        raise ValueError(f"Step {index} begins from a state that does not follow the prior event.")
    after = set(before)
    grants = {tuple(pair) for pair in event["grants"]}
    for edge in header["graph"][index]["edges"]:
        if (
            edge.get("kind") == "propagation"
            and edge["source_id"] in before
            and (edge["capability_owner_id"], edge["capability_id"]) in grants
            and outcomes[edge["edge_id"]]
        ):
            after.add(edge["target_id"])
    if after != set(event["compromised_after"]):
        raise ValueError(f"Step {index} compromised state does not follow its stored outcomes.")
    protected = set(header["protected_node_ids"])
    if bool(protected.intersection(after)) != event["protected_event_observed"]:
        raise ValueError(f"Step {index} protected-event flag does not match its state.")
    if event.get("risk_evidence_class") != "analytical_bound":
        raise ValueError(f"Step {index} risk evidence is not analytical_bound.")
    if event.get("trajectory_evidence_class") != "simulation_estimate":
        raise ValueError(f"Step {index} trajectory is not simulation_estimate.")
    if type(event.get("selection_proven")) is not bool:
        raise ValueError(f"Step {index} selection_proven must be Boolean.")
    if type(event.get("protected_event_observed")) is not bool:
        raise ValueError(f"Step {index} event flag must be Boolean.")
    if event.get("risk_budget_violated") not in (True, False, None):
        raise ValueError(f"Step {index} risk-budget flag is invalid.")
    critical = event.get("critical_task")
    if critical is not None:
        if (
            not isinstance(critical, list)
            or any(
                not isinstance(pair, list) or len(pair) != 2
                or any(not isinstance(part, str) or not part for part in pair)
                for pair in critical
            )
        ):
            raise ValueError(f"Step {index} critical task is invalid.")
    if "critical_task_fallback" in event and type(
        event.get("critical_task_fallback")
    ) is not bool:
        raise ValueError(f"Step {index} critical-task flag is invalid.")
    return digest


def read_event_log(path: str | Path) -> ReallocationEventLog:
    """Read the log, checking JSON, graph alignment and every checksum."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"No controller event log at {source}.")
    text = source.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        raise ValueError("Event log must end with a newline.")
    lines = text.splitlines()
    if len(lines) < 2:
        raise ValueError("Event log needs a header and at least one step.")
    decoded = [_decode(line, index + 1) for index, line in enumerate(lines)]
    header = decoded[0]
    if (
        header.get("record_type") != "header"
        or header.get("schema_version") != EVENT_LOG_SCHEMA
    ):
        raise ValueError("Unsupported or missing event-log header.")
    unsigned = dict(header)
    digest = unsigned.pop("header_sha256", None)
    if digest != _hash(unsigned):
        raise ValueError("Event-log header checksum does not match.")
    graph = header.get("graph")
    if not isinstance(graph, list) or len(graph) < 2:
        raise ValueError("Event-log graph is incomplete.")
    if len(decoded) != len(graph):
        raise ValueError("Event count must match the graph horizon.")
    if header.get("graph_sha256") != _hash(graph):
        raise ValueError("Stored graph checksum does not match.")
    content = {
        "graph_sha256": header["graph_sha256"],
        "uncertainty": header.get("uncertainty"),
        "protected_node_ids": header.get("protected_node_ids"),
        "initial_compromised_node_ids": header.get("initial_compromised_node_ids"),
        "task_grant_options": header.get("task_grant_options"),
        "initial_allocation": header.get("initial_allocation"),
    }
    if header.get("problem_sha256") != _hash(content):
        raise ValueError("Stored problem checksum does not match.")
    previous = digest
    expected_before = set(header["initial_compromised_node_ids"])
    for index, event in enumerate(decoded[1:]):
        previous = _check_event(event, index, previous, header, expected_before)
        expected_before = set(event["compromised_after"])
    return ReallocationEventLog(source, header, tuple(decoded[1:]))
