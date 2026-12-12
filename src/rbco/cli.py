"""The installed command line: ``rbco``.

Sixteen commands, each a thin layer over a module that already has tests:

- ``info``    report the version, the commit and the numeric backend;
- ``run``     run a resumable experiment grid and print where it wrote;
  ``--config`` loads a strict JSON grid and records its exact file digest;
  ``--attacker`` selects the initial foothold set and records it;
- ``replay``  recompute one stored cell and compare it to the stored row;
- ``validate``check the manifest and the rows of a stored run;
- ``validate-uncertainty`` report every defect in a canonical uncertainty file;
- ``compare`` align two or more stored runs by method side by side;
- ``verify``  replay every stored cell and report what reproduces;
- ``diagnose``print the temporal diagnostics of one scenario;
- ``certificate``check the encoding of a stored certificate file;
- ``trace``    print a verified controller event-log timeline;
- ``control``  run one receding-horizon controller trajectory and store it;
- ``serve``    serve stored runs and verified controller events;
- ``report``   write a Markdown report for one stored run;
- ``assets``   rebuild figures and tables from stored results;
- ``bundle``   create or verify a checksummed bundle for one stored run;
- ``baselines``list the brief's method labels and their implementation state.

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
from rbco.attackers import ATTACKER_MODES, DEFAULT_ATTACKER
from rbco.experiments import GridConfig, execute, git_commit

PROGRAM = "rbco"


def _info(arguments: argparse.Namespace) -> int:
    from rbco.dependencies import dependency_statuses

    backend = "missing"

    try:
        import numpy
    except ImportError:  # pragma: no cover - numpy is a declared dependency
        numpy_version = None
    else:
        numpy_version = numpy.__version__
        backend = f"numpy {numpy_version}"

    statuses = dependency_statuses()
    report = {
        "package_version": __version__,
        "commit": git_commit(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "numeric_backend": backend,
        "runtime_dependencies": [status.name for status in statuses],
        "dependencies": [status.as_dict() for status in statuses],
    }

    if arguments.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        for key in (
            "package_version",
            "commit",
            "python",
            "platform",
            "numeric_backend",
        ):
            print(f"{key.replace('_', ' ').capitalize():20} {report[key]}")

        for status in statuses:
            verdict = {True: "ok", False: "unsatisfied", None: "unknown"}[
                status.satisfied
            ]
            print(f"{'Dependency':20} {status.requirement} {verdict}")

    unsatisfied = [status for status in statuses if status.satisfied is False]

    for status in unsatisfied:
        print(
            f"ERROR {status.name} {status.installed} does not satisfy "
            f"{status.requirement}.",
            file=sys.stderr,
        )

    return 1 if unsatisfied else 0


def _fraction(text: str) -> Fraction:
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError) as error:
        raise argparse.ArgumentTypeError(
            f"Not a fraction: {text!r}."
        ) from error


def _run(arguments: argparse.Namespace) -> int:
    try:
        inline_options = (
            arguments.families,
            arguments.seeds,
            arguments.tolerance,
            arguments.attacker,
            arguments.attacker_size,
            arguments.attacker_seed,
        )
        config_file_sha256 = None
        if arguments.config is not None:
            if any(value is not None for value in inline_options):
                raise ValueError("--config cannot be combined with inline grid options")
            from rbco.experiments.config import load_grid_config

            config, config_file_sha256 = load_grid_config(arguments.config)
        else:
            family_names = (
                "chain" if arguments.families is None else arguments.families
            )
            seed_values = "0" if arguments.seeds is None else arguments.seeds
            families = tuple(
                name.strip()
                for name in family_names.split(",")
                if name.strip()
            )
            seeds = tuple(
                int(value)
                for value in seed_values.split(",")
                if value.strip()
            )
            config = GridConfig(
                families=families,
                seeds=seeds,
                absolute_tolerance=(
                    Fraction(1, 64)
                    if arguments.tolerance is None
                    else arguments.tolerance
                ),
                attacker=(
                    DEFAULT_ATTACKER
                    if arguments.attacker is None
                    else arguments.attacker
                ),
                attacker_size=(
                    1 if arguments.attacker_size is None else arguments.attacker_size
                ),
                attacker_seed=(
                    0 if arguments.attacker_seed is None else arguments.attacker_seed
                ),
            )
        summary = execute(
            config,
            arguments.out,
            config_file_sha256=config_file_sha256,
        )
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

    if config_file_sha256 is not None:
        print(f"config sha256 {config_file_sha256}")

    if config.attacker != DEFAULT_ATTACKER:
        print(
            f"attacker {config.attacker} "
            f"size={config.attacker_size} "
            f"seed={config.attacker_seed}"
        )

    for fingerprint, choice in sorted(summary.footholds.items()):
        print(
            f"foothold cell={fingerprint} strategy={choice['strategy']} "
            f"nodes={','.join(choice['node_ids'])} "
            f"risk={choice['risk'][0]}/{choice['risk'][1]} "
            f"candidates={choice['candidates_checked']}"
        )

    return 0


def _report(arguments: argparse.Namespace) -> int:
    from rbco.experiments.runner import RESULTS_NAME
    from rbco.figures.report import write_run_report

    run = Path(arguments.run)
    destination = Path(arguments.out) if arguments.out else run / "report.md"

    try:
        written = write_run_report(run / RESULTS_NAME, destination)
    except (FileNotFoundError, OSError, TypeError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    print(f"WROTE {written}")
    return 0


def _assets(arguments: argparse.Namespace) -> int:
    from rbco.figures.reproduction import build_assets

    try:
        report = build_assets(
            arguments.results,
            arguments.assets,
            arguments.scaling,
        )
    except (FileNotFoundError, OSError, TypeError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    print(f"INFO run {report['run']}")
    for path in report["assets"]:
        print(f"WROTE {path}")
    print(f"INFO scaling rows read {report['scaling_rows']}")
    return 0


def _bundle(arguments: argparse.Namespace) -> int:
    from rbco.figures.bundle import build_bundle, verify_bundle

    try:
        if arguments.verify:
            if arguments.out:
                print("ERROR --out cannot be used with --verify.", file=sys.stderr)
                return 2
            report = verify_bundle(arguments.verify, source_run=arguments.source_run)
            print(f"VERIFIED {report['files']} files in {report['path']}")
            if report["source_verified"]:
                print(f"SOURCE verified {arguments.source_run}")
            return 0

        if arguments.source_run:
            print("ERROR --source-run can only be used with --verify.", file=sys.stderr)
            return 2
        if not arguments.out:
            print("ERROR --out is required when creating a bundle.", file=sys.stderr)
            return 2

        report = build_bundle(arguments.run, arguments.out)
    except (FileNotFoundError, OSError, TypeError, ValueError, RuntimeError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    print(f"WROTE bundle {report['path']}")
    print(f"INFO source run {report['source_run']}")
    print(f"INFO verified {report['files']} files")
    if report["source_verified"]:
        print(f"SOURCE verified {report['source_run']}")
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


def _compare(arguments: argparse.Namespace) -> int:
    from rbco.command_center import ApiError, RunStore
    from rbco.command_center.api import compare_runs

    names = [name.strip() for name in arguments.runs.split(",") if name.strip()]

    if len(names) < 2:
        print("ERROR at least two run names are required.", file=sys.stderr)
        return 2

    try:
        payload = compare_runs(
            RunStore(Path(arguments.root)),
            names,
            only_common_cells=arguments.common_only,
        )
    except (FileNotFoundError, ApiError) as error:
        message = getattr(error, "message", None) or str(error)
        print(f"ERROR {message}", file=sys.stderr)
        return 2

    for summary in payload["runs"]:
        print(
            f"run {summary['run_id']} commit {summary['commit']} "
            f"cells {summary['cells']} rows {summary['rows']} "
            f"cells used {summary['cells_used']}"
        )

    print(f"common cells {payload['common_cells']}")
    print(
        "restricted to common cells "
        + ("yes" if payload["only_common_cells"] else "no")
    )

    run_ids = [summary["run_id"] for summary in payload["runs"]]
    width = max(
        [len("method")] + [len(name) for name in run_ids]
    )

    print("  ".join(["method".ljust(width)] + [name.ljust(width) for name in run_ids]))

    for entry in payload["methods"]:
        values = []

        for name in run_ids:
            mean = entry["mean_upper_bound"].get(name)
            values.append("-" if mean is None else f"{mean:.6f}")

        print(
            "  ".join([entry["method"].ljust(width)] + [value.ljust(width) for value in values])
        )

    return 0


def _verify(arguments: argparse.Namespace) -> int:
    from rbco.experiments import verify_run

    try:
        report = verify_run(arguments.run)
    except (FileNotFoundError, ValueError, TypeError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    print(
        f"run {report.directory} recorded commit {report.recorded_commit} "
        f"current commit {report.current_commit}"
    )

    total = len(report.cells)
    failed = report.mismatched_cells
    print(f"cells total={total} verified={total - len(failed)} mismatched={len(failed)}")

    for cell in failed:
        for mismatch in cell.mismatches:
            print(
                f"MISMATCH cell={cell.fingerprint} family={cell.family} "
                f"seed={cell.seed} method={mismatch.method} "
                f"field={mismatch.field} stored={mismatch.stored} "
                f"recomputed={mismatch.recomputed}"
            )

    return 0 if report.matches else 3


def _validate_uncertainty(arguments: argparse.Namespace) -> int:
    from rbco.uncertainty import validate_canonical_json

    path = Path(arguments.file)

    if not path.is_file():
        print(f"ERROR No uncertainty file at {path}.", file=sys.stderr)
        return 2

    report = validate_canonical_json(
        path.read_text(encoding="utf-8", errors="replace")
    )

    if report.ok:
        print(f"coordinates {report.coordinate_count} valid")
        return 0

    print(
        f"coordinates {report.coordinate_count} issues={len(report.issues)}"
    )

    for issue in report.issues:
        print(f"ISSUE {issue}")

    return 4


def _diagnose(arguments: argparse.Namespace) -> int:
    from rbco.graphs.diagnostics import summarize_temporal_graph
    from rbco.scenarios import build_scenario

    try:
        scenario = build_scenario(arguments.family, seed=arguments.seed)
    except (TypeError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    diagnostics = summarize_temporal_graph(scenario.graph)

    if arguments.json:
        print(
            json.dumps(
                {
                    "family": scenario.family,
                    "seed": scenario.seed,
                    "diagnostics": diagnostics.as_dict(),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return 0

    print(f"family {scenario.family} seed {scenario.seed}")
    print(
        f"horizon {diagnostics.horizon} snapshots {diagnostics.snapshot_count} "
        f"nodes {diagnostics.distinct_node_ids}"
    )
    print(
        f"coordinates {diagnostics.coordinate_count} "
        f"per transition {list(diagnostics.transition_propagation_counts)}"
    )
    print(
        "review flags "
        + ("present" if diagnostics.has_review_flags else "none")
    )

    for label, values in (
        ("ephemeral nodes", diagnostics.ephemeral_node_ids),
        ("absent from terminal", diagnostics.unobserved_in_terminal_ids),
        ("reused propagation ids", diagnostics.reused_propagation_ids),
    ):
        if values:
            print(f"{label} {list(values)}")

    if diagnostics.parallel_channel_groups:
        print(f"parallel channel groups {diagnostics.parallel_channel_groups}")

    return 0


def _certificate(arguments: argparse.Namespace) -> int:
    from rbco.risk import certificate_from_json, certificate_sha256

    path = Path(arguments.file)

    if not path.is_file():
        print(f"ERROR No certificate file at {path}.", file=sys.stderr)
        return 2

    text = path.read_text(encoding="utf-8", errors="replace")

    try:
        json.loads(text)
    except json.JSONDecodeError as error:
        print(f"ERROR not JSON: {error}", file=sys.stderr)
        return 2

    try:
        certificate = certificate_from_json(text)
    except (TypeError, ValueError) as error:
        print(f"INVALID encoding {error}")
        return 3

    print(
        f"certificate encoding valid status={certificate.status} "
        f"coordinates={len(certificate.coordinate_order)} "
        f"digest={certificate_sha256(certificate)}"
    )
    print(
        "note the encoding check does not verify the partition; "
        "that needs the polynomial"
    )
    return 0


def _trace(arguments: argparse.Namespace) -> int:
    from rbco.reallocation.events import read_event_log

    try:
        event_log = read_event_log(arguments.file)
    except (FileNotFoundError, OSError, TypeError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    header = event_log.header
    metadata = header["run_metadata"]
    label = metadata.get("family", "stored-run")
    seed = metadata.get("seed", header["seed"])
    print(
        f"trajectory family={label} seed={seed} "
        f"steps={len(event_log.events)} "
        f"evidence={header['trajectory_evidence_class']}"
    )

    for event in event_log.events:
        lower = event["risk_lower_bound"]
        upper = event["risk_upper_bound"]
        if upper is None:
            risk = "unavailable"
        else:
            risk = f"{Fraction(*lower)}..{Fraction(*upper)}"
        grants = ",".join(
            f"{owner}:{capability}"
            for owner, capability in event["grants"]
        ) or "none"
        added = ",".join(
            f"{owner}:{capability}"
            for owner, capability in event["grants_added"]
        ) or "none"
        revoked = ",".join(
            f"{owner}:{capability}"
            for owner, capability in event["grants_revoked"]
        ) or "none"
        violated = event["risk_budget_violated"]
        budget = "unverified" if violated is None else "violated" if violated else "met"
        print(
            f"step={event['step_index']} status={event['controller_status']} "
            f"grants=[{grants}] added=[{added}] revoked=[{revoked}] "
            f"risk={risk} risk_horizon={event['risk_bound_horizon']} "
            f"budget={budget} evidence={event['risk_evidence_class']}"
        )
    return 0


def _control(arguments: argparse.Namespace) -> int:
    from rbco.attackers import apply_attacker
    from rbco.experiments.runner import (
        TASK_MODEL_VERSION,
        config_sha256,
        git_commit,
        problem_for_scenario,
    )
    from rbco.reallocation import run_receding_horizon, write_event_log
    from rbco.scenarios import build_scenario

    try:
        scenario = build_scenario(arguments.family, seed=arguments.seed)
        scenario, choice = apply_attacker(
            scenario,
            arguments.attacker,
            arguments.attacker_size,
            seed=arguments.attacker_seed,
        )
        problem = problem_for_scenario(scenario)
        config = {
            "family": scenario.family,
            "seed": scenario.seed,
            "parameters": dict(scenario.parameters),
            "attacker": arguments.attacker,
            "attacker_size": arguments.attacker_size,
            "attacker_seed": arguments.attacker_seed,
            "risk_budget": str(arguments.risk_budget),
            "churn_penalty": str(arguments.churn_penalty),
            "simulation_seed": arguments.simulation_seed,
            "max_schedules": arguments.max_schedules,
        }
        result = run_receding_horizon(
            problem,
            risk_budget=arguments.risk_budget,
            seed=arguments.simulation_seed,
            churn_penalty=arguments.churn_penalty,
            max_schedules=arguments.max_schedules,
        )
        metadata = {
            **config,
            "config_sha256": config_sha256(config),
            "source_commit": git_commit(),
            "package_version": __version__,
            "task_model": TASK_MODEL_VERSION,
            "attacker_choice": None if choice is None else choice.as_dict(),
        }
        log = write_event_log(
            Path(arguments.out) / "events.jsonl",
            problem,
            result,
            metadata=metadata,
        )
    except (TypeError, ValueError, OSError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    print(f"WROTE {log.path}")
    print(
        f"steps={len(log.events)} "
        f"protected_event={'observed' if result.protected_event_observed else 'not_observed'} "
        f"evidence={result.evidence_class}"
    )
    print(f"commit {metadata['source_commit']}")
    print(f"config sha256 {metadata['config_sha256']}")
    return 0


def _serve(arguments: argparse.Namespace) -> int:
    from rbco.command_center import RunStore, serve

    try:
        store = RunStore(Path(arguments.results))
        server = serve(
            store,
            host=arguments.host,
            port=arguments.port,
            allow_remote=arguments.host == "0.0.0.0",
        )
    except (OSError, TypeError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2

    print(f"Serving Command Center at http://{arguments.host}:{arguments.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:  # pragma: no cover - interactive shutdown
        return 0
    finally:
        server.server_close()
    return 0


COMMANDS = (
    "info",
    "run",
    "replay",
    "validate",
    "validate-uncertainty",
    "compare",
    "verify",
    "diagnose",
    "certificate",
    "trace",
    "control",
    "serve",
    "baselines",
    "report",
    "assets",
    "bundle",
)


def build_parser() -> argparse.ArgumentParser:
    from rbco.scenarios.generators import SCENARIO_FAMILIES

    parser = argparse.ArgumentParser(
        prog=PROGRAM,
        description=(
            "Risk-bounded capability reallocation: evaluate, replay and "
            "validate certified runs, write reports and rebuild assets."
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
        "--config",
        default=None,
        help="JSON grid configuration file (exclusive with inline grid options)",
    )
    run.add_argument(
        "--families",
        default=None,
        help="comma-separated scenario families (default: chain)",
    )
    run.add_argument(
        "--seeds",
        default=None,
        help="comma-separated integer seeds (default: 0)",
    )
    run.add_argument(
        "--tolerance",
        type=_fraction,
        default=None,
        help="certified gap tolerance as a fraction (default: 1/64)",
    )
    run.add_argument(
        "--attacker",
        choices=ATTACKER_MODES,
        default=None,
        help=(
            "initial foothold strategy: none keeps the generator's set "
            f"(default: {DEFAULT_ATTACKER})"
        ),
    )
    run.add_argument(
        "--attacker-size",
        type=int,
        default=None,
        help="number of initial footholds (default: 1)",
    )
    run.add_argument(
        "--attacker-seed",
        type=int,
        default=None,
        help="seed for the random strategy (default: 0)",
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

    compare = subparsers.add_parser(
        "compare",
        help="align two or more stored runs by method",
    )
    compare.add_argument(
        "--root",
        default="experiments/results",
        help="directory that holds the run directories",
    )
    compare.add_argument(
        "--runs",
        required=True,
        help="comma-separated run names, at least two",
    )
    compare.add_argument(
        "--common-only",
        action="store_true",
        help="restrict every mean to the cells that all runs share",
    )
    compare.set_defaults(handler=_compare)

    verify = subparsers.add_parser(
        "verify",
        help="replay every stored cell and report what reproduces",
    )
    verify.add_argument(
        "--run",
        required=True,
        help="run directory holding manifest.json and results.csv",
    )
    verify.set_defaults(handler=_verify)

    uncertainty = subparsers.add_parser(
        "validate-uncertainty",
        help="report every defect in a canonical uncertainty file",
    )
    uncertainty.add_argument(
        "--file",
        required=True,
        help="canonical JSON file holding one uncertainty set",
    )
    uncertainty.set_defaults(handler=_validate_uncertainty)

    diagnose = subparsers.add_parser(
        "diagnose",
        help="print the temporal diagnostics of one scenario",
    )
    diagnose.add_argument(
        "family",
        help="scenario family, for example chain",
    )
    diagnose.add_argument(
        "--seed",
        type=int,
        default=0,
        help="scenario seed (default: 0)",
    )
    diagnose.add_argument(
        "--json",
        action="store_true",
        help="print the same facts as JSON",
    )
    diagnose.set_defaults(handler=_diagnose)

    certificate = subparsers.add_parser(
        "certificate",
        help="check the encoding of a stored certificate file",
    )
    certificate.add_argument(
        "--file",
        required=True,
        help="canonical JSON file holding one certificate",
    )
    certificate.set_defaults(handler=_certificate)

    trace = subparsers.add_parser(
        "trace",
        help="print the timeline from a verified controller JSONL event log",
    )
    trace.add_argument(
        "--file",
        required=True,
        help="checksummed controller event log in JSONL format",
    )
    trace.set_defaults(handler=_trace)

    control = subparsers.add_parser(
        "control",
        help="run a seeded receding-horizon controller and store JSONL events",
    )
    control.add_argument(
        "--family",
        choices=tuple(SCENARIO_FAMILIES),
        default="chain",
        help="synthetic scenario family (default: chain)",
    )
    control.add_argument("--seed", type=int, default=0, help="scenario seed")
    control.add_argument(
        "--attacker",
        choices=ATTACKER_MODES,
        default=DEFAULT_ATTACKER,
        help="initial foothold strategy",
    )
    control.add_argument("--attacker-size", type=int, default=1)
    control.add_argument("--attacker-seed", type=int, default=0)
    control.add_argument(
        "--simulation-seed", type=int, default=0,
        help="seed for propagation outcomes",
    )
    control.add_argument(
        "--risk-budget", type=_fraction, default=Fraction(1, 10),
        help="finite-horizon risk threshold as a fraction",
    )
    control.add_argument(
        "--churn-penalty", type=_fraction, default=Fraction(1),
        help="fallback penalty per grant addition or revocation",
    )
    control.add_argument(
        "--max-schedules", type=int, default=256,
        help="maximum finite-horizon candidate schedules",
    )
    control.add_argument(
        "--out", default="experiments/results/controller",
        help="directory for events.jsonl",
    )
    control.set_defaults(handler=_control)

    command_center = subparsers.add_parser(
        "serve",
        help="serve stored runs and verified controller events",
    )
    command_center.add_argument(
        "--results",
        default="experiments/results",
        help="root directory holding run and controller event directories",
    )
    command_center.add_argument(
        "--host",
        choices=("127.0.0.1", "0.0.0.0"),
        default="127.0.0.1",
        help="bind address; 0.0.0.0 opts into non-loopback access",
    )
    command_center.add_argument(
        "--port", type=int, default=8765, help="TCP port (default: 8765)"
    )
    command_center.set_defaults(handler=_serve)

    baselines = subparsers.add_parser(
        "baselines",
        help="list the brief B1-B6 baseline labels and the proposed method",
    )
    baselines.set_defaults(handler=_baselines)

    report = subparsers.add_parser(
        "report",
        help="write a Markdown report for one stored run",
    )
    report.add_argument(
        "--run",
        required=True,
        help="run directory holding manifest.json and results.csv",
    )
    report.add_argument(
        "--out",
        default=None,
        help="report path (default: report.md in the run directory)",
    )
    report.set_defaults(handler=_report)

    assets = subparsers.add_parser(
        "assets",
        help="rebuild figures and tables from stored results",
    )
    assets.add_argument(
        "--results",
        default="experiments/results",
        help="directory holding stored run directories",
    )
    assets.add_argument(
        "--assets",
        default="reports/assets",
        help="output directory for generated assets",
    )
    assets.add_argument(
        "--scaling",
        default="experiments/results/scaling/scaling.csv",
        help="stored scaling results CSV",
    )
    assets.set_defaults(handler=_assets)

    bundle = subparsers.add_parser(
        "bundle",
        help="create or verify a checksummed bundle for one stored run",
    )
    bundle_mode = bundle.add_mutually_exclusive_group(required=True)
    bundle_mode.add_argument(
        "--run",
        help="source run directory holding manifest.json and results.csv",
    )
    bundle_mode.add_argument(
        "--verify",
        metavar="DIR",
        help="verify every file and the inventory in an existing bundle",
    )
    bundle.add_argument(
        "--out",
        help="new bundle output directory (required with --run)",
    )
    bundle.add_argument(
        "--source-run",
        help="also verify the original run's manifest and results digests",
    )
    bundle.set_defaults(handler=_bundle)

    return parser


def _baselines(arguments: argparse.Namespace) -> int:
    from rbco.baselines.command import baselines_main

    return baselines_main()


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)

    if not hasattr(arguments, "handler"):
        parser.print_help()
        return 2

    return arguments.handler(arguments)


if __name__ == "__main__":  # pragma: no cover - module entry
    raise SystemExit(main())
