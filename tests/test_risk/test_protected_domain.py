"""Parity of the protected-resource domain rules across entry points.

The rule set ("occurs in the graph sequence, has type PROTECTED_RESOURCE,
is compromise-eligible") is consumed by the model contract, the coded
diagnostics layer, and the risk evaluators. These fixtures pin one case
table against all three consumers, so a change to the rules cannot make
one entry point accept what another rejects, and an input is never
rejected with a different classification depending on which path sees it
first.
"""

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
from rbco.model_validation import validate_model_domain
from rbco.risk._validation import (
    PROTECTED_IDENTIFIER_FORMAT,
    PROTECTED_IDENTIFIER_TYPE,
    PROTECTED_INELIGIBLE,
    PROTECTED_MISSING,
    PROTECTED_WRONG_TYPE,
    inspect_protected_resources,
    require_protected_resources,
    validate_operational_inputs,
)

OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
SEALED = NetworkNode("sealed", NodeType.PROTECTED_RESOURCE, False)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
NODES = (OWNER, SOURCE, VAULT, SEALED, TOOL)

EDGE = PropagationEdge("e", "source", "vault", "invoke", "owner")
GRANTED = CapabilityAllocation({("owner", "invoke")})


def sequence(nodes: tuple[NetworkNode, ...] = NODES) -> GraphSequence:
    return GraphSequence(
        (
            GraphSnapshot(0, nodes, (EDGE,), {"e": 0.25}),
            GraphSnapshot(1, nodes, (), None),
        )
    )


def schedule() -> CapabilityAllocationSchedule:
    return CapabilityAllocationSchedule((GRANTED,))


class TestProtectedRuleClassification(unittest.TestCase):
    def test_valid_set_is_accepted(self):
        protected, issues = inspect_protected_resources(sequence(), {"vault"})
        self.assertEqual(protected, frozenset({"vault"}))
        self.assertEqual(issues, ())

    def test_each_violation_has_one_canonical_code(self):
        cases = (
            ("absent", PROTECTED_MISSING, "absent", "does not occur"),
            ("source", PROTECTED_WRONG_TYPE, "source", "must have type"),
            ("sealed", PROTECTED_INELIGIBLE, "sealed", "compromise-eligible"),
            (" vault", PROTECTED_IDENTIFIER_FORMAT, None, "outer whitespace"),
            ("", PROTECTED_IDENTIFIER_FORMAT, None, "outer whitespace"),
        )

        for identifier, code, named, fragment in cases:
            with self.subTest(identifier=identifier):
                _, issues = inspect_protected_resources(
                    sequence(),
                    [identifier],
                )
                self.assertEqual(len(issues), 1)
                self.assertEqual(issues[0].code, code)
                self.assertEqual(issues[0].identifier, named)
                self.assertIn(fragment, issues[0].message)

    def test_non_string_identifier_is_a_type_issue(self):
        _, issues = inspect_protected_resources(sequence(), [7])
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].code, PROTECTED_IDENTIFIER_TYPE)
        self.assertIsNone(issues[0].identifier)
        self.assertIn("must be a string", issues[0].message)

    def test_issue_order_is_form_first_then_sorted_identifiers(self):
        _, issues = inspect_protected_resources(
            sequence(),
            ["sealed", "absent", "source", 7],
        )
        self.assertEqual(
            [issue.code for issue in issues],
            [
                PROTECTED_IDENTIFIER_TYPE,
                PROTECTED_MISSING,
                PROTECTED_INELIGIBLE,
                PROTECTED_WRONG_TYPE,
            ],
        )
        self.assertEqual(
            [issue.identifier for issue in issues],
            [None, "absent", "sealed", "source"],
        )

    def test_duplicate_identifiers_collapse_to_one_check(self):
        protected, issues = inspect_protected_resources(
            sequence(),
            ["vault", "vault"],
        )
        self.assertEqual(protected, frozenset({"vault"}))
        self.assertEqual(issues, ())

    def test_both_defects_of_one_node_are_reported(self):
        # "tool" is eligible but is not a protected resource; "sealed" is a
        # protected resource but is ineligible. Each yields exactly one
        # issue, independently.
        _, issues = inspect_protected_resources(sequence(), ["sealed"])
        self.assertEqual([issue.code for issue in issues], [PROTECTED_INELIGIBLE])

        other = NetworkNode("mixed", NodeType.TOOL, False)
        _, issues = inspect_protected_resources(
            sequence(NODES + (other,)),
            ["mixed"],
        )
        self.assertEqual(
            [issue.code for issue in issues],
            [PROTECTED_WRONG_TYPE, PROTECTED_INELIGIBLE],
        )


class TestRaisingAdapter(unittest.TestCase):
    def test_missing_identifiers_are_aggregated_and_sorted(self):
        with self.assertRaises(ValueError) as caught:
            require_protected_resources(sequence(), ["zeta", "absent"])
        self.assertEqual(
            str(caught.exception),
            "Protected identifiers do not occur in the graph sequence: "
            "['absent', 'zeta']",
        )

    def test_type_errors_precede_other_violations(self):
        with self.assertRaises(TypeError):
            require_protected_resources(sequence(), ["absent", 7])

    def test_string_container_is_rejected_as_a_type_error(self):
        with self.assertRaises(TypeError):
            require_protected_resources(sequence(), "vault")

    def test_non_iterable_container_is_rejected_as_a_type_error(self):
        with self.assertRaises(TypeError):
            require_protected_resources(sequence(), 3)

    def test_wrong_graph_type_is_rejected(self):
        with self.assertRaises(TypeError):
            require_protected_resources(("not", "a graph"), {"vault"})


class TestEntryPointParity(unittest.TestCase):
    """One case table, three consumers, no disagreement."""

    CASES = (
        # label, protected ids, expected code or None
        ("valid", ["vault"], None),
        ("missing", ["absent"], "protected_missing"),
        ("wrong type", ["source"], "protected_wrong_type"),
        ("ineligible", ["sealed"], "protected_ineligible"),
        ("mixed", ["vault", "source"], "protected_wrong_type"),
        ("blank", [" vault"], "unsupported_configuration"),
        ("non-string", [7], "unsupported_configuration"),
    )

    def test_consumers_agree_case_by_case(self):
        for label, protected_ids, expected_code in self.CASES:
            with self.subTest(case=label):
                graph = sequence()
                allocation = schedule()

                self.assertEqual(
                    validate_model_domain(
                        graph,
                        allocation,
                        _uncertainty(graph),
                        protected_ids,
                    ).is_valid,
                    expected_code is None,
                )

                if expected_code is None:
                    self.assertEqual(
                        require_protected_resources(graph, protected_ids),
                        frozenset(protected_ids),
                    )
                    validate_operational_inputs(
                        graph,
                        allocation,
                        protected_ids,
                        max_coordinates=1,
                        limit_label="test",
                    )
                    continue

                report = validate_model_domain(
                    graph,
                    allocation,
                    _uncertainty(graph),
                    protected_ids,
                )
                self.assertIn(
                    expected_code,
                    {error.code for error in report.errors},
                )

                with self.assertRaises((TypeError, ValueError)):
                    require_protected_resources(graph, protected_ids)

                with self.assertRaises((TypeError, ValueError)):
                    validate_operational_inputs(
                        graph,
                        allocation,
                        protected_ids,
                        max_coordinates=1,
                        limit_label="test",
                    )

    def test_rejection_classification_matches_across_consumers(self):
        # The diagnostics layer must not report an input as valid that the
        # raising contract rejects, and vice versa.
        for label, protected_ids, _ in self.CASES:
            with self.subTest(case=label):
                graph = sequence()

                try:
                    require_protected_resources(graph, protected_ids)
                except (TypeError, ValueError):
                    raised = True
                else:
                    raised = False

                report = validate_model_domain(
                    graph,
                    schedule(),
                    _uncertainty(graph),
                    protected_ids,
                )
                self.assertEqual(raised, not report.is_valid)


def _uncertainty(graph: GraphSequence):
    from rbco.uncertainty.types import (
        BudgetedProbabilityUncertaintySet,
        EdgeTimeCoordinate,
    )

    nominal = {
        EdgeTimeCoordinate(edge.edge_id, snapshot.time_index): snapshot
        .propagation_probabilities[edge.edge_id]
        for snapshot in graph.transition_snapshots
        for edge in snapshot.propagation_edges
    }
    upper = {coordinate: 1.0 for coordinate in nominal}
    return BudgetedProbabilityUncertaintySet(nominal, upper, 1.0)


if __name__ == "__main__":
    unittest.main()
