"""Independent allocation feasibility fixtures.

Feasibility is defined by an independent membership test: a grant is valid
at transition t exactly when the named node appears in G_t, is an agent,
and declares the capability. The production validator is compared against
that definition on hand-built and randomized instances.
"""

from __future__ import annotations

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
)

AGENT = NetworkNode("agent", NodeType.AGENT, True, frozenset({"invoke", "read"}))
SECOND = NetworkNode("second", NodeType.AGENT, True, frozenset({"invoke"}))
TOOL = NetworkNode("tool", NodeType.TOOL, True)


def reference_is_feasible(
    snapshots,
    allocations,
) -> bool:
    """Independent definition of schedule feasibility."""

    if len(snapshots) - 1 != len(allocations):
        return False

    for time_index, allocation in enumerate(allocations):
        nodes = {node.node_id: node for node in snapshots[time_index].nodes}

        for agent_id, capability_id in allocation.grants:
            node = nodes.get(agent_id)

            if node is None:
                return False

            if node.node_type is not NodeType.AGENT:
                return False

            if capability_id not in node.capabilities:
                return False

    return True


def sequence(node_sets) -> GraphSequence:
    snapshots = [
        GraphSnapshot(index, nodes, (), {})
        for index, nodes in enumerate(node_sets)
    ]
    snapshots.append(
        GraphSnapshot(len(node_sets), node_sets[-1], (), None)
    )
    return GraphSequence(tuple(snapshots))


def production_is_feasible(graph, schedule) -> bool:
    try:
        schedule.validate_against(graph)
    except (TypeError, ValueError, IndexError):
        return False

    return True


class TestFeasibilityAgreement(unittest.TestCase):
    def test_hand_built_cases(self):
        cases = (
            (((AGENT, TOOL),), ((("agent", "invoke"),),), True),
            (((AGENT, TOOL),), ((("agent", "deploy"),),), False),
            (((AGENT, TOOL),), ((("tool", "invoke"),),), False),
            (((AGENT, TOOL),), ((("missing", "invoke"),),), False),
            (((AGENT, TOOL),), ((),), True),
            (((AGENT, TOOL), (TOOL,)), ((("agent", "invoke"),), ()), True),
            (((AGENT, TOOL), (TOOL,)), ((),), False),
        )

        for node_sets, grants_per_transition, expected in cases:
            graph = sequence(node_sets)
            schedule = CapabilityAllocationSchedule(
                tuple(
                    CapabilityAllocation(grants)
                    for grants in grants_per_transition
                )
            )

            with self.subTest(grants=grants_per_transition):
                self.assertEqual(
                    production_is_feasible(graph, schedule),
                    expected,
                )
                self.assertEqual(
                    reference_is_feasible(
                        graph.snapshots,
                        schedule.allocations,
                    ),
                    expected,
                )

    def test_random_instances_agree(self):
        rng = random.Random(20261208)
        pool = (
            ("agent", "invoke"),
            ("agent", "read"),
            ("agent", "deploy"),
            ("second", "invoke"),
            ("second", "read"),
            ("tool", "invoke"),
            ("missing", "invoke"),
        )

        for case in range(30):
            horizon = rng.randint(1, 3)
            node_sets = tuple(
                (AGENT, SECOND, TOOL) for _ in range(horizon)
            )
            graph = sequence(node_sets)
            grants_per_transition = tuple(
                tuple(
                    rng.sample(pool, rng.randint(0, 3))
                )
                for _ in range(horizon)
            )
            schedule = CapabilityAllocationSchedule(
                tuple(
                    CapabilityAllocation(grants)
                    for grants in grants_per_transition
                )
            )
            expected = reference_is_feasible(
                graph.snapshots,
                schedule.allocations,
            )

            with self.subTest(case=case):
                self.assertEqual(
                    production_is_feasible(graph, schedule),
                    expected,
                )

    def test_capability_domain_is_checked_per_transition(self):
        # The agent declares "read" in G_0 but not in G_1, so a schedule
        # that grants "read" only at t=1 is infeasible even though it is
        # feasible at t=0.
        narrow = NetworkNode("agent", NodeType.AGENT, True, frozenset({"invoke"}))
        graph = sequence(((AGENT, TOOL), (narrow, TOOL)))
        schedule = CapabilityAllocationSchedule(
            (CapabilityAllocation(()), CapabilityAllocation({("agent", "read")}))
        )

        self.assertFalse(production_is_feasible(graph, schedule))
        self.assertFalse(
            reference_is_feasible(graph.snapshots, schedule.allocations)
        )


if __name__ == "__main__":
    unittest.main()
