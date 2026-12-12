"""Statistics over stored experiment rows.

The runner stores one row per (cell, method). A single seed tells you
nothing about whether one method is better than another, so this module
turns a stored CSV into three numbers per method: a mean, a confidence
interval for that mean, and a paired effect size against a named control.

Everything is computed from the rows that are on disk, in this run. The
metric is a rational stored as ``numerator/denominator``, so it is parsed
exactly and only converted to float at the point where the arithmetic is
reported.

The exploratory summary defaults to the normal approximation
``mean +/- z * sd / sqrt(n)``. Run reports and paper assets can request the
seeded percentile bootstrap instead; its settings are recorded and its
nominal confidence level is not presented as a finite-sample guarantee. The
module reports Cohen's paired ``d_z`` and a rank-biserial effect for the
asymptotic signed-rank tests.
"""

from __future__ import annotations

import math
import random
import statistics
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from typing import Callable, Iterable, Mapping, Sequence

from rbco.experiments.runner import read_results

METRICS = ("nominal_risk", "lower_bound", "upper_bound")
INTERVAL_METHODS = (
    "normal_approximation",
    "student_t",
    "percentile_bootstrap",
    "studentized_bootstrap",
)
_BOOTSTRAP_INTERVAL_METHODS = ("percentile_bootstrap", "studentized_bootstrap")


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


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the regularized incomplete beta function."""

    max_iterations = 200
    epsilon = 3.0e-12
    fpmin = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iterations + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < epsilon:
            break
    return h


def _regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_beta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(log_beta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def _student_t_cdf(t_value: float, df: int) -> float:
    if t_value == 0.0:
        return 0.5
    x = df / (df + t_value * t_value)
    tail = 0.5 * _regularized_incomplete_beta(0.5 * df, 0.5, x)
    return 1.0 - tail if t_value > 0.0 else tail


def student_t_quantile(probability: float, df: int) -> float:
    """Return the Student's t quantile for a probability in (0, 1) and df >= 1."""

    if not 0.0 < probability < 1.0:
        raise ValueError("probability must lie strictly between 0 and 1.")
    if isinstance(df, bool) or not isinstance(df, int) or df < 1:
        raise ValueError("df must be a positive integer.")
    if probability == 0.5:
        return 0.0
    if probability < 0.5:
        return -student_t_quantile(1.0 - probability, df)

    low = 0.0
    high = 1.0
    while _student_t_cdf(high, df) < probability:
        high *= 2.0
    for _ in range(80):
        mid = 0.5 * (low + high)
        if _student_t_cdf(mid, df) < probability:
            low = mid
        else:
            high = mid
    return 0.5 * (low + high)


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
class StudentTInterval:
    """A mean with a Student's t confidence interval."""

    count: int
    df: int
    mean: float
    lower: float
    upper: float
    stdev: float
    t_critical: float

    def __post_init__(self) -> None:
        if self.count < 2:
            raise ValueError("count must be at least two.")
        if self.df != self.count - 1:
            raise ValueError("df must equal count - 1.")
        if self.lower > self.upper:
            raise ValueError("lower must not exceed upper.")
        if self.stdev < 0:
            raise ValueError("stdev must be non-negative.")


def student_t_interval(
    values: Iterable[float],
    confidence: float = 0.95,
) -> StudentTInterval:
    """Return the mean and Student's t confidence interval (df = n - 1)."""

    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1.")

    sample = [float(value) for value in values]
    if len(sample) < 2:
        raise ValueError("values must contain at least two numbers.")

    df = len(sample) - 1
    t_critical = student_t_quantile(0.5 + confidence / 2.0, df)
    mean = statistics.fmean(sample)
    stdev = statistics.stdev(sample)
    half_width = t_critical * stdev / math.sqrt(len(sample))
    return StudentTInterval(
        count=len(sample),
        df=df,
        mean=mean,
        lower=mean - half_width,
        upper=mean + half_width,
        stdev=stdev,
        t_critical=t_critical,
    )


@dataclass(frozen=True, slots=True)
class BootstrapInterval:
    """A mean with a seeded percentile bootstrap interval.

    Risk values are bounded in [0, 1] and can be skewed near a boundary, so
    this percentile interval uses the observed resampling distribution
    instead of a symmetric normal approximation. It is nominal: this
    implementation does not establish finite-sample coverage. The seed is
    stored so the calculation can be reproduced.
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
    choices = generator.choices
    inv_n = 1.0 / len(sample)
    means = [
        sum(choices(sample, k=len(sample))) * inv_n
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


def studentized_bootstrap_interval(
    values: Iterable[float],
    confidence: float = 0.95,
    resamples: int = 2000,
    seed: int = 0,
) -> BootstrapInterval:
    """Return the mean and a seeded studentized (bootstrap-t) interval.

    Pivot statistics ``t* = (mean* - mean) / se*`` adjust for skewness-induced
    mean/variance correlation on bounded outcomes. When ``se == 0`` (a
    constant sample), a degenerate zero-width interval at the mean is
    returned. Resamples with ``se* == 0`` (e.g., under extreme zero-inflation
    at small n) are skipped; if no non-degenerate resamples occur, the interval
    falls back to the Student's t interval bounds.
    """

    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1.")
    if isinstance(resamples, bool) or not isinstance(resamples, int):
        raise TypeError("resamples must be an integer and not Boolean.")
    _validate_seed(seed)
    if resamples < 1:
        raise ValueError("resamples must be positive.")

    sample = [float(value) for value in values]
    n = len(sample)
    if n < 2:
        raise ValueError("values must contain at least two numbers.")

    nominal_mean = statistics.fmean(sample)
    nominal_sd = statistics.stdev(sample)
    nominal_se = nominal_sd / math.sqrt(n)
    if nominal_se == 0.0:
        return BootstrapInterval(
            count=n,
            mean=nominal_mean,
            lower=nominal_mean,
            upper=nominal_mean,
            confidence=confidence,
            resamples=resamples,
            seed=seed,
        )

    generator = random.Random(seed)
    choices = generator.choices
    inv_n = 1.0 / n
    inv_n_minus_1 = 1.0 / (n - 1)
    pivots: list[float] = []
    for _ in range(resamples):
        draw = choices(sample, k=n)
        draw_mean = sum(draw) * inv_n
        sse = 0.0
        for value in draw:
            diff = value - draw_mean
            sse += diff * diff
        draw_se = math.sqrt(sse * inv_n_minus_1 * inv_n)
        if draw_se > 1e-15:
            pivots.append((draw_mean - nominal_mean) / draw_se)

    if not pivots:
        t_fallback = student_t_interval(sample, confidence=confidence)
        return BootstrapInterval(
            count=n,
            mean=nominal_mean,
            lower=t_fallback.lower,
            upper=t_fallback.upper,
            confidence=confidence,
            resamples=resamples,
            seed=seed,
        )

    pivots.sort()
    tail = (1.0 - confidence) / 2.0
    q_low = _percentile(pivots, tail)
    q_high = _percentile(pivots, 1.0 - tail)
    return BootstrapInterval(
        count=n,
        mean=nominal_mean,
        lower=nominal_mean - q_high * nominal_se,
        upper=nominal_mean - q_low * nominal_se,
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
    lower: float | None
    upper: float | None
    effect_size: float
    treatment_better: int
    treatment_worse: int
    tied: int
    interval_method: str = "normal_approximation"
    confidence: float = 0.95
    interval_resamples: int | None = None
    interval_seed: int | None = None
    interval_status: str = "computed"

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


@dataclass(frozen=True, slots=True)
class PairedNonparametricTest:
    """Asymptotic paired signed-rank comparison and its Holm adjustment."""

    method_a: str
    method_b: str
    metric: str
    paired_cells: int
    nonzero_pairs: int
    w_positive: float
    w_negative: float
    p_value: float
    holm_adjusted_p_value: float
    rank_biserial: float
    p_value_method: str
    status: str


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
    *,
    interval_method: str = "normal_approximation",
    resamples: int = 2000,
    seed: int = 0,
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
    interval_seed = seed
    lower, upper, interval_status = _interval_bounds(
        differences,
        confidence,
        interval_method,
        resamples,
        interval_seed,
    )
    stdev = summary.stdev
    effect_size = summary.mean / stdev if stdev > 0 else 0.0

    return PairedComparison(
        treatment=treatment,
        control=control,
        metric=metric,
        cells=len(differences),
        mean_difference=summary.mean,
        lower=lower,
        upper=upper,
        effect_size=effect_size,
        treatment_better=better,
        treatment_worse=worse,
        tied=tied,
        interval_method=interval_method,
        confidence=confidence,
        interval_resamples=resamples if interval_method in _BOOTSTRAP_INTERVAL_METHODS else None,
        interval_seed=interval_seed if interval_method in _BOOTSTRAP_INTERVAL_METHODS else None,
        interval_status=interval_status,
    )


def holm_adjust(p_values: Sequence[float]) -> tuple[float, ...]:
    """Return Holm step-down adjusted p-values in the input order.

    This is a deterministic adjustment of the supplied values. If the inputs
    are asymptotic p-value approximations, the adjusted outputs remain
    approximate; this helper does not establish an error-control theorem.
    """

    values = [float(value) for value in p_values]
    if any(not math.isfinite(value) or value < 0.0 or value > 1.0 for value in values):
        raise ValueError("p-values must be finite numbers in [0, 1].")
    if not values:
        return ()

    order = sorted(range(len(values)), key=lambda index: (values[index], index))
    adjusted = [0.0] * len(values)
    running_max = 0.0
    count = len(values)
    for rank, index in enumerate(order):
        candidate = min(1.0, (count - rank) * values[index])
        running_max = max(running_max, candidate)
        adjusted[index] = running_max
    return tuple(adjusted)


def _wilcoxon_signed_rank(
    differences: Sequence[Fraction],
) -> tuple[int, float, float, float, str]:
    """Compute tie-corrected, continuity-corrected asymptotic signed-rank p."""

    nonzero = [(index, abs(value)) for index, value in enumerate(differences) if value]
    if not nonzero:
        return 0, 0.0, 0.0, 1.0, "all_zero_differences"

    ordered = sorted(nonzero, key=lambda item: item[1])
    ranks: dict[int, float] = {}
    tie_sizes: list[int] = []
    start = 0
    next_rank = 1
    while start < len(ordered):
        stop = start + 1
        while stop < len(ordered) and ordered[stop][1] == ordered[start][1]:
            stop += 1
        tie_size = stop - start
        average_rank = (next_rank + next_rank + tie_size - 1) / 2.0
        tie_sizes.append(tie_size)
        for index, _ in ordered[start:stop]:
            ranks[index] = average_rank
        next_rank += tie_size
        start = stop

    positive = sum(ranks[index] for index, value in enumerate(differences) if value > 0)
    negative = sum(ranks[index] for index, value in enumerate(differences) if value < 0)
    total = positive + negative
    rank_biserial = (positive - negative) / total if total else 0.0

    n = len(nonzero)
    mean = n * (n + 1) / 4.0
    variance = n * (n + 1) * (2 * n + 1) / 24.0
    variance -= sum(size**3 - size for size in tie_sizes) / 48.0
    if variance <= 0.0:
        return n, positive, negative, 1.0, "degenerate_asymptotic_variance"

    distance = max(0.0, abs(positive - mean) - 0.5)
    z_score = distance / math.sqrt(variance)
    p_value = min(1.0, math.erfc(z_score / math.sqrt(2.0)))
    return n, positive, negative, p_value, "asymptotic_normal_tie_corrected"


def paired_nonparametric_tests(
    rows: Sequence[Mapping[str, str]],
    metric: str = "upper_bound",
) -> tuple[PairedNonparametricTest, ...]:
    """Test all available unordered method pairs for one metric.

    Each pair uses matched ``cell_fingerprint`` rows and differences
    ``method_b - method_a``; positive differences favor ``method_a`` because
    lower risk is better. P-values use a tie-corrected normal approximation
    to the Wilcoxon signed-rank statistic, with zero differences discarded.
    Holm adjustment is applied across the returned tests for this metric.
    Tests are emitted as approximations, not exact finite-sample results.
    """

    if metric not in METRICS:
        raise ValueError(f"metric must be one of {METRICS!r}; got {metric!r}.")

    methods: list[str] = []
    by_cell: dict[str, dict[str, Mapping[str, str]]] = {}
    for row in rows:
        method = row["method"]
        if method not in methods:
            methods.append(method)
        cell = by_cell.setdefault(row["cell_fingerprint"], {})
        if method in cell:
            raise ValueError(
                f"Cell {row['cell_fingerprint']!r} has duplicate rows for {method!r}."
            )
        cell[method] = row

    pending: list[dict[str, object]] = []
    for method_a, method_b in combinations(methods, 2):
        differences = [
            _metric_value(pair[method_b], metric) - _metric_value(pair[method_a], metric)
            for pair in by_cell.values()
            if method_a in pair and method_b in pair
        ]
        if not differences:
            continue

        nonzero, w_positive, w_negative, p_value, status = _wilcoxon_signed_rank(differences)
        pending.append(
            {
                "method_a": method_a,
                "method_b": method_b,
                "paired_cells": len(differences),
                "nonzero_pairs": nonzero,
                "w_positive": w_positive,
                "w_negative": w_negative,
                "p_value": p_value,
                "rank_biserial": (
                    (w_positive - w_negative) / (w_positive + w_negative)
                    if w_positive + w_negative
                    else 0.0
                ),
                "status": status,
            }
        )

    adjusted = holm_adjust([float(item["p_value"]) for item in pending])
    return tuple(
        PairedNonparametricTest(
            method_a=str(item["method_a"]),
            method_b=str(item["method_b"]),
            metric=metric,
            paired_cells=int(item["paired_cells"]),
            nonzero_pairs=int(item["nonzero_pairs"]),
            w_positive=float(item["w_positive"]),
            w_negative=float(item["w_negative"]),
            p_value=float(item["p_value"]),
            holm_adjusted_p_value=adjusted[index],
            rank_biserial=float(item["rank_biserial"]),
            p_value_method=(
                "degenerate_all_zero" if item["status"] == "all_zero_differences"
                else "asymptotic_normal_tie_corrected"
            ),
            status=str(item["status"]),
        )
        for index, item in enumerate(pending)
    )
def summarize_methods(
    rows: Sequence[Mapping[str, str]],
    metric: str = "upper_bound",
    confidence: float = 0.95,
    *,
    interval_method: str = "normal_approximation",
    resamples: int = 2000,
    seed: int = 0,
) -> tuple[dict[str, object], ...]:
    """Return one mean-and-interval row per method, in stored order.

    ``percentile_bootstrap`` records the supplied seed and resample count.
    With fewer than two observations it reports no interval instead of
    presenting a zero-width interval as if the sample supported one.
    """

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
        sample = grouped[method]
        summary = mean_and_interval(sample, confidence)
        interval_seed = seed
        lower, upper, interval_status = _interval_bounds(
            sample,
            confidence,
            interval_method,
            resamples,
            interval_seed,
        )

        summaries.append(
            {
                "method": method,
                "metric": metric,
                "cells": summary.count,
                "mean": summary.mean,
                "lower": lower,
                "upper": upper,
                "stdev": summary.stdev,
                "z": summary.z if interval_method == "normal_approximation" else None,
                "interval_method": interval_method,
                "confidence": confidence,
                "interval_resamples": resamples if interval_method in _BOOTSTRAP_INTERVAL_METHODS else None,
                "interval_seed": interval_seed if interval_method in _BOOTSTRAP_INTERVAL_METHODS else None,
                "interval_status": interval_status,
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
    interval_method: str = "percentile_bootstrap",
    resamples: int = 2000,
    seed: int = 0,
) -> dict[str, object]:
    """Read stored results and return disclosed nominal interval summaries.

    Percentile-bootstrap intervals are descriptive estimates; this function
    does not establish finite-sample coverage. The paired interval resamples
    matched cell differences together.
    """

    rows = read_results(results_path)

    return {
        "metric": metric,
        "confidence": confidence,
        "methods": summarize_methods(
            rows,
            metric,
            confidence,
            interval_method=interval_method,
            resamples=resamples,
            seed=seed,
        ),
        "paired": paired_comparison(
            rows,
            treatment,
            control,
            metric,
            confidence,
            interval_method=interval_method,
            resamples=resamples,
            seed=seed,
        ),
        "interval_method": interval_method,
        "interval_resamples": resamples if interval_method in _BOOTSTRAP_INTERVAL_METHODS else None,
        "interval_seed": seed if interval_method in _BOOTSTRAP_INTERVAL_METHODS else None,
    }


def _validate_seed(seed: int) -> None:
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer and not Boolean.")


def _interval_bounds(
    values: Sequence[float],
    confidence: float,
    interval_method: str,
    resamples: int,
    seed: int,
) -> tuple[float | None, float | None, str]:
    _validate_seed(seed)

    if interval_method not in INTERVAL_METHODS:
        raise ValueError(
            f"interval_method must be one of {INTERVAL_METHODS!r}; "
            f"got {interval_method!r}."
        )

    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must lie strictly between 0 and 1.")

    if isinstance(resamples, bool) or not isinstance(resamples, int):
        raise TypeError("resamples must be an integer and not Boolean.")

    if resamples < 1:
        raise ValueError("resamples must be positive.")

    if interval_method == "normal_approximation":
        summary = mean_and_interval(values, confidence)
        return summary.lower, summary.upper, "computed"

    if len(values) < 2:
        return None, None, "insufficient_sample"

    if interval_method == "student_t":
        interval = student_t_interval(values, confidence=confidence)
        return interval.lower, interval.upper, "computed"

    if interval_method == "studentized_bootstrap":
        interval = studentized_bootstrap_interval(
            values,
            confidence=confidence,
            resamples=resamples,
            seed=seed,
        )
        return interval.lower, interval.upper, "computed"

    interval = bootstrap_interval(
        values,
        confidence=confidence,
        resamples=resamples,
        seed=seed,
    )
    return interval.lower, interval.upper, "computed"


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
