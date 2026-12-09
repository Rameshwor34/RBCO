"""Load an edge-list CSV into a scenario, with explicit failure modes.

Real network descriptions arrive as tables, not as Python constructors.
This adapter turns one documented table into the same validated
`Scenario` the generators produce, so an experiment can cite a file
instead of a constructor call.

Required columns (header names are exact):

- ``time_index``: the transition the attempt belongs to, starting at 0;
- ``source_id``, ``target_id``: node identifiers;
- ``capability_id``, ``owner_id``: the capability the attempt uses and the
  agent that owns it;
- ``probability``: the nominal probability in [0, 1].

Nodes are derived, not declared separately: an owner becomes an agent that
declares its capability, and any other endpoint becomes a tool. A
protected identifier must occur as an endpoint and becomes a protected
resource. Rows are sorted before edge identifiers are assigned, so two
files with the same rows in a different order load to the same scenario.
"""

from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path
from typing import Iterable, Mapping, Sequence

from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.scenarios.generators import Scenario
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

REQUIRED_COLUMNS = (
    "time_index",
    "source_id",
    "target_id",
    "capability_id",
    "owner_id",
    "probability",
)


def read_edge_list(path: str | Path) -> tuple[dict[str, str], ...]:
    """Read and validate the table, returning rows sorted deterministically."""

    source = Path(path)

    if not source.is_file():
        raise FileNotFoundError(f"No edge-list file at {source}.")

    with source.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)

        if reader.fieldnames is None:
            raise ValueError("The edge list has no header row.")

        missing = [
            column
            for column in REQUIRED_COLUMNS
            if column not in reader.fieldnames
        ]

        if missing:
            raise ValueError(
                "The edge list is missing required columns: "
                f"{missing!r}."
            )

        rows = [
            {column: (row[column] or "").strip() for column in REQUIRED_COLUMNS}
            for row in reader
        ]

    if not rows:
        raise ValueError("The edge list contains no rows.")

    for row in rows:
        for column in REQUIRED_COLUMNS:
            if not row[column]:
                raise ValueError(
                    f"Empty value in column {column!r}: {row!r}."
                )

        try:
            row["time_index"] = int(row["time_index"])
        except ValueError as exc:
            raise ValueError(
                f"time_index must be an integer: {row!r}."
            ) from exc

        try:
            probability = float(row["probability"])
        except ValueError as exc:
            raise ValueError(
                f"probability must be a number: {row!r}."
            ) from exc

        if not 0.0 <= probability <= 1.0:
            raise ValueError(
                f"probability must lie in [0, 1]: {row!r}."
            )

        row["probability"] = probability

    rows.sort(
        key=lambda item: (
            item["time_index"],
            item["source_id"],
            item["target_id"],
            item["capability_id"],
            item["owner_id"],
        )
    )

    time_indices = sorted({row["time_index"] for row in rows})

    if time_indices[0] != 0:
        raise ValueError("time_index must start at 0.")

    if time_indices != list(range(len(time_indices))):
        raise ValueError(
            "time_index must be consecutive from 0; got "
            f"{time_indices!r}."
        )

    return tuple(rows)


def scenario_from_edge_list(
    path: str | Path,
    *,
    protected_node_ids: Iterable[str],
    initial_compromised_node_ids: Iterable[str] = (),
    gamma_u: Fraction | None = None,
) -> Scenario:
    """Build a validated scenario from an edge-list CSV."""

    rows = read_edge_list(path)

    owners: dict[str, set[str]] = {}
    endpoints: set[str] = set()

    for row in rows:
        owners.setdefault(row["owner_id"], set()).add(
            row["capability_id"]
        )
        endpoints.add(row["source_id"])
        endpoints.add(row["target_id"])

    protected = frozenset(protected_node_ids)

    if not protected:
        raise ValueError(
            "protected_node_ids must name at least one node; use the "
            "scenario generators for a zero-protected test case."
        )

    unknown_protected = protected - endpoints

    if unknown_protected:
        raise ValueError(
            "Protected identifiers must occur in the edge list: "
            f"{sorted(unknown_protected)!r}."
        )

    nodes = []

    for node_id in sorted(endpoints | set(owners)):
        if node_id in protected:
            nodes.append(
                NetworkNode(node_id, NodeType.PROTECTED_RESOURCE, True)
            )
        elif node_id in owners:
            nodes.append(
                NetworkNode(
                    node_id,
                    NodeType.AGENT,
                    True,
                    frozenset(owners[node_id]),
                )
            )
        else:
            nodes.append(NetworkNode(node_id, NodeType.TOOL, True))

    node_tuple = tuple(nodes)
    time_count = max(row["time_index"] for row in rows) + 1

    snapshots = []
    nominal: dict[EdgeTimeCoordinate, float] = {}
    upper: dict[EdgeTimeCoordinate, float] = {}
    allocations = []

    for time_index in range(time_count):
        time_rows = [
            row for row in rows if row["time_index"] == time_index
        ]
        edges = []
        probabilities = {}
        grants = set()

        for index, row in enumerate(time_rows):
            edge_id = f"t{time_index}-{index:03d}"
            edges.append(
                PropagationEdge(
                    edge_id,
                    row["source_id"],
                    row["target_id"],
                    row["capability_id"],
                    row["owner_id"],
                )
            )
            probabilities[edge_id] = row["probability"]
            coordinate = EdgeTimeCoordinate(edge_id, time_index)
            nominal[coordinate] = row["probability"]
            upper[coordinate] = min(1.0, row["probability"] + 0.25)
            grants.add((row["owner_id"], row["capability_id"]))

        snapshots.append(
            GraphSnapshot(time_index, node_tuple, tuple(edges), probabilities)
        )
        allocations.append(CapabilityAllocation(frozenset(grants)))

    snapshots.append(
        GraphSnapshot(time_count, node_tuple, (), None)
    )

    coordinate_count = len(nominal)
    budget = (
        Fraction(max(1, coordinate_count // 4), 1)
        if gamma_u is None
        else gamma_u
    )

    return Scenario(
        family="edgelist",
        seed=0,
        parameters={"rows": len(rows), "transitions": time_count},
        graph=GraphSequence(tuple(snapshots)),
        schedule=CapabilityAllocationSchedule(tuple(allocations)),
        uncertainty=BudgetedProbabilityUncertaintySet(
            nominal,
            upper,
            budget,
        ),
        protected_node_ids=protected,
        initial_compromised_node_ids=frozenset(
            initial_compromised_node_ids
        ),
    )
