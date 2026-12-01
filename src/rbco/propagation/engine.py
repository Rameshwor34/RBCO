"""Synchronous stochastic compromise propagation for RBCO v1."""

from __future__ import annotations

import random

from collections.abc import Mapping
from types import MappingProxyType

from rbco.graphs.types import GraphSequence, GraphSnapshot
from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.propagation.types import CompromiseState


def _validate_transition_inputs(
    snapshot: GraphSnapshot,
    allocation: CapabilityAllocation,
    state: CompromiseState,
) -> None:
    if not isinstance(snapshot, GraphSnapshot):
        raise TypeError("snapshot must be a GraphSnapshot.")

    if not isinstance(allocation, CapabilityAllocation):
        raise TypeError("allocation must be a CapabilityAllocation.")

    if not isinstance(state, CompromiseState):
        raise TypeError("state must be a CompromiseState.")

    if snapshot.propagation_probabilities is None:
        raise ValueError(
            "A transition snapshot must define propagation probabilities."
        )

    current_nodes = {
        node.node_id: node
        for node in snapshot.nodes
    }

    for node_id in state.compromised_node_ids:
        current = current_nodes.get(node_id)

        if current is not None and not current.compromise_eligible:
            raise ValueError(
                f"Compromised node {node_id!r} is currently ineligible."
            )


def transition(
    snapshot: GraphSnapshot,
    allocation: CapabilityAllocation,
    state: CompromiseState,
    attempt_outcomes: Mapping[str, bool],
) -> CompromiseState:
    """Apply one synchronous transition using explicit edge outcomes."""

    _validate_transition_inputs(snapshot, allocation, state)

    if not isinstance(attempt_outcomes, Mapping):
        raise TypeError("attempt_outcomes must be a mapping.")

    edges = tuple(
        sorted(snapshot.propagation_edges, key=lambda edge: edge.edge_id)
    )

    expected_ids = {edge.edge_id for edge in edges}
    supplied_ids = set(attempt_outcomes.keys())

    if supplied_ids != expected_ids:
        missing = expected_ids - supplied_ids
        extra = supplied_ids - expected_ids

        raise ValueError(
            "Attempt outcome keys must exactly match propagation edges. "
            f"Missing={sorted(missing)!r}, extra={sorted(extra)!r}"
        )

    for edge_id, outcome in attempt_outcomes.items():
        if not isinstance(edge_id, str):
            raise TypeError("Attempt outcome keys must be strings.")
        if type(outcome) is not bool:
            raise TypeError("Attempt outcomes must be Boolean values.")

    beginning_state = state.compromised_node_ids
    newly_compromised: set[str] = set()

    for edge in edges:
        if edge.source_id not in beginning_state:
            continue

        if not allocation.is_granted(
            edge.capability_owner_id,
            edge.capability_id,
        ):
            continue

        if attempt_outcomes[edge.edge_id]:
            newly_compromised.add(edge.target_id)

    current_eligible = {
        node.node_id
        for node in snapshot.nodes
        if node.compromise_eligible
    }

    return CompromiseState(
        compromised_node_ids=frozenset(
            set(beginning_state) | newly_compromised
        ),
        known_eligible_node_ids=frozenset(
            set(state.known_eligible_node_ids) | current_eligible
        ),
    )


def sample_attempt_outcomes(
    snapshot: GraphSnapshot,
    rng: random.Random,
) -> Mapping[str, bool]:
    """Sample independent Bernoulli outcomes for every propagation edge."""

    if not isinstance(snapshot, GraphSnapshot):
        raise TypeError("snapshot must be a GraphSnapshot.")

    if snapshot.propagation_probabilities is None:
        raise ValueError(
            "A transition snapshot must define propagation probabilities."
        )

    if not isinstance(rng, random.Random):
        raise TypeError("rng must be an instance of random.Random.")

    probabilities = snapshot.propagation_probabilities

    outcomes = {
        edge.edge_id: (
            rng.random() < probabilities[edge.edge_id]
        )
        for edge in sorted(
            snapshot.propagation_edges,
            key=lambda item: item.edge_id,
        )
    }

    return MappingProxyType(outcomes)


def simulate_horizon(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    initial_compromised_node_ids=(),
    seed: int = 0,
) -> tuple[CompromiseState, ...]:
    """Simulate one seeded trajectory over exactly H transitions.

    Returns H+1 states. This is one trajectory, not a risk estimate or
    robust-risk guarantee.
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

    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and cannot be Boolean.")

    allocation_schedule.validate_against(graph_sequence)

    current_state = CompromiseState.initial(
        graph_sequence.initial_snapshot,
        initial_compromised_node_ids,
    )

    rng = random.Random(seed)
    states = [current_state]

    for time_index, snapshot in enumerate(
        graph_sequence.transition_snapshots
    ):
        outcomes = sample_attempt_outcomes(snapshot, rng)

        current_state = transition(
            snapshot,
            allocation_schedule.at(time_index),
            current_state,
            outcomes,
        )

        states.append(current_state)

    if len(states) != graph_sequence.horizon + 1:
        raise RuntimeError("Internal horizon-state count invariant failed.")

    return tuple(states)