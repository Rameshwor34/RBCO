"""A conservative union bound over time-expanded compromise walks.

Derivation
==========

The model is the one ``rbco.risk.protected_event`` and
``rbco.propagation.transition`` implement:

1. The sequence is G_0 .. G_H with H transitions. Only edges of
   G_0 .. G_(H-1) are attempts; terminal-snapshot edges are never
   attempts and carry no coordinate.
2. During transition t, an attempt on edge e = (u, v, capability c) fires
   iff (a) u is compromised at the start of t, that is u is in z_t;
   (b) the schedule holds the grant (owner(e), c) at t; and (c) the
   Bernoulli attempt succeeds. Attempts are independent across edges.
3. z_(t+1) = z_t union the targets of the fired attempts. Compromise is
   persistent, and a node compromised during t cannot propagate until t+1.
4. The protected event is E = {z_t meets K for some t in 0 .. H}.

A *walk* of length m >= 1 is a sequence of attempts e_1 .. e_m with

- strictly increasing transition indices t_1 < ... < t_m;
- source(e_1) in z_0;
- target(e_k) = source(e_(k+1)) for every k;
- each e_k granted at t_k;
- target(e_m) in K.

A_w is the event "every attempt of w succeeds".

Claim: E is a subset of the union of A_w over all walks w.

Proof: If K meets z_0 then E is certain, and the bound is 1 by the
initial-hit rule below. Otherwise let j >= 1 be the first index with
K meeting z_j, and let v in K be a node newly compromised in transition
j-1. Then some attempt (u, v) at t = j-1 fired, so u is in z_t and the
grant is held. If u is in z_0, the one-edge walk at time t is realised.
Otherwise u was newly compromised in some transition i < t, which gives
another fired edge into u at a strictly earlier time. Repeating this
argument gives a chain of strictly increasing times that ends in z_0:
a walk whose every attempt fired. Induction on j proves the claim.

Because the times strictly increase, the set of walks is finite even when
the graph has cycles, and a chain never uses two edges of the same
transition (the synchronous rule forbids it).

Probability bound: for any feasible P and any walk w,

    Pr_P(A_w) = product over e in w of p_e
             <= product over e in w of u_e,

because 0 <= p_e <= u_e at every coordinate. Hence

    R_H(x, P) = Pr_P(E)
             <= sum over w of Pr_P(A_w)
             <= sum over w of product over e in w of u_e.

The right side does not depend on P, so it upper-bounds
sup over P in U of R_H(x, P) for every budget Gamma_U. The budget is
deliberately unused: that is the price of a bound that needs no
independence assumption across walks. The sum can exceed 1 and is
reported clamped to 1, because a probability cannot exceed 1.

What this bound is not
======================

It is not exact. It is not the risk at the worst-case tensor. It counts
overlapping walks more than once. It is valid only under the assumptions
above: single-source "one compromised predecessor is enough" propagation,
independent attempts, persistent compromise and the synchronous rule. If
the model required k compromised neighbours at once, a single path would
no longer dominate the event and this module would be wrong.

The coarseness is a property of the method, not of the implementation:
the tests compare it against exact rational risk on every small fixture.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from typing import Mapping

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.exact import exact_fraction
from rbco.graphs.types import GraphSequence, PropagationEdge
from rbco.propagation.types import CompromiseState
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)

DEFAULT_WALK_LIMIT = 4096


@dataclass(frozen=True, slots=True)
class Walk:
    """One time-expanded path from an initial foothold to the protected set."""

    node_ids: tuple[str, ...]
    edge_ids: tuple[str, ...]
    time_indices: tuple[int, ...]
    probability: Fraction

    def as_dict(self) -> dict[str, object]:
        return {
            "node_ids": list(self.node_ids),
            "edge_ids": list(self.edge_ids),
            "time_indices": list(self.time_indices),
            "probability": [
                self.probability.numerator,
                self.probability.denominator,
            ],
        }


@dataclass(frozen=True, slots=True)
class WalkBound:
    """The enumerated walks and the conservative bound they certify."""

    walks: tuple[Walk, ...]
    total: Fraction
    bound: Fraction
    initial_hit: bool
    walk_limit: int

    @property
    def walk_count(self) -> int:
        return len(self.walks)

    def as_dict(self) -> dict[str, object]:
        return {
            "walk_count": self.walk_count,
            "total": [self.total.numerator, self.total.denominator],
            "bound": [self.bound.numerator, self.bound.denominator],
            "initial_hit": self.initial_hit,
            "walk_limit": self.walk_limit,
        }


def _active_edges(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
) -> tuple[tuple[PropagationEdge, ...], ...]:
    """Return the granted propagation edges of every transition."""

    allocation_schedule.validate_against(graph_sequence)
    transitions: list[tuple[PropagationEdge, ...]] = []

    for time_index, snapshot in enumerate(
        graph_sequence.transition_snapshots
    ):
        grants = allocation_schedule.at(time_index).grants
        transitions.append(
            tuple(
                sorted(
                    (
                        edge
                        for edge in snapshot.propagation_edges
                        if (edge.capability_owner_id, edge.capability_id)
                        in grants
                    ),
                    key=lambda edge: edge.edge_id,
                )
            )
        )

    return tuple(transitions)


def walk_union_bound(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    protected_node_ids: Iterable[str],
    initial_compromised_node_ids: Iterable[str],
    uncertainty_set: BudgetedProbabilityUncertaintySet,
    *,
    walk_limit: int = DEFAULT_WALK_LIMIT,
) -> WalkBound:
    """Enumerate every walk and return the sum of its upper probabilities.

    The enumeration is exhaustive under the walk definition in the module
    docstring. ``walk_limit`` guards the count: when it would be exceeded
    the call raises instead of returning the sum of a smaller, unstated
    walk set, because a truncated sum is not a bound.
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

    if not isinstance(
        uncertainty_set,
        BudgetedProbabilityUncertaintySet,
    ):
        raise TypeError(
            "uncertainty_set must be a BudgetedProbabilityUncertaintySet."
        )

    if isinstance(walk_limit, bool) or not isinstance(walk_limit, int):
        raise TypeError("walk_limit must be an integer.")

    if walk_limit < 1:
        raise ValueError("walk_limit must be positive.")

    if isinstance(protected_node_ids, (str, bytes)):
        raise TypeError(
            "protected_node_ids must be an iterable of identifiers."
        )

    protected = frozenset(protected_node_ids)
    initial_state = CompromiseState.initial(
        graph_sequence.initial_snapshot,
        initial_compromised_node_ids,
    )
    uncertainty_set.validate_against(graph_sequence)

    upper = {
        coordinate: exact_fraction(
            value,
            f"Upper probability for {coordinate!r}",
        )
        for coordinate, value in uncertainty_set.upper_probabilities.items()
    }

    if protected.intersection(initial_state.compromised_node_ids):
        return WalkBound((), Fraction(1), Fraction(1), True, walk_limit)

    transitions = _active_edges(graph_sequence, allocation_schedule)
    horizon = graph_sequence.horizon
    walks: list[Walk] = []

    def extend(
        node_id: str,
        earliest_time: int,
        node_ids: tuple[str, ...],
        edge_ids: tuple[str, ...],
        times: tuple[int, ...],
        probability: Fraction,
    ) -> None:
        if len(edge_ids) >= horizon:
            return

        for time_index in range(earliest_time, horizon):
            for edge in transitions[time_index]:
                if edge.source_id != node_id:
                    continue

                coordinate = EdgeTimeCoordinate(
                    edge.edge_id,
                    time_index,
                )
                edge_probability = upper[coordinate]
                next_probability = probability * edge_probability

                if edge.target_id in protected:
                    walks.append(
                        Walk(
                            node_ids + (edge.target_id,),
                            edge_ids + (edge.edge_id,),
                            times + (time_index,),
                            next_probability,
                        )
                    )

                    if len(walks) > walk_limit:
                        raise ValueError(
                            f"More than {walk_limit} walks; the bound "
                            "would need a larger walk_limit. A truncated "
                            "sum is not a bound."
                        )

                    # The first protected hit ends the walk; the
                    # domination argument traces the first such hit.
                    continue

                extend(
                    edge.target_id,
                    time_index + 1,
                    node_ids + (edge.target_id,),
                    edge_ids + (edge.edge_id,),
                    times + (time_index,),
                    next_probability,
                )

    for node_id in sorted(initial_state.compromised_node_ids):
        extend(node_id, 0, (node_id,), (), (), Fraction(1))

    walks.sort(key=lambda walk: (walk.time_indices, walk.edge_ids))
    total = sum((walk.probability for walk in walks), Fraction(0))

    return WalkBound(
        tuple(walks),
        total,
        min(total, Fraction(1)),
        False,
        walk_limit,
    )
