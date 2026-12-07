"""Boundary conditions for capability allocation."""

from __future__ import annotations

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
)

AGENT = NetworkNode("agent", NodeType.AGENT, True, frozenset({"invoke"}))
TOOL = NetworkNode("tool", NodeType.TOOL, True)
NODES = (AGENT, TOOL)


def graph(horizon: int) -> GraphSequence:
    snapshots = [
        GraphSnapshot(index, NODES, (), {}) for index in range(horizon)
    ]
    snapshots.append(GraphSnapshot(horizon, NODES, (), None))
    return GraphSequence(tuple(snapshots))


class TestBoundaryConditions(unittest.TestCase):
    def test_minimal_horizon_schedule(self):
        schedule = CapabilityAllocationSchedule(
            (CapabilityAllocation({("agent", "invoke")}),)
        )
        schedule.validate_against(graph(1))

        self.assertEqual(schedule.horizon, 1)

    def test_empty_allocation_is_a_valid_zero_grant(self):
        allocation = CapabilityAllocation(frozenset())

        self.assertEqual(allocation.grants, frozenset())
        self.assertFalse(allocation.is_granted("agent", "invoke"))

    def test_horizon_boundaries(self):
        horizon = 4
        schedule = CapabilityAllocationSchedule(
            tuple(CapabilityAllocation(()) for _ in range(horizon))
        )
        schedule.validate_against(graph(horizon))

        self.assertEqual(schedule.at(0).grants, frozenset())
        self.assertEqual(schedule.at(horizon - 1).grants, frozenset())

        with self.assertRaises(IndexError):
            schedule.at(horizon)
        with self.assertRaises(IndexError):
            schedule.at(-1)

    def test_duplicate_grants_are_rejected_before_normalization(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            CapabilityAllocation(
                [
                    ("agent", "invoke"),
                    ("agent", "invoke"),
                ]
            )

    def test_invalid_capability_identifiers_are_rejected(self):
        for capability_id in ("", " invoke", "invoke ", "   "):
            with self.subTest(capability_id=capability_id):
                with self.assertRaises(ValueError):
                    CapabilityAllocation({("agent", capability_id)})

    def test_invalid_ownership_is_rejected(self):
        for agent_id in ("", " agent", "agent "):
            with self.subTest(agent_id=agent_id):
                with self.assertRaises(ValueError):
                    CapabilityAllocation({(agent_id, "invoke")})

    def test_a_tool_cannot_own_a_capability_grant(self):
        schedule = CapabilityAllocationSchedule(
            (CapabilityAllocation({("tool", "invoke")}),)
        )

        with self.assertRaisesRegex(ValueError, "is not an agent"):
            schedule.validate_against(graph(1))

    def test_schedule_horizon_mismatch_in_both_directions(self):
        too_short = CapabilityAllocationSchedule((CapabilityAllocation(()),))
        too_long = CapabilityAllocationSchedule(
            tuple(CapabilityAllocation(()) for _ in range(3))
        )

        with self.assertRaises(ValueError):
            too_short.validate_against(graph(2))
        with self.assertRaises(ValueError):
            too_long.validate_against(graph(2))

    def test_single_transition_cannot_be_empty(self):
        with self.assertRaises(ValueError):
            CapabilityAllocationSchedule([])

    def test_grant_sets_are_copied(self):
        grants = {("agent", "invoke")}
        allocation = CapabilityAllocation(grants)
        grants.add(("agent", "read"))

        self.assertEqual(
            allocation.grants,
            frozenset({("agent", "invoke")}),
        )


if __name__ == "__main__":
    unittest.main()
