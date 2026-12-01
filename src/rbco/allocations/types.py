"""Immutable capability allocations and fixed-horizon schedules."""

from __future__ import annotations

from dataclasses import dataclass

from rbco.graphs.types import GraphSequence, NodeType


def _validate_identifier(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{field_name} must be a string.")

    if not value:
        raise ValueError(f"{field_name} must not be empty.")

    if value != value.strip():
        raise ValueError(
            f"{field_name} must not contain outer whitespace."
        )

    if not value.strip():
        raise ValueError(f"{field_name} must not be whitespace.")

    return value


@dataclass(frozen=True, slots=True)
class CapabilityAllocation:
    """Immutable binary grants for one graph transition."""

    grants: frozenset[tuple[str, str]]

    def __post_init__(self) -> None:
        raw = self.grants

        if isinstance(raw, (str, bytes)):
            raise TypeError("grants must be an iterable of grant pairs.")

        try:
            iterator = iter(raw)
        except TypeError as exc:
            raise TypeError("grants must be iterable.") from exc

        normalized: set[tuple[str, str]] = set()

        for index, pair in enumerate(iterator):
            if isinstance(pair, (str, bytes)):
                raise TypeError(
                    f"Grant {index} must be a two-item pair."
                )

            if not isinstance(pair, (tuple, list)):
                raise TypeError(
                    f"Grant {index} must be a tuple or list."
                )

            if len(pair) != 2:
                raise ValueError(
                    f"Grant {index} must contain exactly two items."
                )

            agent_id = _validate_identifier(
                pair[0], f"Grant {index} agent_id"
            )
            capability_id = _validate_identifier(
                pair[1], f"Grant {index} capability_id"
            )

            grant = (agent_id, capability_id)

            if grant in normalized:
                raise ValueError(f"Duplicate capability grant: {grant!r}")

            normalized.add(grant)

        object.__setattr__(self, "grants", frozenset(normalized))

    def is_granted(self, agent_id: str, capability_id: str) -> bool:
        agent_id = _validate_identifier(agent_id, "agent_id")
        capability_id = _validate_identifier(
            capability_id, "capability_id"
        )
        return (agent_id, capability_id) in self.grants

    def capability_gate(self, agent_id: str, capability_id: str) -> int:
        """Return 1 if authorized, otherwise 0.

        Authorization is independent of the owner's compromise state.
        """
        return int(self.is_granted(agent_id, capability_id))


@dataclass(frozen=True, slots=True)
class CapabilityAllocationSchedule:
    """Exactly H predetermined allocations for H transitions."""

    allocations: tuple[CapabilityAllocation, ...]

    def __post_init__(self) -> None:
        raw = self.allocations

        if isinstance(raw, (str, bytes)):
            raise TypeError("allocations must be an iterable.")

        try:
            frozen = tuple(raw)
        except TypeError as exc:
            raise TypeError("allocations must be iterable.") from exc

        if not frozen:
            raise ValueError(
                "An allocation schedule must contain at least one transition."
            )

        for index, allocation in enumerate(frozen):
            if not isinstance(allocation, CapabilityAllocation):
                raise TypeError(
                    f"Schedule entry {index} must be a CapabilityAllocation."
                )

        object.__setattr__(self, "allocations", frozen)

    @property
    def horizon(self) -> int:
        return len(self.allocations)

    def at(self, time_index: int) -> CapabilityAllocation:
        if isinstance(time_index, bool) or not isinstance(time_index, int):
            raise TypeError("time_index must be an integer.")

        if time_index < 0 or time_index >= self.horizon:
            raise IndexError(
                f"Transition index {time_index} outside "
                f"[0, {self.horizon - 1}]."
            )

        return self.allocations[time_index]

    def validate_against(self, graph_sequence: GraphSequence) -> None:
        """Validate grants against the matching G_t for each transition."""

        if not isinstance(graph_sequence, GraphSequence):
            raise TypeError("graph_sequence must be a GraphSequence.")

        if self.horizon != graph_sequence.horizon:
            raise ValueError(
                "Allocation schedule horizon does not match graph sequence."
            )

        transition_snapshots = graph_sequence.transition_snapshots

        for time_index, (allocation, snapshot) in enumerate(
            zip(self.allocations, transition_snapshots)
        ):
            nodes = snapshot.node_by_id

            for agent_id, capability_id in allocation.grants:
                node = nodes.get(agent_id)

                if node is None:
                    raise ValueError(
                        f"Transition {time_index}: unknown agent {agent_id!r}."
                    )

                if node.node_type is not NodeType.AGENT:
                    raise ValueError(
                        f"Transition {time_index}: {agent_id!r} is not an agent."
                    )

                if capability_id not in node.capabilities:
                    raise ValueError(
                        f"Transition {time_index}: agent {agent_id!r} "
                        f"does not declare {capability_id!r}."
                    )