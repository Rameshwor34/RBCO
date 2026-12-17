"""Budget-aware relative-accuracy solver and its independent audit."""
from dataclasses import replace
from fractions import Fraction
import itertools
import unittest

from rbco.risk import build_robust_risk_polynomial, maximize_robust_risk
from rbco_studio import certify, robust_audit, robust_bnb
from rbco_studio.engine import select_grants
from rbco_studio.templates import PRESETS


def problem(preset, horizon, radius=.5, gamma=2):
    cfg = PRESETS[preset]
    seq, sch, prot, unc, ini, _ = certify.build_problem(cfg, select_grants(cfg), horizon, radius, gamma)
    return build_robust_risk_polynomial(seq, sch, prot, unc, ini)


class Solver(unittest.TestCase):
    def test_certifies_within_relative_tolerance_and_audits_pass(self):
        for preset, horizon in ((0, 3), (2, 3), (2, 4)):
            poly = problem(preset, horizon)
            cert = robust_bnb.maximize(poly.deviation_coefficients, len(poly.coordinates), poly.gamma_u)
            self.assertEqual(cert.status, 'relative_optimal')
            self.assertLessEqual(cert.upper - cert.lower, cert.relative_tolerance * cert.upper)
            self.assertTrue(all(ok for _, ok, _ in robust_audit.audit(poly, cert)))

    def test_interval_is_consistent_with_frozen_engine_and_grid_search(self):
        poly = problem(2, 3)
        n = len(poly.coordinates)
        cert = robust_bnb.maximize(poly.deviation_coefficients, n, poly.gamma_u)
        frozen = maximize_robust_risk(poly, Fraction(1, 1000), max_coordinates=n)
        self.assertLessEqual(cert.lower, frozen.upper_bound)
        self.assertLessEqual(frozen.lower_bound, cert.upper)
        grid = [Fraction(k, 8) for k in range(9)]
        for d in itertools.product(grid, repeat=n):
            if sum(d) <= poly.gamma_u:
                self.assertLessEqual(poly.evaluate_deviations(dict(zip(poly.coordinates, d))), cert.upper)

    def test_audit_rejects_tampered_certificates(self):
        poly = problem(0, 3)
        cert = robust_bnb.maximize(poly.deviation_coefficients, len(poly.coordinates), poly.gamma_u)
        leaves = list(cert.leaves)
        k = next(i for i, leaf in enumerate(leaves) if leaf.upper is not None)
        leaves[k] = replace(leaves[k], upper=leaves[k].upper / 2)
        verdicts = dict((name, ok) for name, ok, _ in robust_audit.audit(poly, replace(cert, leaves=tuple(leaves))))
        self.assertFalse(verdicts['leaf bounds'])
        verdicts = dict((name, ok) for name, ok, _ in robust_audit.audit(poly, replace(cert, leaves=tuple(leaves[1:]))))
        self.assertFalse(verdicts['partition'])
        verdicts = dict((name, ok) for name, ok, _ in robust_audit.audit(poly, replace(cert, lower=cert.lower * 2)))
        self.assertFalse(verdicts['witness'])


if __name__ == '__main__':
    unittest.main()
