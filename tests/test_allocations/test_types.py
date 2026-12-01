"""Unit tests for capability allocations and schedules."""

import unittest
from dataclasses import FrozenInstanceError

from rbco.allocations import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.graphs import GraphSequence, GraphSnapshot, NetworkNode, NodeType


def make_sequence(capabilities_by_time=None):
    if capabilities_by_time is None:
        capabilities_by_time = [
            ("read", "write"),
            ("read", "write"),
        ]

    snapshots = []

    for t, capabilities in enumerate(capabilities_by_time):
        agent = NetworkNode(
            node_id="agent-1",
            node_type=NodeType.AGENT,
            compromise_eligible=True,
            capabilities=frozenset(capabilities),
        )

        snapshots.append(
            GraphSnapshot(
                time_index=t,
                nodes=(agent,),
                edges=(),
                propagation_probabilities={},
            )
        )

    final_agent = NetworkNode(
        node_id="agent-1",
        node_type=NodeType.AGENT,
        compromise_eligible=True,
        capabilities=frozenset(capabilities_by_time[-1]),
    )

    snapshots.append(
        GraphSnapshot(
            time_index=len(capabilities_by_time),
            nodes=(final_agent,),
            edges=(),
            propagation_probabilities=None,
        )
    )

    return GraphSequence(snapshots=tuple(snapshots))


class TestCapabilityAllocation(unittest.TestCase):

    def test_valid_grant_is_recognized(self):
        a = CapabilityAllocation({("agent-1", "read")})
        self.assertTrue(a.is_granted("agent-1", "read"))

    def test_missing_grant_is_false(self):
        a = CapabilityAllocation({("agent-1", "read")})
        self.assertFalse(a.is_granted("agent-1", "write"))

    def test_binary_gate_enabled(self):
        a = CapabilityAllocation({("agent-1", "read")})
        self.assertEqual(a.capability_gate("agent-1", "read"), 1)

    def test_binary_gate_disabled(self):
        a = CapabilityAllocation({("agent-1", "read")})
        self.assertEqual(a.capability_gate("agent-1", "write"), 0)

    def test_empty_allocation_is_valid(self):
        self.assertEqual(CapabilityAllocation(set()).grants, frozenset())

    def test_valid_grants_are_frozen(self):
        source = [["agent-1", "read"]]
        a = CapabilityAllocation(source)
        source.append(["agent-1", "write"])
        self.assertEqual(a.grants, frozenset({("agent-1", "read")}))

    def test_grant_set_is_immutable(self):
        a = CapabilityAllocation({("agent-1", "read")})
        with self.assertRaises(AttributeError):
            a.grants.add(("agent-1", "write"))

    def test_duplicate_grants_rejected(self):
        with self.assertRaises(ValueError):
            CapabilityAllocation([
                ("agent-1", "read"),
                ("agent-1", "read"),
            ])

    def test_malformed_grant_rejected(self):
        with self.assertRaises(ValueError):
            CapabilityAllocation([("agent-1",)])

    def test_string_grant_rejected(self):
        with self.assertRaises(TypeError):
            CapabilityAllocation(["agent-1"])

    def test_non_iterable_grants_rejected(self):
        with self.assertRaises(TypeError):
            CapabilityAllocation(123)

    def test_empty_agent_identifier_rejected(self):
        with self.assertRaises(ValueError):
            CapabilityAllocation({("", "read")})

    def test_empty_capability_identifier_rejected(self):
        with self.assertRaises(ValueError):
            CapabilityAllocation({("agent-1", "")})

    def test_outer_whitespace_rejected(self):
        with self.assertRaises(ValueError):
            CapabilityAllocation({(" agent-1", "read")})


class TestCapabilityAllocationSchedule(unittest.TestCase):

    def test_valid_schedule(self):
        s = CapabilityAllocationSchedule((
            CapabilityAllocation({("agent-1", "read")}),
            CapabilityAllocation({("agent-1", "write")}),
        ))
        self.assertEqual(s.horizon, 2)

    def test_schedule_contains_exact_transition_allocations(self):
        a = CapabilityAllocation(set())
        s = CapabilityAllocationSchedule((a,))
        self.assertEqual(s.allocations, (a,))

    def test_allocation_at_first_transition(self):
        a = CapabilityAllocation({("agent-1", "read")})
        s = CapabilityAllocationSchedule((a,))
        self.assertIs(s.at(0), a)

    def test_allocation_at_second_transition(self):
        a = CapabilityAllocation({("agent-1", "read")})
        b = CapabilityAllocation({("agent-1", "write")})
        s = CapabilityAllocationSchedule((a, b))
        self.assertIs(s.at(1), b)

    def test_at_rejects_negative_index(self):
        s = CapabilityAllocationSchedule((CapabilityAllocation(set()),))
        with self.assertRaises(IndexError):
            s.at(-1)

    def test_at_rejects_terminal_index(self):
        s = CapabilityAllocationSchedule((CapabilityAllocation(set()),))
        with self.assertRaises(IndexError):
            s.at(1)

    def test_at_rejects_boolean_index(self):
        s = CapabilityAllocationSchedule((CapabilityAllocation(set()),))
        with self.assertRaises(TypeError):
            s.at(True)

    def test_empty_schedule_rejected(self):
        with self.assertRaises(ValueError):
            CapabilityAllocationSchedule(())

    def test_non_iterable_schedule_rejected(self):
        with self.assertRaises(TypeError):
            CapabilityAllocationSchedule(123)

    def test_string_schedule_rejected(self):
        with self.assertRaises(TypeError):
            CapabilityAllocationSchedule("invalid")

    def test_invalid_schedule_entry_rejected(self):
        with self.assertRaises(TypeError):
            CapabilityAllocationSchedule((object(),))

    def test_schedule_is_immutable(self):
        s = CapabilityAllocationSchedule((CapabilityAllocation(set()),))
        with self.assertRaises(FrozenInstanceError):
            s.allocations = ()

    def test_schedule_input_is_frozen(self):
        source = [CapabilityAllocation(set())]
        s = CapabilityAllocationSchedule(source)
        source.append(CapabilityAllocation(set()))
        self.assertEqual(s.horizon, 1)

    def test_schedule_allows_reallocation(self):
        s = CapabilityAllocationSchedule((
            CapabilityAllocation({("agent-1", "read")}),
            CapabilityAllocation({("agent-1", "write")}),
        ))
        self.assertTrue(s.at(0).is_granted("agent-1", "read"))
        self.assertTrue(s.at(1).is_granted("agent-1", "write"))

    def test_schedule_horizon_mismatch_rejected(self):
        sequence = make_sequence()
        s = CapabilityAllocationSchedule((
            CapabilityAllocation(set()),
        ))
        with self.assertRaises(ValueError):
            s.validate_against(sequence)

    def test_valid_schedule_matches_graph_sequence(self):
        sequence = make_sequence()
        s = CapabilityAllocationSchedule((
            CapabilityAllocation({("agent-1", "read")}),
            CapabilityAllocation({("agent-1", "write")}),
        ))
        s.validate_against(sequence)

    def test_non_graph_sequence_rejected(self):
        s = CapabilityAllocationSchedule((CapabilityAllocation(set()),))
        with self.assertRaises(TypeError):
            s.validate_against(object())

    def test_unknown_agent_rejected(self):
        sequence = make_sequence()
        s = CapabilityAllocationSchedule((
            CapabilityAllocation({("missing-agent", "read")}),
            CapabilityAllocation(set()),
        ))
        with self.assertRaises(ValueError):
            s.validate_against(sequence)

    def test_non_agent_owner_rejected(self):
        resource = NetworkNode(
            node_id="resource-1",
            node_type=NodeType.PROTECTED_RESOURCE,
            compromise_eligible=False,
            capabilities=frozenset(),
        )
        sequence = GraphSequence((
            GraphSnapshot(
                time_index=0,
                nodes=(resource,),
                edges=(),
                propagation_probabilities={},
            ),
            GraphSnapshot(
                time_index=1,
                nodes=(resource,),
                edges=(),
                propagation_probabilities=None,
            ),
        ))
        s = CapabilityAllocationSchedule((
            CapabilityAllocation({("resource-1", "read")}),
        ))
        with self.assertRaises(ValueError):
            s.validate_against(sequence)

    def test_undeclared_capability_rejected(self):
        sequence = make_sequence()
        s = CapabilityAllocationSchedule((
            CapabilityAllocation({("agent-1", "admin")}),
            CapabilityAllocation(set()),
        ))
        with self.assertRaises(ValueError):
            s.validate_against(sequence)

    def test_capability_domain_can_change_over_time(self):
        sequence = make_sequence([("read",), ("write",)])
        s = CapabilityAllocationSchedule((
            CapabilityAllocation({("agent-1", "read")}),
            CapabilityAllocation({("agent-1", "write")}),
        ))
        s.validate_against(sequence)

    def test_grants_need_not_be_used_by_propagation_edges(self):
        sequence = make_sequence()
        s = CapabilityAllocationSchedule((
            CapabilityAllocation({("agent-1", "write")}),
            CapabilityAllocation(set()),
        ))
        s.validate_against(sequence)


if __name__ == "__main__":
    unittest.main()