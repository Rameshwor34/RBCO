"""Statistics over stored experiment rows.

The runner stores one row per (cell, method). A single seed tells you
nothing about whether one method is better than another, so this module
turns a stored CSV into three numbers per method: a mean, a confidence
interval for that mean, and a paired effect size against a named control.

Everything is computed from the rows that are on disk, in this run. The
metric is a rational stored as ``numerator/denominator``, so it is parsed
exactly and only converted to float at the point where the arithmetic is
reported.

The interval is the normal approximation ``mean +/- z * sd / sqrt(n)``,
with ``z`` from the inverse normal CDF. It is an approximation for more
than about thirty samples and a crude one below that; the row count is
always reported next to it so a reader can judge. The paired effect size
is Cohen's ``d_z``, the mean of the per-cell differences divided by their
sample standard deviation.
"""

from __future__ import annotations

import math
import random
import statistics
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Iterable, Mapping, Sequence

from rbco.experiments.runner import read_results

METRICS = ("nominal_risk", "lower_bound", "upper_bound")


def normal_quantile(probability: float) -> float:
    """Return the standard normal quantile for a probability in (0, 1).

    Uses the Acklam rational approximation, whose relative error is below
    1.2e-9 across the open interval, which is far more precision than a
    reported interval needs.
    """

    if not 0.0 < probability < 1.0:
        raise ValueError("probability must lie strictly between 0 and 1.")

    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )

    low = 0.02425
    high = 1.0 - low

    if probability < low:
        q = math.sqrt(-2.0 * math.log(probability))
        return (
            ((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q
            + c[5]
        ) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)

    if probability > high:
        q = math.sqrt(-2.0 * math.log(1.0 - probability))
        return -(
            ((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q
            + c[5]
        ) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)

    q = probability - 0.5
    r = q * q
    return (
        (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r
         + a[5]) * q
    ) / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r
         + 1.0)


def parse_fraction(text: str) -> Fraction:
    """Parse a ``numerator/denominator`` cell into an exact Fraction."""

    if not isinstance(text, str):
        raise TypeError("A stored metric must be a string.")

    parts = text.split("/")

    if len(parts) != 2:
        raise ValueError(f"Not a rational pair: {text!r}.")

    try:
        numerator = int(parts[0])
        denominator = int(parts[1])
    except ValueError as exc:
        raise ValueError(f"Not a rational pair: {text!r}.") from exc

    if denominator <= 0:
        raise ValueError(f"Denominator must be positive: {text!r}.")

    return Fraction(numerator, denominator)


@dataclass(frozen=True, slots=True)
class Summary:
    """A mean with a normal-approximation interval."""

    count: int
    mean: float
    lower: float
    upper: float
    stdev: float
    z: float

    def __post_init__(self) -> None:
        if self.count < 1:
            raise ValueError("count must be positive.")

        if self.lower > self.upper:
            raise ValueError("lower must not exceed upper.")

        if self.stdev < 0:
            raise ValueError("stdev must be non-negative.")


def mean_and_interval(
    values: Iterable[float],
    confidence: float = 0.95,
) -> Summary:
    """Return the mean and its normal-approximation confidence interval."""

    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1.")

    sample = [float(value) for value in values]

    if not sample:
        raise ValueError("values must contain at least one number.")

    z = normal_quantile(0.5 + confidence / 2.0)
    mean = statistics.fmean(sample)
    stdev = statistics.stdev(sample) if len(sample) > 1 else 0.0
    half_width = z * stdev / math.sqrt(len(sample))

    return Summary(
        count=len(sample),
        mean=mean,
        lower=mean - half_width,
        upper=mean + half_width,
        stdev=stdev,
        z=z,
    )


@dataclass(frozen=True, slots=True)
class BootstrapInterval:
    """A mean with a seeded percentile bootstrap interval.

    The normal-approximation interval assumes a roughly symmetric sampling
    distribution. Risk values are bounded in [0, 1] and sit near a boundary
    often enough that the assumption is worth checking against a method
    that does not make it. The seed is stored with the interval so the
    number can be reproduced exactly.
    """

    count: int
    mean: float
    lower: float
    upper: float
    confidence: float
    resamples: int
    seed: int

    def __post_init__(self) -> None:
        if self.count < 2:
            raise ValueError("count must be at least two.")

        if self.lower > self.upper:
            raise ValueError("lower must not exceed upper.")

        if self.resamples < 1:
            raise ValueError("resamples must be positive.")

    @property
    def width(self) -> float:
        return self.upper - self.lower

    def as_dict(self) -> dict[str, object]:
        return {
            "count": self.count,
            "mean": self.mean,
            "lower": self.lower,
            "upper": self.upper,
            "confidence": self.confidence,
            "resamples": self.resamples,
            "seed": self.seed,
        }


def _percentile(ordered: list[float], fraction: float) -> float:
    """Linear-interpolation percentile of an already sorted sample."""

    if not ordered:  # pragma: no cover - callers pass a nonempty list
        raise ValueError("ordered must not be empty.")

    position = fraction * (len(ordered) - 1)
    low = math.floor(position)
    high = math.ceil(position)

    if low == high:
        return ordered[low]

    weight = position - low

    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def bootstrap_interval(
    values: Iterable[float],
    confidence: float = 0.95,
    resamples: int = 2000,
    seed: int = 0,
) -> BootstrapInterval:
    """Return the mean and its percentile bootstrap interval.

    Resampling is with replacement, ``resamples`` times, with the mean of
    each resample recorded; the interval is the central percentile range of
    that bootstrap distribution. The generator is seeded, so the result is
    reproducible and not a source of noise in a stored run.
    """

    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1.")

    if isinstance(resamples, bool) or not isinstance(resamples, int):
        raise TypeError("resamples must be an integer and not Boolean.")

    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and not Boolean.")

    if resamples < 1:
        raise ValueError("resamples must be positive.")

    sample = [float(value) for value in values]

    if len(sample) < 2:
        raise ValueError("values must contain at least two numbers.")

    generator = random.Random(seed)
    means = [
        statistics.fmean(generator.choices(sample, k=len(sample)))
        for _ in range(resamples)
    ]
    means.sort()

    tail = (1.0 - confidence) / 2.0
    nominal_mean = statistics.fmean(sample)

    return BootstrapInterval(
        count=len(sample),
        mean=nominal_mean,
        lower=_percentile(means, tail),
        upper=_percentile(means, 1.0 - tail),
        confidence=confidence,
        resamples=resamples,
        seed=seed,
    )


@dataclass(frozen=True, slots=True)
class PairedComparison:
    """Per-cell differences between a treatment and a control method."""

    treatment: str
    control: str
    metric: str
    cells: int
    mean_difference: float
    lower: float
    upper: float
    effect_size: float
    treatment_better: int
    treatment_worse: int
    tied: int

    def __post_init__(self) -> None:
        if self.cells < 1:
            raise ValueError("cells must be positive.")

        if (
            self.treatment_better
            + self.treatment_worse
            + self.tied
            != self.cells
        ):
            raise ValueError("The win/loss/tie counts must sum to cells.")


def _metric_value(row: Mapping[str, str], metric: str) -> Fraction:
    if metric not in METRICS:
        raise ValueError(
            f"metric must be one of {METRICS!r}; got {metric!r}."
        )

    return parse_fraction(row[metric])


def paired_comparison(
    rows: Sequence[Mapping[str, str]],
    treatment: str,
    control: str,
    metric: str = "upper_bound",
    confidence: float = 0.95,
) -> PairedComparison:
    """Compare two methods cell by cell, pairing on the cell fingerprint.

    Lower is better for every stored metric, because all three are risks.
    A difference is ``control - treatment``, so a positive mean difference
    means the treatment has the smaller risk.
    """

    if metric not in METRICS:
        raise ValueError(
            f"metric must be one of {METRICS!r}; got {metric!r}."
        )

    by_cell: dict[str, dict[str, Mapping[str, str]]] = {}

    for row in rows:
        cell = by_cell.setdefault(row["cell_fingerprint"], {})
        method = row["method"]

        if method in cell:
            raise ValueError(
                "A cell holds more than one row for method "
                f"{method!r}; the comparison needs one row per method."
            )

        cell[method] = row

    differences: list[float] = []
    better = worse = tied = 0

    for cell, methods in by_cell.items():
        if treatment not in methods or control not in methods:
            continue

        treated = _metric_value(methods[treatment], metric)
        controlled = _metric_value(methods[control], metric)
        difference = controlled - treated
        differences.append(float(difference))

        if difference > 0:
            better += 1
        elif difference < 0:
            worse += 1
        else:
            tied += 1

    if not differences:
        raise ValueError(
            f"No cell contains both {treatment!r} and {control!r}."
        )

    summary = mean_and_interval(differences, confidence)
    stdev = summary.stdev
    effect_size = (
        summary.mean / stdev if stdev > 0 else 0.0
    )

    return PairedComparison(
        treatment=treatment,
        control=control,
        metric=metric,
        cells=len(differences),
        mean_difference=summary.mean,
        lower=summary.lower,
        upper=summary.upper,
        effect_size=effect_size,
        treatment_better=better,
        treatment_worse=worse,
        tied=tied,
    )


def summarize_methods(
    rows: Sequence[Mapping[str, str]],
    metric: str = "upper_bound",
    confidence: float = 0.95,
) -> tuple[dict[str, object], ...]:
    """Return one mean-and-interval row per method, in stored order."""

    grouped: dict[str, list[float]] = {}
    order: list[str] = []

    for row in rows:
        method = row["method"]

        if method not in grouped:
            grouped[method] = []
            order.append(method)

        grouped[method].append(float(_metric_value(row, metric)))

    summaries = []

    for method in order:
        summary = mean_and_interval(grouped[method], confidence)

        summaries.append(
            {
                "method": method,
                "metric": metric,
                "cells": summary.count,
                "mean": summary.mean,
                "lower": summary.lower,
                "upper": summary.upper,
                "stdev": summary.stdev,
                "z": summary.z,
            }
        )

    return tuple(summaries)


def summarize_run(
    results_path: str,
    *,
    treatment: str = "robust-certified",
    control: str = "static",
    metric: str = "upper_bound",
    confidence: float = 0.95,
) -> dict[str, object]:
    """Read a stored results file and return both summaries in one mapping."""

    rows = read_results(results_path)

    return {
        "metric": metric,
        "confidence": confidence,
        "methods": summarize_methods(rows, metric, confidence),
        "paired": paired_comparison(
            rows,
            treatment,
            control,
            metric,
            confidence,
        ),
    }


def effect_size_label(value: float) -> str:
    """Return the conventional small/medium/large label for |d|."""

    magnitude = abs(value)

    if magnitude < 0.2:
        return "negligible"

    if magnitude < 0.5:
        return "small"

    if magnitude < 0.8:
        return "medium"

    return "large"


METRIC_ACCESSORS: Mapping[str, Callable[[Mapping[str, str]], Fraction]] = {
    metric: (lambda row, name=metric: _metric_value(row, name))
    for metric in METRICS
}
