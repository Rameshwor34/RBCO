"""Capability-owner semantics for propagation.

The capability owner authorizes an attempt; it does not have to be
compromised for the attempt to succeed, and a compromised owner does not
bypass the grant. These tests pin both directions.
"""

from __future__ import annotations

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

OWNER = NetworkNode(
    "owner",
    NodeType.AGENT,
    True,
    frozenset({"invoke", "read"}),
)
SOURCE = NetworkNode("source", NodeType.AGENT, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, VAULT)


def edge(edge_id: str, capability_id: str = "invoke") -> PropagationEdge:
    return PropagationEdge(
        edge_id,
        "source",
        "vault",
        capability_id,
        "owner",
    )


def state() -> CompromiseState:
    return CompromiseState(
        compromised_node_ids=frozenset({"source"}),
        known_eligible_node_ids=frozenset(
            {"owner", "source", "vault"}
        ),
    )


def snapshot(item: PropagationEdge) -> GraphSnapshot:
    return GraphSnapshot(0, NODES, (item,), {item.edge_id: 0.5})


class TestCapabilityOwnerSemantics(unittest.TestCase):
    def test_uncompromised_owner_still_authorizes_propagation(self):
        granted = CapabilityAllocation({("owner", "invoke")})
        result = transition(
            snapshot(edge("attempt")),
            granted,
            state(),
            {"attempt": True},
        )

        self.assertNotIn("owner", result.compromised_node_ids)
        self.assertIn("vault", result.compromised_node_ids)

    def test_compromised_owner_without_a_grant_cannot_propagate(self):
        compromised_state = CompromiseState(
            compromised_node_ids=frozenset({"source", "owner"}),
            known_eligible_node_ids=frozenset(
                {"owner", "source", "vault"}
            ),
        )
        result = transition(
            snapshot(edge("attempt")),
            CapabilityAllocation(()),
            compromised_state,
            {"attempt": True},
        )

        self.assertIn("owner", result.compromised_node_ids)
        self.assertNotIn("vault", result.compromised_node_ids)

    def test_grant_for_a_different_capability_does_not_authorize(self):
        result = transition(
            snapshot(edge("attempt", "invoke")),
            CapabilityAllocation({("owner", "read")}),
            state(),
            {"attempt": True},
        )

        self.assertNotIn("vault", result.compromised_node_ids)

    def test_grant_for_a_different_owner_does_not_authorize(self):
        other_owner = NetworkNode(
            "second-owner",
            NodeType.AGENT,
            True,
            frozenset({"invoke"}),
        )
        nodes = NODES + (other_owner,)
        item = edge("attempt")
        graph = GraphSnapshot(0, nodes, (item,), {"attempt": 0.5})

        result = transition(
            graph,
            CapabilityAllocation({("second-owner", "invoke")}),
            state(),
            {"attempt": True},
        )

        self.assertNotIn("vault", result.compromised_node_ids)

    def test_capability_gate_is_independent_of_compromise(self):
        granted = CapabilityAllocation({("owner", "invoke")})
        blocked = CapabilityAllocation(())

        self.assertEqual(granted.capability_gate("owner", "invoke"), 1)
        self.assertEqual(blocked.capability_gate("owner", "invoke"), 0)

    def test_grant_identity_is_validated(self):
        granted = CapabilityAllocation({("owner", "invoke")})

        with self.assertRaises(TypeError):
            granted.is_granted(1, "invoke")
        with self.assertRaises(ValueError):
            granted.is_granted(" owner", "invoke")
        with self.assertRaises(ValueError):
            granted.is_granted("owner", "")

    def test_duplicate_grants_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate capability"):
            CapabilityAllocation(
                [("owner", "invoke"), ("owner", "invoke")]
            )

    def test_malformed_grant_pairs_are_rejected(self):
        for grants in (
            [("owner",)],
            [("owner", "invoke", "extra")],
            ["owner"],
            [("owner", 1)],
        ):
            with self.subTest(grants=grants):
                with self.assertRaises((TypeError, ValueError)):
                    CapabilityAllocation(grants)


if __name__ == "__main__":
    unittest.main()
