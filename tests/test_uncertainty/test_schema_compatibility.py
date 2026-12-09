"""Cross-writer compatibility for the v1 uncertainty schema.

RBCO-092 pins what a schema version promises but the round-trip tests do
not: a well-formed ``rbco.uncertainty.budgeted.v1`` payload written by a
different writer must decode to the same set. Different writers choose key
order, whitespace, coordinate order, and equivalent rational pairs.
"""

from fractions import Fraction
import json
import unittest

from rbco.uncertainty.serialization import (
    SCHEMA_VERSION,
    canonical_sha256,
    from_canonical_json,
    to_canonical_json,
)
from rbco.uncertainty.types import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)


FIRST = EdgeTimeCoordinate("café-edge", 0)
SECOND = EdgeTimeCoordinate("plain-edge", 1)


def original() -> BudgetedProbabilityUncertaintySet:
    return BudgetedProbabilityUncertaintySet(
        {FIRST: 0.25, SECOND: 0.25},
        {FIRST: 0.75, SECOND: 0.75},
        Fraction(1),
    )


def payload() -> dict:
    """A v1 payload in a deliberately non-canonical writer style."""

    return {
        "upper_probabilities": [
            {"denominator": 8, "numerator": 6},
            {"numerator": 12, "denominator": 16},
        ],
        "nominal_probabilities": [
            {"denominator": 4, "numerator": 1},
            {"numerator": 2, "denominator": 8},
        ],
        "coordinates": [
            {"time_index": 0, "edge_id": "café-edge"},
            {"edge_id": "plain-edge", "time_index": 1},
        ],
        "gamma_u": {"denominator": 4, "numerator": 4},
        "schema": SCHEMA_VERSION,
    }


class TestV1Compatibility(unittest.TestCase):
    def assert_same_set(self, decoded, expected) -> None:
        self.assertEqual(decoded.coordinates, expected.coordinates)
        for coordinate in expected.coordinates:
            with self.subTest(coordinate=coordinate):
                self.assertEqual(
                    decoded.nominal_probabilities[coordinate],
                    expected.nominal_probabilities[coordinate],
                )
                self.assertEqual(
                    decoded.upper_probabilities[coordinate],
                    expected.upper_probabilities[coordinate],
                )
        self.assertEqual(decoded.exact_gamma_u, expected.exact_gamma_u)

    def test_a_foreign_payload_with_whitespace_and_unreduced_pairs_decodes(self):
        text = json.dumps(payload(), indent=2, ensure_ascii=True)
        expected = original()

        self.assertNotEqual(text, to_canonical_json(expected))

        decoded = from_canonical_json(text)

        self.assert_same_set(decoded, expected)

    def test_a_foreign_payload_re_encodes_to_the_same_bytes_and_digest(self):
        expected = original()
        decoded = from_canonical_json(json.dumps(payload()))

        self.assertEqual(
            to_canonical_json(decoded),
            to_canonical_json(expected),
        )
        self.assertEqual(
            canonical_sha256(decoded),
            canonical_sha256(expected),
        )

    def test_coordinate_lists_may_arrive_in_another_order(self):
        reordered = payload()
        reordered["coordinates"].reverse()
        reordered["nominal_probabilities"].reverse()
        reordered["upper_probabilities"].reverse()

        decoded = from_canonical_json(json.dumps(reordered))

        self.assert_same_set(decoded, original())
        self.assertEqual(
            canonical_sha256(decoded),
            canonical_sha256(original()),
        )

    def test_surrounding_whitespace_is_not_part_of_the_schema(self):
        canonical = to_canonical_json(original())

        for text in (
            canonical + "\n",
            "\n  " + canonical + "  \n",
            canonical.replace(",", ", "),
            canonical.replace(":", ": "),
        ):
            with self.subTest(text=text[-12:]):
                decoded = from_canonical_json(text)
                self.assert_same_set(decoded, original())
                self.assertEqual(
                    canonical_sha256(decoded),
                    canonical_sha256(original()),
                )

    def test_an_unknown_schema_is_still_rejected_when_formatted_differently(self):
        bad = payload()
        bad["schema"] = "rbco.uncertainty.budgeted.v2"

        with self.assertRaisesRegex(ValueError, "Unsupported uncertainty schema"):
            from_canonical_json(json.dumps(bad, indent=4))


if __name__ == "__main__":
    unittest.main()
