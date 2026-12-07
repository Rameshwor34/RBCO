"""Independent fixed-tensor risk reference by forward state distribution.

The production exact evaluator enumerates every edge-time Bernoulli
assignment and replays the synchronous transition for each one. This
reference uses a different algorithm: it keeps a probability distribution
over compromised node sets and pushes it through each transition, enumerating
only that transition's edge outcomes. It never calls ``transition`` or
``evaluate_fixed_tensor_risk_exact``.

The two algorithms should agree on every instance. Where they do not, one
of them misstates the propagation semantics.
"""

from __future__ import annotations

from fractions import Fraction
import random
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
from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.uncertainty.types import EdgeTimeCoordinate

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
ALL_NODES = (OWNER, SOURCE, TOOL, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})
BLOCKED = CapabilityAllocation(())


def edge(
    edge_id: str,
    source_id: str,
    target_id: str,
) -> PropagationEdge:
    return PropagationEdge(
        edge_id,
        source_id,
        target_id,
        "invoke",
        "owner",
    )


def sequence(
    transitions: tuple[tuple[PropagationEdge, ...], ...],
) -> GraphSequence:
    snapshots = [
        GraphSnapshot(
            time_index,
            ALL_NODES,
            edges,
            {item.edge_id: 0.5 for item in edges},
        )
        for time_index, edges in enumerate(transitions)
    ]
    snapshots.append(
        GraphSnapshot(len(transitions), ALL_NODES, (), None)
    )
    return GraphSequence(tuple(snapshots))


def schedule(
    horizon: int,
    allocation: CapabilityAllocation = GRANTED,
) -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule(
        tuple(allocation for _ in range(horizon))
    )


def reference_risk(
    graph_sequence: GraphSequence,
    allocation_schedule: CapabilityAllocationSchedule,
    protected: frozenset[str],
    probabilities: dict[EdgeTimeCoordinate, Fraction],
    initial_compromised: frozenset[str],
) -> Fraction:
    """Forward distribution over compromised node sets."""

    distribution: dict[frozenset[str], Fraction] = {
        frozenset(initial_compromised): Fraction(1)
    }

    for time_index, snapshot in enumerate(
        graph_sequence.transition_snapshots
    ):
        edges = tuple(
            sorted(snapshot.propagation_edges, key=lambda item: item.edge_id)
        )
        grants = allocation_schedule.at(time_index).grants
        next_distribution: dict[frozenset[str], Fraction] = {}

        for state, state_probability in distribution.items():
            for mask in range(1 << len(edges)):
                outcome_probability = state_probability
                newly_compromised: set[str] = set()

                for index, item in enumerate(edges):
                    probability = probabilities[
                        EdgeTimeCoordinate(item.edge_id, time_index)
                    ]
                    fired = bool(mask & (1 << index))
                    outcome_probability *= (
                        probability if fired else 1 - probability
                    )

                    if not fired:
                        continue

                    # Synchronous semantics: the source must be compromised
                    # at the beginning of this transition, and the
                    # capability must be granted. The owner need not be
                    # compromised.
                    if item.source_id not in state:
                        continue

                    if (
                        item.capability_owner_id,
                        item.capability_id,
                    ) not in grants:
                        continue

                    newly_compromised.add(item.target_id)

                new_state = frozenset(state | newly_compromised)
                next_distribution[new_state] = (
                    next_distribution.get(new_state, Fraction(0))
                    + outcome_probability
                )

        distribution = next_distribution

    return sum(
        (
            probability
            for state, probability in distribution.items()
            if protected.intersection(state)
        ),
        Fraction(0),
    )


class TestHandComputableInstances(unittest.TestCase):
    def test_single_edge(self):
        graph = sequence(((edge("e0", "source", "vault"),),))
        probabilities = {
            EdgeTimeCoordinate("e0", 0): Fraction(1, 2)
        }
        initial = frozenset({"source"})
        risk = reference_risk(
            graph,
            schedule(1),
            frozenset({"vault"}),
            probabilities,
            initial,
        )
        self.assertEqual(risk, Fraction(1, 2))
        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                graph,
                schedule(1),
                ("vault",),
                probabilities,
                ("source",),
            ),
            risk,
        )

    def test_two_step_chain_multiplies(self):
        graph = sequence(
            (
                (edge("e0", "source", "tool"),),
                (edge("e1", "tool", "vault"),),
            )
        )
        probabilities = {
            EdgeTimeCoordinate("e0", 0): Fraction(1, 2),
            EdgeTimeCoordinate("e1", 1): Fraction(1, 2),
        }
        initial = frozenset({"source"})
        risk = reference_risk(
            graph,
            schedule(2),
            frozenset({"vault"}),
            probabilities,
            initial,
        )
        self.assertEqual(risk, Fraction(1, 4))
        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                graph,
                schedule(2),
                ("vault",),
                probabilities,
                ("source",),
            ),
            risk,
        )

    def test_simultaneous_edges_cannot_chain_in_one_transition(self):
        # tool -> vault is listed after source -> tool in the same snapshot.
        # Synchronous semantics forbid the second hop: tool is not
        # compromised at the beginning of the transition.
        graph = sequence(
            (
                (
                    edge("e0", "source", "tool"),
                    edge("e1", "tool", "vault"),
                ),
            )
        )
        probabilities = {
            EdgeTimeCoordinate("e0", 0): Fraction(1),
            EdgeTimeCoordinate("e1", 0): Fraction(1),
        }
        initial = frozenset({"source"})
        risk = reference_risk(
            graph,
            schedule(1),
            frozenset({"vault"}),
            probabilities,
            initial,
        )
        self.assertEqual(risk, Fraction(0))
        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                graph,
                schedule(1),
                ("vault",),
                probabilities,
                ("source",),
            ),
            Fraction(0),
        )

    def test_persistent_compromise_unlocks_the_next_transition(self):
        graph = sequence(
            (
                (
                    edge("e0", "source", "tool"),
                    edge("e1", "tool", "vault"),
                ),
                (edge("e2", "tool", "vault"),),
            )
        )
        probabilities = {
            EdgeTimeCoordinate("e0", 0): Fraction(1),
            EdgeTimeCoordinate("e1", 0): Fraction(1),
            EdgeTimeCoordinate("e2", 1): Fraction(1, 2),
        }
        initial = frozenset({"source"})
        risk = reference_risk(
            graph,
            schedule(2),
            frozenset({"vault"}),
            probabilities,
            initial,
        )
        self.assertEqual(risk, Fraction(1, 2))
        self.assertEqual(
            evaluate_fixed_tensor_risk_exact(
                graph,
                schedule(2),
                ("vault",),
                probabilities,
                ("source",),
            ),
            risk,
        )

    def test_blocked_capability_prevents_propagation(self):
        graph = sequence(((edge("e0", "source", "vault"),),))
        probabilities = {EdgeTimeCoordinate("e0", 0): Fraction(1)}

        risk = reference_risk(
            graph,
            schedule(1, BLOCKED),
            frozenset({"vault"}),
            probabilities,
            frozenset({"source"}),
        )
        self.assertEqual(risk, Fraction(0))

    def test_initially_compromised_protected_node_is_certain(self):
        graph = sequence(((edge("e0", "source", "tool"),),))
        probabilities = {EdgeTimeCoordinate("e0", 0): Fraction(0)}
        risk = reference_risk(
            graph,
            schedule(1),
            frozenset({"vault"}),
            probabilities,
            frozenset({"source", "vault"}),
        )
        self.assertEqual(risk, Fraction(1))


class TestRandomSmallInstances(unittest.TestCase):
    def test_production_and_reference_agree(self):
        rng = random.Random(20261207)
        transition_pools = (
            (edge("e0", "source", "tool"),),
            (edge("e0", "source", "vault"),),
            (
                edge("e0", "source", "tool"),
                edge("e1", "source", "vault"),
            ),
            (
                edge("e0", "source", "tool"),
                edge("e1", "tool", "vault"),
            ),
            (
                edge("e0", "source", "tool"),
                edge("e1", "source", "vault"),
                edge("e2", "tool", "vault"),
            ),
        )

        for case in range(24):
            horizon = rng.randrange(1, 3)
            transitions = tuple(
                rng.choice(transition_pools) for _ in range(horizon)
            )
            # Edge identifiers are reused across transitions, so keep only
            # one occurrence per transition and rename duplicates.
            renamed = []
            for time_index, edges in enumerate(transitions):
                renamed.append(
                    tuple(
                        edge(
                            f"{item.edge_id}-t{time_index}",
                            item.source_id,
                            item.target_id,
                        )
                        for item in edges
                    )
                )

            graph = sequence(tuple(renamed))
            coordinates = tuple(
                EdgeTimeCoordinate(item.edge_id, time_index)
                for time_index, snapshot in enumerate(
                    graph.transition_snapshots
                )
                for item in snapshot.propagation_edges
            )
            probabilities = {
                coordinate: Fraction(rng.randint(0, 4), 4)
                for coordinate in coordinates
            }
            allocation = rng.choice((GRANTED, BLOCKED))
            initial = frozenset(
                rng.choice((("source",), ("source", "tool"), ()))
            )

            reference = reference_risk(
                graph,
                schedule(horizon, allocation),
                frozenset({"vault"}),
                probabilities,
                initial,
            )
            production = evaluate_fixed_tensor_risk_exact(
                graph,
                schedule(horizon, allocation),
                ("vault",),
                probabilities,
                tuple(sorted(initial)),
            )

            with self.subTest(case=case, horizon=horizon):
                self.assertEqual(production, reference)
                self.assertGreaterEqual(reference, 0)
                self.assertLessEqual(reference, 1)


if __name__ == "__main__":
    unittest.main()
