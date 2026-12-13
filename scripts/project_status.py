"""Regenerate the RBCO implementation status from the checked-out tree.

Run ``.venv/Scripts/python scripts/project_status.py --refresh`` to run the
full unittest suite and regenerate the status and backlog documents. The
repository check verifies that the generated documents match this source
snapshot, so code or test changes cannot silently leave the status report
stale.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATUS_PATH = Path("docs/development/RBCO_90_MILESTONE_PROGRESS.md")
BACKLOG_PATH = Path("docs/EXPANSION_BACKLOG.md")
SNAPSHOT_PATH = Path("docs/development/RBCO_STATUS_TEST_SNAPSHOT.json")
MILESTONE_LEDGER_PATH = Path("docs/development/RBCO_90_MILESTONE_LEDGER.json")
GENERATED_PATHS = {STATUS_PATH.as_posix(), BACKLOG_PATH.as_posix(), SNAPSHOT_PATH.as_posix()}
SKIP_DIRS = {".git", ".venv", "rbco.egg-info", "build", "dist", "tmp", "MachineLearningCVE", ".cloud-attachments", ".freebuff"}
SOURCE_SUFFIXES = {
    ".py", ".md", ".toml", ".json", ".yml", ".yaml", ".csv", ".txt",
    ".pdf", ".png", ".tex", ".svg", ".gz", ".cjs", ".html", ".js", ".css", ".ps1",
}
SOURCE_NAMES = {"Dockerfile", ".dockerignore", "SHA256SUMS", ".gitattributes"}
REFERENCE_MANIFEST_PATH = Path("docs/reference/manifest.json")
EXPECTED_TARGET_DIAGRAMS = tuple(
    f"{index:02d}_{name}.png"
    for index, name in enumerate((
        "system_architecture", "math_model", "algorithm_loop", "experiment_program",
        "ui_live_ops", "ui_whatif_certificate", "data_storage_plan", "repo_milestones_gates",
    ), start=1)
)

# The paths below are executable audit hooks: the report derives each status
# from the presence of its implementation and test sources, then applies the
# explicit remaining-scope notes rather than treating file presence as proof
# of scientific validity.
DELIVERABLES = (
    ("01", "System and threat-model specification", "WP1", ("docs/research/propagation_model_specification.md", "docs/research/WP1_PROOF_OBLIGATION_REVIEW.md", "docs/research/RELATED_WORK_AND_NOVELTY_REVIEW.md", "src/rbco/graphs/types.py"), ("tests/test_propagation/test_synchronous_semantics.py",), "Partially implemented", "The rendered PDF review closes upper-envelope dominance and fixed-input M1 monotonicity conditionally; general dynamic allocation hardness remains unresolved with a documented fallback. A targeted P2 review exists; belief-state response, real-agent fidelity validation, and empirical calibration remain."),
    ("02", "Stateful agent-network simulator", "WP2", ("src/rbco/propagation/engine.py", "src/rbco/scenarios/generators.py"), ("tests/test_propagation/test_engine.py", "tests/test_scenarios/test_generators.py"), "Partially implemented", "The candidate does not cover real agent behavior, recovery, or full node churn."),
    ("03", "Probabilistic compromise-propagation engine", "WP2", ("src/rbco/propagation/engine.py", "src/rbco/risk/exact.py"), ("tests/test_propagation/test_transition_reference.py", "tests/test_risk/test_exact.py"), "Implemented and validated on finite cases", "Validation is against exact fixtures and references, not empirical agent networks."),
    ("04", "Uncertainty and risk-analysis engine", "WP2", ("src/rbco/uncertainty/types.py", "src/rbco/risk/robust_optimizer.py", "src/rbco/risk/walk_bound.py", "src/rbco/risk/vectorized.py", "docs/research/INTERVAL_COVERAGE_ANALYSIS.md"), ("tests/test_risk/test_walk_bound.py", "tests/test_risk/test_vectorized_estimator.py", "tests/test_risk/test_bruteforce_crosscheck.py"), "Partially implemented", "P3 interval-coverage analysis and brute-force cross-checks verify exact Fraction enclosure for N<=8 BnB and N=9..16 root certificates; walk-bound argument remains conditional on M1 and fixed foothold; no empirical calibration."),
    ("05", "Robust capability-reallocation optimizer", "WP3", ("src/rbco/reallocation/search.py", "src/rbco/risk/robust_optimizer.py"), ("tests/test_reallocation/test_search.py", "tests/test_risk/test_robust_optimizer.py"), "Partially implemented", "Finite schedule candidates are certified on supported small instances and selection uses task-utility/churn inputs. The PDF MILP/cut loop, dynamic-allocation hardness proof, and broad-scale method are not implemented."),
    ("06", "Receding-horizon algorithm", "WP3", ("src/rbco/reallocation/controller.py", "src/rbco/reallocation/events.py"), ("tests/test_reallocation/test_controller.py", "tests/test_reallocation/test_events.py"), "Implemented as a finite-candidate prototype", "Each step replans from the observed compromise state and writes verifiable events. It is not the PDF's MILP/cut algorithm, uses a synthetic task proxy, and makes no recursive-feasibility claim."),
    ("07", "Baseline implementations", "WP4", ("src/rbco/baselines/comparison.py", "src/rbco/baselines/centrality_hardening.py", "src/rbco/baselines/sample_average.py", "src/rbco/baselines/static_robust.py", "src/rbco/baselines/registered.py"), ("tests/test_baselines/test_comparison.py", "tests/test_baselines/test_sample_average.py", "tests/test_baselines/test_static_robust.py", "tests/test_cli/test_baselines_command.py"), "Partially implemented", "B1–B6 and the proposed method are registered and integrated. B4 selection is a seeded synthetic CVaR proxy; B5 is a fixed schedule. These implementations do not establish the brief's full task or real-workflow validity."),
    ("08", "Reproducible experimental framework", "WP4", ("scripts/service_run.py", "scripts/reproduce_service.py", "src/rbco/experiments/runner.py", "src/rbco/experiments/replay.py", "src/rbco/reallocation/events.py"), ("tests/test_service_archive.py", "tests/test_experiments/test_task_proxy.py", "tests/test_experiments/test_runner.py", "tests/test_experiments/test_replay.py", "tests/test_reallocation/test_events.py"), "Partially implemented", "Run manifests and event logs carry hashes, seeds, source provenance and evidence labels. The separate service-v2 study has 800 synthetic inputs and a verified archive, not public workflow traces."),
    ("09", "Statistical and sensitivity-analysis pipeline", "WP4", ("scripts/service_analysis.py", "src/rbco/experiments/statistics.py", "src/rbco/experiments/coverage.py", "src/rbco/figures/evidence.py"), ("tests/test_service_analysis.py", "tests/test_experiments/test_statistics.py", "tests/test_experiments/test_bootstrap.py", "tests/test_experiments/test_coverage.py"), "Partially implemented", "Student-t, studentized bootstrap, percentile bootstrap, normal approximation, and asymptotic Wilcoxon/Holm tests are implemented; P3 coverage study quantifies finite-sample undercoverage on skewed/zero-inflated distributions; service-v2 adds stratum sign tests, Holm and paired intervals."),
    ("10", "Interactive 3D visualization platform", "WP5", ("src/rbco/command_center/api.py", "src/rbco/command_center/frontend.py", "src/rbco/command_center/projection.py", "src/rbco_studio/server.py", "src/rbco_studio/web/scene.js"), ("tests/test_studio.py", "tests/test_command_center/test_frontend.py", "tests/test_command_center/test_event_logs.py"), "Partially implemented", "The A–H read-only views replay checksummed backend events and use backend-projected network points. The separate studio supports perspective replay, graph editing and bounded paired experiments; no general optimizer-backed what-if/certificate inspector or live job stream."),
    ("11", "Publication-quality figures and tables", "WP5", ("scripts/service_figures.py", "src/rbco/figures/svg.py", "src/rbco/figures/tables.py"), ("tests/test_service_figures.py", "tests/test_figures/test_svg.py", "tests/test_figures/test_tables.py"), "Partially implemented", "Four SVG figures and four TeX fragments reproduce from service-v2; they do not cover the full original proposal."),
    ("12", "Documentation and deployment configuration", "WP5", ("docs/architecture/RBCO_ARCHITECTURE.md", "docs/development/environment.md", "docs/development/deployment.md", "Dockerfile", "compose.yaml"), ("tests/test_readme_consistency.py", "tests/test_deployment.py"), "Partially implemented", "Pinned Docker/Compose deployment and health probe are present. Hosted Linux Docker build, runtime checks and Chromium replay passed at d914120. Not Windows verification."),
    ("13", "IEEE-style manuscript and supplement", "WP6", ("docs/research/RBCO_MANUSCRIPT_DRAFT.md", "docs/research/CLAIMS_AUDIT.md", "docs/research/IEEE_TIFS_READINESS_REVIEW.md"), ("tests/test_service_claims.py",), "Evaluation draft", "Synthetic evaluation only. Not submission-ready; no systematic full-text review or real-agent validation."),
)

WORK_PACKAGES = {
    "WP1": ("Formal model and proof obligations", "D01", "The typed model and its semantics are documented and tested on finite cases."),
    "WP2": ("Simulator and risk engine", "D02-D04", "Stateful simulation, exact risk, robust-risk certificates, Monte Carlo estimation, and a walk bound exist."),
    "WP3": ("Optimizer and receding-horizon algorithm", "D05-D06", "A certified finite-candidate search and an event-logged receding-horizon prototype exist; the proposed MILP/cut solver and broad-scale performance remain open."),
    "WP4": ("Experiments and statistics", "D07-D09", "All six baseline labels and the proposed method are integrated; the separate service-v2 study has a frozen synthetic matrix and stratified inference. Public traces remain absent."),
    "WP5": ("Command Center, figures, and deployment", "D10-D12", "The studio, offline A–H stored-event dashboard, local serving command, figure utilities, and pinned Compose deployment exist."),
    "WP6": ("Manuscript and literature survey", "D13", "A targeted review, scoped evaluation draft, claims audit and readiness review exist. No submission is recommended."),
}

BACKLOG = (
    ("P3 Storage", "RBCO-158 found 142/150 proposed upper-tier inputs unsupported. The approved compact design supersedes the bulk target. See `docs/development/CONFIRMATORY_EXPERIMENT_PLAN.md` and `reports/service/manifest.json`. No padded data."),
    ("WP1", "Source-verified review: p^hi dominance and fixed-input M1 risk monotonicity are conditional; the fixed-foothold walk bound and restricted Set Cover reduction have explicit assumptions. Real-agent validation, probability calibration, belief updates, and general dynamic-allocation hardness remain open. A targeted related-work review must not be presented as an exhaustive novelty proof."),
    ("WP2", "The engine is checked against finite exact references, not deployed agents. No red-team probability data or workflow traces are present; calibration and model-fidelity claims cannot be completed from synthetic fixtures."),
    ("WP3", "The finite-candidate controller replans from observed state, certifies supported finite candidates, and stores verifiable events. It does not implement the PDF's MILP/cut loop or critical-task fallback. Maintain model-conditional and no-recursive-feasibility limits; dynamic-allocation hardness is unresolved."),
    ("WP4", "Service-v2 is separate from v3. Results and exclusions: `docs/research/STATISTICAL_AND_ABLATION_ANALYSIS.md`. Trace fidelity, adaptive threats and independent evaluation remain outside this freeze."),
    ("WP5", "Hosted Docker verification passed with two persistent controller logs; see `docs/development/deployment.md`. No live what-if or certificate inspector."),
    ("WP6", "Not submission-ready. See `docs/research/IEEE_TIFS_READINESS_REVIEW.md`. Independent validation and systematic prior-work comparison remain necessary."),
)


def source_digest() -> str:
    """Hash the current implementation, tests, configuration, and evidence files."""
    digest = hashlib.sha256()
    candidates: list[Path] = []
    for directory, subdirectories, filenames in os.walk(ROOT):
        subdirectories[:] = sorted(name for name in subdirectories if name not in SKIP_DIRS)
        base = Path(directory)
        for filename in filenames:
            path = base / filename
            relative = path.relative_to(ROOT).as_posix()
            if (
                relative not in GENERATED_PATHS
                and not relative.startswith(("reports/assets/", "experiments/results/"))
                and (path.suffix.lower() in SOURCE_SUFFIXES or path.name in SOURCE_NAMES)
            ):
                candidates.append(path)
    for path in sorted(candidates):
        relative = path.relative_to(ROOT).as_posix()
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def reference_bundle_state() -> dict[str, object]:
    """Validate the checked-in brief and target diagrams against their hashes."""
    manifest_path = ROOT / REFERENCE_MANIFEST_PATH
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"valid": False, "brief": None, "diagram_count": 0, "errors": ["reference manifest missing or invalid"]}

    errors: list[str] = []
    brief = manifest.get("brief")
    if not isinstance(brief, dict):
        errors.append("brief entry missing")
        brief = {}
    brief_path = brief.get("path")
    brief_hash = brief.get("sha256")
    if not isinstance(brief_path, str) or not isinstance(brief_hash, str):
        errors.append("brief path/hash missing")
        brief_summary = None
    else:
        path = ROOT / brief_path
        actual_hash = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        if actual_hash != brief_hash:
            errors.append("brief file absent or hash mismatch")
        if brief.get("pages") != 2:
            errors.append("brief page count differs from the verified two-page source")
        brief_summary = {"path": brief_path, "sha256": actual_hash, "pages": brief.get("pages")}

    diagrams = manifest.get("target_diagrams")
    if not isinstance(diagrams, list):
        errors.append("target_diagrams must be a list")
        diagrams = []
    if len(diagrams) != 8:
        errors.append(f"expected 8 target diagrams, found {len(diagrams)}")
    actual_names = tuple(Path(item["path"]).name for item in diagrams if isinstance(item, dict) and isinstance(item.get("path"), str))
    if actual_names != EXPECTED_TARGET_DIAGRAMS:
        errors.append("target diagram names/order differ from the supplied set")
    seen_paths: set[str] = set()
    for item in diagrams:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("sha256"), str):
            errors.append("diagram entry missing path/hash")
            continue
        relative = item["path"]
        if relative in seen_paths:
            errors.append(f"duplicate diagram path: {relative}")
        seen_paths.add(relative)
        path = ROOT / relative
        actual_hash = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
        if actual_hash != item["sha256"]:
            errors.append(f"diagram absent or hash mismatch: {relative}")

    return {
        "valid": not errors,
        "brief": brief_summary,
        "diagram_count": len(diagrams),
        "errors": errors,
    }


def reference_bundle_line() -> str:
    state = reference_bundle_state()
    brief = state.get("brief")
    if not state["valid"] or not isinstance(brief, dict):
        errors = "; ".join(state["errors"])
        return f"**Reference bundle: INVALID** — {errors}. See `docs/reference/SPECIFICATION_GAP_MAP.md`."
    return (
        f"**Reference bundle:** original PDF verified in-tree at `{brief['path']}` "
        f"(SHA-256 `{brief['sha256']}`); {state['diagram_count']}/8 target diagrams hash-verified. "
        "Coverage and open conflicts: `docs/reference/SPECIFICATION_GAP_MAP.md`."
    )


def source_commit() -> str:
    command = ["git", "log", "-1", "--format=%H", "HEAD", "--", ".",
               ":(exclude)docs/development/RBCO_90_MILESTONE_PROGRESS.md",
               ":(exclude)docs/EXPANSION_BACKLOG.md",
               ":(exclude)docs/development/RBCO_STATUS_TEST_SNAPSHOT.json"]
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    return result.stdout.strip()[:12] if result.returncode == 0 and result.stdout.strip() else "unavailable"


def milestone_ledger_state(snapshot: dict[str, object]) -> dict[str, object]:
    """Audit the normalized ledger against Git, live evidence paths, and the test snapshot."""
    try:
        ledger = json.loads((ROOT / MILESTONE_LEDGER_PATH).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return {"valid": False, "error": f"ledger missing or invalid: {type(error).__name__}"}

    rows = ledger.get("milestones")
    if ledger.get("schema") != "rbco.milestone-ledger.v1" or ledger.get("target_count") != 90 or not isinstance(rows, list):
        return {"valid": False, "error": "ledger schema or target count is invalid"}
    ordinals = [row.get("ordinal") for row in rows if isinstance(row, dict)]
    if len(rows) != 90 or ordinals != list(range(1, 91)):
        return {"valid": False, "error": "ledger must contain each ordinal 1–90 exactly once in order"}

    counts = {state: 0 for state in ("accepted", "reopened", "in_progress", "queued", "needs_review")}
    missing_evidence: list[str] = []
    invalid_commits: list[str] = []
    accepted_with_paths = 0
    for row in rows:
        state = row.get("state")
        if state not in counts:
            return {"valid": False, "error": f"unknown milestone state: {state}"}
        counts[state] += 1
        if state != "accepted":
            continue
        identifier = str(row.get("id", row.get("ordinal")))
        commit = row.get("commit")
        resolved = subprocess.run(
            ["git", "cat-file", "-e", f"{commit}^{{commit}}"], cwd=ROOT,
            text=True, capture_output=True, check=False,
        ) if isinstance(commit, str) and commit else None
        if resolved is None or resolved.returncode != 0:
            invalid_commits.append(identifier)
        evidence = row.get("evidence_paths")
        absent = [
            path for path in evidence if isinstance(path, str) and not (ROOT / path).exists()
        ] if isinstance(evidence, list) else ["evidence_paths missing"]
        tests = row.get("test_paths")
        absent_tests = [
            path for path in tests if isinstance(path, str) and not (ROOT / path).exists()
        ] if isinstance(tests, list) and tests else ["test_paths missing"]
        if absent or absent_tests:
            missing_evidence.append(f"{identifier}: {absent + absent_tests}")
        else:
            accepted_with_paths += 1

    for identifier, follow in ledger.get("follow_up", {}).items():
        for key in ("evidence", "test"):
            if not (ROOT / follow.get(key, "")).is_file():
                missing_evidence.append(f"{identifier}: {key}")
        if "commit" in follow:
            subject = subprocess.run(
                ["git", "show", "-s", "--format=%s", follow["commit"]], cwd=ROOT,
                text=True, capture_output=True, check=False,
            )
            if not subject.stdout.startswith(identifier + ":"):
                invalid_commits.append(identifier)
    suite_current = (
        snapshot.get("test_status") == "passed"
        and snapshot.get("source_digest") == source_digest()
    )
    errors = []
    if invalid_commits:
        errors.append(f"accepted rows have unresolved commits: {invalid_commits[:5]}")
    if missing_evidence:
        errors.append(f"accepted rows have missing evidence paths: {missing_evidence[:5]}")
    return {
        "valid": not errors,
        "error": "; ".join(errors) if errors else None,
        "counts": counts,
        "accepted_with_current_paths": accepted_with_paths,
        "suite_current": suite_current,
        "currently_supported": accepted_with_paths if suite_current else 0,
        "suite_status": snapshot.get("test_status", "not recorded"),
    }


def milestone_ledger_line(snapshot: dict[str, object]) -> str:
    state = milestone_ledger_state(snapshot)
    if not state.get("valid"):
        return f"**Programme ledger: INVALID** — {state.get('error', 'unknown ledger error')}."
    counts = state["counts"]
    current = state["currently_supported"]
    validation = (
        f"{current} accepted rows have extant commits and evidence paths with a passing full-suite snapshot for this source digest."
        if state["suite_current"]
        else "No accepted rows are counted as current verification because the full-suite snapshot is stale or not passing."
    )
    return (
        f"**Programme ledger (90):** {counts['accepted']} accepted in ledger; "
        f"{counts['reopened']} reopened; {counts['in_progress']} in progress; "
        f"{counts['queued']} queued; {counts['needs_review']} need review. {validation} "
        "The full-suite run is repository-wide; it does not rerun each historical milestone probe. "
        f"Ledger: `{MILESTONE_LEDGER_PATH.as_posix()}`."
    )


def _status_rows() -> list[tuple[str, str, str, str, str, str]]:
    rows = []
    for number, title, wp, sources, tests, status, gaps in DELIVERABLES:
        source_state = "present" if sources and all((ROOT / item).is_file() for item in sources) else "missing/partial"
        test_state = "present" if tests and all((ROOT / item).is_file() for item in tests) else "missing/partial"
        if number == "07":
            baseline_state = baseline_registry_state()
            missing = baseline_state.get("missing", [])
            if baseline_state.get("error"):
                status = "Status unavailable"
                gaps = f"Baseline registry inspection failed: {baseline_state['error']}"
            elif missing:
                status = "Partially implemented"
                gaps = "Not implemented in the baseline registry: " + ", ".join(missing) + "."
            else:
                status = "Registered; acceptance tests still govern"
                gaps = "B1–B6 are registered; registration alone does not establish that they match the brief or evidence class."
        rows.append((number, title, wp, status, source_state, test_state + "; " + gaps))
    return rows


def baseline_registry_state() -> dict[str, object]:
    """Read B1–B6 labels from the package rather than duplicating their state."""
    source_root = str(ROOT / "src")
    added = source_root not in sys.path
    if added:
        sys.path.insert(0, source_root)
    try:
        from rbco.baselines.centrality_hardening import BRIEF_LABELS, BRIEF_TO_NAME

        missing = [label for label in BRIEF_LABELS if not BRIEF_TO_NAME.get(label)]
        return {"missing": missing, "registered": list(BRIEF_LABELS)}
    except Exception as error:
        return {"missing": [], "registered": [], "error": f"{type(error).__name__}: {error}"}
    finally:
        if added:
            sys.path.remove(source_root)


def _test_line(snapshot: dict[str, object]) -> str:
    if snapshot.get("source_digest") != source_digest():
        return "**Test status: stale** — source files changed since the recorded test run; run `scripts/project_status.py --refresh`."
    command = snapshot.get("command", [])
    interpreter = command[0].replace("\\", "/") if isinstance(command, list) and command and isinstance(command[0], str) else ""
    environment = "repository virtual environment" if "/.venv/" in f"/{interpreter}/" else "active Python environment"
    return (f"**Test status:** {snapshot.get('test_status', 'not recorded')}; "
            f"{snapshot.get('tests_run', 'unknown')} tests; command `python -m unittest discover -s tests` via the {environment}. "
            f"Run record is tied to source digest `{snapshot.get('source_digest', 'unknown')[:12]}`.")


def render_status(snapshot: dict[str, object]) -> str:
    audited_revision = snapshot.get("source_commit") or source_commit()
    lines = [
        "# RBCO project status (generated)", "",
        "<!-- Generated by scripts/project_status.py; do not edit by hand. -->",
        f"<!-- source-state-sha256: {source_digest()} -->", "",
        f"Last committed implementation revision: `{audited_revision}`. Source contents and the test run are bound by the digest above.",
        _test_line(snapshot), "",
        milestone_ledger_line(snapshot), "",
        reference_bundle_line(),
        "The source-verified WP1 proof-obligation review and its conditional results are documented in `docs/research/WP1_PROOF_OBLIGATION_REVIEW.md`; the remaining source-provenance checklist is in `docs/development/SPEC_SOURCE_REVALIDATION.md`.", "",
        "## DONE", "",
        "### Verified repository work by work package", "",
    ]
    for wp, (name, deliverables, done) in WORK_PACKAGES.items():
        lines += [f"#### {wp} — {name}", "", f"**Present:** {done}", ""]
        for number, title, item_wp, status, source_state, details in _status_rows():
            if item_wp == wp:
                gap_text = details.split("; ", 1)[1]
                lines.append(f"- D{number} {title}: **{status}**. Source files: {source_state}. {gap_text}")
        lines.append("")
    lines += [
        "## REMAINING", "",
        "### Milestone-count interpretation", "",
        "The normalized 90-row ledger records implementation milestones and their evidence paths. A 90/90 ledger count is not a claim that the research vision, real-agent validation, confirmatory study, or publication criteria are complete. This report checks accepted-row commit/path presence and binds current verification to the source-digest-matched full suite; historical acceptance probes are not individually rerun.", "",
        "### After the 90-row ledger", "",
        "RBCO-154–158: recovery and preflight. RBCO-159–164: scoped service-v2 study, analysis and offline reproduction. RBCO-165: host browser. RBCO-166–167: evaluation and readiness review. RBCO-168–170: Linux Docker verification passed after an initial failed run. See `HANDOFF.md` for evidence and exclusions.", "",
        "### Current gaps by work package", "",
    ]
    for wp, work in BACKLOG:
        lines += [f"#### {wp}", "", work, ""]
    lines += [
        "### Deliverable inventory", "",
        "Statuses use the repository’s implementation scope and listed test hooks; file and test presence do not imply a proof or real-world validation.", "",
        "| ID | Deliverable | WP | Current status | Source files | Test files |",
        "|---|---|---|---|---|---|",
    ]
    for number, title, wp, sources, tests, status, _ in DELIVERABLES:
        lines.append(f"| {number} | {title} | {wp} | {status} | {'; '.join(f'`{x}`' for x in sources) or '—'} | {'; '.join(f'`{x}`' for x in tests) or '—'} |")
    lines += [
        "", "### Evidence-class audit", "",
        "The research engine separates exact finite-instance certificates, analytical bounds, simulation estimates, and observed measurements; a passing suite is not proof. Experiment rows label risk and selection evidence, and the A–H Command Center replays checksummed controller events with provenance. Full trace-to-model and per-value evidence typing are incomplete. No formal guarantee or real-agent result is inferred by this report.", "",
        "### Regeneration and stale-report gate", "",
        "Run `python scripts/project_status.py --refresh` in the project virtual environment to execute the suite and regenerate this file and the backlog. `scripts/check_repository.py` recomputes the source digest, including the PDF, diagrams, and deployment configuration, and fails if generated reports or reference hashes are stale. The test result is bound to that same digest.", "",
    ]
    return "\n".join(lines)


def render_backlog(snapshot: dict[str, object]) -> str:
    baseline_state = baseline_registry_state()
    missing_baselines = baseline_state.get("missing", [])
    if baseline_state.get("error"):
        baseline_note = f"Baseline registry status unavailable: {baseline_state['error']}."
    elif missing_baselines:
        baseline_note = "Not implemented in the registry: " + ", ".join(missing_baselines) + "."
    else:
        baseline_note = "B1–B6 are registered; acceptance tests and evidence-class checks still govern implementation status."
    lines = [
        "# RBCO current backlog (generated)", "",
        "<!-- Generated by scripts/project_status.py; do not edit by hand. -->",
        f"<!-- source-state-sha256: {source_digest()} -->", "",
        f"Audited source commit: `{snapshot.get('source_commit', 'unavailable')}`.", _test_line(snapshot), "",
        reference_bundle_line(),
        "Proof-level source reconciliation remains tracked in `docs/development/SPEC_SOURCE_REVALIDATION.md`.", "",
        "| WP | Remaining work |", "|---|---|",
    ]
    lines.append(f"| Programme ledger | {milestone_ledger_line(snapshot).replace('**', '')} |")
    lines.extend(f"| {wp} | {work} |" for wp, work in BACKLOG)
    lines += ["", f"Baseline registry: {baseline_note}", ""]
    return "\n".join(lines)


def _write_reports(snapshot: dict[str, object]) -> None:
    (ROOT / STATUS_PATH).write_text(render_status(snapshot), encoding="utf-8")
    (ROOT / BACKLOG_PATH).write_text(render_backlog(snapshot), encoding="utf-8")


def check_generated_status() -> bool:
    snapshot_path = ROOT / SNAPSHOT_PATH
    status_path = ROOT / STATUS_PATH
    backlog_path = ROOT / BACKLOG_PATH
    try:
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if snapshot.get("source_digest") != source_digest() or not reference_bundle_state()["valid"]:
        return False
    return (milestone_ledger_state(snapshot).get("valid", False)
            and status_path.is_file() and status_path.read_text(encoding="utf-8") == render_status(snapshot)
            and backlog_path.is_file() and backlog_path.read_text(encoding="utf-8") == render_backlog(snapshot))


def run_suite() -> dict[str, object]:
    command = suite_command()
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    output = completed.stdout + completed.stderr
    if completed.returncode:
        print(output, file=sys.stderr)
    match = re.search(r"Ran (\d+) tests?", output)
    return {
        "test_status": "passed" if completed.returncode == 0 else "failed",
        "tests_run": int(match.group(1)) if match else "unknown",
        "return_code": completed.returncode,
        "command": command,
        "source_digest": source_digest(),
    }


def suite_command() -> list[str]:
    """Use the repository's installed environment when it is available."""
    candidates = (
        ROOT / ".venv" / "Scripts" / "python.exe",
        ROOT / ".venv" / "bin" / "python",
    )
    interpreter = next((path for path in candidates if path.is_file()), Path(sys.executable))
    return [str(interpreter), "-m", "unittest", "discover", "-s", "tests"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="run tests and regenerate both status documents")
    parser.add_argument("--check", action="store_true", help="check that generated documents match the current source snapshot")
    args = parser.parse_args(argv)
    if args.check:
        return 0 if check_generated_status() else 1
    if not args.refresh:
        parser.error("choose --refresh or --check")
    # Publish a current-source provisional snapshot before running the suite.
    # The suite itself runs check_repository.py, which rejects stale reports.
    pending: dict[str, object] = {
        "test_status": "pending refresh",
        "tests_run": "pending",
        "return_code": 0,
        "command": suite_command(),
        "source_digest": source_digest(),
        "source_commit": source_commit(),
    }
    (ROOT / SNAPSHOT_PATH).write_text(json.dumps(pending, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_reports(pending)
    snapshot = run_suite()
    snapshot["source_commit"] = source_commit()
    (ROOT / SNAPSHOT_PATH).write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_reports(snapshot)
    return int(snapshot["return_code"])


if __name__ == "__main__":
    raise SystemExit(main())
