"""Small-instance exact fixed-tensor protected-event evaluation."""

from __future__ import annotations

from collections.abc import Mapping
from fractions import Fraction
from math import isfinite
from numbers import Rational, Real
from typing import Iterable

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence
from rbco.propagation.types import CompromiseState
from rbco.risk._validation import (
    normalize_identifiers,
    validate_protected_resources,
)
from rbco.uncertainty.types import EdgeTimeCoordinate


DEFAULT_MAX_EXACT_COORDINATES = 16


def _probability_as_fraction(
    value: Real,
    coordinate: EdgeTimeCoordinate,
) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(
            f"Probability for {coordinate!r} must be a real numeric value "
            "and cannot be Boolean."
        )

    if isinstance(value, Rational):
        probability = Fraction(value)
    else:
        numeric_value = float(value)

        if not isfinite(numeric_value):
            raise ValueError(
                f"Probability for {coordinate!r} must be finite."
            )

        probability = Fraction.from_float(numeric_value)

    if not 0 <= probability <= 1:
        raise ValueError(
            f"Probability for {coordinate!r} must lie in [0, 1]."
        )

    return probability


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

    if not isinstance(graph_sequence, GraphSequence):
        raise TypeError("graph_sequence must be a GraphSequence.")

    if not isinstance(
        allocation_schedule,
        CapabilityAllocationSchedule,
    ):
        raise TypeError(
            "allocation_schedule must be a CapabilityAllocationSchedule."
        )

    if not isinstance(probability_tensor, Mapping):
        raise TypeError("probability_tensor must be a mapping.")

    if (
        isinstance(max_coordinates, bool)
        or not isinstance(max_coordinates, int)
        or max_coordinates < 0
    ):
        raise ValueError(
            "max_coordinates must be a nonnegative integer "
            "and cannot be Boolean."
        )

    allocation_schedule.validate_against(graph_sequence)

    protected = normalize_identifiers(
        protected_node_ids,
        "protected_node_ids",
    )
    validate_protected_resources(graph_sequence, protected)

    initial_state = CompromiseState.initial(
        graph_sequence.initial_snapshot,
        initial_compromised_node_ids,
    )

    coordinates = tuple(
        sorted(
            (
                EdgeTimeCoordinate(edge.edge_id, snapshot.time_index)
                for snapshot in graph_sequence.transition_snapshots
                for edge in snapshot.propagation_edges
            ),
            key=lambda coordinate: (
                coordinate.time_index,
                coordinate.edge_id,
            ),
        )
    )

    if len(coordinates) > max_coordinates:
        raise ValueError(
            "Exact fixed-tensor evaluation supports at most "
            f"{max_coordinates} edge-time coordinates; "
            f"graph sequence has {len(coordinates)}."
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
