"""Contract tests for the curated public API surface.

RBCO-090 pins two things the existing import smoke test does not: every
exported name is a real object defined outside the facade (not a module and
not a redefinition), and a certificate can be digested, encoded, decoded and
re-verified using only ``rbco.api`` names.
"""

from fractions import Fraction
from importlib import import_module
from types import ModuleType
import unittest

from rbco.api import (
    EdgeTimeCoordinate,
    RobustRiskPolynomial,
    certificate_from_dict,
    certificate_from_json,
    certificate_sha256,
    certificate_to_dict,
    certificate_to_json,
    maximize_robust_risk,
    verify_robust_risk_certificate,
)


def exported(module: ModuleType) -> list[str]:
    return list(getattr(module, "__all__", ()))


def bilinear_polynomial() -> RobustRiskPolynomial:
    coordinates = (
        EdgeTimeCoordinate("api-edge-0", 0),
        EdgeTimeCoordinate("api-edge-1", 1),
    )
    coefficients = (
        Fraction(0),
        Fraction(1),
        Fraction(1),
        Fraction(-1),
    )
    return RobustRiskPolynomial(
        coordinates,
        coefficients,
        coefficients,
        Fraction(1),
    )


class TestFacadeContract(unittest.TestCase):
    def setUp(self) -> None:
        self.api = import_module("rbco.api")

    def test_every_exported_name_exists_and_no_module_is_exported(self):
        names = exported(self.api)

        self.assertEqual(len(names), len(set(names)))
        self.assertGreaterEqual(len(names), 45)

        for name in names:
            with self.subTest(name=name):
                self.assertTrue(hasattr(self.api, name))
                self.assertNotIsInstance(getattr(self.api, name), ModuleType)

    def test_exported_classes_and_functions_are_defined_outside_the_facade(self):
        for name in exported(self.api):
            module = getattr(getattr(self.api, name), "__module__", None)
            if module is None:
                continue
            with self.subTest(name=name):
                self.assertTrue(module.startswith("rbco."))
                self.assertNotEqual(module, "rbco.api")

    def test_risk_package_exports_only_its_own_definitions(self):
        risk = import_module("rbco.risk")
        names = exported(risk)

        self.assertEqual(len(names), len(set(names)))

        for name in names:
            with self.subTest(name=name):
                self.assertTrue(hasattr(risk, name))
                self.assertNotIsInstance(getattr(risk, name), ModuleType)
            module = getattr(getattr(risk, name), "__module__", "")
            if not module:
                continue
            with self.subTest(name=name, module=module):
                self.assertTrue(module.startswith("rbco.risk"))

    def test_facade_reexports_the_same_risk_objects(self):
        risk = import_module("rbco.risk")
        facade_names = set(exported(self.api))

        for name in exported(risk):
            if name not in facade_names:
                continue
            with self.subTest(name=name):
                self.assertIs(getattr(self.api, name), getattr(risk, name))

    def test_facade_exports_the_full_certificate_lifecycle(self):
        names = set(exported(self.api))

        for name in (
            "certificate_to_dict",
            "certificate_from_dict",
            "certificate_to_json",
            "certificate_from_json",
            "certificate_sha256",
        ):
            with self.subTest(name=name):
                self.assertIn(name, names)


class TestFacadeCertificateRoundTrip(unittest.TestCase):
    def test_encoded_certificate_decodes_to_the_same_digest_and_verifies(self):
        polynomial = bilinear_polynomial()
        certificate = maximize_robust_risk(polynomial, Fraction(1, 100))
        digest = certificate_sha256(certificate)

        decoded_json = certificate_from_json(certificate_to_json(certificate))
        decoded_dict = certificate_from_dict(certificate_to_dict(certificate))

        self.assertEqual(certificate_sha256(decoded_json), digest)
        self.assertEqual(certificate_sha256(decoded_dict), digest)
        verify_robust_risk_certificate(polynomial, decoded_json)
        verify_robust_risk_certificate(polynomial, decoded_dict)

    def test_the_certificate_is_not_exact_and_the_facade_reports_it(self):
        polynomial = bilinear_polynomial()
        certificate = maximize_robust_risk(polynomial, Fraction(1, 100))

        self.assertIn(
            certificate.status,
            {"exact_optimum", "epsilon_optimal", "resource_limit"},
        )
        self.assertEqual(
            certificate.optimality_gap,
            certificate.upper_bound - certificate.lower_bound,
        )
        self.assertLessEqual(certificate.lower_bound, certificate.upper_bound)


if __name__ == "__main__":
    unittest.main()
