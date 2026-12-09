"""Vectorised Monte Carlo risk estimation on CPU with numpy.

The scalar estimator in :mod:`rbco.risk.estimator` simulates one trajectory
per draw with a Python loop. At tens of thousands of trials that loop
dominates the cost, not the model. This module runs the same Bernoulli
model and the same synchronous transition rule as a batch of trajectories
at once with ``numpy`` boolean arrays, and reports the same Hoeffding
interval for the sampling error.

The estimator is an estimate, not a bound. It answers "what is the risk at
this fixed tensor, as far as sampling can tell?", and is calibrated against
:func:`rbco.risk.exact.evaluate_fixed_tensor_risk_exact` on instances small
enough to enumerate. The certified worst case over an uncertainty set still
comes from the exact polynomial path.

GPU note: the batch is a dense ``trials x coordinates`` boolean matrix, and
``numpy`` on the CPU is enough for the sizes here. A CUDA backend would need
a pinned ``torch`` wheel (roughly 2.5 GB) and a measured speedup; neither is
present, so this module is CPU-only by decision, not by oversight.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from typing import Iterable, Mapping

import numpy as np

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence
from rbco.risk._validation import (
    normalize_identifiers as _normalize_identifiers,
    validate_protected_resources as _validate_protected_resources,
)
from rbco.uncertainty.types import EdgeTimeCoordinate, sorted_coordinates

DEFAULT_BATCH_SIZE = 65_536
MAX_BATCH_SIZE = 1_048_576


@dataclass(frozen=True, slots=True)
class VectorizedRiskEstimate:
    """A batched Monte Carlo estimate with its sampling interval."""

    trials: int
    events: int
    confidence_level: float = 0.95
    batch_size: int = DEFAULT_BATCH_SIZE
    seed: int = 0

    def __post_init__(self) -> None:
        if (
            isinstance(self.trials, bool)
            or not isinstance(self.trials, int)
            or self.trials < 1
        ):
            raise ValueError("trials must be a positive integer.")

        if (
            isinstance(self.events, bool)
            or not isinstance(self.events, int)
            or not 0 <= self.events <= self.trials
        ):
            raise ValueError(
                "events must be an integer between zero and trials."
            )

        if (
            isinstance(self.confidence_level, bool)
            or not isinstance(self.confidence_level, Real)
            or not math.isfinite(float(self.confidence_level))
            or not 0.0 < float(self.confidence_level) < 1.0
        ):
            raise ValueError(
                "confidence_level must be finite and strictly between "
                "zero and one."
            )

        if (
            isinstance(self.batch_size, bool)
            or not isinstance(self.batch_size, int)
            or not 1 <= self.batch_size <= MAX_BATCH_SIZE
        ):
            raise ValueError(
                "batch_size must be an integer between 1 and "
                f"{MAX_BATCH_SIZE}."
            )

        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise TypeError("seed must be an integer and cannot be Boolean.")

        object.__setattr__(
            self,
            "confidence_level",
            float(self.confidence_level),
        )

    @property
    def estimate(self) -> float:
        return self.events / self.trials

    @property
    def hoeffding_radius(self) -> float:
        delta = 1.0 - self.confidence_level
        return math.sqrt(math.log(2.0 / delta) / (2.0 * self.trials))

    @property
    def lower_bound(self) -> float:
        return max(0.0, self.estimate - self.hoeffding_radius)

    @property
    def upper_bound(self) -> float:
        return min(1.0, self.estimate + self.hoeffding_radius)

    @property
    def confidence_interval(self) -> tuple[float, float]:
        return self.lower_bound, self.upper_bound


def _coordinate_plan(
    graph_sequence: GraphSequence,
) -> tuple[
    tuple[EdgeTimeCoordinate, ...],
    dict[EdgeTimeCoordinate, int],
]:
    coordinates = sorted_coordinates(
        EdgeTimeCoordinate(edge.edge_id, snapshot.time_index)
        for snapshot in graph_sequence.transition_snapshots
        for edge in snapshot.propagation_edges
    )

    return coordinates, {
        coordinate: index
        for index, coordinate in enumerate(coordinates)
    }


def _probabilities(
    graph_sequence: GraphSequence,
    probability_tensor: Mapping[EdgeTimeCoordinate, Real] | None,
    coordinates: tuple[EdgeTimeCoordinate, ...],
) -> np.ndarray:
    if probability_tensor is None:
        values = []

        for coordinate in coordinates:
            snapshot = graph_sequence.transition_snapshots[
                coordinate.time_index
            ]
            probabilities = snapshot.propagation_probabilities

            if probabilities is None:  # pragma: no cover - invariant
                raise ValueError(
                    "A transition snapshot must define probabilities."
                )

            values.append(float(probabilities[coordinate.edge_id]))
    else:
        if not isinstance(probability_tensor, Mapping):
            raise TypeError("probability_tensor must be a mapping.")

        expected = set(coordinates)
        supplied = set(probability_tensor)

        if supplied != expected:
            missing = sorted(expected - supplied, key=lambda item: (
                item.time_index,
                item.edge_id,
            ))
            unexpected = sorted(supplied - expected, key=lambda item: (
                item.time_index,
                item.edge_id,
            ))
            raise ValueError(
                "probability_tensor coordinates must exactly match the "
                "graph sequence. "
                f"Missing: {missing!r}; unexpected: {unexpected!r}."
            )

        values = [float(probability_tensor[coordinate]) for coordinate in coordinates]

    array = np.asarray(values, dtype=np.float64)

    if array.size and not np.all((array >= 0.0) & (array <= 1.0)):
        raise ValueError("Every probability must lie in [0, 1].")

    return array


def _batch_events(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    protected: frozenset[str],
    initial_compromised: frozenset[str],
    coordinate_positions: Mapping[EdgeTimeCoordinate, int],
    attempts: np.ndarray,
) -> np.ndarray:
    """Return the protected-event indicator for each row of ``attempts``."""

    nodes = graph_sequence.initial_snapshot.nodes
    node_positions = {
        node.node_id: index for index, node in enumerate(nodes)
    }

    compromised = np.zeros((attempts.shape[0], len(nodes)), dtype=bool)

    for node_id in initial_compromised:
        if node_id in node_positions:
            compromised[:, node_positions[node_id]] = True

    protected_columns = [
        node_positions[node_id]
        for node_id in protected
        if node_id in node_positions
    ]

    event = np.zeros(attempts.shape[0], dtype=bool)

    if protected_columns:
        event |= compromised[:, protected_columns].any(axis=1)

    for time_index, snapshot in enumerate(
        graph_sequence.transition_snapshots
    ):
        granted = allocation_schedule.at(time_index).grants
        begun = compromised.copy()

        for edge in snapshot.propagation_edges:
            if (edge.capability_owner_id, edge.capability_id) not in granted:
                continue

            source = node_positions[edge.source_id]
            target = node_positions[edge.target_id]
            coordinate_index = coordinate_positions[
                EdgeTimeCoordinate(edge.edge_id, time_index)
            ]
            compromised[:, target] |= (
                begun[:, source] & attempts[:, coordinate_index]
            )

        if protected_columns:
            event |= compromised[:, protected_columns].any(axis=1)

    return event


def estimate_risk_vectorized(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    protected_node_ids: Iterable[str],
    initial_compromised_node_ids: Iterable[str] = (),
    trials: int = 100_000,
    seed: int = 0,
    confidence_level: float = 0.95,
    *,
    probability_tensor: Mapping[EdgeTimeCoordinate, Real] | None = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> VectorizedRiskEstimate:
    """Estimate fixed-tensor risk with batched trajectories.

    ``probability_tensor`` defaults to the graph's stored probabilities.
    Each batch draws one uniform per trial and coordinate, compares it with
    the probability to obtain the Bernoulli attempts, and applies the same
    synchronous transition rule as the scalar simulator: only nodes
    compromised at the beginning of a transition may propagate, and newly
    compromised nodes wait for the next transition.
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

    if (
        isinstance(trials, bool)
        or not isinstance(trials, int)
        or trials < 1
    ):
        raise ValueError("trials must be a positive integer.")

    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and cannot be Boolean.")

    if (
        isinstance(confidence_level, bool)
        or not isinstance(confidence_level, Real)
        or not math.isfinite(float(confidence_level))
        or not 0.0 < float(confidence_level) < 1.0
    ):
        raise ValueError(
            "confidence_level must be finite and strictly between "
            "zero and one."
        )

    if (
        isinstance(batch_size, bool)
        or not isinstance(batch_size, int)
        or not 1 <= batch_size <= MAX_BATCH_SIZE
    ):
        raise ValueError(
            "batch_size must be an integer between 1 and "
            f"{MAX_BATCH_SIZE}."
        )

    allocation_schedule.validate_against(graph_sequence)

    protected = _normalize_identifiers(
        protected_node_ids,
        "protected_node_ids",
    )
    _validate_protected_resources(graph_sequence, protected)

    initial = _normalize_identifiers(
        initial_compromised_node_ids,
        "initial_compromised_node_ids",
    )

    coordinates, positions = _coordinate_plan(graph_sequence)
    probabilities = _probabilities(
        graph_sequence,
        probability_tensor,
        coordinates,
    )

    generator = np.random.default_rng(seed)
    events = 0
    remaining = trials

    while remaining > 0:
        rows = min(batch_size, remaining)
        uniforms = generator.random(
            (rows, len(coordinates)),
            dtype=np.float64,
        )
        attempts = uniforms < probabilities
        batch = _batch_events(
            graph_sequence,
            allocation_schedule,
            protected,
            initial,
            positions,
            attempts,
        )
        events += int(batch.sum())
        remaining -= rows

    return VectorizedRiskEstimate(
        trials=trials,
        events=events,
        confidence_level=float(confidence_level),
        batch_size=batch_size,
        seed=seed,
    )
