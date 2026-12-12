"""Empirical coverage study for RBCO statistical confidence intervals.

Evaluates finite-sample coverage, mean interval width, and tail miss rates of
``normal_approximation``, ``student_t``, ``percentile_bootstrap``,
``studentized_bootstrap``, and distribution-free ``hoeffding_bounded``
intervals across bounded, skewed, bimodal, and zero-inflated distributions.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import random
import statistics
from typing import Callable

from rbco.experiments.statistics import (
    bootstrap_interval,
    mean_and_interval,
    normal_quantile,
    student_t_interval,
    student_t_quantile,
    studentized_bootstrap_interval,
)

COVERAGE_METHODS = (
    "normal_approximation",
    "student_t",
    "percentile_bootstrap",
    "studentized_bootstrap",
    "hoeffding_bounded",
)


@dataclass(frozen=True, slots=True)
class CoverageDistribution:
    """One bounded synthetic distribution with known population mean and span."""

    name: str
    description: str
    true_mean: float
    value_span: float
    sampler: Callable[[random.Random, int], list[float]]


@dataclass(frozen=True, slots=True)
class CoverageCellResult:
    """Empirical coverage metrics for one (distribution, n, method) cell."""

    distribution: str
    sample_size: int
    method: str
    trials: int
    confidence: float
    resamples: int
    empirical_coverage: float
    left_miss_rate: float
    right_miss_rate: float
    mean_width: float

    def as_dict(self) -> dict[str, object]:
        return {
            "distribution": self.distribution,
            "sample_size": self.sample_size,
            "method": self.method,
            "trials": self.trials,
            "confidence": self.confidence,
            "resamples": self.resamples,
            "empirical_coverage": self.empirical_coverage,
            "left_miss_rate": self.left_miss_rate,
            "right_miss_rate": self.right_miss_rate,
            "mean_width": self.mean_width,
        }


def default_coverage_distributions() -> tuple[CoverageDistribution, ...]:
    """Return bounded distributions modeling RBCO risks and paired diffs."""

    return (
        CoverageDistribution(
            name="symmetric_beta_2_2",
            description="Beta(2, 2) on [0, 1] (mean 0.5)",
            true_mean=0.5,
            value_span=1.0,
            sampler=lambda rng, n: [rng.betavariate(2.0, 2.0) for _ in range(n)],
        ),
        CoverageDistribution(
            name="skewed_beta_0.5_5",
            description="Beta(0.5, 5.0) on [0, 1] (low-risk right-skewed)",
            true_mean=0.5 / 5.5,
            value_span=1.0,
            sampler=lambda rng, n: [rng.betavariate(0.5, 5.0) for _ in range(n)],
        ),
        CoverageDistribution(
            name="bimodal_beta_0.3_0.3",
            description="Beta(0.3, 0.3) on [0, 1] (boundary-concentrated)",
            true_mean=0.5,
            value_span=1.0,
            sampler=lambda rng, n: [rng.betavariate(0.3, 0.3) for _ in range(n)],
        ),
        CoverageDistribution(
            name="zero_inflated_70pct",
            description="0.7 * delta_0 + 0.3 * Beta(2, 5) on [0, 1] (tied pairs)",
            true_mean=0.3 * (2.0 / 7.0),
            value_span=1.0,
            sampler=lambda rng, n: [
                0.0 if rng.random() < 0.7 else rng.betavariate(2.0, 5.0)
                for _ in range(n)
            ],
        ),
        CoverageDistribution(
            name="paired_diff_skewed",
            description="0.6 * Beta(1.5, 4.0) - 0.1 on [-0.1, 0.5] (skewed diff)",
            true_mean=0.6 * (1.5 / 5.5) - 0.1,
            value_span=0.6,
            sampler=lambda rng, n: [
                0.6 * rng.betavariate(1.5, 4.0) - 0.1 for _ in range(n)
            ],
        ),
    )


def hoeffding_bounded_interval(
    values: list[float],
    value_span: float,
    confidence: float = 0.95,
) -> tuple[float, float]:
    """Return distribution-free Hoeffding CI for a bounded mean."""

    if len(values) < 1:
        raise ValueError("values must contain at least one number.")
    if value_span <= 0.0:
        raise ValueError("value_span must be positive.")
    alpha = 1.0 - confidence
    half_width = value_span * math.sqrt(math.log(2.0 / alpha) / (2.0 * len(values)))
    mean = statistics.fmean(values)
    return mean - half_width, mean + half_width


def _compute_interval(
    sample: list[float],
    method: str,
    value_span: float,
    confidence: float,
    resamples: int,
    seed: int,
) -> tuple[float, float]:
    if method == "normal_approximation":
        summary = mean_and_interval(sample, confidence=confidence)
        return summary.lower, summary.upper
    if method == "student_t":
        interval = student_t_interval(sample, confidence=confidence)
        return interval.lower, interval.upper
    if method == "percentile_bootstrap":
        interval = bootstrap_interval(
            sample,
            confidence=confidence,
            resamples=resamples,
            seed=seed,
        )
        return interval.lower, interval.upper
    if method == "studentized_bootstrap":
        interval = studentized_bootstrap_interval(
            sample,
            confidence=confidence,
            resamples=resamples,
            seed=seed,
        )
        return interval.lower, interval.upper
    if method == "hoeffding_bounded":
        return hoeffding_bounded_interval(
            sample,
            value_span=value_span,
            confidence=confidence,
        )
    raise ValueError(f"Unknown coverage method: {method!r}.")


def _evaluate_numpy(
    samples: list[list[float]],
    dist: CoverageDistribution,
    n: int,
    method: str,
    trials: int,
    confidence: float,
    resamples: int,
    seed: int,
) -> CoverageCellResult | None:
    try:
        import numpy as np
    except ImportError:
        return None

    arr = np.asarray(samples, dtype=np.float64)
    means = arr.mean(axis=1)
    sds = arr.std(axis=1, ddof=1)
    se = sds / math.sqrt(n)
    tail = (1.0 - confidence) / 2.0

    if method == "normal_approximation":
        z = normal_quantile(0.5 + confidence / 2.0)
        lowers = means - z * se
        uppers = means + z * se
    elif method == "student_t":
        tc = student_t_quantile(0.5 + confidence / 2.0, n - 1)
        lowers = means - tc * se
        uppers = means + tc * se
    elif method == "hoeffding_bounded":
        hw = dist.value_span * math.sqrt(math.log(2.0 / (1.0 - confidence)) / (2.0 * n))
        lowers = means - hw
        uppers = means + hw
    elif method in ("percentile_bootstrap", "studentized_bootstrap"):
        np_rng = np.random.default_rng(seed)
        idx = np_rng.integers(0, n, size=(trials, resamples, n))
        bsamp = arr[np.arange(trials)[:, None, None], idx]
        bmeans = bsamp.mean(axis=2)
        if method == "percentile_bootstrap":
            lowers = np.quantile(bmeans, tail, axis=1)
            uppers = np.quantile(bmeans, 1.0 - tail, axis=1)
        else:
            bse = bsamp.std(axis=2, ddof=1) / math.sqrt(n)
            tc = student_t_quantile(0.5 + confidence / 2.0, n - 1)
            lowers = np.empty(trials, dtype=np.float64)
            uppers = np.empty(trials, dtype=np.float64)
            for row_idx in range(trials):
                if se[row_idx] == 0.0:
                    lowers[row_idx] = means[row_idx]
                    uppers[row_idx] = means[row_idx]
                    continue
                valid = bse[row_idx] > 1e-15
                if not np.any(valid):
                    lowers[row_idx] = means[row_idx] - tc * se[row_idx]
                    uppers[row_idx] = means[row_idx] + tc * se[row_idx]
                else:
                    pivots = (bmeans[row_idx, valid] - means[row_idx]) / bse[row_idx, valid]
                    q_lo, q_hi = np.quantile(pivots, [tail, 1.0 - tail])
                    lowers[row_idx] = means[row_idx] - q_hi * se[row_idx]
                    uppers[row_idx] = means[row_idx] - q_lo * se[row_idx]
    else:
        raise ValueError(f"Unknown coverage method: {method!r}.")

    left_miss = int(np.sum(dist.true_mean < lowers))
    right_miss = int(np.sum(dist.true_mean > uppers))
    covered = trials - left_miss - right_miss
    mean_width = float(np.mean(uppers - lowers))
    return CoverageCellResult(
        distribution=dist.name,
        sample_size=n,
        method=method,
        trials=trials,
        confidence=confidence,
        resamples=resamples,
        empirical_coverage=covered / trials,
        left_miss_rate=left_miss / trials,
        right_miss_rate=right_miss / trials,
        mean_width=mean_width,
    )


def run_coverage_study(
    *,
    sample_sizes: tuple[int, ...] = (10, 20, 30, 50),
    trials: int = 500,
    resamples: int = 400,
    confidence: float = 0.95,
    seed: int = 0,
    distributions: tuple[CoverageDistribution, ...] | None = None,
    methods: tuple[str, ...] = COVERAGE_METHODS,
    backend: str = "auto",
) -> tuple[CoverageCellResult, ...]:
    """Measure empirical coverage across distributions, n, and CI methods."""

    if trials < 1:
        raise ValueError("trials must be positive.")
    if resamples < 1:
        raise ValueError("resamples must be positive.")
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1.")
    if backend not in ("auto", "python", "numpy"):
        raise ValueError("backend must be 'auto', 'python', or 'numpy'.")

    selected_distributions = (
        default_coverage_distributions()
        if distributions is None
        else distributions
    )
    results: list[CoverageCellResult] = []
    rng = random.Random(seed)

    for dist_idx, dist in enumerate(selected_distributions):
        for n in sample_sizes:
            if n < 2:
                raise ValueError("All sample sizes must be at least 2.")
            samples = [dist.sampler(rng, n) for _ in range(trials)]
            for method_idx, method in enumerate(methods):
                cell_seed = (
                    seed * 1_000_003
                    + dist_idx * 100_003
                    + n * 1009
                    + method_idx * 31
                )
                if backend in ("auto", "numpy"):
                    np_result = _evaluate_numpy(
                        samples,
                        dist,
                        n,
                        method,
                        trials,
                        confidence,
                        resamples,
                        cell_seed,
                    )
                    if np_result is not None:
                        results.append(np_result)
                        continue
                    if backend == "numpy":
                        raise RuntimeError("numpy backend requested but numpy is not installed.")

                covered = 0
                left_miss = 0
                right_miss = 0
                width_sum = 0.0
                for trial_idx, sample in enumerate(samples):
                    boot_seed = cell_seed + trial_idx * 17
                    lo, hi = _compute_interval(
                        sample,
                        method,
                        dist.value_span,
                        confidence,
                        resamples,
                        boot_seed,
                    )
                    width_sum += hi - lo
                    if dist.true_mean < lo:
                        left_miss += 1
                    elif dist.true_mean > hi:
                        right_miss += 1
                    else:
                        covered += 1

                results.append(
                    CoverageCellResult(
                        distribution=dist.name,
                        sample_size=n,
                        method=method,
                        trials=trials,
                        confidence=confidence,
                        resamples=resamples,
                        empirical_coverage=covered / trials,
                        left_miss_rate=left_miss / trials,
                        right_miss_rate=right_miss / trials,
                        mean_width=width_sum / trials,
                    )
                )

    return tuple(results)
