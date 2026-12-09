"""Measure the three cost curves of the RBCO pipeline.

Writes CSV with provenance lines outside git and prints a Markdown table.
Every number is measured on this machine in this run. With ``--repeats``
greater than one, each point is measured several times and the report shows
the mean, the sample standard deviation, and the min/median/max, because a
single timing cannot support a claim about noise.
"""

from __future__ import annotations

import argparse
import platform
import sys
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY / "src"))

from rbco.benchmarks.scaling import (  # noqa: E402
    exact_rows,
    monte_carlo_rows,
    search_rows,
    summarise_repeats,
    write_csv,
    write_repeat_csv,
)
from rbco.experiments import git_commit  # noqa: E402


def markdown_table(rows: list[dict[str, object]]) -> str:
    lines = [
        "| Sweep | Coordinates | Horizon | Parameter | Seconds | Peak MiB | Result |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]

    for row in rows:
        lines.append(
            "| {sweep} | {coordinates} | {horizon} | {parameter} | "
            "{seconds:.3f} | {peak:.2f} | {result} |".format(
                sweep=row["sweep"],
                coordinates=row["coordinates"],
                horizon=row["horizon"],
                parameter=row["parameter"],
                seconds=float(row["seconds"]),
                peak=float(row["peak_bytes"]) / (1024 * 1024),
                result=row["result"],
            )
        )

    return "\n".join(lines)


def variance_table(rows: list[dict[str, object]]) -> str:
    lines = [
        (
            "| Sweep | Coordinates | Parameter | Reps | Mean s | Stdev s | "
            "Min s | Median s | Max s | Peak MiB |"
        ),
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for row in rows:
        lines.append(
            "| {sweep} | {coordinates} | {parameter} | {repetitions} | "
            "{mean:.4f} | {stdev:.4f} | {minimum:.4f} | {median:.4f} | "
            "{maximum:.4f} | {peak:.2f} |".format(
                sweep=row["sweep"],
                coordinates=row["coordinates"],
                parameter=row["parameter"],
                repetitions=row["repetitions"],
                mean=float(row["seconds_mean"]),
                stdev=float(row["seconds_stdev"]),
                minimum=float(row["seconds_min"]),
                median=float(row["seconds_median"]),
                maximum=float(row["seconds_max"]),
                peak=float(row["peak_bytes"]) / (1024 * 1024),
            )
        )

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default="experiments/results/scaling/scaling.csv",
        help="CSV output path",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="smaller sweeps, for a smoke run",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=1,
        help="measure every point this many times and report the spread",
    )
    arguments = parser.parse_args(argv)

    if arguments.repeats < 1:
        print("ERROR repeats must be at least one.", file=sys.stderr)
        return 2

    exact_sizes = [4, 6, 8] if arguments.quick else [4, 6, 8, 10, 12]
    search_sizes = [2, 3] if arguments.quick else [3, 4, 5]
    trial_counts = [1_000, 10_000] if arguments.quick else [
        1_000,
        10_000,
        100_000,
        1_000_000,
    ]

    def collect() -> list[dict[str, object]]:
        return (
            exact_rows(exact_sizes)
            + search_rows(
                search_sizes,
                tolerance=Fraction(1, 64),
                max_nodes=1_024,
            )
            + monte_carlo_rows(trial_counts)
        )

    provenance = (
        f"commit {git_commit()}",
        f"python {sys.version.split()[0]}",
        f"platform {platform.platform()}",
        f"recorded_at {datetime.now(timezone.utc).isoformat()}",
        "peak_bytes is tracemalloc's peak, not process RSS",
    )

    if arguments.repeats == 1:
        rows = collect()
        destination = write_csv(rows, arguments.out, provenance)
        print(markdown_table(rows))
        print()
        print(f"INFO wrote {destination}")
        return 0

    runs = [collect() for _ in range(arguments.repeats)]
    summaries = summarise_repeats(runs)
    destination = write_repeat_csv(
        summaries,
        arguments.out,
        provenance + (f"repeats {arguments.repeats}",),
    )
    print(variance_table(summaries))
    print()
    print(f"INFO wrote {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
