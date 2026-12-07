"""Shared validation helpers for fixed-probability risk evaluation."""

from __future__ import annotations

from typing import Iterable

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence, NodeType
from rbco.uncertainty.types import EdgeTimeCoordinate, sorted_coordinates


def normalize_identifiers(
    values: Iterable[str],
    field_name: str,
) -> frozenset[str]:
    if isinstance(values, (str, bytes)):
        raise TypeError(
            f"{field_name} must be an iterable of identifiers, "
            "not a string or bytes object."
        )

    try:
        items = tuple(values)
    except TypeError as exc:
        raise TypeError(
            f"{field_name} must be iterable."
        ) from exc

    normalized = set()

    for value in items:
        if not isinstance(value, str):
            raise TypeError(
                f"{field_name} entries must be strings."
            )

        if not value or value.strip() != value:
            raise ValueError(
                f"{field_name} contains an invalid identifier."
            )

        normalized.add(value)

    return frozenset(normalized)


def validate_operational_inputs(
    graph_sequence,
    allocation_schedule,
    protected_node_ids: Iterable[str],
    *,
    max_coordinates: int,
    limit_label: str,
    max_coordinates_name: str = "max_coordinates",
) -> tuple[tuple[EdgeTimeCoordinate, ...], frozenset[str]]:
    """Validate the inputs shared by every risk evaluation path.

    Both the exact fixed-tensor evaluator and the robust polynomial builder
    need the same allocation/graph agreement, protected-resource checks,
    canonical coordinate order, and coordinate-limit enforcement. Keeping
    them here means the two entry points cannot drift apart.
    """

    if not isinstance(graph_sequence, GraphSequence):
        raise TypeError("graph_sequence must be a GraphSequence.")

    if not isinstance(
        allocation_schedule,
        CapabilityAllocationSchedule,
    ):
        raise TypeError(
            "allocation_schedule must be a CapabilityAllocationSchedule."
        )

    if (
        isinstance(max_coordinates, bool)
        or not isinstance(max_coordinates, int)
        or max_coordinates < 0
    ):
        raise ValueError(
            f"{max_coordinates_name} must be a nonnegative integer "
            "and cannot be Boolean."
        )

    allocation_schedule.validate_against(graph_sequence)

    protected = normalize_identifiers(
        protected_node_ids,
        "protected_node_ids",
    )
    validate_protected_resources(graph_sequence, protected)

    coordinates = sorted_coordinates(
        EdgeTimeCoordinate(edge.edge_id, snapshot.time_index)
        for snapshot in graph_sequence.transition_snapshots
        for edge in snapshot.propagation_edges
    )

    if len(coordinates) > max_coordinates:
        raise ValueError(
            f"{limit_label} supports at most "
            f"{max_coordinates} edge-time coordinates; "
            f"graph sequence has {len(coordinates)}."
        )

    return coordinates, protected


def validate_protected_resources(
    graph_sequence: GraphSequence,
    protected_node_ids: frozenset[str],
) -> None:
    observed = {}

    for snapshot in graph_sequence.snapshots:
        for node in snapshot.nodes:
            if node.node_id in protected_node_ids:
                observed[node.node_id] = node

    missing = protected_node_ids.difference(observed)

    if missing:
        raise ValueError(
            "Protected identifiers do not occur in the graph sequence: "
            f"{sorted(missing)!r}"
        )

    for node_id in sorted(protected_node_ids):
        node = observed[node_id]

        if node.node_type is not NodeType.PROTECTED_RESOURCE:
            raise ValueError(
                f"Protected node {node_id!r} must have type "
                "PROTECTED_RESOURCE."
            )

        if not node.compromise_eligible:
            raise ValueError(
                f"Protected node {node_id!r} must be "
                "compromise-eligible."
            )
