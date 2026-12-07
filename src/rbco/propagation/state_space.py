"""State-space accounting for one evaluation horizon.

A compromise state is a subset of the eligible nodes, so the state space has
at most ``2 ** n`` members for ``n`` eligible nodes. This module reports that
bound and can enforce an explicit limit on it.

What the bound is and is not:

- It is an *upper bound* on the number of subsets, not the number of states
  reachable under the transition rule. Persistence, blocked allocations, and
  unreachable sources can make the reachable set much smaller. A caller that
  needs the reachable count must enumerate it.
- Eligibility is pooled over the whole horizon. A node that becomes eligible
  only in a later snapshot is still a possible member of a state at that
  time, and compromise persists, so pooling is the correct way to bound the
  state space of the horizon. It can therefore exceed the eligible count of
  any single snapshot.
- The bound counts states only. Uncertainty coordinates are reported
  alongside because the exact and branch-and-bound paths are exponential in
  the coordinate count, not in the state count; a caller needs both numbers
  to judge the cost of a horizon.

Nothing here evaluates risk, simulates propagation, or changes a model. The
limit check raises on violation; it never silently truncates.
"""

from __future__ import annotations

from dataclasses import dataclass

from rbco.graphs.types import GraphSequence


@dataclass(frozen=True, slots=True)
class CompromiseStateSpace:
    """State-space bound and horizon shape for one graph sequence.

    ``maximum_state_count`` is ``2 ** eligible_node_count``, the number of
    subsets of the pooled eligible nodes. ``coordinate_count`` is the number
    of propagation edge-time coordinates in the transition snapshots, which
    is the exponent of the exact and branch-and-bound risk paths.
    """

    eligible_node_count: int
    maximum_state_count: int
    horizon: int
    coordinate_count: int

    @property
    def bits_per_state(self) -> int:
        """Bits needed to index one state, i.e. the eligible node count."""

        return self.eligible_node_count

    def exceeds(
        self,
        *,
        max_states: int | None = None,
        max_eligible_nodes: int | None = None,
    ) -> bool:
        """Return whether the bound exceeds either supplied limit."""

        if max_states is not None:
            if max_states < 0:
                return True
            if self.maximum_state_count > max_states:
                return True

        if max_eligible_nodes is not None:
            if max_eligible_nodes < 0:
                return True
            if self.eligible_node_count > max_eligible_nodes:
                return True

        return False

    def as_dict(self) -> dict[str, int]:
        """Return a JSON-friendly view."""

        return {
            "eligible_node_count": self.eligible_node_count,
            "maximum_state_count": self.maximum_state_count,
            "horizon": self.horizon,
            "coordinate_count": self.coordinate_count,
        }


def _validate_limit(value: object, name: str) -> int | None:
    if value is None:
        return None

    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be a nonnegative integer or None.")

    if value < 0:
        raise ValueError(f"{name} must be nonnegative.")

    return value


def state_space_size(graph_sequence: GraphSequence) -> CompromiseStateSpace:
    """Return the state-space bound for one graph sequence.

    Eligible identifiers are pooled across every snapshot, including the
    terminal one, because a node eligible at the end of the horizon is a
    possible state member. Coordinates count propagation edges in the
    transition snapshots only; the terminal snapshot creates no transition.
    """

    if not isinstance(graph_sequence, GraphSequence):
        raise TypeError("graph_sequence must be a GraphSequence.")

    eligible: set[str] = set()
    coordinate_count = 0

    for snapshot in graph_sequence.snapshots:
        eligible.update(
            node.node_id
            for node in snapshot.nodes
            if node.compromise_eligible
        )

    for snapshot in graph_sequence.transition_snapshots:
        coordinate_count += len(snapshot.propagation_edges)

    return CompromiseStateSpace(
        eligible_node_count=len(eligible),
        maximum_state_count=1 << len(eligible),
        horizon=graph_sequence.horizon,
        coordinate_count=coordinate_count,
    )


def require_state_space(
    graph_sequence: GraphSequence,
    *,
    max_states: int | None = None,
    max_eligible_nodes: int | None = None,
) -> CompromiseStateSpace:
    """Return the bound, raising when it exceeds a supplied limit.

    Both limits are optional. A limit of zero is meaningful: it admits only
    the empty state space (``2 ** 0``) or a horizon with no eligible nodes.
    """

    max_states = _validate_limit(max_states, "max_states")
    max_eligible_nodes = _validate_limit(
        max_eligible_nodes, "max_eligible_nodes"
    )

    space = state_space_size(graph_sequence)

    if (
        max_eligible_nodes is not None
        and space.eligible_node_count > max_eligible_nodes
    ):
        raise ValueError(
            "State-space accounting supports at most "
            f"{max_eligible_nodes} eligible nodes across the horizon; "
            f"this graph sequence has {space.eligible_node_count} and "
            f"therefore at most {space.maximum_state_count} states."
        )

    if max_states is not None and space.maximum_state_count > max_states:
        raise ValueError(
            "State-space accounting supports at most "
            f"{max_states} states; this graph sequence has "
            f"{space.eligible_node_count} eligible nodes and therefore at "
            f"most {space.maximum_state_count} states."
        )

    return space
