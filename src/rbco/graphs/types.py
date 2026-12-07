"""Validated, immutable typed graph structures for RBCO.

A GraphSnapshot represents one G_t and the probabilities
associated with the transition from t to t+1.

Propagation probabilities are transition-specific and are
stored separately from propagation-edge identity.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from math import isfinite
from numbers import Real
from types import MappingProxyType
from typing import Mapping


class NodeType(str, Enum):
    """Recognized RBCO node types."""

    AGENT = "agent"
    TOOL = "tool"
    API = "api"
    MEMORY = "memory"
    DATABASE = "database"
    PROTECTED_RESOURCE = "protected_resource"


class EdgeType(str, Enum):
    """Recognized RBCO edge types."""

    ACCESS = "access"
    DEPENDENCY = "dependency"
    PROPAGATION = "propagation"


def _validate_identifier(value: str, field_name: str) -> None:
    """Require a nonempty string without outer whitespace."""

    if not isinstance(value, str):
        raise TypeError(f"{field_name} must be a string.")

    if not value or not value.strip():
        raise ValueError(f"{field_name} must not be empty.")

    if value != value.strip():
        raise ValueError(
            f"{field_name} must not contain outer whitespace."
        )


@dataclass(frozen=True, slots=True)
class NetworkNode:
    """A typed node with explicit compromise eligibility.

    Only agent nodes may declare capability domains.
    """

    node_id: str
    node_type: NodeType
    compromise_eligible: bool
    capabilities: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        _validate_identifier(self.node_id, "node_id")

        if not isinstance(self.node_type, NodeType):
            raise TypeError("node_type must be a NodeType.")

        if not isinstance(self.compromise_eligible, bool):
            raise TypeError(
                "compromise_eligible must be a bool."
            )

        if isinstance(self.capabilities, str):
            raise TypeError(
                "capabilities must be an iterable of identifiers, "
                "not a string."
            )

        try:
            normalized = frozenset(self.capabilities)
        except TypeError as exc:
            raise TypeError(
                "capabilities must be an iterable of hashable identifiers."
            ) from exc

        for capability_id in normalized:
            _validate_identifier(capability_id, "capability_id")

        if self.node_type is not NodeType.AGENT and normalized:
            raise ValueError(
                "Only agent nodes may declare capability domains."
            )

        object.__setattr__(self, "capabilities", normalized)


@dataclass(frozen=True, slots=True)
class RelationshipEdge:
    """An access or dependency edge, not a propagation edge."""

    edge_id: str
    source_id: str
    target_id: str
    edge_type: EdgeType

    def __post_init__(self) -> None:
        _validate_identifier(self.edge_id, "edge_id")
        _validate_identifier(self.source_id, "source_id")
        _validate_identifier(self.target_id, "target_id")

        if not isinstance(self.edge_type, EdgeType):
            raise TypeError("edge_type must be an EdgeType.")

        if self.edge_type not in (
            EdgeType.ACCESS,
            EdgeType.DEPENDENCY,
        ):
            raise ValueError(
                "RelationshipEdge supports only ACCESS or DEPENDENCY."
            )


@dataclass(frozen=True, slots=True)
class PropagationEdge:
    """A directed edge controlled by one agent capability."""

    edge_id: str
    source_id: str
    target_id: str
    capability_id: str
    capability_owner_id: str

    def __post_init__(self) -> None:
        _validate_identifier(self.edge_id, "edge_id")
        _validate_identifier(self.source_id, "source_id")
        _validate_identifier(self.target_id, "target_id")
        _validate_identifier(self.capability_id, "capability_id")
        _validate_identifier(
            self.capability_owner_id,
            "capability_owner_id",
        )


@dataclass(frozen=True, slots=True)
class GraphSnapshot:
    """A validated graph G_t and optional outgoing probabilities.

    A mapping supplies the complete transition probabilities from
    t to t+1. Every propagation edge must have exactly one entry.

    None explicitly indicates that no outgoing transition
    probability mapping is attached to this snapshot. GraphSequence
    restricts this representation to its terminal snapshot.

    The graph records and any supplied probability mapping are immutable.
    """

    time_index: int
    nodes: tuple[NetworkNode, ...]
    edges: tuple[RelationshipEdge | PropagationEdge, ...]
    propagation_probabilities: Mapping[str, float] | None = None
    allow_propagation_self_loops: bool = False
    # Two propagation edges with the same source, target, capability, and
    # owner are two independent Bernoulli attempts on one causal channel.
    # That is a legitimate model (parallel redundancy), so it stays enabled
    # by default. Set this to False to reject such duplicates when a model
    # intends one attempt per channel and an accidental duplicate would be
    # silently double-counted in the risk polynomial.
    allow_parallel_propagation_edges: bool = True

    def __post_init__(self) -> None:

        if type(self.time_index) is not int or self.time_index < 0:
            raise ValueError(
                "time_index must be a nonnegative integer."
            )

        if not isinstance(self.allow_propagation_self_loops, bool):
            raise TypeError(
                "allow_propagation_self_loops must be a bool."
            )

        if not isinstance(self.allow_parallel_propagation_edges, bool):
            raise TypeError(
                "allow_parallel_propagation_edges must be a bool."
            )

        try:
            nodes = tuple(self.nodes)
            edges = tuple(self.edges)
        except TypeError as exc:
            raise TypeError(
                "nodes and edges must be iterable."
            ) from exc

        if any(
            not isinstance(node, NetworkNode)
            for node in nodes
        ):
            raise TypeError(
                "Every graph node must be a NetworkNode."
            )

        if any(
            not isinstance(
                edge,
                (RelationshipEdge, PropagationEdge),
            )
            for edge in edges
        ):
            raise TypeError(
                "Every graph edge must be a RelationshipEdge "
                "or PropagationEdge."
            )

        object.__setattr__(self, "nodes", nodes)
        object.__setattr__(self, "edges", edges)

        # Validate node identity.

        node_by_id: dict[str, NetworkNode] = {}

        for node in nodes:
            if node.node_id in node_by_id:
                raise ValueError(
                    f"Duplicate node identifier: {node.node_id}"
                )

            node_by_id[node.node_id] = node

        # Validate edge identity and references.

        edge_ids: set[str] = set()
        propagation_channels: dict[tuple[str, str, str, str], str] = {}

        for edge in edges:

            if edge.edge_id in edge_ids:
                raise ValueError(
                    f"Duplicate edge identifier: {edge.edge_id}"
                )

            edge_ids.add(edge.edge_id)

            if edge.source_id not in node_by_id:
                raise ValueError(
                    f"Unknown source node '{edge.source_id}' "
                    f"on edge '{edge.edge_id}'."
                )

            if edge.target_id not in node_by_id:
                raise ValueError(
                    f"Unknown target node '{edge.target_id}' "
                    f"on edge '{edge.edge_id}'."
                )

            if isinstance(edge, PropagationEdge):

                source = node_by_id[edge.source_id]
                target = node_by_id[edge.target_id]

                if not source.compromise_eligible:
                    raise ValueError(
                        f"Propagation source '{source.node_id}' "
                        "is not compromise-eligible."
                    )

                if not target.compromise_eligible:
                    raise ValueError(
                        f"Propagation target '{target.node_id}' "
                        "is not compromise-eligible."
                    )

                if (
                    edge.source_id == edge.target_id
                    and not self.allow_propagation_self_loops
                ):
                    raise ValueError(
                        f"Propagation self-loop '{edge.edge_id}' "
                        "is disabled."
                    )

                owner = node_by_id.get(
                    edge.capability_owner_id
                )

                if owner is None:
                    raise ValueError(
                        f"Unknown capability owner "
                        f"'{edge.capability_owner_id}' "
                        f"on edge '{edge.edge_id}'."
                    )

                if owner.node_type is not NodeType.AGENT:
                    raise ValueError(
                        f"Capability owner '{owner.node_id}' "
                        "must be an agent node."
                    )

                if edge.capability_id not in owner.capabilities:
                    raise ValueError(
                        f"Capability '{edge.capability_id}' is not "
                        f"declared in agent '{owner.node_id}' "
                        "capability domain."
                    )

                # Two edges with the same source, target, and capability
                # pair are two independent Bernoulli attempts on one
                # causal channel. The probability model assigns one
                # coordinate per edge, so a duplicated channel would be
                # double-counted in the risk polynomial. Reject it instead
                # of silently modelling two attempts.
                channel = (
                    edge.source_id,
                    edge.target_id,
                    edge.capability_id,
                    edge.capability_owner_id,
                )
                previous_edge_id = propagation_channels.get(channel)

                if (
                    previous_edge_id is not None
                    and not self.allow_parallel_propagation_edges
                ):
                    raise ValueError(
                        "Duplicate propagation channel: edges "
                        f"{previous_edge_id!r} and {edge.edge_id!r} share "
                        "source, target, capability, and owner. Use one "
                        "edge or model a distinct capability."
                    )

                propagation_channels[channel] = edge.edge_id

        if self.propagation_probabilities is None:
            object.__setattr__(
                self,
                'propagation_probabilities',
                None,
            )
        else:
            # Validate probability mapping before set operations.

            if not isinstance(
                self.propagation_probabilities,
                Mapping,
            ):
                raise TypeError(
                    "propagation_probabilities must be a mapping."
                )

            probabilities = dict(self.propagation_probabilities)

            for edge_id in probabilities:
                _validate_identifier(
                    edge_id,
                    "propagation probability edge_id",
                )

            propagation_edge_ids = {
                edge.edge_id
                for edge in edges
                if isinstance(edge, PropagationEdge)
            }

            supplied_ids = set(probabilities)

            missing = propagation_edge_ids - supplied_ids
            unexpected = supplied_ids - propagation_edge_ids

            if missing:
                raise ValueError(
                    "Missing propagation probabilities for edges: "
                    + ", ".join(sorted(missing))
                )

            if unexpected:
                raise ValueError(
                    "Probabilities supplied for non-propagation "
                    "or unknown edges: "
                    + ", ".join(sorted(unexpected))
                )

            # Validate finite probabilities in [0, 1].

            for edge_id, probability in probabilities.items():

                if isinstance(probability, bool) or not isinstance(
                    probability,
                    Real,
                ):
                    raise TypeError(
                        f"Probability for edge '{edge_id}' "
                        "must be a real numeric value."
                    )

                numeric_probability = float(probability)

                if not isfinite(numeric_probability):
                    raise ValueError(
                        f"Probability for edge '{edge_id}' "
                        "must be finite."
                    )

                if not 0.0 <= numeric_probability <= 1.0:
                    raise ValueError(
                        f"Probability for edge '{edge_id}' "
                        "must lie in [0, 1]."
                    )

                probabilities[edge_id] = numeric_probability

            object.__setattr__(
                self,
                "propagation_probabilities",
                MappingProxyType(probabilities),
            )

    @property
    def node_by_id(self) -> Mapping[str, NetworkNode]:
        """Return a read-only node lookup."""

        return MappingProxyType(
            {
                node.node_id: node
                for node in self.nodes
            }
        )

    @property
    def propagation_edges(self) -> tuple[PropagationEdge, ...]:
        """Return only propagation edges."""

        return tuple(
            edge
            for edge in self.edges
            if isinstance(edge, PropagationEdge)
        )
@dataclass(frozen=True, slots=True)
class GraphSequence:
    """Immutable snapshots G_0 through G_H for H transitions.

    Node identity metadata. A node identifier denotes one persistent
    entity for the whole horizon: its ``node_type`` and
    ``compromise_eligible`` designation must not change, including across
    a disappearance and reappearance.

    Propagation channel identity. By default, an ``edge_id`` is a
    per-snapshot identifier. Reusing one identifier for different
    channels at different times is supported and is how a multi-hop path
    is written (``source -> mid`` at t=0, ``mid -> vault`` at t=1). The
    uncertainty coordinates ``(edge_id, 0)`` and ``(edge_id, 1)`` are then
    distinct causal channels that merely share a row label.

    Set ``require_stable_channel_identity=True`` to instead require that
    one propagation identifier denote one channel (source, target,
    capability, owner) for the whole horizon. A model that names each
    channel uniquely and wants that naming enforced can opt in; the
    risk polynomial and certificate coordinate labels then identify a
    single channel unambiguously.
    """

    snapshots: tuple[GraphSnapshot, ...]
    require_stable_channel_identity: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.require_stable_channel_identity, bool):
            raise TypeError(
                "require_stable_channel_identity must be a bool."
            )

        try:
            snapshots = tuple(self.snapshots)
        except TypeError as exc:
            raise TypeError(
                "snapshots must be an iterable of GraphSnapshot objects."
            ) from exc

        if len(snapshots) < 2:
            raise ValueError(
                "GraphSequence requires at least two snapshots."
            )

        if any(
            not isinstance(snapshot, GraphSnapshot)
            for snapshot in snapshots
        ):
            raise TypeError(
                "Every sequence entry must be a GraphSnapshot."
            )

        for expected_index, snapshot in enumerate(snapshots):
            if snapshot.time_index != expected_index:
                raise ValueError(
                    "Snapshot time indices must be consecutive "
                    "and start at zero; expected "
                    f"{expected_index}, got {snapshot.time_index}."
                )

            is_terminal = expected_index == len(snapshots) - 1

            if is_terminal:
                if snapshot.propagation_probabilities is not None:
                    raise ValueError(
                        "Terminal snapshot must have "
                        "propagation_probabilities=None."
                    )
            elif snapshot.propagation_probabilities is None:
                raise ValueError(
                    f"Transition snapshot G_{expected_index} "
                    "requires a probability mapping."
                )

        # A node ID denotes one persistent entity throughout this
        # evaluation horizon. Disappearance does not erase its identity
        # metadata: a later reappearance must retain the same node type
        # and compromise-eligibility designation.
        identity_metadata = {}

        for snapshot in snapshots:
            for node in snapshot.nodes:
                metadata = (
                    node.node_type,
                    node.compromise_eligible,
                )

                previous = identity_metadata.get(node.node_id)

                if previous is not None and previous != metadata:
                    previous_type, previous_eligibility = previous

                    raise ValueError(
                        "Node identity metadata must remain stable "
                        "throughout a GraphSequence. "
                        f"Node {node.node_id!r} previously had "
                        f"node_type={previous_type!r} and "
                        "compromise_eligible="
                        f"{previous_eligibility!r}, but now has "
                        f"node_type={node.node_type!r} and "
                        "compromise_eligible="
                        f"{node.compromise_eligible!r}."
                    )

                identity_metadata[node.node_id] = metadata

        # By default an edge identifier is per-snapshot. When the caller
        # opts into stable channel identity, one propagation identifier
        # must denote one (source, target, capability, owner) channel for
        # the whole horizon, so coordinate labels name one channel.
        if self.require_stable_channel_identity:
            propagation_channels: dict[
                str,
                tuple[tuple[str, str, str, str], int],
            ] = {}

            for snapshot in snapshots:
                for edge in snapshot.edges:
                    if not isinstance(edge, PropagationEdge):
                        continue

                    channel = (
                        edge.source_id,
                        edge.target_id,
                        edge.capability_id,
                        edge.capability_owner_id,
                    )

                    previous = propagation_channels.get(edge.edge_id)

                    if previous is not None and previous[0] != channel:
                        previous_channel, previous_time = previous
                        (
                            previous_source,
                            previous_target,
                            previous_capability,
                            previous_owner,
                        ) = previous_channel

                        raise ValueError(
                            "Propagation channel identity must remain "
                            "stable when require_stable_channel_identity "
                            "is set. Edge identifier "
                            f"{edge.edge_id!r} denoted source="
                            f"{previous_source!r}, target="
                            f"{previous_target!r}, capability="
                            f"{previous_capability!r}, owner="
                            f"{previous_owner!r} at time {previous_time}, "
                            "but at time "
                            f"{snapshot.time_index} denotes source="
                            f"{edge.source_id!r}, "
                            f"target={edge.target_id!r}, "
                            f"capability={edge.capability_id!r}, "
                            f"owner={edge.capability_owner_id!r}. Use one "
                            "identifier per causal channel, or leave "
                            "require_stable_channel_identity unset."
                        )

                    propagation_channels[edge.edge_id] = (
                        channel,
                        snapshot.time_index,
                    )

        object.__setattr__(self, "snapshots", snapshots)

    @property
    def horizon(self) -> int:
        return len(self.snapshots) - 1

    @property
    def initial_snapshot(self) -> GraphSnapshot:
        return self.snapshots[0]

    @property
    def terminal_snapshot(self) -> GraphSnapshot:
        return self.snapshots[-1]

    @property
    def transition_snapshots(self) -> tuple[GraphSnapshot, ...]:
        return self.snapshots[:-1]
