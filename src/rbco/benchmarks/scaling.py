"""Measurements for the scaling report.

Three sweeps, each measuring one part of the pipeline on generated
scenarios:

- ``exact``: the fixed-tensor exact evaluator against the coordinate count,
  which is the 2**N enumeration cost;
- ``search``: the certified branch and bound against the coordinate count,
  which is the exponential search cost the certificate has to pay for;
- ``monte_carlo``: the batched estimator against the trial count at a fixed
  graph, which is the linear sampling cost.

Every row is measured here and now. Nothing in the report is estimated,
interpolated, or copied from another machine. The peak allocation is
``tracemalloc``'s Python and numpy allocation peak, not process RSS.
"""

from __future__ import annotations

import csv
import statistics
import time
import tracemalloc
from pathlib import Path
from dataclasses import dataclass
from fractions import Fraction
from typing import Callable, Iterable, TypeVar

from rbco.risk.exact import evaluate_fixed_tensor_risk_exact
from rbco.risk.robust_objective import build_robust_risk_polynomial
from rbco.risk.robust_optimizer import maximize_robust_risk
from rbco.risk.vectorized import estimate_risk_vectorized
from rbco.scenarios.generators import (
    Scenario,
    chain_scenario,
    fanout_scenario,
)

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class Measurement:
    """One wall-clock and peak-allocation observation."""

    seconds: float
    peak_bytes: int

    def __post_init__(self) -> None:
        if self.seconds < 0:
            raise ValueError("seconds must be non-negative.")

        if self.peak_bytes < 0:
            raise ValueError("peak_bytes must be non-negative.")


def timed(function: Callable[[], T]) -> tuple[Measurement, T]:
    """Run ``function`` once and return its measurement and its result."""

    if not callable(function):
        raise TypeError("function must be callable.")

    tracemalloc.start()

    try:
        started = time.perf_counter()
        result = function()
        elapsed = time.perf_counter() - started
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    return Measurement(seconds=elapsed, peak_bytes=peak), result


def _scenario(coordinates: int) -> Scenario:
    # A chain of length L has exactly L coordinates over L transitions, so
    # the sweep parameter is both the coordinate count and the horizon.
    return chain_scenario(length=coordinates, seed=0)


def exact_rows(sizes: Iterable[int]) -> list[dict[str, object]]:
    """Measure the exact evaluator on a chain of each requested length."""

    rows = []

    for size in sizes:
        if isinstance(size, bool) or not isinstance(size, int) or size < 2:
            raise ValueError("Every size must be an integer of at least 2.")

        scenario = _scenario(size)
        tensor = dict(scenario.uncertainty.nominal_probabilities)

        measurement, risk = timed(
            lambda: evaluate_fixed_tensor_risk_exact(
                scenario.graph,
                scenario.schedule,
                scenario.protected_node_ids,
                tensor,
                scenario.initial_compromised_node_ids,
            )
        )

        rows.append(
            {
                "sweep": "exact",
                "coordinates": size,
                "horizon": scenario.horizon,
                "parameter": size,
                "seconds": measurement.seconds,
                "peak_bytes": measurement.peak_bytes,
                "result": (
                    f"{float(risk):.6f} "
                    f"({risk.numerator}/{risk.denominator})"
                ),
            }
        )

    return rows


def search_rows(
    sizes: Iterable[int],
    *,
    tolerance: Fraction = Fraction(1, 64),
    max_nodes: int = 1_024,
) -> list[dict[str, object]]:
    """Measure polynomial construction and certified search per length."""

    rows = []

    for size in sizes:
        if isinstance(size, bool) or not isinstance(size, int) or size < 2:
            raise ValueError("Every size must be an integer of at least 2.")

        scenario = _scenario(size)

        (build_measurement, polynomial) = timed(
            lambda: build_robust_risk_polynomial(
                scenario.graph,
                scenario.schedule,
                scenario.protected_node_ids,
                scenario.uncertainty,
                scenario.initial_compromised_node_ids,
            )
        )

        def run_search():
            return maximize_robust_risk(
                polynomial,
                tolerance,
                max_nodes=max_nodes,
                max_coordinates=size,
            )

        search_measurement, certificate = timed(run_search)

        rows.append(
            {
                "sweep": "search",
                "coordinates": size,
                "horizon": scenario.horizon,
                "parameter": size,
                "seconds": build_measurement.seconds
                + search_measurement.seconds,
                "peak_bytes": max(
                    build_measurement.peak_bytes,
                    search_measurement.peak_bytes,
                ),
                "result": (
                    f"{certificate.status} "
                    f"gb={float(certificate.lower_bound):.6f} "
                    f"gu={float(certificate.upper_bound):.6f} "
                    f"nodes={certificate.explored_boxes}"
                ),
            }
        )

    return rows


def monte_carlo_rows(
    trial_counts: Iterable[int],
    *,
    coordinates: int = 6,
    batch_size: int = 65_536,
) -> list[dict[str, object]]:
    """Measure the batched estimator on one fixed fanout graph.

    The fanout family is used instead of the chain because a chain needs
    every attempt to succeed and its risk is therefore tiny at these
    probabilities: a zero event count would measure the seed, not the
    estimator. The fanout graph has the same number of coordinates and a
    risk around one in ten, which gives the trial count something to
    resolve.
    """

    scenario = fanout_scenario(width=coordinates // 2, seed=0)
    rows = []

    for trials in trial_counts:
        if (
            isinstance(trials, bool)
            or not isinstance(trials, int)
            or trials < 1
        ):
            raise ValueError("Every trial count must be a positive integer.")

        measurement, estimate = timed(
            lambda: estimate_risk_vectorized(
                scenario.graph,
                scenario.schedule,
                scenario.protected_node_ids,
                scenario.initial_compromised_node_ids,
                trials=trials,
                seed=0,
                batch_size=batch_size,
            )
        )

        rows.append(
            {
                "sweep": "monte_carlo",
                "coordinates": len(scenario.uncertainty.coordinates),
                "horizon": scenario.horizon,
                "parameter": trials,
                "seconds": measurement.seconds,
                "peak_bytes": measurement.peak_bytes,
                "result": (
                    f"events={estimate.events} "
                    f"radius={estimate.hoeffding_radius:.6f}"
                ),
            }
        )

    return rows


COLUMNS = (
    "sweep",
    "coordinates",
    "horizon",
    "parameter",
    "seconds",
    "peak_bytes",
    "result",
)


def write_csv(
    rows: Iterable[dict[str, object]],
    path: str | Path,
    provenance: Iterable[str] = (),
) -> Path:
    """Write the rows as CSV with ``#`` provenance lines above the header."""

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    with destination.open("w", encoding="utf-8", newline="") as handle:
        for line in provenance:
            handle.write(f"# {line}\n")

        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()

        for row in rows:
            writer.writerow(
                {
                    column: (
                        f"{row[column]:.6f}"
                        if column == "seconds"
                        else row[column]
                    )
                    for column in COLUMNS
                }
            )

    return destination


def summarise_repeats(
    runs: Iterable[Iterable[dict[str, object]]],
) -> list[dict[str, object]]:
    """Repeat each measurement and report its spread.

    One timing is not evidence: the noise of a shared laptop is on the same
    order as some of the differences a reader might want to see. ``runs``
    holds one row list per repetition, and each output row reports the
    count, mean, sample standard deviation, minimum, median and maximum
    seconds for one (sweep, parameter) point, plus the largest peak.

    Every repetition must cover the same points, in any order; a missing or
    extra point is an error rather than a silently shorter sample.
    """

    grouped: dict[tuple[object, object, object], dict[str, object]] = {}
    order: list[tuple[object, object, object]] = []
    repetitions = 0

    for rows in runs:
        repetitions += 1
        seen: set[tuple[object, object, object]] = set()

        for row in rows:
            key = (
                row["sweep"],
                row["coordinates"],
                row["parameter"],
            )

            if key in seen:
                raise ValueError(
                    f"Duplicate measurement point in one repetition: {key!r}."
                )

            seen.add(key)

            if key not in grouped:
                grouped[key] = {
                    "sweep": row["sweep"],
                    "coordinates": row["coordinates"],
                    "horizon": row["horizon"],
                    "parameter": row["parameter"],
                    "seconds": [],
                    "peak_bytes": 0,
                    "result": row["result"],
                }
                order.append(key)

            entry = grouped[key]
            entry["seconds"].append(float(row["seconds"]))
            entry["peak_bytes"] = max(
                int(entry["peak_bytes"]),
                int(row["peak_bytes"]),
            )

    if repetitions == 0 or not order:
        raise ValueError("At least one repetition with rows is required.")

    for key, entry in grouped.items():
        samples = entry["seconds"]

        if len(samples) != repetitions:
            raise ValueError(
                "Every repetition must cover the same points; "
                f"{key!r} appeared {len(samples)} times in "
                f"{repetitions} repetitions."
            )

    summaries = []

    for key in order:
        entry = grouped[key]
        samples = sorted(entry["seconds"])
        mean = statistics.fmean(samples)
        stdev = statistics.stdev(samples) if len(samples) > 1 else 0.0
        middle = len(samples) // 2

        if len(samples) % 2:
            median = samples[middle]
        else:
            median = (samples[middle - 1] + samples[middle]) / 2

        summaries.append(
            {
                "sweep": entry["sweep"],
                "coordinates": entry["coordinates"],
                "horizon": entry["horizon"],
                "parameter": entry["parameter"],
                "repetitions": repetitions,
                "seconds_mean": mean,
                "seconds_stdev": stdev,
                "seconds_min": samples[0],
                "seconds_median": median,
                "seconds_max": samples[-1],
                "peak_bytes": entry["peak_bytes"],
                "result": entry["result"],
            }
        )

    return summaries


REPEAT_COLUMNS = (
    "sweep",
    "coordinates",
    "horizon",
    "parameter",
    "repetitions",
    "seconds_mean",
    "seconds_stdev",
    "seconds_min",
    "seconds_median",
    "seconds_max",
    "peak_bytes",
    "result",
)


def write_repeat_csv(
    rows: Iterable[dict[str, object]],
    path: str | Path,
    provenance: Iterable[str] = (),
) -> Path:
    """Write the repeated-measurement summary as CSV."""

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    with destination.open("w", encoding="utf-8", newline="") as handle:
        for line in provenance:
            handle.write(f"# {line}\n")

        writer = csv.DictWriter(handle, fieldnames=REPEAT_COLUMNS)
        writer.writeheader()

        for row in rows:
            writer.writerow(
                {
                    column: (
                        f"{row[column]:.6f}"
                        if column.startswith("seconds")
                        else row[column]
                    )
                    for column in REPEAT_COLUMNS
                }
            )

    return destination


def seconds_per_trial(row: dict[str, object]) -> float:
    """Return nanoseconds per trial for a Monte Carlo row."""

    trials = row.get("parameter")

    if row.get("sweep") != "monte_carlo" or not isinstance(trials, int):
        raise ValueError("Only a Monte Carlo row has a per-trial cost.")

    return float(row["seconds"]) * 1e9 / trials
