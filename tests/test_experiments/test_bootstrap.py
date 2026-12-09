"""Bootstrap interval: seeded, bounded, and wider where it should be.

The fixtures use synthetic samples whose behaviour is known: a symmetric
one, a strongly skewed one with two hundred values, and two samples of the
same distribution with different sizes. The last pair shows that the width
falls as the sample grows, which is the property a confidence interval has
to have to be useful at all.
"""

from __future__ import annotations

import random
import unittest

from rbco.experiments import BootstrapInterval, bootstrap_interval


def skewed_sample(size: int, seed: int = 7) -> list[float]:
    """A right-skewed sample of means bounded near a ceiling of one."""

    generator = random.Random(seed)

    return [generator.betavariate(2.0, 6.0) for _ in range(size)]


class TestBootstrapInterval(unittest.TestCase):

    def test_the_same_seed_gives_the_same_interval(self):
        sample = skewed_sample(40)

        first = bootstrap_interval(sample, seed=11)
        second = bootstrap_interval(sample, seed=11)

        self.assertEqual(first, second)
        self.assertEqual(first.as_dict(), second.as_dict())

    def test_a_different_seed_moves_the_bounds(self):
        sample = skewed_sample(40)

        first = bootstrap_interval(sample, seed=1)
        second = bootstrap_interval(sample, seed=2)

        self.assertNotEqual((first.lower, first.upper), (second.lower, second.upper))

    def test_the_interval_contains_the_mean_on_a_skewed_sample(self):
        interval = bootstrap_interval(skewed_sample(200), seed=3)

        self.assertLess(interval.lower, interval.mean)
        self.assertGreater(interval.upper, interval.mean)
        self.assertGreater(interval.upper - interval.lower, 0.0)

    def test_the_interval_lies_inside_the_observed_range(self):
        sample = skewed_sample(60)
        interval = bootstrap_interval(sample, seed=5)

        self.assertGreaterEqual(interval.lower, min(sample))
        self.assertLessEqual(interval.upper, max(sample))

    def test_the_width_falls_as_the_sample_grows(self):
        small = bootstrap_interval(skewed_sample(20), seed=9)
        large = bootstrap_interval(skewed_sample(320), seed=9)

        self.assertLess(large.width, small.width / 2.0)

    def test_a_constant_sample_has_zero_width(self):
        interval = bootstrap_interval([0.5] * 10, seed=0)

        self.assertEqual(interval.width, 0.0)
        self.assertEqual(interval.mean, 0.5)

    def test_a_higher_confidence_gives_a_wider_interval(self):
        sample = skewed_sample(80)

        narrow = bootstrap_interval(sample, confidence=0.9, seed=4)
        wide = bootstrap_interval(sample, confidence=0.99, seed=4)

        self.assertGreater(wide.width, narrow.width)

    def test_the_count_and_provenance_are_reported(self):
        interval = bootstrap_interval(
            skewed_sample(25),
            confidence=0.9,
            resamples=500,
            seed=13,
        )

        self.assertEqual(interval.count, 25)
        self.assertEqual(interval.resamples, 500)
        self.assertEqual(interval.confidence, 0.9)
        self.assertEqual(interval.seed, 13)

    def test_rejections(self):
        sample = skewed_sample(5)

        with self.assertRaises(ValueError):
            bootstrap_interval([], )

        with self.assertRaises(ValueError):
            bootstrap_interval([0.1])

        with self.assertRaises(ValueError):
            bootstrap_interval(sample, confidence=1.0)

        with self.assertRaises(ValueError):
            bootstrap_interval(sample, confidence=0.0)

        with self.assertRaises(ValueError):
            bootstrap_interval(sample, resamples=0)

        with self.assertRaises(TypeError):
            bootstrap_interval(sample, resamples=True)

        with self.assertRaises(TypeError):
            bootstrap_interval(sample, seed=False)

    def test_the_interval_object_rejects_inconsistent_values(self):
        with self.assertRaises(ValueError):
            BootstrapInterval(1, 0.5, 0.0, 1.0, 0.95, 10, 0)

        with self.assertRaises(ValueError):
            BootstrapInterval(5, 0.5, 0.6, 0.4, 0.95, 10, 0)

        with self.assertRaises(ValueError):
            BootstrapInterval(5, 0.5, 0.4, 0.6, 0.95, 0, 0)


if __name__ == "__main__":
    unittest.main()
