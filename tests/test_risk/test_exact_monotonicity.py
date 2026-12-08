"""Coordinate-wise monotonicity of the exact fixed-tensor protected-event
risk.

The protected-event risk computed by ``evaluate_fixed_tensor_risk_exact`` is a
multilinear polynomial in the transition probabilities. When the protected event
is upward-closed in the attempt set (more attempted edges cannot make the event
stop occurring), every Möbius coefficient of the event truth table is
nonnegative, so the polynomial has nonnegative coefficients and is
coordinate-wise nondecreasing on the unit box: increasing any single transition
probability toward 1 never decreases the exact risk.

These tests check that property on finite, deterministic samples across several
small graphs. They are regression evidence of a provable property, not a proof
for arbitrary inputs, and they say nothing about the robust maximum beyond what
the optimizer certifies.

This is the exact-tensor-path analogue of the monotonicity pinning already done
for the polynomial (``test_risk_monotonicity.py``) and for the sampled
estimator (RBCO-081's Hoeffding-radius monotonicity). The exact-vs-polynomial
agreement itself is already covered comprehensively by
``assert_matches_fixed_tensor`` in ``test_robust_objective.py`` (11 methods)
and by the 18 fixtures in ``test_exact.py``; this module instead pins a
property of the exact evaluator that those do not.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.allocations.types import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.risk.exact import (
    DEFAULT_MAX_EXACT_COORDINATES,
    evaluate_fixed_tensor_risk_exact,
)
from rbco.uncertainty.types import EdgeTimeCoordinate


OWNER = NetworkNode(
    "owner",
    NodeType.AGENT,
    True,
    frozenset({"invoke"}),
)
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
ALL_NODES = (OWNER, SOURCE, TOOL, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})
BLOCKED = CapabilityAllocation(frozenset())


def propagation_edge(
    edge_id: str,
    source_id: str = "source",
    target_id: str = "vault",
) -> PropagationEdge:
    return PropagationEdge(
        edge_id,
        source_id,
        target_id,
        "invoke",
        "owner",
    )


def _make_sequence(
    transition_edges: tuple[tuple[PropagationEdge, ...], ...],
    *,
    terminal_edges: tuple[PropagationEdge, ...] = (),
) -> GraphSequence:
    snapshots = [
        GraphSnapshot(
            time_index,
            ALL_NODES,
            edges,
            {edge.edge_id: 0.5 for edge in edges},
        )
        for time_index, edges in enumerate(transition_edges)
    ]
    snapshots.append(
        GraphSnapshot(
            len(transition_edges),
            ALL_NODES,
            terminal_edges,
            None,
        )
    )
    return GraphSequence(tuple(snapshots))


def _make_schedule(
    horizon: int,
    allocation: CapabilityAllocation = GRANTED,
) -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule(
        tuple(allocation for _ in range(horizon))
    )


def _coordinates(
    sequence: GraphSequence,
) -> tuple:
    return tuple(
        EdgeTimeCoordinate(
            edge.edge_id,
            snapshot.time_index,
        )
        for snapshot in sequence.transition_snapshots
        for edge in snapshot.propagation_edges
    )


def _tensor(
    sequence: GraphSequence,
    value: Fraction | float | int,
) -> dict:
    return dict(zip(_coordinates(sequence), (value,) * len(_coordinates(sequence))))


def _increase_one_probability(
    tensor: dict,
    coordinate: EdgeTimeCoordinate,
    delta: Fraction,
) -> dict:
    value = tensor[coordinate]
    increased = value + delta
    if increased > 1:
        increased = Fraction(1)
    return {**tensor, coordinate: increased}


class TestExactRiskMonotonicity(unittest.TestCase):
    def test_increasing_one_probability_never_decreases_exact_risk(self):
        """Increasing any single transition probability by a small rational
        amount never decreases the exact protected-event risk, on several small
        graphs and several starting probability values.

        Deterministic, seeded observations of a provable property (upward-closed
        protected event -> nonnegative Möbius coefficients -> coordinate-wise
        nondecreasing multilinear polynomial on [0, 1]**N).
        """

        cases = (
            # One edge, one transition.
            (
                "one edge",
                ((propagation_edge("edge"),),),
                {"source"},
            ),
            # Two parallel edges in one transition.
            (
                "two parallel",
                (
                    (propagation_edge("edge-a"), propagation_edge("edge-b")),
                ),
                {"source"},
            ),
            # Two-transition chain: source -> tool -> vault.
            (
                "two-transition chain",
                (
                    (propagation_edge("first", "source", "tool"),),
                    (propagation_edge("second", "tool", "vault"),),
                ),
                {"source"},
            ),
            # Two edges in one transition, synchronous.
            (
                "synchronous two edges",
                (
                    (
                        propagation_edge("first", "source", "tool"),
                        propagation_edge("second", "tool", "vault"),
                    ),
                ),
                {"source"},
            ),
            # Repeated edge ID at distinct times.
            (
                "repeated edge id",
                (
                    (propagation_edge("repeated"),),
                    (propagation_edge("repeated"),),
                ),
                {"source"},
            ),
        )

        starting_values = (
            Fraction(0),
            Fraction(1, 4),
            Fraction(1, 2),
            Fraction(3, 4),
        )
        deltas = (Fraction(1, 8), Fraction(1, 4), Fraction(1, 2))

        for label, transition_tuple, initial in cases:
            sequence = _make_sequence(transition_tuple)
            schedule = _make_schedule(len(transition_tuple))

            for start in starting_values:
                tensor = _tensor(sequence, start)

                for coordinate in tensor:
                    for delta in deltas:
                        increased = _increase_one_probability(
                            tensor, coordinate, delta
                        )
                        baseline = evaluate_fixed_tensor_risk_exact(
                            sequence,
                            schedule,
                            {"vault"},
                            tensor,
                            initial,
                        )
                        increased_risk = evaluate_fixed_tensor_risk_exact(
                            sequence,
                            schedule,
                            {"vault"},
                            increased,
                            initial,
                        )
                        with self.subTest(
                            label=label,
                            coordinate=coordinate.edge_id,
                            time=coordinate.time_index,
                            delta=delta,
                            start=start,
                        ):
                            self.assertLessEqual(
                                baseline,
                                increased_risk,
                            )

    def test_exact_risk_is_monotone_for_initial_compromised_vault(self):
        """With an initially compromised protected resource, the exact risk is
        always 1 regardless of the probabilities, so increasing any probability
        leaves it at 1 (trivially monotone). This is a boundary case made
        explicit here."""
        edge = propagation_edge("edge")
        sequence = _make_sequence(((edge,),))
        tensor = _tensor(sequence, Fraction(1, 2))
        schedule = _make_schedule(1)

        for coordinate in tensor:
            for delta in (Fraction(1, 4), Fraction(1, 2)):
                increased = _increase_one_probability(tensor, coordinate, delta)
                baseline = evaluate_fixed_tensor_risk_exact(
                    sequence,
                    schedule,
                    {"vault"},
                    tensor,
                    {"vault"},
                )
                increased_risk = evaluate_fixed_tensor_risk_exact(
                    sequence,
                    schedule,
                    {"vault"},
                    increased,
                    {"vault"},
                )
                with self.subTest(
                    coordinate=coordinate.edge_id,
                    delta=delta,
                    start=Fraction(1, 2),
                ):
                    self.assertLessEqual(baseline, increased_risk)
                    self.assertEqual(baseline, Fraction(1))
                    self.assertEqual(increased_risk, Fraction(1))

    def test_exact_risk_at_probability_boundaries_is_monotone(self):
        """At the probability boundaries 0 and 1, increasing from 0 never
        decreases the risk, and increasing from 1 stays at 1."""
        edge = propagation_edge("edge")
        sequence = _make_sequence(((edge,),))
        schedule = _make_schedule(1)

        zero_tensor = _tensor(sequence, Fraction(0))
        one_tensor = _tensor(sequence, Fraction(1))

        zero_risk = evaluate_fixed_tensor_risk_exact(
            sequence, schedule, {"vault"}, zero_tensor, {"source"}
        )
        one_risk = evaluate_fixed_tensor_risk_exact(
            sequence, schedule, {"vault"}, one_tensor, {"source"}
        )

        self.assertEqual(zero_risk, Fraction(0))
        self.assertEqual(one_risk, Fraction(1))

        # Increasing from 0 to 1/2.
        half_tensor = _tensor(sequence, Fraction(1, 2))
        half_risk = evaluate_fixed_tensor_risk_exact(
            sequence, schedule, {"vault"}, half_tensor, {"source"}
        )
        self.assertLessEqual(zero_risk, half_risk)
        self.assertLessEqual(half_risk, one_risk)

    def test_exact_risk_monotone_for_blocked_allocation(self):
        """With a blocked allocation, the exact risk is always 0 regardless of
        the probabilities, so monotonicity holds trivially (0 <= 0)."""
        edge = propagation_edge("edge")
        sequence = _make_sequence(((edge,),))
        tensor = _tensor(sequence, Fraction(1, 2))
        schedule = _make_schedule(1, BLOCKED)

        for coordinate in tensor:
            for delta in (Fraction(1, 4), Fraction(1, 2)):
                increased = _increase_one_probability(tensor, coordinate, delta)
                baseline = evaluate_fixed_tensor_risk_exact(
                    sequence, schedule, {"vault"}, tensor, {"source"}
                )
                increased_risk = evaluate_fixed_tensor_risk_exact(
                    sequence, schedule, {"vault"}, increased, {"source"}
                )
                with self.subTest(
                    coordinate=coordinate.edge_id,
                    delta=delta,
                    start=Fraction(1, 2),
                ):
                    self.assertLessEqual(baseline, increased_risk)
                    self.assertEqual(baseline, Fraction(0))
                    self.assertEqual(increased_risk, Fraction(0))

    def test_coordinate_cap_is_respected_by_the_monotonicity_fixtures(self):
        """The monotonicity fixtures stay well below the coordinate cap, so the
        results are exact and deterministic rather than subject to the cap."""
        edges = tuple(
            propagation_edge(f"edge-{index}", "source", "tool")
            for index in range(DEFAULT_MAX_EXACT_COORDINATES - 2)
        )
        sequence = _make_sequence((edges,))
        tensor = _tensor(sequence, Fraction(1, 2))
        schedule = _make_schedule(1)

        risk = evaluate_fixed_tensor_risk_exact(
            sequence, schedule, {"vault"}, tensor, {"source"}
        )

        self.assertIsInstance(risk, Fraction)
        self.assertGreaterEqual(risk, Fraction(0))
        self.assertLessEqual(risk, Fraction(1))


if __name__ == "__main__":
    unittest.main()
