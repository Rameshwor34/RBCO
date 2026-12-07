"""Read-only diagnostics for one temporal propagation model.

These diagnostics answer the questions a reviewer asks before trusting a
graph sequence: how long is the horizon, how many uncertainty coordinates
does it produce, which nodes come and go, and which identifiers are reused
across snapshots.

None of these situations is an error. Reusing a propagation identifier for
a multi-hop path, running a snapshot with no propagation edges, and losing
a node before the terminal snapshot are all supported. The diagnostics make
them visible so an accidental instance is noticed during review instead of
surfacing as an unexplained risk number.

This module performs no validation beyond the type check that its input is
a :class:`~rbco.graphs.types.GraphSequence`. Construction validity is the
sequence's own responsibility.
"""

from __future__ import annotations

from dataclasses import dataclass

from rbco.graphs.types import (
    GraphSequence,
    NodeType,
    PropagationEdge,
)


@dataclass(frozen=True, slots=True)
class TemporalGraphDiagnostics:
    """Summary counts and review flags for one graph sequence.

    ``transition_propagation_counts`` has one entry per transition
    ``t = 0 .. H-1`` and therefore excludes the terminal snapshot. Its sum
    is ``coordinate_count``: the size N of the uncertainty domain.
    """

    horizon: int
    snapshot_count: int
    node_count_per_snapshot: tuple[int, ...]
    relationship_edge_count_per_snapshot: tuple[int, ...]
    propagation_edge_count_per_snapshot: tuple[int, ...]
    transition_propagation_counts: tuple[int, ...]
    coordinate_count: int
    distinct_node_ids: int
    ephemeral_node_ids: tuple[str, ...]
    unobserved_in_terminal_ids: tuple[str, ...]
    reused_propagation_ids: tuple[str, ...]
    parallel_channel_groups: int
    protected_resource_ids: tuple[str, ...]

    @property
    def has_review_flags(self) -> bool:
        """True when any diagnostic situation is present."""

        return bool(
            self.ephemeral_node_ids
            or self.unobserved_in_terminal_ids
            or self.reused_propagation_ids
            or self.parallel_channel_groups
        )

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-friendly view for reporting."""

        return {
            "horizon": self.horizon,
            "snapshot_count": self.snapshot_count,
            "node_count_per_snapshot": list(self.node_count_per_snapshot),
            "relationship_edge_count_per_snapshot": list(
                self.relationship_edge_count_per_snapshot
            ),
            "propagation_edge_count_per_snapshot": list(
                self.propagation_edge_count_per_snapshot
            ),
            "transition_propagation_counts": list(
                self.transition_propagation_counts
            ),
            "coordinate_count": self.coordinate_count,
            "distinct_node_ids": self.distinct_node_ids,
            "ephemeral_node_ids": list(self.ephemeral_node_ids),
            "unobserved_in_terminal_ids": list(
                self.unobserved_in_terminal_ids
            ),
            "reused_propagation_ids": list(self.reused_propagation_ids),
            "parallel_channel_groups": self.parallel_channel_groups,
            "protected_resource_ids": list(self.protected_resource_ids),
            "has_review_flags": self.has_review_flags,
        }


def summarize_temporal_graph(
    graph_sequence: GraphSequence,
) -> TemporalGraphDiagnostics:
    """Summarize one graph sequence without evaluating risk.

    Returns a frozen :class:`TemporalGraphDiagnostics`. Node identifiers in
    the tuple fields are sorted so the result is deterministic.
    """

    if not isinstance(graph_sequence, GraphSequence):
        raise TypeError("graph_sequence must be a GraphSequence.")

    snapshots = graph_sequence.snapshots
    terminal = graph_sequence.terminal_snapshot

    node_counts = []
    relationship_counts = []
    propagation_counts = []
    # node_id -> first snapshot index observed in
    first_seen: dict[str, int] = {}
    # node_id -> last snapshot index observed in
    last_seen: dict[str, int] = {}
    propagation_id_times: dict[str, set[int]] = {}
    parallel_groups = 0

    for snapshot in snapshots:
        node_counts.append(len(snapshot.nodes))

        relationship_edges = 0
        propagation_edges = 0
        channels: dict[tuple[str, str, str, str], int] = {}

        for edge in snapshot.edges:
            if isinstance(edge, PropagationEdge):
                propagation_edges += 1
                propagation_id_times.setdefault(
                    edge.edge_id, set()
                ).add(snapshot.time_index)
                channel = (
                    edge.source_id,
                    edge.target_id,
                    edge.capability_id,
                    edge.capability_owner_id,
                )
                channels[channel] = channels.get(channel, 0) + 1
            else:
                relationship_edges += 1

        parallel_groups += sum(
            1 for count in channels.values() if count > 1
        )

        relationship_counts.append(relationship_edges)
        propagation_counts.append(propagation_edges)

        for node in snapshot.nodes:
            first_seen.setdefault(node.node_id, snapshot.time_index)
            last_seen[node.node_id] = snapshot.time_index

    terminal_node_ids = {node.node_id for node in terminal.nodes}

    # An ephemeral node disappears before the terminal snapshot and never
    # returns: its last observation is an earlier snapshot.
    last_transition_index = graph_sequence.horizon - 1

    ephemeral = sorted(
        node_id
        for node_id, last in last_seen.items()
        if last <= last_transition_index and node_id not in terminal_node_ids
    )

    unobserved_in_terminal = sorted(
        node_id
        for node_id in first_seen
        if node_id not in terminal_node_ids
    )

    reused_ids = sorted(
        edge_id
        for edge_id, times in propagation_id_times.items()
        if len(times) > 1
    )

    protected = sorted(
        {
            node.node_id
            for snapshot in snapshots
            for node in snapshot.nodes
            if node.node_type is NodeType.PROTECTED_RESOURCE
        }
    )

    transition_counts = tuple(propagation_counts[:-1])

    return TemporalGraphDiagnostics(
        horizon=graph_sequence.horizon,
        snapshot_count=len(snapshots),
        node_count_per_snapshot=tuple(node_counts),
        relationship_edge_count_per_snapshot=tuple(relationship_counts),
        propagation_edge_count_per_snapshot=tuple(propagation_counts),
        transition_propagation_counts=transition_counts,
        coordinate_count=sum(transition_counts),
        distinct_node_ids=len(first_seen),
        ephemeral_node_ids=tuple(ephemeral),
        unobserved_in_terminal_ids=tuple(unobserved_in_terminal),
        reused_propagation_ids=tuple(reused_ids),
        parallel_channel_groups=parallel_groups,
        protected_resource_ids=tuple(protected),
    )
