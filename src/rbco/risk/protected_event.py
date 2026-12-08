"""Canonical deterministic protected-event evaluation.

Both exact risk paths (``evaluate_fixed_tensor_risk_exact`` and
``build_robust_risk_polynomial``) must decide, for one realised vector of
edge-attempt outcomes, whether the protected event occurred. That decision
is defined here once, so the two paths cannot drift apart, and so the
horizon convention is stated in the module that implements it rather than
only in prose.

Horizon convention
------------------

For a graph sequence G_0 .. G_H with H transitions and a realised attempt
assignment over the transition coordinates:

- The states are z_0 (the initial compromise state, before any transition)
  and z_1 .. z_H (the state after each transition). There are exactly H+1
  states, and there is no state after G_H.
- The protected event occurs iff K intersects z_t for some t in 0..H. The
  event therefore includes t = 0: a protected identity that is already
  compromised initially makes the event certain, for every assignment.
- Only edges in a transition snapshot G_t (t < H) can propagate. Edges in
  the terminal snapshot G_H are never attempts: they carry no probability
  and contribute no coordinate.
- Compromise is synchronous and persistent. A node compromised at the
  beginning of transition t may propagate during t; a node newly
  compromised during t may not propagate until transition t+1. Once
  compromised, an identity stays compromised.

This module evaluates a supplied assignment. It does not enumerate,
sample, or optimize over attempt vectors.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Iterable

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence
from rbco.uncertainty.types import EdgeTimeCoordinate


def iter_compromised_states(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    initial_compromised_node_ids: Iterable[str],
    coordinate_positions: Mapping[EdgeTimeCoordinate, int],
    assignment: int,
) -> Iterator[frozenset[str]]:
    """Yield the compromised set after each horizon state, z_0 .. z_H.

    Yields exactly ``graph_sequence.horizon + 1`` frozensets. The first is
    the initial set, yielded before any transition is applied, which is
    what makes the t = 0 part of the protected-event horizon explicit.
    """

    compromised = frozenset(initial_compromised_node_ids)
    yield compromised

    for time_index, snapshot in enumerate(
        graph_sequence.transition_snapshots
    ):
        beginning_state = compromised
        newly_compromised: set[str] = set()
        granted = allocation_schedule.at(time_index).grants

        for edge in snapshot.propagation_edges:
            if edge.source_id not in beginning_state:
                continue

            if (edge.capability_owner_id, edge.capability_id) not in granted:
                continue

            coordinate = EdgeTimeCoordinate(edge.edge_id, time_index)
            coordinate_index = coordinate_positions[coordinate]

            if assignment & (1 << coordinate_index):
                newly_compromised.add(edge.target_id)

        compromised = beginning_state.union(newly_compromised)
        yield compromised


def protected_event_occurs(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    protected_node_ids: Iterable[str],
    initial_compromised_node_ids: Iterable[str],
    coordinate_positions: Mapping[EdgeTimeCoordinate, int],
    assignment: int,
) -> bool:
    """Return whether the protected event occurs for one assignment.

    Checks the states z_0 .. z_H in order and stops at the first state whose
    compromised set meets the protected set, so an initial foothold is
    detected without applying any transition.
    """

    protected = frozenset(protected_node_ids)

    if not protected:
        return False

    return any(
        not protected.isdisjoint(state)
        for state in iter_compromised_states(
            graph_sequence,
            allocation_schedule,
            initial_compromised_node_ids,
            coordinate_positions,
            assignment,
        )
    )
