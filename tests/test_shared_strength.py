"""Regression checks for joint certification with finite shared weaknesses."""

import unittest
from dataclasses import replace
from fractions import Fraction as F

from experiments.shared_risk.example import CHOICES, chain, scenarios, schedule, utility
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from rbco_shared import Plan, objectives, search


class SharedStrengthTests(unittest.TestCase):
    def setUp(self):
        self.full = schedule(True)
        self.plan = Plan(("A", "A"), self.full, F(2))

    def test_chain_bias(self):
        states = {x: chain(self.plan, [x, x], F(0), 0) for x in (0.25, 0.75)}
        (mixed,) = objectives(states, {x: F(1, 2) for x in states})
        self.assertEqual(mixed.deviation_coefficients[0], F(5, 16))
        self.assertGreater(mixed.deviation_coefficients[0], F(1, 2) ** 2)

    def test_joint_search(self):
        result = search(
            CHOICES, (self.full, schedule(False)), utility, scenarios, F(1, 4)
        )
        self.assertEqual(len(result.assessments), 8)
        self.assertFalse(result.unresolved)
        self.assertEqual(result.winner.plan.utility, 2)
        self.assertEqual(len(set(result.winner.plan.models)), 2)
        self.assertLessEqual(result.winner.upper, F(1, 4))
        for row in result.assessments:
            if row.plan.utility == 1:
                self.assertEqual(row.upper, 0)
            elif len(set(row.plan.models)) == 1:
                self.assertGreater(row.lower, F(1, 4))
        with self.assertRaises(ValueError):
            verify_robust_risk_certificate(
                scenarios(self.plan)["A"], result.winner.proofs[0]
            )

    def test_limit_does_not_become_verdict(self):
        result = search(
            (("A",), ("A",)), (self.full,), utility, scenarios, F(7, 10), max_nodes=1
        )
        self.assertIsNone(result.winner)
        self.assertEqual(result.unresolved, result.assessments)
        self.assertEqual(len(result.unresolved), 1)

    def test_law_and_budget(self):
        states = scenarios(self.plan)
        for weights in ({}, {"A": 0.5, "B": 0.5}, {"A": F(-1), "B": F(2)}):
            with self.assertRaises(ValueError):
                objectives(states, weights)
        with self.assertRaises(ValueError):
            objectives(dict(states, B=replace(states["B"], gamma_u=F(0))))
        with self.assertRaises(ValueError):
            objectives({})

    def test_work_required(self):
        result = search(CHOICES, (self.full,), lambda *_: None, scenarios, F(1))
        self.assertIsNone(result.winner)
        self.assertFalse(result.assessments)

    def test_fixed_law_is_distinct_from_adversarial_state(self):
        def common(plan):
            return {
                z: chain(plan, [p, p], F(0), 0)
                for z, p in (("low", 0.25), ("high", 0.75))
            }

        args = ((("A",), ("A",)), (self.full,), utility, common, F(1, 3))
        self.assertIsNone(search(*args).winner)
        result = search(*args, weights={"low": F(1, 2), "high": F(1, 2)})
        self.assertEqual(result.winner.upper, F(5, 16))
        self.assertEqual(result.winner.state_order, ("low", "high"))
        self.assertEqual(result.winner.law, (F(1, 2), F(1, 2)))

    def test_missing_state_cannot_improve_candidate(self):
        def incomplete(plan):
            states = scenarios(plan)
            if plan.models[1] == "B":
                del states["B"]
            return states

        with self.assertRaises(ValueError):
            search(CHOICES, (self.full,), utility, incomplete, F(1))
