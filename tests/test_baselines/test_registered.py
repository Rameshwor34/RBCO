"""The registered comparison follows the six-baseline brief order."""

from __future__ import annotations

import unittest

from rbco.baselines import (
    REGISTERED_METHOD_ORDER,
    compare_registered_baselines,
)
from rbco.risk.robust_certificate import verify_robust_risk_certificate
from tests.test_baselines.test_comparison import problem


class TestRegisteredComparison(unittest.TestCase):
    def test_returns_every_brief_method_and_verifiable_risk_evidence(self):
        comparison = compare_registered_baselines(
            problem(),
            sample_seed=47,
            sample_count=12,
        )
        self.assertEqual(
            tuple(result.name for result in comparison.results),
            REGISTERED_METHOD_ORDER,
        )
        self.assertEqual(comparison.by_name("sample-average-cvar").selection_seed, 47)
        self.assertIsNotNone(comparison.by_name("static-robust").selection_score)
        for result in comparison.results:
            with self.subTest(method=result.name):
                verify_robust_risk_certificate(result.polynomial, result.certificate)


if __name__ == "__main__":
    unittest.main()
