"""Exhaustive small-state equivalence for the synchronous transition.

The existing transition checks sample allocations, states, and outcomes.
This module enumerates them: for every subset of eligible nodes as the
beginning compromised set, and every assignment of attempt outcomes to the
propagation edges, the production transition must equal a reference written
directly from the definition.

The reference never calls ``transition`` and shares no helper with it. It
models the definition literally:

    next = beginning
         | { target(e) : outcome(e) and source(e) in beginning
                        and (owner(e), capability(e)) is granted }

Two facts are checked per case: the compromised set, and the known-eligible
set, which the production transition extends with the snapshot's eligible
nodes. Because the enumeration covers all 2**k states and all 2**m outcome
assignments, agreement is a finite exhaustive check of the transition rule
for that instance, not a sample.
"""

from __future__ import annotations

from itertools import combinations, product
import unittest

from rbco.allocations.types import CapabilityAllocation
from rbco.graphs.types import (
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)
from rbco.propagation.engine import transition
from rbco.propagation.types import CompromiseState

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
MIDDLE = NetworkNode("middle", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
THREE = (OWNER, SOURCE, MIDDLE)
FOUR = (OWNER, SOURCE, MIDDLE, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})
BLOCKED = CapabilityAllocation(set())


def edge(edge_id: str, source_id: str, target_id: str) -> PropagationEdge:
    return PropagationEdge(
        edge_id, source_id, target_id, "invoke", "owner"
    )


def snapshot(time_index: int, nodes, edges) -> GraphSnapshot:
    return GraphSnapshot(
        time_index,
        nodes,
        edges,
        {item.edge_id: 0.5 for item in edges},
    )


def all_subsets(members) -> list[frozenset[str]]:
    ordered = sorted(members)
    return [
        frozenset(chosen)
        for size in range(len(ordered) + 1)
        for chosen in combinations(ordered, size)
    ]


def all_outcome_assignments(edges) -> list[dict[str, bool]]:
    ordered = sorted(edges, key=lambda item: item.edge_id)
    assignments = []

    for pattern in product((False, True), repeat=len(ordered)):
        assignments.append(
            {
                item.edge_id: outcome
                for item, outcome in zip(ordered, pattern)
            }
        )

    return assignments


def reference_transition(
    edges,
    grants: frozenset[tuple[str, str]],
    beginning: frozenset[str],
    outcomes: dict[str, bool],
) -> frozenset[str]:
    """The transition definition, applied literally."""

    compromised = set(beginning)

    for item in edges:
        if not outcomes[item.edge_id]:
            continue
        if item.source_id not in beginning:
            continue
        if (item.capability_owner_id, item.capability_id) not in grants:
            continue
        compromised.add(item.target_id)

    return frozenset(compromised)


class TestExhaustiveTransitionEquivalence(unittest.TestCase):
    def assert_exhaustive_agreement(
        self,
        nodes,
        edges,
        allocation: CapabilityAllocation,
    ) -> int:
        eligible = frozenset(
            node.node_id for node in nodes if node.compromise_eligible
        )
        current = snapshot(0, nodes, edges)
        cases = 0

        for beginning in all_subsets(eligible):
            for outcomes in all_outcome_assignments(edges):
                state = CompromiseState(
                    compromised_node_ids=beginning,
                    known_eligible_node_ids=eligible,
                )

                expected = reference_transition(
                    edges,
                    allocation.grants,
                    beginning,
                    outcomes,
                )
                actual = transition(current, allocation, state, outcomes)

                with self.subTest(
                    beginning=sorted(beginning),
                    outcomes=outcomes,
                ):
                    self.assertEqual(
                        actual.compromised_node_ids,
                        expected,
                    )
                    self.assertEqual(
                        actual.known_eligible_node_ids,
                        eligible,
                    )

                cases += 1

        return cases

    def test_two_nodes_and_one_edge_are_exhausted(self):
        nodes = (OWNER, SOURCE, MIDDLE)
        edges = (edge("e0", "source", "middle"),)

        cases = self.assert_exhaustive_agreement(nodes, edges, GRANTED)

        # 3 eligible nodes -> 8 subsets; 1 edge -> 2 assignments.
        self.assertEqual(cases, 8 * 2)

    def test_chain_of_three_edges_is_exhausted(self):
        nodes = FOUR
        edges = (
            edge("e0", "source", "middle"),
            edge("e1", "middle", "vault"),
            edge("e2", "source", "vault"),
        )

        cases = self.assert_exhaustive_agreement(nodes, edges, GRANTED)

        # 4 eligible nodes -> 16 subsets; 3 edges -> 8 assignments.
        self.assertEqual(cases, 16 * 8)

    def test_blocked_allocation_never_adds_a_node(self):
        nodes = THREE
        edges = (edge("e0", "source", "middle"),)

        cases = self.assert_exhaustive_agreement(nodes, edges, BLOCKED)

        self.assertEqual(cases, 8 * 2)

    def test_parallel_edges_combine_by_or_exhaustively(self):
        nodes = THREE
        edges = (
            edge("first", "source", "middle"),
            edge("second", "source", "middle"),
        )

        cases = self.assert_exhaustive_agreement(nodes, edges, GRANTED)

        self.assertEqual(cases, 8 * 4)


class TestExhaustiveSynchronousRule(unittest.TestCase):
    def test_newly_compromised_node_never_propagates_in_the_same_step(self):
        nodes = FOUR
        edges = (
            edge("e0", "source", "middle"),
            edge("e1", "middle", "vault"),
        )
        current = snapshot(0, nodes, edges)
        eligible = frozenset(
            node.node_id for node in nodes if node.compromise_eligible
        )

        checked = 0

        for beginning in all_subsets(eligible):
            for outcomes in all_outcome_assignments(edges):
                state = CompromiseState(
                    compromised_node_ids=beginning,
                    known_eligible_node_ids=eligible,
                )
                actual = transition(current, GRANTED, state, outcomes)

                # The second edge only fires when "middle" was compromised at
                # the beginning of the transition, never because the first
                # edge compromised it during this same transition. A vault
                # already compromised at the beginning stays compromised.
                should_reach_vault = (
                    "vault" in beginning
                    or (outcomes["e1"] and "middle" in beginning)
                )

                with self.subTest(
                    beginning=sorted(beginning),
                    outcomes=dict(outcomes),
                ):
                    self.assertEqual(
                        "vault" in actual.compromised_node_ids,
                        should_reach_vault,
                    )

                checked += 1

        self.assertEqual(checked, 16 * 4)

    def test_compromise_is_monotone_across_every_case(self):
        nodes = FOUR
        edges = (edge("e0", "source", "vault"),)
        current = snapshot(0, nodes, edges)
        eligible = frozenset(
            node.node_id for node in nodes if node.compromise_eligible
        )

        for beginning in all_subsets(eligible):
            for outcomes in all_outcome_assignments(edges):
                state = CompromiseState(
                    compromised_node_ids=beginning,
                    known_eligible_node_ids=eligible,
                )
                actual = transition(current, GRANTED, state, outcomes)

                with self.subTest(
                    beginning=sorted(beginning),
                    outcomes=dict(outcomes),
                ):
                    self.assertLessEqual(
                        beginning,
                        actual.compromised_node_ids,
                    )


if __name__ == "__main__":
    unittest.main()
