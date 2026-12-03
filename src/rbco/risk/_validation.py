"""Shared validation helpers for fixed-probability risk evaluation."""

from __future__ import annotations

from typing import Iterable

from rbco.graphs.types import GraphSequence, NodeType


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
