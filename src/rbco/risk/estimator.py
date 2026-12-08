"""Finite-horizon protected-event Monte Carlo risk estimation.

This module estimates risk for one fixed probability configuration.
It does not compute a supremum over a probability uncertainty set.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from numbers import Real
from typing import Iterable

from rbco.allocations.types import CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence
from rbco.propagation.engine import simulate_horizon
from rbco.propagation.types import CompromiseState
from rbco.risk._validation import (
    normalize_identifiers as _normalize_identifiers,
    validate_protected_resources as _validate_protected_resources,
)


@dataclass(frozen=True, slots=True)
class RiskEstimate:
    """Fixed-probability risk result with an explicit exactness status.

    Sampled results carry a two-sided Hoeffding interval for independent
    Bernoulli trajectory-level protected-event indicators. Exact results
    have a zero-width interval; they are reported when the protected event
    is decided by the input topology rather than by chance, including a
    configuration whose every transition probability is zero or one.

    Neither result type is a robust uncertainty-set bound.
    """

    trials: int
    events: int
    confidence_level: float = 0.95
    is_exact: bool = False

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

        if not isinstance(self.is_exact, bool):
            raise ValueError("is_exact must be a Boolean.")

        if self.is_exact and self.events not in (0, self.trials):
            raise ValueError(
                "An exact result must have either zero events or "
                "all trials as events."
            )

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
        if self.is_exact:
            return 0.0

        delta = 1.0 - self.confidence_level
        return math.sqrt(
            math.log(2.0 / delta) / (2.0 * self.trials)
        )

    @property
    def lower_bound(self) -> float:
        return max(0.0, self.estimate - self.hoeffding_radius)

    @property
    def upper_bound(self) -> float:
        return min(1.0, self.estimate + self.hoeffding_radius)

    @property
    def confidence_interval(self) -> tuple[float, float]:
        return self.lower_bound, self.upper_bound


def protected_event_occurred(
    states: Iterable[CompromiseState],
    protected_node_ids: Iterable[str],
) -> bool:
    """Return whether any protected identity is compromised at any state.

    The initial state is included. A compromised identity remains
    relevant even while absent from an intermediate graph snapshot.
    """

    protected = _normalize_identifiers(
        protected_node_ids,
        "protected_node_ids",
    )

    if isinstance(states, (str, bytes)):
        raise TypeError("states must be an iterable of CompromiseState.")

    try:
        trajectory = tuple(states)
    except TypeError as exc:
        raise TypeError("states must be iterable.") from exc

    if not trajectory:
        raise ValueError("states must contain at least one state.")

    for state in trajectory:
        if not isinstance(state, CompromiseState):
            raise TypeError(
                "Every trajectory entry must be a CompromiseState."
            )

    return any(
        bool(protected.intersection(state.compromised_node_ids))
        for state in trajectory
    )


def configuration_is_deterministic(graph_sequence: GraphSequence) -> bool:
    """Return whether every transition probability is exactly zero or one.

    ``GraphSnapshot`` normalizes propagation probabilities to Python floats
    before storing them, so testing against the two float endpoints is an
    exact test of the stored values. When every probability is an endpoint,
    ``sample_attempt_outcomes`` returns the same outcome for every draw and
    every sampled trajectory is identical; sampling then adds work without
    adding information.

    An empty set of transition coordinates is deterministic: the only
    trajectory is the initial state.
    """

    if not isinstance(graph_sequence, GraphSequence):
        raise TypeError("graph_sequence must be a GraphSequence.")

    for snapshot in graph_sequence.transition_snapshots:
        probabilities = snapshot.propagation_probabilities

        if probabilities is None:  # pragma: no cover - sequence invariant
            raise ValueError(
                "A transition snapshot must define propagation probabilities."
            )

        for probability in probabilities.values():
            if probability != 0.0 and probability != 1.0:
                return False

    return True


def estimate_risk(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    protected_node_ids: Iterable[str],
    initial_compromised_node_ids: Iterable[str] = (),
    trials: int = 10000,
    seed: int = 0,
    confidence_level: float = 0.95,
) -> RiskEstimate:
    """Estimate fixed-probability finite-horizon protected-event risk.

    Each trial simulates one complete trajectory over the same
    predetermined graph sequence and allocation schedule.

    A master random generator derives a separate pseudorandom seed
    for each trajectory. Repeating the call with identical inputs
    reproduces the same result.

    The returned Hoeffding interval applies to the Monte Carlo
    sampling error under the implemented fixed-probability model.

    A deterministic configuration, meaning every transition probability is
    exactly zero or one, is decided by a single trajectory and reported as
    exact with a zero-width interval. Reporting a sampling interval there
    would understate what the input determines.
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

    allocation_schedule.validate_against(graph_sequence)

    protected = _normalize_identifiers(
        protected_node_ids,
        "protected_node_ids",
    )

    _validate_protected_resources(
        graph_sequence,
        protected,
    )

    initial_state = CompromiseState.initial(
        graph_sequence.initial_snapshot,
        initial_compromised_node_ids,
    )

    if not protected.issubset(initial_state.known_eligible_node_ids.union(
        frozenset(
            node.node_id
            for snapshot in graph_sequence.snapshots
            for node in snapshot.nodes
            if node.compromise_eligible
        )
    )):
        raise ValueError(
            "Protected resources must be known eligible identities."
        )

    # A protected foothold at t=0 makes every trajectory an event.
    if protected.intersection(initial_state.compromised_node_ids):
        return RiskEstimate(
            trials=trials,
            events=trials,
            confidence_level=float(confidence_level),
            is_exact=True,
        )

    # An empty protected set has zero probability by definition.
    if not protected:
        return RiskEstimate(
            trials=trials,
            events=0,
            confidence_level=float(confidence_level),
            is_exact=True,
        )

    # A deterministic configuration makes every trajectory identical, so one
    # simulation decides the event for all trials.
    if configuration_is_deterministic(graph_sequence):
        decided = protected_event_occurred(
            simulate_horizon(
                graph_sequence=graph_sequence,
                allocation_schedule=allocation_schedule,
                initial_compromised_node_ids=(
                    initial_state.compromised_node_ids
                ),
                seed=seed,
            ),
            protected,
        )

        return RiskEstimate(
            trials=trials,
            events=trials if decided else 0,
            confidence_level=float(confidence_level),
            is_exact=True,
        )

    master_rng = random.Random(seed)
    events = 0

    for _ in range(trials):
        trial_seed = master_rng.getrandbits(128)

        states = simulate_horizon(
            graph_sequence=graph_sequence,
            allocation_schedule=allocation_schedule,
            initial_compromised_node_ids=initial_state.compromised_node_ids,
            seed=trial_seed,
        )

        if protected_event_occurred(states, protected):
            events += 1

    return RiskEstimate(
        trials=trials,
        events=events,
        confidence_level=float(confidence_level),
    )
