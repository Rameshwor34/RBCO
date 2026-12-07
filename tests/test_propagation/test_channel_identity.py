"""Propagation channel identity across a graph sequence.

By default an ``edge_id`` is a per-snapshot identifier: reusing one
identifier for different channels at different times is how a multi-hop
path is written. The opt-in ``require_stable_channel_identity`` mode
instead requires one propagation identifier to denote exactly one channel
(source, target, capability, owner) for the whole horizon, so that the
``(edge_id, time_index)`` coordinate, which labels risk-polynomial
coordinates and certificate coordinate entries, names a single channel.

These tests pin both halves of that contract independently of the risk and
certificate layers.
"""

from __future__ import annotations

import unittest

from rbco.graphs.types import (
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
)

OWNER = NetworkNode(
    "owner", NodeType.AGENT, True, frozenset({"invoke", "read"})
)
SOURCE = NetworkNode(
    "source", NodeType.AGENT, True, frozenset({"invoke"})
)
FIRST_TARGET = NetworkNode("first", NodeType.TOOL, True)
SECOND_TARGET = NetworkNode("second", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, FIRST_TARGET, SECOND_TARGET, VAULT)


def propagation_edge(
    edge_id: str,
    *,
    source_id: str = "source",
    target_id: str = "first",
    capability_id: str = "invoke",
    capability_owner_id: str = "owner",
) -> PropagationEdge:
    return PropagationEdge(
        edge_id,
        source_id,
        target_id,
        capability_id,
        capability_owner_id,
    )


def transition(
    time_index: int,
    edges,
    *,
    nodes=NODES,
) -> GraphSnapshot:
    return GraphSnapshot(
        time_index,
        nodes,
        edges,
        {edge.edge_id: 0.5 for edge in edges},
    )


def terminal(
    time_index: int,
    edges=(),
    *,
    nodes=NODES,
) -> GraphSnapshot:
    return GraphSnapshot(time_index, nodes, edges, None)


def sequence(snapshots, *, strict: bool = False) -> GraphSequence:
    return GraphSequence(
        tuple(snapshots),
        require_stable_channel_identity=strict,
    )


class TestStableChannelIdentity(unittest.TestCase):
    def test_same_channel_reused_across_snapshots_is_allowed(self):
        built = sequence(
            (
                transition(0, (propagation_edge("attempt"),)),
                transition(1, (propagation_edge("attempt"),)),
                terminal(2),
            ),
            strict=True,
        )

        self.assertEqual(built.horizon, 2)

    def test_same_channel_reused_after_a_gap_is_allowed(self):
        built = sequence(
            (
                transition(0, (propagation_edge("attempt"),)),
                transition(1, ()),
                transition(2, (propagation_edge("attempt"),)),
                terminal(3),
            ),
            strict=True,
        )

        self.assertEqual(built.horizon, 3)

    def test_channel_reused_in_the_terminal_snapshot_is_allowed(self):
        built = sequence(
            (
                transition(0, (propagation_edge("attempt"),)),
                terminal(1, (propagation_edge("attempt"),)),
            ),
            strict=True,
        )

        self.assertEqual(
            len(built.terminal_snapshot.propagation_edges), 1
        )

    def test_distinct_identifiers_may_use_distinct_channels(self):
        built = sequence(
            (
                transition(
                    0,
                    (
                        propagation_edge("to-first"),
                        propagation_edge("to-second", target_id="second"),
                    ),
                ),
                terminal(1),
            ),
            strict=True,
        )

        self.assertEqual(
            sorted(
                edge.edge_id
                for edge in built.initial_snapshot.propagation_edges
            ),
            ["to-first", "to-second"],
        )


class TestStrictChannelIdentityDrift(unittest.TestCase):
    def test_target_drift_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "Propagation channel identity",
        ):
            sequence(
                (
                    transition(0, (propagation_edge("attempt"),)),
                    transition(
                        1,
                        (propagation_edge("attempt", target_id="second"),),
                    ),
                    terminal(2),
                ),
                strict=True,
            )

    def test_source_drift_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "Propagation channel identity",
        ):
            sequence(
                (
                    transition(0, (propagation_edge("attempt"),)),
                    transition(
                        1,
                        (propagation_edge("attempt", source_id="owner"),),
                    ),
                    terminal(2),
                ),
                strict=True,
            )

    def test_capability_drift_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "Propagation channel identity",
        ):
            sequence(
                (
                    transition(0, (propagation_edge("attempt"),)),
                    transition(
                        1,
                        (propagation_edge("attempt", capability_id="read"),),
                    ),
                    terminal(2),
                ),
                strict=True,
            )

    def test_owner_drift_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "Propagation channel identity",
        ):
            sequence(
                (
                    transition(0, (propagation_edge("attempt"),)),
                    transition(
                        1,
                        (
                            propagation_edge(
                                "attempt",
                                capability_owner_id="source",
                            ),
                        ),
                    ),
                    terminal(2),
                ),
                strict=True,
            )

    def test_drift_after_a_gap_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "Propagation channel identity",
        ):
            sequence(
                (
                    transition(0, (propagation_edge("attempt"),)),
                    transition(1, ()),
                    transition(
                        2,
                        (propagation_edge("attempt", target_id="vault"),),
                    ),
                    terminal(3),
                ),
                strict=True,
            )

    def test_drift_in_the_terminal_snapshot_is_rejected(self):
        with self.assertRaisesRegex(
            ValueError,
            "Propagation channel identity",
        ):
            sequence(
                (
                    transition(0, (propagation_edge("attempt"),)),
                    terminal(
                        1,
                        (propagation_edge("attempt", target_id="vault"),),
                    ),
                ),
                strict=True,
            )

    def test_error_names_the_identifier_and_both_times(self):
        with self.assertRaises(ValueError) as context:
            sequence(
                (
                    transition(0, (propagation_edge("attempt"),)),
                    transition(
                        1,
                        (propagation_edge("attempt", target_id="second"),),
                    ),
                    terminal(2),
                ),
                strict=True,
            )

        message = str(context.exception)
        self.assertIn("'attempt'", message)
        self.assertIn("at time 0", message)
        self.assertIn("at time 1", message)
        self.assertIn("'first'", message)
        self.assertIn("'second'", message)


class TestDefaultChannelIdentityIsLenient(unittest.TestCase):
    def test_multi_hop_path_sharing_one_identifier_is_allowed(self):
        # source -> first at t=0, first -> vault at t=1: one row label,
        # two distinct causal channels. This is the established default
        # semantic and must keep working.
        built = sequence(
            (
                transition(0, (propagation_edge("hop"),)),
                transition(
                    1,
                    (propagation_edge("hop", source_id="first", target_id="vault"),),
                ),
                terminal(2, nodes=(FIRST_TARGET, VAULT)),
            )
        )

        self.assertEqual(built.horizon, 2)
        self.assertEqual(
            [
                (edge.edge_id, edge.source_id, edge.target_id)
                for snapshot in built.transition_snapshots
                for edge in snapshot.propagation_edges
            ],
            [("hop", "source", "first"), ("hop", "first", "vault")],
        )

    def test_identifier_drift_is_allowed_by_default(self):
        built = sequence(
            (
                transition(0, (propagation_edge("attempt"),)),
                transition(
                    1,
                    (propagation_edge("attempt", target_id="second"),),
                ),
                terminal(2),
            )
        )

        self.assertEqual(built.horizon, 2)

    def test_flag_must_be_a_boolean(self):
        with self.assertRaises(TypeError):
            GraphSequence(
                (transition(0, ()), terminal(1)),
                require_stable_channel_identity="yes",
            )

    def test_flag_defaults_to_false(self):
        built = sequence((transition(0, ()), terminal(1)))

        self.assertFalse(built.require_stable_channel_identity)


if __name__ == "__main__":
    unittest.main()
