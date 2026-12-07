"""Small-instance exact fixed-tensor protected-event evaluation."""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from numbers import Real
from typing import Iterable

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.exact import exact_probability
from rbco.graphs.types import GraphSequence
from rbco.propagation.types import CompromiseState
from rbco.risk._validation import validate_operational_inputs
from rbco.uncertainty.types import EdgeTimeCoordinate


DEFAULT_MAX_EXACT_COORDINATES = 16


def _probability_as_fraction(
    value: Real,
    coordinate: EdgeTimeCoordinate,
) -> Fraction:
    return exact_probability(
        value,
        f"Probability for {coordinate!r}",
    )


def _event_for_assignment(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    initial_compromised_node_ids: frozenset[str],
    protected_node_ids: frozenset[str],
    coordinate_positions: Mapping[EdgeTimeCoordinate, int],
    assignment: int,
) -> bool:
    compromised = set(initial_compromised_node_ids)

    if protected_node_ids.intersection(compromised):
        return True

    for time_index, snapshot in enumerate(
        graph_sequence.transition_snapshots
    ):
        beginning_state = compromised
        newly_compromised = set()
        allocation = allocation_schedule.at(time_index)

        for edge in snapshot.propagation_edges:
            if edge.source_id not in beginning_state:
                continue

            if (
                edge.capability_owner_id,
                edge.capability_id,
            ) not in allocation.grants:
                continue

            coordinate = EdgeTimeCoordinate(edge.edge_id, time_index)
            coordinate_index = coordinate_positions[coordinate]

            if assignment & (1 << coordinate_index):
                newly_compromised.add(edge.target_id)

        compromised = beginning_state.union(newly_compromised)

        if protected_node_ids.intersection(compromised):
            return True

    return False


def evaluate_fixed_tensor_risk_exact(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    protected_node_ids: Iterable[str],
    probability_tensor: Mapping[EdgeTimeCoordinate, Real],
    initial_compromised_node_ids: Iterable[str] = (),
    *,
    max_coordinates: int = DEFAULT_MAX_EXACT_COORDINATES,
) -> Fraction:
    """Return exact horizon-wide protected-event risk for one fixed tensor.

    Every Bernoulli outcome assignment over transition edge-time
    coordinates is enumerated. The graph's stored probabilities are not
    used for this calculation; ``probability_tensor`` supplies the fixed
    probabilities for the entire horizon.

    Rational values are preserved exactly. Non-rational real values are
    converted to Python float and interpreted as that exact binary value.
    The return value is therefore an exact rational for the resulting
    numeric values, not a Monte Carlo estimate.

    Runtime is exponential in the number N of transition edge-time
    coordinates: 2**N assignments are evaluated. By default N is capped
    at ``DEFAULT_MAX_EXACT_COORDINATES``; callers may explicitly configure
    a different nonnegative ``max_coordinates`` value.

    This function evaluates only a supplied fixed tensor. It does not
    optimize over an uncertainty set or provide a robust-risk guarantee.
    """

    if not isinstance(probability_tensor, Mapping):
        raise TypeError("probability_tensor must be a mapping.")

    coordinates, protected = validate_operational_inputs(
        graph_sequence,
        allocation_schedule,
        protected_node_ids,
        max_coordinates=max_coordinates,
        limit_label="Exact fixed-tensor evaluation",
    )

    initial_state = CompromiseState.initial(
        graph_sequence.initial_snapshot,
        initial_compromised_node_ids,
    )

    supplied = dict(probability_tensor)

    for coordinate in supplied:
        if not isinstance(coordinate, EdgeTimeCoordinate):
            raise TypeError(
                "Every probability tensor key must be an "
                "EdgeTimeCoordinate."
            )

    expected_coordinates = set(coordinates)
    supplied_coordinates = set(supplied)

    if supplied_coordinates != expected_coordinates:
        missing = sorted(
            expected_coordinates - supplied_coordinates,
            key=lambda coordinate: (
                coordinate.time_index,
                coordinate.edge_id,
            ),
        )
        unexpected = sorted(
            supplied_coordinates - expected_coordinates,
            key=lambda coordinate: (
                coordinate.time_index,
                coordinate.edge_id,
            ),
        )
        raise ValueError(
            "Probability tensor coordinates must exactly match "
            "the graph sequence's transition propagation edges. "
            f"Missing coordinates: {missing!r}; "
            f"unexpected coordinates: {unexpected!r}."
        )

    probabilities = tuple(
        _probability_as_fraction(supplied[coordinate], coordinate)
        for coordinate in coordinates
    )
    coordinate_positions = {
        coordinate: index
        for index, coordinate in enumerate(coordinates)
    }

    total_risk = Fraction(0)

    for assignment in range(1 << len(coordinates)):
        assignment_probability = Fraction(1)

        for index, probability in enumerate(probabilities):
            if assignment & (1 << index):
                assignment_probability *= probability
            else:
                assignment_probability *= 1 - probability

        if _event_for_assignment(
            graph_sequence=graph_sequence,
            allocation_schedule=allocation_schedule,
            initial_compromised_node_ids=initial_state.compromised_node_ids,
            protected_node_ids=protected,
            coordinate_positions=coordinate_positions,
            assignment=assignment,
        ):
            total_risk += assignment_probability

    return total_risk
