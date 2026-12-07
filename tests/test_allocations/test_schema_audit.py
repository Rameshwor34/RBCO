"""Schema audit for capability allocations and schedules."""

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
    PropagationEdge,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke", "read"}))
TOOL = NetworkNode("tool", NodeType.TOOL, True)
NODES = (OWNER, TOOL)


def graph(horizon: int = 1) -> GraphSequence:
    snapshots = [
        GraphSnapshot(index, NODES, (), {}) for index in range(horizon)
    ]
    snapshots.append(GraphSnapshot(horizon, NODES, (), None))
    return GraphSequence(tuple(snapshots))


class TestAllocationSchema(unittest.TestCase):
    def test_grants_are_a_frozenset_of_pairs(self):
        allocation = CapabilityAllocation({("owner", "invoke")})

        self.assertIsInstance(allocation.grants, frozenset)
        self.assertEqual(allocation.grants, frozenset({("owner", "invoke")}))

    def test_allocation_is_immutable(self):
        allocation = CapabilityAllocation({("owner", "invoke")})

        with self.assertRaises(Exception):
            allocation.grants = frozenset()

    def test_lists_are_accepted_and_normalized(self):
        allocation = CapabilityAllocation([("owner", "invoke")])

        self.assertEqual(allocation.grants, frozenset({("owner", "invoke")}))

    def test_empty_allocation_is_valid(self):
        allocation = CapabilityAllocation(())

        self.assertEqual(allocation.grants, frozenset())
        self.assertEqual(allocation.capability_gate("owner", "invoke"), 0)

    def test_string_grants_are_rejected(self):
        with self.assertRaises(TypeError):
            CapabilityAllocation("owner")

    def test_non_iterable_grants_are_rejected(self):
        with self.assertRaises(TypeError):
            CapabilityAllocation(5)

    def test_pair_shapes_are_enforced(self):
        for grants in (
            [("owner",)],
            [("owner", "invoke", "extra")],
            [("owner",)],
        ):
            with self.subTest(grants=grants):
                with self.assertRaises(ValueError):
                    CapabilityAllocation(grants)

    def test_identifier_rules_are_enforced(self):
        for grant in (
            ("", "invoke"),
            ("owner", ""),
            (" owner", "invoke"),
            ("owner ", "invoke"),
            (1, "invoke"),
            ("owner", 1),
        ):
            with self.subTest(grant=grant):
                with self.assertRaises((TypeError, ValueError)):
                    CapabilityAllocation({grant})

    def test_duplicate_grants_are_rejected_as_lists(self):
        with self.assertRaisesRegex(ValueError, "Duplicate capability"):
            CapabilityAllocation(
                [("owner", "invoke"), ("owner", "invoke")]
            )


class TestScheduleSchema(unittest.TestCase):
    def test_schedule_requires_at_least_one_allocation(self):
        with self.assertRaisesRegex(ValueError, "at least one transition"):
            CapabilityAllocationSchedule(())

    def test_schedule_requires_allocation_objects(self):
        with self.assertRaises(TypeError):
            CapabilityAllocationSchedule(({("owner", "invoke")},))

    def test_horizon_and_at(self):
        schedule = CapabilityAllocationSchedule(
            (CapabilityAllocation(()), CapabilityAllocation({("owner", "read")}))
        )

        self.assertEqual(schedule.horizon, 2)
        self.assertEqual(schedule.at(0).grants, frozenset())
        self.assertEqual(
            schedule.at(1).grants,
            frozenset({("owner", "read")}),
        )

    def test_at_rejects_bad_indices(self):
        schedule = CapabilityAllocationSchedule((CapabilityAllocation(()),))

        for index in (-1, 1, 5):
            with self.subTest(index=index):
                with self.assertRaises(IndexError):
                    schedule.at(index)

        for index in (True, "0", 1.0):
            with self.subTest(index=index):
                with self.assertRaises(TypeError):
                    schedule.at(index)

    def test_validate_against_requires_matching_horizon(self):
        with self.assertRaisesRegex(ValueError, "horizon"):
            CapabilityAllocationSchedule(
                (CapabilityAllocation(()),)
            ).validate_against(graph(2))

    def test_validate_against_rejects_unknown_agent(self):
        schedule = CapabilityAllocationSchedule(
            (CapabilityAllocation({("missing", "invoke")}),)
        )

        with self.assertRaisesRegex(ValueError, "unknown agent"):
            schedule.validate_against(graph(1))

    def test_validate_against_rejects_non_agent_owner(self):
        schedule = CapabilityAllocationSchedule(
            (CapabilityAllocation({("tool", "invoke")}),)
        )

        with self.assertRaisesRegex(ValueError, "is not an agent"):
            schedule.validate_against(graph(1))

    def test_validate_against_rejects_undeclared_capability(self):
        schedule = CapabilityAllocationSchedule(
            (CapabilityAllocation({("owner", "deploy")}),)
        )

        with self.assertRaisesRegex(ValueError, "does not declare"):
            schedule.validate_against(graph(1))

    def test_validate_against_accepts_declared_capability(self):
        schedule = CapabilityAllocationSchedule(
            (CapabilityAllocation({("owner", "invoke")}),)
        )
        schedule.validate_against(graph(1))

    def test_validate_against_rejects_wrong_type(self):
        schedule = CapabilityAllocationSchedule((CapabilityAllocation(()),))

        with self.assertRaises(TypeError):
            schedule.validate_against("graph")


if __name__ == "__main__":
    unittest.main()
