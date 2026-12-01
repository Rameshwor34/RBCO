"""Immutable compromise-state types for RBCO."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from rbco.graphs.types import GraphSnapshot


def _normalize_identifiers(values: Iterable[str], field_name: str) -> frozenset[str]:
    if isinstance(values, (str, bytes)):
        raise TypeError(f"{field_name} must be an iterable of identifiers.")

    try:
        normalized = frozenset(values)
    except TypeError as exc:
        raise TypeError(f"{field_name} must be iterable.") from exc

    for value in normalized:
        if not isinstance(value, str):
            raise TypeError(f"{field_name} entries must be strings.")
        if not value or value.strip() != value:
            raise ValueError(f"{field_name} contains an invalid identifier.")

    return normalized


@dataclass(frozen=True, slots=True)
class CompromiseState:
    """Persistent compromise state and known eligible entity identities."""

    compromised_node_ids: frozenset[str]
    known_eligible_node_ids: frozenset[str]

    def __post_init__(self) -> None:
        compromised = _normalize_identifiers(
            self.compromised_node_ids,
            "compromised_node_ids",
        )
        known = _normalize_identifiers(
            self.known_eligible_node_ids,
            "known_eligible_node_ids",
        )

        if not compromised.issubset(known):
            raise ValueError(
                "Every compromised node must be a known eligible node."
            )

        object.__setattr__(self, "compromised_node_ids", compromised)
        object.__setattr__(self, "known_eligible_node_ids", known)

    @classmethod
    def initial(
        cls,
        snapshot: GraphSnapshot,
        compromised_node_ids: Iterable[str] = (),
    ) -> CompromiseState:
        """Create initial state, validating IDs against G_0."""

        if not isinstance(snapshot, GraphSnapshot):
            raise TypeError("snapshot must be a GraphSnapshot.")

        compromised = _normalize_identifiers(
            compromised_node_ids,
            "compromised_node_ids",
        )

        eligible = frozenset(
            node.node_id
            for node in snapshot.nodes
            if node.compromise_eligible
        )

        unknown = compromised - eligible

        if unknown:
            raise ValueError(
                "Initial compromised nodes must exist and be eligible "
                f"in the initial graph: {sorted(unknown)!r}"
            )

        return cls(
            compromised_node_ids=compromised,
            known_eligible_node_ids=eligible,
        )