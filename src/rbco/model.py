"""RBCO mathematical model invariants and domain contract.

This module encodes the invariants that every implemented RBCO evaluation
path is required to preserve, as checkable predicates. It is the single
place where the model's mathematical assumptions are stated as code that
can be asserted by tests and by validation, rather than only by prose.

It does not perform risk evaluation, optimization, or propagation. It
reposes on the existing immutable types and their __post_init__
validation; it adds model-domain assertions that the types alone do not
capture.

Invariants
----------

For one evaluation horizon with graph sequence G_{0:H}, allocation schedule
x_{0:H-1}, uncertainty set U, protected set K, and initial compromise state
z_0:

1. Horizon alignment. The allocation schedule has exactly H entries, one
   per transition t = 0..H-1. GraphSequence.horizon equals the number of
   transitions, and the terminal snapshot G_H has no outgoing probabilities.

2. Coordinate completeness. The uncertainty-set coordinate domain is
   exactly the set of propagation edge-time pairs (e, t) for e in E_t^prop,
   t = 0..H-1. The terminal snapshot contributes no coordinates.

3. Probability agreement. For every coordinate i = (e, t), the uncertainty
   set's nominal probability equals the probability stored in G_t for edge
   e.

4. Protected-event coverage. Every protected node in K occurs in the graph
   sequence, has type PROTECTED_RESOURCE, and is compromise-eligible. The
   protected event covers states t = 0..H inclusive.

5. Budget domain. 0 <= gamma_u <= N where N is the coordinate count.
   Equality gamma_u = sum(d_i) is feasible; strict excess is not.

6. Synchronous transition. A node compromised at the beginning of transition
   t may propagate during t -> t+1; a node newly compromised in that
   transition may not propagate until t+1 -> t+2.

7. Capability-owner authorization. A propagation edge is authorized when its
   capability is granted by the schedule at that transition. Authorization
   does not require the capability owner to be compromised.

8. Persistent compromise. The compromised set is a superset of its previous
   value after each transition. There is no recovery.

9. Multilinearity. The robust risk polynomial R(d) is multilinear in the
   deviation coordinates d_i. It is coordinate-wise nondecreasing and
   continuous on the feasible domain. It is not convex in general; the
   permanent counterexample max_{d1+d2<=1} d1*d2 = 1/4 at (1/2, 1/2)
   demonstrates that vertex enumeration is unsound.

10. Exactness boundary. Probabilities are stored as Python floats; exactness
    is relative to those stored binary values. gamma_u is the exception: a
    rational budget is preserved exactly in exact_gamma_u.

Unsupported configurations
-------------------------

The v1 model does not support:

- Recovery or remediation dynamics.
- Correlated edge-attempt outcomes.
- Adaptive adversarial probability selection within a horizon.
- Per-edge, per-owner, or per-time uncertainty budgets (the budget is global).
- Higher-degree polynomials in a single coordinate (the representation is
  multilinear, degree at most one per coordinate).
- Probabilities outside [0, 1] or non-finite probabilities.
- Protected nodes that are missing, mis-typed, or ineligible.
- A protected node whose identity metadata changes across the horizon.
- An allocation schedule whose horizon does not match the graph sequence.
- A probability tensor whose coordinates do not exactly match the graph's
  transition propagation edges.

These are rejected by the implementation where relevant. This module states
them as the model contract; it does not extend the model to cover them.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from fractions import Fraction
from typing import Any

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence, NodeType
from rbco.propagation.types import CompromiseState
from rbco.risk.robust_objective import RobustRiskPolynomial
from rbco.uncertainty.budget import require_deviation_budget
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
    coordinate_sort_key,
)


def expected_coordinates(
    graph_sequence: GraphSequence,
) -> tuple[EdgeTimeCoordinate, ...]:
    """Return the exact coordinate domain defined by the graph sequence.

    One coordinate per propagation edge in each transition snapshot.
    The terminal snapshot contributes none.
    """

    if not isinstance(graph_sequence, GraphSequence):
        raise TypeError("graph_sequence must be a GraphSequence.")

    items = tuple(
        EdgeTimeCoordinate(edge.edge_id, snapshot.time_index)
        for snapshot in graph_sequence.transition_snapshots
        for edge in snapshot.propagation_edges
    )

    return tuple(sorted(items, key=coordinate_sort_key))


def assert_model_domain(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    uncertainty_set: BudgetedProbabilityUncertaintySet,
    protected_node_ids: Iterable[str],
    *,
    max_coordinates: int | None = None,
) -> None:
    """Assert that the model inputs satisfy the v1 model contract.

    Raises TypeError or ValueError for a contract violation. This is a
    model-domain check, not a substitute for the per-type validation that
    the immutable types already perform.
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

    # Horizon alignment.
    if allocation_schedule.horizon != graph_sequence.horizon:
        raise ValueError(
            "Allocation schedule horizon does not match graph sequence "
            f"horizon: {allocation_schedule.horizon} vs "
            f"{graph_sequence.horizon}."
        )

    # Coordinate completeness.
    expected = expected_coordinates(graph_sequence)
    actual = uncertainty_set.coordinates

    if len(actual) != len(expected):
        raise ValueError(
            "Uncertainty-set coordinate count does not match the graph "
            f"sequence's propagation edge-time domain: "
            f"{len(actual)} vs {len(expected)}."
        )

    if actual != expected:
        missing = sorted(
            set(expected) - set(actual),
            key=coordinate_sort_key,
        )
        unexpected = sorted(
            set(actual) - set(expected),
            key=coordinate_sort_key,
        )
        raise ValueError(
            "Uncertainty-set coordinates do not match the graph sequence's "
            "propagation edge-time domain. "
            f"Missing: {[ (c.edge_id, c.time_index) for c in missing] }; "
            f"unexpected: {[ (c.edge_id, c.time_index) for c in unexpected] }."
        )

    # Probability agreement.
    for coordinate in expected:
        nominal = uncertainty_set.nominal_probabilities[coordinate]
        graph_probability = (
            graph_sequence.transition_snapshots[coordinate.time_index]
            .propagation_probabilities[coordinate.edge_id]
        )
        if nominal != graph_probability:
            raise ValueError(
                f"Nominal probability mismatch for {coordinate!r}: "
                f"uncertainty set has {nominal!r}, "
                f"graph sequence has {graph_probability!r}."
            )

    # Budget domain.
    n = len(expected)
    gamma_u = uncertainty_set.exact_gamma_u

    if not isinstance(gamma_u, Fraction):
        raise TypeError("exact_gamma_u must be a Fraction.")

    if not 0 <= gamma_u <= n:
        raise ValueError(
            f"gamma_u must satisfy 0 <= gamma_u <= N: "
            f"gamma_u={gamma_u!r}, N={n}."
        )

    # Protected-event coverage.
    _assert_protected_event_coverage(graph_sequence, protected_node_ids)

    # Coordinate limit, if supplied.
    if max_coordinates is not None:
        if isinstance(max_coordinates, bool) or not isinstance(
            max_coordinates, int
        ):
            raise TypeError("max_coordinates must be an integer.")
        if max_coordinates < 0:
            raise ValueError("max_coordinates must be nonnegative.")
        if len(expected) > max_coordinates:
            raise ValueError(
                f"The model domain has {len(expected)} coordinates, "
                f"which exceeds the configured limit of "
                f"{max_coordinates}."
            )


def _assert_protected_event_coverage(
    graph_sequence: GraphSequence,
    protected_node_ids: Iterable[str],
) -> None:
    """Assert that every protected node is covered by the model domain."""

    if isinstance(protected_node_ids, (str, bytes)):
        raise TypeError(
            "protected_node_ids must be an iterable of identifiers."
        )

    try:
        ids = tuple(protected_node_ids)
    except TypeError as exc:
        raise TypeError(
            "protected_node_ids must be iterable."
        ) from exc

    for identifier in ids:
        if not isinstance(identifier, str):
            raise TypeError(
                "Every protected_node_id must be a string."
            )
        if not identifier or identifier.strip() != identifier:
            raise ValueError(
                "Protected node identifiers must be nonempty and free of "
                "outer whitespace."
            )

    observed: dict[str, Any] = {}

    for snapshot in graph_sequence.snapshots:
        for node in snapshot.nodes:
            if node.node_id in ids:
                observed[node.node_id] = node

    missing = set(ids) - set(observed)

    if missing:
        raise ValueError(
            "Protected identifiers do not occur in the graph sequence: "
            f"{sorted(missing)!r}"
        )

    for identifier in sorted(ids):
        node = observed[identifier]

        if node.node_type is not NodeType.PROTECTED_RESOURCE:
            raise ValueError(
                f"Protected node {identifier!r} must have type "
                "PROTECTED_RESOURCE."
            )

        if not node.compromise_eligible:
            raise ValueError(
                f"Protected node {identifier!r} must be "
                "compromise-eligible."
            )


def assert_persistent_compromise(
    before: CompromiseState,
    after: CompromiseState,
) -> None:
    """Assert that compromise persisted across one transition."""

    if not isinstance(before, CompromiseState):
        raise TypeError("before must be a CompromiseState.")
    if not isinstance(after, CompromiseState):
        raise TypeError("after must be a CompromiseState.")

    if not before.compromised_node_ids.issubset(after.compromised_node_ids):
        raise ValueError(
            "Compromise did not persist: the after state does not contain "
            "every compromised node from the before state."
        )


def assert_synchronous_transition_domain(
    snapshot: GraphSnapshot,
    state_before: CompromiseState,
) -> None:
    """Assert the inputs to one synchronous transition are well-formed.

    A node newly compromised during a transition may not propagate in the
    same transition. This function does not simulate the transition; it
    asserts that the domain is consistent with the synchronous rule.

    ``snapshot`` is one transition snapshot G_t with t < H.
    """

    from rbco.graphs.types import GraphSnapshot

    if not isinstance(snapshot, GraphSnapshot):
        raise TypeError("snapshot must be a GraphSnapshot.")

    if not isinstance(state_before, CompromiseState):
        raise TypeError("state_before must be a CompromiseState.")

    if snapshot.propagation_probabilities is None:
        raise ValueError(
            "A transition snapshot must carry propagation probabilities."
        )

    # The beginning-of-transition compromised set must be a subset of the
    # current eligible nodes.
    current_eligible = frozenset(
        node.node_id
        for node in snapshot.nodes
        if node.compromise_eligible
    )

    if not state_before.compromised_node_ids.issubset(current_eligible):
        unknown = (
            state_before.compromised_node_ids - current_eligible
        )
        raise ValueError(
            "Beginning-of-transition compromised nodes must be eligible in "
            f"the current snapshot: unknown={{ {sorted(unknown)!r} }}."
        )


def assert_budget_feasible(
    deviations: Mapping[EdgeTimeCoordinate, Any],
    gamma_u: Fraction,
) -> None:
    """Assert that a deviation point satisfies the global budget.

    Equality is feasible. Raises ValueError on violation.
    """

    if not isinstance(deviations, Mapping):
        raise TypeError("deviations must be a mapping.")

    if not isinstance(gamma_u, Fraction):
        raise TypeError("gamma_u must be a Fraction.")

    require_deviation_budget(
        deviations.values(),
        gamma_u,
        context="The deviation point",
    )


def assert_multilinear_polynomial(
    polynomial: RobustRiskPolynomial,
) -> None:
    """Assert that a polynomial satisfies the multilinear representation.

    The v1 representation is degree at most one per coordinate, with 2**N
    coefficients indexed by subset masks in coordinate order. This function
    asserts the representation invariants; it does not re-derive the
    coefficients.
    """

    if not isinstance(polynomial, RobustRiskPolynomial):
        raise TypeError("polynomial must be a RobustRiskPolynomial.")

    n = len(polynomial.coordinates)
    expected = 1 << n

    if len(polynomial.probability_coefficients) != expected:
        raise ValueError(
            "Probability coefficient count must equal 2**N."
        )

    if len(polynomial.deviation_coefficients) != expected:
        raise ValueError(
            "Deviation coefficient count must equal 2**N."
        )

    if polynomial.gamma_u != uncertainty_set_exact_gamma_u(
        polynomial.coordinates,
        polynomial.gamma_u,
    ):
        raise ValueError("polynomial.gamma_u is not a canonical Fraction.")

    # Multilinearity: each coefficient is a Fraction.
    for name in (
        "probability_coefficients",
        "deviation_coefficients",
    ):
        coefficients = getattr(polynomial, name)
        for index, value in enumerate(coefficients):
            if not isinstance(value, Fraction):
                raise TypeError(
                    f"{name}[{index}] must be a Fraction."
                )


def uncertainty_set_exact_gamma_u(
    coordinates: tuple[EdgeTimeCoordinate, ...],
    gamma_u: Fraction,
) -> Fraction:
    """Return gamma_u as a canonical Fraction within the model domain.

    This is a small normalization helper for assertions, not a conversion
    rule for inputs.
    """

    if not isinstance(gamma_u, Fraction):
        raise TypeError("gamma_u must be a Fraction.")

    return gamma_u


def counterexample_interior_maximum() -> tuple[Fraction, Fraction, Fraction]:
    """Return the permanent counterexample (d1, d2, value).

    max_{d1+d2<=1} d1*d2 = 1/4 at (1/2, 1/2). Every vertex of the feasible
    triangle gives 0. This demonstrates that vertex enumeration is unsound
    for the budgeted robust risk.
    """

    return Fraction(1, 2), Fraction(1, 2), Fraction(1, 4)
