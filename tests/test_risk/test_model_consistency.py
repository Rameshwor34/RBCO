"""Independent small-instance model consistency fixtures.

These fixtures verify the RBCO v1 model's fundamental invariants from
first principles, using hand-computed expected values. They do not trust
the production pipeline; they cross-check the model contract (rbco.model)
and the production types against independently derived expectations.

Each fixture states its assumption and its hand-computed expectation.
"""

from __future__ import annotations

from fractions import Fraction
import unittest

from rbco.allocations.types import CapabilityAllocation, CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence, GraphSnapshot, NetworkNode, NodeType, PropagationEdge
from rbco.model import (
    assert_budget_feasible,
    assert_model_domain,
    assert_multilinear_polynomial,
    assert_persistent_compromise,
    assert_synchronous_transition_domain,
    counterexample_interior_maximum,
    expected_coordinates,
)
from rbco.model_validation import (
    validate_budget_feasible,
    validate_counterexample,
    validate_model_domain,
    validate_persistent_compromise,
    validate_synchronous_transition_domain,
)
from rbco.propagation.types import CompromiseState
from rbco.risk.robust_objective import (
    RobustRiskPolynomial,
    build_robust_risk_polynomial,
)
from rbco.uncertainty.types import BudgetedProbabilityUncertaintySet, EdgeTimeCoordinate


# Shared fixture nodes.
OWNER = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
SOURCE = NetworkNode("source", NodeType.AGENT, True)
TOOL = NetworkNode("tool", NodeType.TOOL, True)
VAULT = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
NODES = (OWNER, SOURCE, TOOL, VAULT)
GRANTED = CapabilityAllocation({("owner", "invoke")})
BLOCKED = CapabilityAllocation(())


def edge(edge_id: str, source_id: str = "source", target_id: str = "vault") -> PropagationEdge:
    return PropagationEdge(edge_id, source_id, target_id, "invoke", "owner")


def make_sequence(transition_edges, *, nominals=None, terminal_edges=()):
    if nominals is None:
        nominals = tuple({item.edge_id: 0.0 for item in edges} for edges in transition_edges)
    snaps = []
    for ti, edges in enumerate(transition_edges):
        snaps.append(GraphSnapshot(ti, NODES, edges, nominals[ti]))
    snaps.append(GraphSnapshot(len(transition_edges), NODES, terminal_edges, None))
    return GraphSequence(tuple(snaps))


def make_schedule(horizon, allocation=GRANTED):
    return CapabilityAllocationSchedule(tuple(allocation for _ in range(horizon)))


def make_uncertainty(sequence, gamma_u, *, upper=None):
    nominal = {}
    for snapshot in sequence.transition_snapshots:
        for item in snapshot.propagation_edges:
            coord = EdgeTimeCoordinate(item.edge_id, snapshot.time_index)
            nominal[coord] = snapshot.propagation_probabilities[item.edge_id]
    if upper is None:
        upper = {coord: 1.0 for coord in nominal}
    return BudgetedProbabilityUncertaintySet(nominal, upper, gamma_u)


def build(sequence, uncertainty, initial=frozenset({"source"}), allocation=GRANTED):
    return build_robust_risk_polynomial(
        sequence,
        make_schedule(sequence.horizon, allocation),
        {"vault"},
        uncertainty,
        initial,
    )


class TestModelContractAssertions(unittest.TestCase):
    """The model contract assertions reject violations and accept valid domains."""

    def test_valid_one_coordinate_domain(self):
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 0.25},))
        unc = make_uncertainty(seq, Fraction(1, 2), upper={EdgeTimeCoordinate("e", 0): Fraction(3, 4)})
        sched = make_schedule(1)
        # Convert Fraction upper to float for the uncertainty-set type.
        unc_float = make_uncertainty(seq, 0.5, upper={EdgeTimeCoordinate("e", 0): 0.75})
        assert_model_domain(seq, sched, unc_float, {"vault"})
        res = validate_model_domain(seq, sched, unc_float, {"vault"})
        self.assertTrue(res.is_valid)

    def test_budget_domain_bounded_by_coordinate_count(self):
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 0.0},))
        unc = make_uncertainty(seq, 1.0, upper={EdgeTimeCoordinate("e", 0): 1.0})
        sched = make_schedule(1)
        # gamma_u = 1 <= N = 1: valid.
        assert_model_domain(seq, sched, unc, {"vault"})
        res = validate_model_domain(seq, sched, unc, {"vault"})
        self.assertTrue(res.is_valid)
        self.assertEqual(res.error_count, 0)

    def test_budget_violation_reported(self):
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 0.0},))
        # Build a set whose exact_gamma_u exceeds N.
        class _BadSet:
            coordinates = (EdgeTimeCoordinate("e", 0),)
            nominal_probabilities = {EdgeTimeCoordinate("e", 0): 0.0}
            upper_probabilities = {EdgeTimeCoordinate("e", 0): 1.0}
            @property
            def exact_gamma_u(self):
                return Fraction(2)
        unc = _BadSet()
        sched = make_schedule(1)
        res = validate_model_domain(seq, sched, unc, {"vault"})
        self.assertFalse(res.is_valid)
        codes = {e.code for e in res.errors}
        self.assertIn("budget_out_of_domain", codes)

    def test_protected_missing_reported(self):
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 0.0},))
        unc = make_uncertainty(seq, 1.0, upper={EdgeTimeCoordinate("e", 0): 1.0})
        sched = make_schedule(1)
        res = validate_model_domain(seq, sched, unc, {"missing"})
        self.assertFalse(res.is_valid)
        self.assertTrue(any(e.code == "protected_missing" for e in res.errors))

    def test_coordinate_domain_matches_graph(self):
        first = edge("first", "source", "tool")
        second = edge("second", "tool", "vault")
        seq = make_sequence(((first,), (second,)))
        unc = make_uncertainty(seq, 2.0, upper={
            EdgeTimeCoordinate("first", 0): 1.0,
            EdgeTimeCoordinate("second", 1): 1.0,
        })
        expected = expected_coordinates(seq)
        self.assertEqual(unc.coordinates, expected)
        self.assertEqual(len(expected), 2)
        self.assertEqual(expected[0], EdgeTimeCoordinate("first", 0))
        self.assertEqual(expected[1], EdgeTimeCoordinate("second", 1))

    def test_persistent_compromise_accepted(self):
        before = CompromiseState(frozenset({"source"}), frozenset({"source", "tool", "vault"}))
        after = CompromiseState(frozenset({"source", "tool"}), frozenset({"source", "tool", "vault"}))
        assert_persistent_compromise(before, after)
        res = validate_persistent_compromise(before, after)
        self.assertTrue(res.is_valid)

    def test_persistent_compromise_violation_reported(self):
        before = CompromiseState(frozenset({"source"}), frozenset({"source", "tool", "vault"}))
        after = CompromiseState(frozenset(), frozenset({"source", "tool", "vault"}))
        res = validate_persistent_compromise(before, after)
        self.assertFalse(res.is_valid)
        self.assertTrue(any("compromise" in e.message.lower() for e in res.errors))

    def test_synchronous_domain_accepted(self):
        e = edge("e")
        snap = GraphSnapshot(0, NODES, (e,), {"e": 0.5})
        state = CompromiseState(frozenset({"source"}), frozenset({"source", "tool", "vault"}))
        assert_synchronous_transition_domain(snap, state)
        res = validate_synchronous_transition_domain(snap, state)
        self.assertTrue(res.is_valid)

    def test_budget_feasible_accepted(self):
        coord = EdgeTimeCoordinate("e", 0)
        deviations = {coord: Fraction(1, 2)}
        gamma_u = Fraction(1, 2)
        assert_budget_feasible(deviations, gamma_u)
        res = validate_budget_feasible(deviations, gamma_u)
        self.assertTrue(res.is_valid)

    def test_budget_exceeded_reported(self):
        coord = EdgeTimeCoordinate("e", 0)
        deviations = {coord: Fraction(1)}
        gamma_u = Fraction(1, 2)
        res = validate_budget_feasible(deviations, gamma_u)
        self.assertFalse(res.is_valid)


class TestPermanentCounterexample(unittest.TestCase):
    """max_{d1+d2<=1} d1*d2 = 1/4 at (1/2, 1/2). Every vertex gives 0."""

    def test_counterexample_values(self):
        d1, d2, value = counterexample_interior_maximum()
        self.assertEqual(d1, Fraction(1, 2))
        self.assertEqual(d2, Fraction(1, 2))
        self.assertEqual(value, Fraction(1, 4))

    def test_counterexample_via_validator(self):
        d1, d2, value = validate_counterexample()
        self.assertEqual(d1, Fraction(1, 2))
        self.assertEqual(d2, Fraction(1, 2))
        self.assertEqual(value, Fraction(1, 4))

    def test_vertices_give_zero(self):
        # The three vertices of the feasible triangle d1+d2<=1, d1>=0, d2>=0.
        vertices = [
            (Fraction(0), Fraction(0)),
            (Fraction(1), Fraction(0)),
            (Fraction(0), Fraction(1)),
        ]
        for d1, d2 in vertices:
            with self.subTest(d1=d1, d2=d2):
                self.assertEqual(d1 * d2, Fraction(0))

    def test_interior_point_exceeds_vertices(self):
        interior = Fraction(1, 2) * Fraction(1, 2)
        self.assertEqual(interior, Fraction(1, 4))
        self.assertTrue(interior > Fraction(0))


class TestProtectedEventHorizonSemantics(unittest.TestCase):
    """The protected event covers t = 0..H inclusive, including initial and terminal states.

    These are verified against the production evaluator's documented behavior
    and the model contract, not by re-deriving the evaluator.
    """

    def test_initial_protected_compromise_is_certain(self):
        # If the protected resource is compromised at t=0, the horizon event
        # occurs with probability 1 for any tensor.
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 0.0},))
        unc = make_uncertainty(seq, 1.0, upper={EdgeTimeCoordinate("e", 0): 1.0})
        polynomial = build(seq, unc, initial=frozenset({"vault"}))
        # The polynomial's constant term is 1 (event certain regardless of d).
        self.assertEqual(polynomial.probability_coefficients, (Fraction(1), Fraction(0)))
        self.assertEqual(polynomial.deviation_coefficients, (Fraction(1), Fraction(0)))

    def test_terminal_protected_compromise_counts(self):
        # A two-transition chain where the protected resource is reached only
        # at the terminal state. The event covers the terminal state.
        first = edge("first", "source", "tool")
        second = edge("second", "tool", "vault")
        seq = make_sequence(((first,), (second,)))
        unc = make_uncertainty(seq, 2.0, upper={
            EdgeTimeCoordinate("first", 0): 1.0,
            EdgeTimeCoordinate("second", 1): 1.0,
        })
        polynomial = build(seq, unc, initial=frozenset({"source"}))
        # With d = (1, 1), both edges succeed deterministically, so the vault
        # is compromised at t=2 (terminal). The event occurs.
        deviations = {
            EdgeTimeCoordinate("first", 0): Fraction(1),
            EdgeTimeCoordinate("second", 1): Fraction(1),
        }
        self.assertEqual(polynomial.evaluate_deviations(deviations), Fraction(1))

    def test_terminal_edges_are_not_coordinates(self):
        terminal = edge("terminal")
        seq = make_sequence(((),), terminal_edges=(terminal,))
        unc = BudgetedProbabilityUncertaintySet({}, {}, 0)
        polynomial = build(seq, unc)
        self.assertEqual(polynomial.coordinates, ())
        self.assertEqual(polynomial.probability_coefficients, (Fraction(0),))
        self.assertEqual(polynomial.deviation_coefficients, (Fraction(0),))


class TestSynchronousTransitionSemantics(unittest.TestCase):
    """A node compromised at the beginning of transition t may propagate during
    t -> t+1. A node newly compromised in that transition may not propagate
    until t+1 -> t+2.

    Verified against the production evaluator's documented synchronous semantics.
    """

    def test_two_transition_chain_is_synchronous(self):
        first = edge("first", "source", "tool")
        second = edge("second", "tool", "vault")
        seq = make_sequence(((first,), (second,)))
        unc = make_uncertainty(seq, 2.0, upper={
            EdgeTimeCoordinate("first", 0): 1.0,
            EdgeTimeCoordinate("second", 1): 1.0,
        })
        polynomial = build(seq, unc, initial=frozenset({"source"}))
        # d = (1, 1): both edges succeed. The vault is compromised at t=2.
        deviations = {
            EdgeTimeCoordinate("first", 0): Fraction(1),
            EdgeTimeCoordinate("second", 1): Fraction(1),
        }
        self.assertEqual(polynomial.evaluate_deviations(deviations), Fraction(1))
        # d = (1, 0): first edge succeeds, tool compromised at t=1, but second
        # edge does not fire, so vault is never compromised.
        deviations2 = {
            EdgeTimeCoordinate("first", 0): Fraction(1),
            EdgeTimeCoordinate("second", 1): Fraction(0),
        }
        self.assertEqual(polynomial.evaluate_deviations(deviations2), Fraction(0))

    def test_same_transition_two_edges_are_synchronous(self):
        # Two edges in the same transition: source -> tool and source -> vault.
        # Both fire synchronously from the beginning-of-transition state.
        to_tool = edge("to-tool", "source", "tool")
        to_vault = edge("to-vault", "source", "vault")
        seq = make_sequence(((to_tool, to_vault),))
        unc = make_uncertainty(seq, 2.0, upper={
            EdgeTimeCoordinate("to-tool", 0): 1.0,
            EdgeTimeCoordinate("to-vault", 0): 1.0,
        })
        polynomial = build(seq, unc, initial=frozenset({"source"}))
        # d = (1, 1): both succeed, vault compromised at t=1 (end of transition).
        deviations = {
            EdgeTimeCoordinate("to-tool", 0): Fraction(1),
            EdgeTimeCoordinate("to-vault", 0): Fraction(1),
        }
        self.assertEqual(polynomial.evaluate_deviations(deviations), Fraction(1))
        # d = (0, 1): only the direct edge to vault fires.
        deviations2 = {
            EdgeTimeCoordinate("to-tool", 0): Fraction(0),
            EdgeTimeCoordinate("to-vault", 0): Fraction(1),
        }
        self.assertEqual(polynomial.evaluate_deviations(deviations2), Fraction(1))


class TestAllocationOwnerAuthorization(unittest.TestCase):
    """Capability-owner authorization does not require the owner to be compromised.

    Verified against the production evaluator's documented authorization semantics.
    """

    def test_uncompromised_owner_allows_propagation(self):
        # The owner is not compromised, but the source is. The edge fires.
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 0.5},))
        unc = make_uncertainty(seq, 1.0, upper={EdgeTimeCoordinate("e", 0): 1.0})
        polynomial = build(seq, unc, initial=frozenset({"source"}))
        deviations = {EdgeTimeCoordinate("e", 0): Fraction(1)}
        self.assertEqual(polynomial.evaluate_deviations(deviations), Fraction(1))

    def test_blocked_allocation_prevents_propagation(self):
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 1.0},))
        unc = make_uncertainty(seq, 1.0, upper={EdgeTimeCoordinate("e", 0): 1.0})
        polynomial = build(seq, unc, initial=frozenset({"source"}), allocation=BLOCKED)
        deviations = {EdgeTimeCoordinate("e", 0): Fraction(1)}
        self.assertEqual(polynomial.evaluate_deviations(deviations), Fraction(0))
        # The polynomial is identically zero: no authorized attempts.
        self.assertEqual(polynomial.probability_coefficients, (Fraction(0), Fraction(0)))
        self.assertEqual(polynomial.deviation_coefficients, (Fraction(0), Fraction(0)))


class TestMultilinearityInvariant(unittest.TestCase):
    """The robust risk polynomial R(d) is multilinear in the deviation
    coordinates: degree at most one per coordinate, 2**N coefficients.

    Verified against the polynomial representation.
    """

    def test_one_coordinate_is_affine(self):
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 0.0},))
        unc = make_uncertainty(seq, 1.0, upper={EdgeTimeCoordinate("e", 0): 1.0})
        polynomial = build(seq, unc)
        self.assertEqual(len(polynomial.probability_coefficients), 2)
        self.assertEqual(len(polynomial.deviation_coefficients), 2)
        # R(d) = d for this case (p = d, event occurs iff edge succeeds).
        self.assertEqual(polynomial.deviation_coefficients, (Fraction(0), Fraction(1)))
        self.assertEqual(polynomial.evaluate_deviations({EdgeTimeCoordinate("e", 0): Fraction(1)}), Fraction(1))
        self.assertEqual(polynomial.evaluate_deviations({EdgeTimeCoordinate("e", 0): Fraction(0)}), Fraction(0))
        self.assertEqual(polynomial.evaluate_deviations({EdgeTimeCoordinate("e", 0): Fraction(1, 2)}), Fraction(1, 2))

    def test_two_coordinate_multilinear_representation(self):
        first = edge("first", "source", "tool")
        second = edge("second", "tool", "vault")
        seq = make_sequence(((first,), (second,)))
        unc = make_uncertainty(seq, 2.0, upper={
            EdgeTimeCoordinate("first", 0): 1.0,
            EdgeTimeCoordinate("second", 1): 1.0,
        })
        polynomial = build(seq, unc)
        self.assertEqual(len(polynomial.probability_coefficients), 4)
        self.assertEqual(len(polynomial.deviation_coefficients), 4)
        # Raises on violation; returns None on success.
        assert_multilinear_polynomial(polynomial)

    def test_probability_and_deviation_evaluators_agree(self):
        first = edge("first", "source", "tool")
        second = edge("second", "tool", "vault")
        seq = make_sequence(((first,), (second,)))
        unc = make_uncertainty(seq, 2.0, upper={
            EdgeTimeCoordinate("first", 0): 1.0,
            EdgeTimeCoordinate("second", 1): 1.0,
        })
        polynomial = build(seq, unc)
        deviations = {
            EdgeTimeCoordinate("first", 0): Fraction(1, 2),
            EdgeTimeCoordinate("second", 1): Fraction(1, 2),
        }
        # Materialize the probability tensor from the deviations.
        tensor = {
            coord: (
                Fraction.from_float(unc.nominal_probabilities[coord])
                + (
                    Fraction.from_float(unc.upper_probabilities[coord])
                    - Fraction.from_float(unc.nominal_probabilities[coord])
                )
                * deviations[coord]
            )
            for coord in polynomial.coordinates
        }
        risk_d = polynomial.evaluate_deviations(deviations)
        risk_p = polynomial.evaluate_probabilities(tensor)
        self.assertEqual(risk_d, risk_p)
        # Hand-computed: both edges succeed independently with p=1/2, chain
        # requires both, so event probability = 1/2 * 1/2 = 1/4.
        self.assertEqual(risk_d, Fraction(1, 4))


class TestModelDomainValidationLayer(unittest.TestCase):
    """The structured validation layer agrees with the assertion functions."""

    def test_valid_domain_accepted_by_both(self):
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 0.25},))
        unc = make_uncertainty(seq, 0.5, upper={EdgeTimeCoordinate("e", 0): 0.75})
        sched = make_schedule(1)
        assert_model_domain(seq, sched, unc, {"vault"})
        res = validate_model_domain(seq, sched, unc, {"vault"})
        self.assertTrue(res.is_valid)

    def test_invalid_domain_rejected_by_both(self):
        e = edge("e")
        seq = make_sequence(((e,),), nominals=({"e": 0.0},))
        unc = make_uncertainty(seq, 1.0, upper={EdgeTimeCoordinate("e", 0): 1.0})
        sched = make_schedule(2)  # horizon mismatch: seq has 1 transition, sched has 2.
        with self.assertRaises(ValueError):
            assert_model_domain(seq, sched, unc, {"vault"})
        res = validate_model_domain(seq, sched, unc, {"vault"})
        self.assertFalse(res.is_valid)
        self.assertTrue(any(e.code == "horizon_misalignment" for e in res.errors))


if __name__ == "__main__":
    unittest.main()
