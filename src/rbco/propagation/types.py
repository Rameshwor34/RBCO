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
    """Persistent compromise state and known eligible entity identities.

    Identity contract
    -----------------

    A state is the pair (compromised set, known eligible set). Both are
    stored as frozensets, so equality and hashing are set-based and
    independent of the order the identifiers arrived in: two states built
    from the same members in different orders are the same state with the
    same hash. ``compromised_node_ids`` is always a subset of
    ``known_eligible_node_ids``; the constructor rejects a state where it
    is not.

    The sets are unordered by nature. Reporting, enumeration, and log
    output need a stable order, so the ordered projections
    :attr:`sorted_compromised_node_ids` and
    :attr:`sorted_known_eligible_node_ids` are the canonical way to read
    them. Sorting is lexicographic over the identifiers, which is
    locale-independent.

    ``known_eligible_node_ids`` may grow as the horizon introduces nodes;
    membership records that an identifier is a known eligible entity, not
    that the node is present in the current snapshot. A compromised node
    that has disappeared therefore remains compromised.
    """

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

    @property
    def sorted_compromised_node_ids(self) -> tuple[str, ...]:
        """Return the compromised identifiers in deterministic order."""

        return tuple(sorted(self.compromised_node_ids))

    @property
    def sorted_known_eligible_node_ids(self) -> tuple[str, ...]:
        """Return the known eligible identifiers in deterministic order."""

        return tuple(sorted(self.known_eligible_node_ids))

    @property
    def size(self) -> int:
        """Return the number of compromised nodes."""

        return len(self.compromised_node_ids)

    def is_compromised(self, node_id: str) -> bool:
        """Return whether one identifier is compromised in this state.

        The identifier is validated for type and shape even when it is not
        present, so a malformed query is a caller error rather than a
        silent False.
        """

        if not isinstance(node_id, str):
            raise TypeError("node_id must be a string.")

        if not node_id or node_id.strip() != node_id:
            raise ValueError(
                "node_id must be nonempty and free of outer whitespace."
            )

        return node_id in self.compromised_node_ids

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