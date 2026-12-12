# RBCO Engineering Handoff

**Last audited:** 2026-12-12  
**Branch:** `main` (ready for `RBCO-154` commit and push of `e7646a9`..`RBCO-154` to `origin/main`)  
**Next milestone ID:** `RBCO-155` (P2: Literature check with verified citations)

---

## 1. Step 0 Recovery & Audit Summary

### 1.1 Git & Uncommitted Work
- `HEAD` (`18b23f8`) is 44 commits ahead of `origin/main` (`074cff4`); none of the recent work from `e7646a9`..`18b23f8` has been pushed to `origin` yet.
- Two tracked files have uncommitted edits (kept intact):
  - `docs/reference/SPECIFICATION_GAP_MAP.md`: updates §§6–10 and Diagrams 01–08 status for B4/B5, controller, event log, trace, A–H dashboard, and pinned deployment.
  - `scripts/project_status.py`: adds `Dockerfile`/`.dockerignore` to `SOURCE_NAMES` in `source_digest()`, updates `DELIVERABLES`, `WORK_PACKAGES`, `BACKLOG`, `render_status()`, and `render_backlog()`.
  - **Issue in uncommitted `scripts/project_status.py`:** `DELIVERABLES` D01/D13 already reference `docs/research/RELATED_WORK_AND_NOVELTY_REVIEW.md`, `docs/research/RBCO_MANUSCRIPT_DRAFT.md`, and `tests/test_research_artifacts.py`, which do not exist yet, and `docs/development/RBCO_STATUS_TEST_SNAPSHOT.json` has not been refreshed.

### 1.2 Full Test Suite Baseline (Step 0)
- Command: `.venv/Scripts/python.exe -m unittest discover -s tests`
- Result: **1478 tests ran in 408.057s; 9 failures** (all 9 explained below):
  1. `test_command_center.test_compare.TestCompareRoutes.test_two_runs_are_aligned_by_method`: expects 5 methods, got 7 (stale expectation from before `b4ccc76` integrated B4 and B5 into `compare_registered_baselines`).
  2. `test_experiments.test_verify_run.TestVerifyRun.test_an_honest_run_verifies`: expects 5 methods per cell, got 7 (same cause).
  3. `test_figures.test_report.TestRunReport.test_a_pipe_in_a_method_name_is_escaped`: `startswith("| sta")` matches both `| sta\|tic |` and `| static-robust |` (2 != 1; same cause).
  4. `test_figures.test_report.TestRunReport.test_every_method_has_one_table_row`: expects 5 method rows, got 7 (same cause).
  5. `test_figures.test_report.TestRunReport.test_the_header_names_the_run_and_the_counts`: expects `- Rows: 10`, got `- Rows: 14` (2 cells × 7 methods; same cause).
  6. `test_project_status.TestReferenceBundle.test_baseline_status_is_read_from_the_current_registry`: fails because `test_status` is stale (`**Test status: stale**`) and the test checks the rendered report from the stale snapshot.
  7. `test_project_status.TestReferenceBundle.test_generated_status_reports_verified_sources_and_open_review`: fails because uncommitted `scripts/project_status.py` removed `"B4 and B5 have been reopened"`, which `tests/test_project_status.py` still asserts.
  8. `test_repository_checks.TestRepositoryChecks.test_checks_pass`: 9/10 checks pass; `check_generated_status_is_current()` fails because `RBCO_STATUS_TEST_SNAPSHOT.json` and generated docs do not match the current source digest.
  9. `test_repository_checks.TestRepositoryChecks.test_every_check_reports_a_verdict`: fails due to check 10 failing.

### 1.3 Ledger & Source Documents Audited
- `docs/reference/source/RBCO_Risk_Bounded_Capability_Reallocation_Project_Brief.pdf` (2 pages, visually inspected).
- `docs/development/EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md` (13,650 proposed rows; 40–50 GB / 46 GB budget; 40% stop rule on 45 GB).
- `docs/development/RBCO_90_MILESTONE_PROGRESS.md` and `docs/development/RBCO_90_MILESTONE_LEDGER.json` (82 accepted, 2 reopened: `RBCO-141`, `RBCO-142`; 1 in_progress: `RBCO-143`; 5 queued: `RBCO-144`, `RBCO-145`, `RBCO-146`, `RBCO-150`, `RBCO-152`).
- `docs/development/RBCO_60_MILESTONE_FINAL_REPORT.md` and `docs/research/WP1_PROOF_OBLIGATION_REVIEW.md`.

---

## 2. Remaining Work & Acceptance Criteria

### P1 — Gap Map, Status Generator, Ledger & Test Repair (`RBCO-154`) — COMPLETED
- Repaired the 5 stale 5-method test assertions (`tests/test_command_center/test_compare.py`, `tests/test_experiments/test_verify_run.py`, `tests/test_figures/test_report.py`) to align with `REGISTERED_METHOD_ORDER` (7 methods).
- Closed all 8 open rows in `docs/development/RBCO_90_MILESTONE_LEDGER.json` (`RBCO-141`, `RBCO-142`, `RBCO-143`, `RBCO-144`, `RBCO-145`, `RBCO-146`, `RBCO-150`, `RBCO-152`) with verified commits and passing test paths (`90/90` accepted).
- Reconciled `scripts/project_status.py` (existing paths only in `DELIVERABLES`, registry status line), `tests/test_project_status.py`, and `docs/reference/SPECIFICATION_GAP_MAP.md`.
- Verified via `scripts/project_status.py --refresh` (full suite) and `scripts/check_repository.py`.

### P2 — Literature Check with Verified Citations (`RBCO-155`)
- **Scope:** Conduct a verified literature survey opening every cited source (no unverified/memory citations). Cover LLM-agent capability/tool-use security & prompt-injection/compromise propagation, dynamic capability/least-privilege access control, robust optimization under budgeted uncertainty (Bertsimas–Sim), Bernstein global optimization for multilinear polynomials, and attack-graph / epidemic-on-network propagation bounds.
- **Acceptance criteria:** `docs/research/RELATED_WORK_AND_NOVELTY_REVIEW.md` created with every cited URL/DOI/paper explicitly fetched/verified, clear table comparing closest prior work vs. RBCO, and an honest novelty statement scoped to what RBCO actually implements; test/repo checks pass; committed and pushed.

### P3 — Interval-Coverage Gap Resolution (`RBCO-156`)
- **Scope:** Formally resolve and document the interval-coverage gap across:
  1. Uncertainty-set / Bernstein certificate (`maximize_robust_risk`, root 9-coordinate certificate vs 8-coordinate BnB ceiling, `check_leaf_bounds` vs `partition_audit`, rational vs float64 boundary, M1 assumptions and fixed-foothold scope).
  2. Statistical confidence interval coverage (currently nominal percentile bootstrap + asymptotic Wilcoxon; run a simulation coverage study across small/moderate seed counts `n` and skewed/boundary-concentrated `[0, 1]` distributions to measure actual empirical coverage vs nominal 95%, and specify exact finite-sample or bootstrap choices with stated assumptions).
  3. Cross-check Bernstein/BnB optimization bounds and interval enclosures against exhaustive brute-force grid/vertex/LP/enumeration on small instances.
- **Acceptance criteria:** Written analysis in `docs/research/INTERVAL_COVERAGE_ANALYSIS.md`, coverage simulation script/module and brute-force cross-check tests passing in `tests/`, full suite green, committed and pushed.

### P4 — Synthetic Task Proxy & Topology Choice Validation (`RBCO-157`)
- **Scope:** Audit `src/rbco/experiments/runner.py::_problem_for` (`one-active-grant-per-transition-v1`) and all scenario generators (`chain`, `fanout`, `layered`, `mesh`, `erdos-renyi`, `barabasi-albert`, `watts-strogatz`, `stochastic-block`):
  - Verify zero-grant schedules are rejected as invalid when task requirements exist.
  - Formally identify which graph families / parameterizations have trivial or single-choice candidate spaces (e.g., `fanout` where `agent-0` owns every edge so only `{('agent-0', 'invoke')}` exists -> `schedule_count == 1` -> zero allocation choice; check `layered` too!) so they are excluded from optimizer-advantage claims.
  - Ensure non-degenerate candidate spaces exist where reallocation actually faces non-trivial risk–utility–churn trade-offs, or explicitly document and exclude zero-choice strata.
- **Acceptance criteria:** `docs/research/TASK_PROXY_AND_TOPOLOGY_AUDIT.md` plus programmatic audit test(s) verifying zero-grant rejection and exact candidate-space cardinality/non-degeneracy per family; full suite green; committed and pushed.

### P5 — Freeze Confirmatory Experiment Plan & Storage Projection (`RBCO-158`)
- **Scope:** Measure representative serialized chunks for the candidate matrix (following `EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md` stop rule: project storage from measured bytes before any bulk generation, verify it fits hardware/storage limits without manufacturing data). Freeze the confirmatory experiment config(s) under `configs/`: exact methods (7), graph families (with P4 exclusions explicit), sizes, seeds (with pilot variance check), risk/uncertainty budgets, attacker modes, metrics (feasibility, certified risk, task utility, reconfiguration cost, runtime, peak memory, resource-limited rate), statistical tests (paired differences, justified CIs, Holm correction, effect sizes), and exclusions.
- **Acceptance criteria:** Checked-in `configs/confirmatory_plan.json` (and pilot/storage scripts + `docs/development/CONFIRMATORY_EXPERIMENT_PLAN.md`), measured storage projection documented, full suite green, committed and pushed.

### P6 — Run Confirmatory Matrix (Resumably) (`RBCO-159`)
- **Scope:** Execute the frozen confirmatory matrix using the resumable runner (outside git for large/raw artifacts if needed, with compact reproducible summary/manifests). Instrument and report feasibility, certified lower/upper risk bounds, empirical/simulated compromise frequency, task utility, reconfiguration cost, optimization runtime, peak memory, and resource-limited rate across all strata.
- **Acceptance criteria:** Confirmatory run completes with valid manifest, `rbco validate` and `rbco verify` passing on stored run(s), summary metrics recorded in `docs/development/CONFIRMATORY_RESULTS_SUMMARY.md`, full suite green, committed and pushed.

### P7 — Statistical Analysis, Ablations & Sensitivity (`RBCO-160`)
- **Scope:** Run paired comparisons within strata, justified 95% CIs, Holm multiple-comparison correction, paired effect sizes (`d_z` and rank-biserial), plus ablations (uncertainty radius/budget $\Gamma_U$ sweeps, $\lambda$ churn trade-off, static vs receding-horizon, bound vs Monte Carlo) and sensitivity analysis (including uncertainty-set misspecification). Keep all negative/null/resource-limited results intact.
- **Acceptance criteria:** Automated analysis script + `docs/research/STATISTICAL_AND_ABLATION_ANALYSIS.md` with full tables and negative results preserved, tests passing, committed and pushed.

### P8 — Scripted Publication Figures & Tables (`RBCO-161`)
- **Scope:** Generate all manuscript SVG/PDF/PNG figures and LaTeX tables directly by script from the stored confirmatory/ablation results (zero hand-edited numbers).
- **Acceptance criteria:** Script(s) + generated assets under `reports/assets/` (or configured output) verified against stored results, tests passing, committed and pushed.

### P9 — One-Command Clean-Clone Reproduction (`RBCO-162`)
- **Scope:** Ensure a single command reproduces the confirmatory/audit tables, figures, manifests, and SHA-256 checksums, and verify it end-to-end in a fresh temporary clean clone of the repository.
- **Acceptance criteria:** `scripts/reproduce_all.py` (or unified command) runs cleanly in a fresh `git clone` and passes manifest/checksum verification; verification log/doc committed and pushed.

### P10 — Docker Build & Live Browser Command Center Verification (`RBCO-163`)
- **Scope:** Build and run the pinned Docker Compose deployment (`docker compose up --build -d`), verify `/api/health`, run a controller trace inside the container, open the A–H Command Center in a real browser (via browser subagent), exercise views A–H, and save screenshots as verification artifacts.
- **Acceptance criteria:** Container builds and passes healthcheck; real browser inspection verifies all A–H views render from stored checksummed events with zero console/page errors; screenshots saved and documented; committed and pushed.

### P11 — Evaluation, Limitations, Reproducibility & Claims Audit (`RBCO-164`)
- **Scope:** Write complete IEEE-style Evaluation, Limitations, and Reproducibility manuscript sections (`docs/research/RBCO_MANUSCRIPT_DRAFT.md`), plus a strict Claims Audit (`docs/research/CLAIMS_AUDIT.md`) mapping every scientific/engineering claim to an observed result, proof/certificate, or verified citation, with explicit evidence class tags.
- **Acceptance criteria:** Every claim traced; no unsupported formal/empirical claims; consistency tests passing; committed and pushed.

### P12 — Honest IEEE TIFS Readiness Review (`RBCO-165`)
- **Scope:** Write an unflinching IEEE TIFS readiness review (`docs/research/IEEE_TIFS_READINESS_REVIEW.md`) detailing reviewer weaknesses (e.g., synthetic M1 fidelity gap, small exact BnB coordinate ceiling, proxy utility, missing MILP/GPU scale), what to add before submission, and what to drop/descope. Do not promise acceptance.
- **Acceptance criteria:** Complete review + final `HANDOFF.md` + refreshed `project_status.py` (`90/90` + all post-90 milestones documented), full suite green, `check_repository.py` 10/10 PASS, committed and pushed.
