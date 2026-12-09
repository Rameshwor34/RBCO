"""The installed command line: ``rbco``.

Four commands, each a thin layer over a module that already has tests:

- ``info``    report the version, the commit and the numeric backend;
- ``run``     run a resumable experiment grid and print where it wrote;
- ``replay``  recompute one stored cell and compare it to the stored row;
- ``validate``check the schema and the values of a stored results file.

The command does no arithmetic of its own. It parses arguments, calls the
library, prints one line per fact, and exits with a status that a script can
test:

- 0 success;
- 2 usage error or a rejected grid;
- 3 a stored row disagrees with a recomputation;
- 4 a stored results file is malformed.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from fractions import Fraction
from pathlib import Path
from typing import Sequence

from rbco import __version__
from rbco.experiments import GridConfig, execute, git_commit

PROGRAM = "rbco"


def _info(arguments: argparse.Namespace) -> int:
    backend = "missing"

    try:
        import numpy
    except ImportError:  # pragma: no cover - numpy is a declared dependency
        numpy_version = None
    else:
        numpy_version = numpy.__version__
        backend = f"numpy {numpy_version}"

    report = {
        "package_version": __version__,
        "commit": git_commit(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "numeric_backend": backend,
        "runtime_dependencies": ["numpy"] if numpy_version else [],
    }

    if arguments.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0

    for key in (
        "package_version",
        "commit",
        "python",
        "platform",
        "numeric_backend",
    ):
        print(f"{key.replace('_', ' ').capitalize():20} {report[key]}")

    return 0


def _fraction(text: str) -> Fraction:
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError) as error:
        raise argparse.ArgumentTypeError(
            f"Not a fraction: {text!r}."
        ) from error


def _run(arguments: argparse.Namespace) -> int:
    families = tuple(
        name.strip() for name in arguments.families.split(",") if name.strip()
    )
    seeds = tuple(
        int(value) for value in arguments.seeds.split(",") if value.strip()
    )

    if not families:
        print("ERROR at least one family is required.", file=sys.stderr)
        return 2

    try:
        config = GridConfig(
            families=families,
            seeds=seeds,
            absolute_tolerance=arguments.tolerance,
        )
        summary = execute(config, arguments.out)
    except (TypeError, ValueError, OSError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    print(
        f"cells total={summary.cells_total} "
        f"run={summary.cells_run} skipped={summary.cells_skipped} "
        f"rows={summary.rows_written}"
    )
    print(f"manifest {summary.manifest_path}")
    print(f"results {summary.results_path}")
    print(f"commit {summary.manifest['commit']}")
    return 0


def _replay(arguments: argparse.Namespace) -> int:
    from rbco.experiments import replay_cell

    try:
        report = replay_cell(arguments.run, arguments.cell)
    except (FileNotFoundError, ValueError, TypeError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    checked = len(report.methods)

    if report.matches:
        print(
            f"cell {report.fingerprint} family={report.family} "
            f"seed={report.seed} methods={checked} matches"
        )
        return 0

    print(
        f"cell {report.fingerprint} family={report.family} "
        f"seed={report.seed} methods={checked} "
        f"mismatches={len(report.mismatches)}"
    )

    for mismatch in report.mismatches:
        print(
            f"MISMATCH method={mismatch.method} field={mismatch.field} "
            f"stored={mismatch.stored} recomputed={mismatch.recomputed}"
        )

    return 3


def _validate(arguments: argparse.Namespace) -> int:
    from rbco.experiments import (
        MANIFEST_NAME,
        RESULTS_NAME,
        validate_manifest,
        validate_results,
    )

    directory = Path(arguments.run)

    try:
        manifest_report = validate_manifest(directory / MANIFEST_NAME)
        results_report = validate_results(directory / RESULTS_NAME)
    except FileNotFoundError as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    issues = manifest_report.issues + results_report.issues

    if not issues:
        print(f"rows {results_report.rows} valid")
        print(f"manifest cells {manifest_report.rows} valid")
        return 0

    print(f"rows {results_report.rows} issues={len(issues)}")

    for issue in issues:
        print(f"ISSUE {issue}")

    return 4


COMMANDS = ("info", "run", "replay", "validate")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROGRAM,
        description=(
            "Risk-bounded capability reallocation: evaluate, replay and "
            "validate certified runs."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{PROGRAM} {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="command")

    info = subparsers.add_parser(
        "info",
        help="print version, commit and numeric backend",
    )
    info.add_argument(
        "--json",
        action="store_true",
        help="print the same facts as JSON",
    )
    info.set_defaults(handler=_info)

    run = subparsers.add_parser(
        "run",
        help="run a resumable experiment grid",
    )
    run.add_argument(
        "--families",
        default="chain",
        help="comma-separated scenario families (default: chain)",
    )
    run.add_argument(
        "--seeds",
        default="0",
        help="comma-separated integer seeds (default: 0)",
    )
    run.add_argument(
        "--tolerance",
        type=_fraction,
        default=Fraction(1, 64),
        help="certified gap tolerance as a fraction (default: 1/64)",
    )
    run.add_argument(
        "--out",
        default="experiments/results/cli",
        help="output directory for manifest.json and results.csv",
    )
    run.set_defaults(handler=_run)

    replay = subparsers.add_parser(
        "replay",
        help="recompute a stored cell and compare it to the stored rows",
    )
    replay.add_argument(
        "--run",
        required=True,
        help="run directory holding manifest.json and results.csv",
    )
    replay.add_argument(
        "--cell",
        default=None,
        help="cell fingerprint (default: the first cell)",
    )
    replay.set_defaults(handler=_replay)

    validate = subparsers.add_parser(
        "validate",
        help="check the schema and values of a stored results file",
    )
    validate.add_argument(
        "--run",
        required=True,
        help="run directory holding results.csv",
    )
    validate.set_defaults(handler=_validate)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)

    if not hasattr(arguments, "handler"):
        parser.print_help()
        return 2

    return arguments.handler(arguments)


if __name__ == "__main__":  # pragma: no cover - module entry
    raise SystemExit(main())
