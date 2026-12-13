# RBCO Engineering Handoff

## Current — RBCO-166

P11 scoped evaluation drafted. Next: readiness review, scope ledger, final full suite and clean clone.

## Milestone log

- RBCO-166 Evaluation manuscript and bounded claims audit — docs/research/CLAIMS_AUDIT.md; 12000 witness checks and raw counter assertions passed.


- RBCO-165 Browser replay evidence and Docker integration gate (image unverified) — docs/development/deployment.md; host Chromium 131 A-H passed; no Docker CLI or engine.


- RBCO-164 Offline scientific and artifact reproduction — scripts/reproduce_service.py; isolated CPython replay and checksum verification passed.


- RBCO-163 Generate four SVG figures and four TeX tables from stored outcomes — scripts/service_figures.py; Figure regeneration test passed; PNG and PDF exports rendered via Chromium 131.


- RBCO-162 Paired inference, ties and sensitivity diagnostics — docs/research/STATISTICAL_AND_ABLATION_ANALYSIS.md; 3 analysis tests; 96 tests and 256 stratum summaries.


- RBCO-161 Resumable study and verified compact outcomes — reports/service/manifest.json; 800 inputs replayed, 12800 rows, archive integrity and resume tests.


- RBCO-160 Freeze service-v2 protocol, methods and compact pilot — docs/development/CONFIRMATORY_EXPERIMENT_PLAN.md; 192 pilot cells; service and policy tests.


- RBCO-159 Independent service and exact two-step certificate — docs/research/TASK_PROXY_AND_TOPOLOGY_AUDIT.md; 4 service tests passed.

## Recovery and verification

- Clean start at 98a5708, equal to origin/main. Fetched full history for
  ledger validation. P1–P3 are already committed (a84a38f, 11b261f, 98a5708).
  Reviewed the brief text, Diagram 04, storage proposal, progress and handoff.
  Prior Windows tasks are not running in this checkout.
- Initial Linux discovery without NumPy: 1,454 tests, nine failures and five
  errors. Installed editable RBCO and NumPy 2.4.6 in ignored .venv. Repaired
  Windows-only test, local-backup link and editable metadata digest pollution.
  Six historical objects (061–066) absent even after unshallowing: matched
  unique subjects and changed paths to reachable commits, preserving old IDs.
  Added missing test links. Historical probes are not individually re-run.
- Current gate: see `docs/development/RBCO_STATUS_TEST_SNAPSHOT.json` for
  the full-suite verdict and digest. Run `python scripts/project_status.py --refresh`
  then `python scripts/check_repository.py` using the installed environment.
  Count a follow-up only after its passing gate and verified remote commit.
- P4: `docs/research/TASK_PROXY_AND_TOPOLOGY_AUDIT.md` and
  `tests/test_experiments/test_task_proxy.py`. Four focused tests passed.
  No confirmatory output produced. RBCO-157 pushed and verified at e55eb37 (1,492 tests, 10 checks).
  Resolve the claim boundary first: all feasible utility scores equal one;
  static zero-risk optima are common. No real task or dynamic utility claim.
  Account for invalid topology seeds and pre-solver size rejection explicitly.
  Only random, centrality and worst-case are named strategies today; no
  substitute for missing strategies or trace data. The two matrix proposals
  disagree and neither is frozen. Measure before bulk generation.

- RBCO-158 preflight: `docs/development/MATRIX_PREFLIGHT.md` and
  `scripts/preflight_matrix.py --sample`. 142/150 upper-tier inputs fail
  generation. P5 is **not frozen**. Decide on independent task rewards vs
  risk/churn-only scope, revise size support, and complete representative
  storage and precision pilots before the next milestone (RBCO-159).
  The existing reproduction script is not proof of clean-clone reproduction.

## Programme and acceptance criteria (P1–P3 historical records)

### P1 — Gap Map, Status Generator, Ledger & Test Repair (`RBCO-154`) — COMPLETED
- Repaired the 5 stale 5-method test assertions (`tests/test_command_center/test_compare.py`, `tests/test_experiments/test_verify_run.py`, `tests/test_figures/test_report.py`) to align with `REGISTERED_METHOD_ORDER` (7 methods).
- Closed all 8 open rows in `docs/development/RBCO_90_MILESTONE_LEDGER.json` (`RBCO-141`, `RBCO-142`, `RBCO-143`, `RBCO-144`, `RBCO-145`, `RBCO-146`, `RBCO-150`, `RBCO-152`) with verified commits and passing test paths (`90/90` accepted).
- Reconciled `scripts/project_status.py` (existing paths only in `DELIVERABLES`, registry status line), `tests/test_project_status.py`, and `docs/reference/SPECIFICATION_GAP_MAP.md`.
- Verified via `scripts/project_status.py --refresh` (full suite) and `scripts/check_repository.py`.

### P2 — Literature Check with Verified Citations (`RBCO-155`) — COMPLETED
- Created `docs/research/RELATED_WORK_AND_NOVELTY_REVIEW.md` with 14 primary references directly opened and verified via `arxiv.org`, `ojs.aaai.org`, and `api.crossref.org` (multi-agent prompt infection/authorization, LLM capability isolation, attack graphs, POMDP cyber defense, chance-constrained POMDPs, Bertsimas–Sim budgeted robustness, and Bernstein global optimization).
- Documented closest prior work comparisons (ATAG, AgentCap/CaMeL, Miehling et al., RAO*, Bertsimas–Sim, Titi & Garloff) and an honest novelty statement scoped strictly to implemented code.
- Updated `scripts/project_status.py` and verified via `--refresh` and `scripts/check_repository.py`.

### P3 — Interval-Coverage Gap Resolution (`RBCO-156`) — COMPLETED
- Documented assumptions, deterministic Bernstein certificate guarantees vs non-guarantees (coordinate ceiling, root-only fallback, `resource_limit`, float64-to-Fraction boundary, M1/fixed-$S_0$ scope) in `docs/research/INTERVAL_COVERAGE_ANALYSIS.md`.
- Added `student_t_quantile`, `student_t_interval`, and `studentized_bootstrap_interval` to `src/rbco/experiments/statistics.py`, plus `src/rbco/experiments/coverage.py` and `scripts/run_coverage_study.py`.
- Ran 1000-trial empirical 95% coverage study across $n \in \{10, 20, 30, 50\}$ and five bounded distributions, showing why normal-z and percentile bootstrap undercover (`0.921–0.929` at $n=30$ under skew/zero-inflation) while `student_t` + `studentized_bootstrap` at $n \ge 30$ restore ~93–97.5% coverage at practical widths.
- Added `tests/test_risk/test_bruteforce_crosscheck.py` and `tests/test_experiments/test_coverage.py`, cross-checking BnB/Bernstein/interval enclosures against exhaustive grid, polytope vertex enumeration, and analytical KKT optima.

### P4 — Synthetic Task Proxy & Topology Choice Validation (`RBCO-157`, see gate above)
- **Scope:** Audit `src/rbco/experiments/runner.py::_problem_for` (`one-active-grant-per-transition-v1`) and all scenario generators (`chain`, `fanout`, `layered`, `mesh`, `erdos-renyi`, `barabasi-albert`, `watts-strogatz`, `stochastic-block`):
  - Verify zero-grant schedules are rejected as invalid when task requirements exist.
  - Formally identify which graph families / parameterizations have trivial or single-choice candidate spaces (e.g., `fanout` where `agent-0` owns every edge so only `{('agent-0', 'invoke')}` exists -> `schedule_count == 1` -> zero allocation choice; check `layered` too!) so they are excluded from optimizer-advantage claims.
  - Ensure non-degenerate candidate spaces exist where reallocation actually faces non-trivial risk–utility–churn trade-offs, or explicitly document and exclude zero-choice strata.
- **Acceptance criteria:** `TASK_PROXY_AND_TOPOLOGY_AUDIT.md` (under `docs/research/`) plus programmatic audit test(s) verifying zero-grant rejection and exact candidate-space cardinality/non-degeneracy per family; full suite green; committed and pushed.

### P5 — Freeze Confirmatory Experiment Plan & Storage Projection (`RBCO-159`)
- **Scope:** Measure representative serialized chunks for the candidate matrix (following `EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md` stop rule: project storage from measured bytes before any bulk generation, verify it fits hardware/storage limits without manufacturing data). Freeze the confirmatory experiment config(s) under `configs/`: exact methods (7), graph families (with P4 exclusions explicit), sizes, seeds (with pilot variance check), risk/uncertainty budgets, attacker modes, metrics (feasibility, certified risk, task utility, reconfiguration cost, runtime, peak memory, resource-limited rate), statistical tests (paired differences, justified CIs, Holm correction, effect sizes), and exclusions.
- **Acceptance criteria:** Checked-in `configs/confirmatory_plan.json` (and pilot/storage scripts + `CONFIRMATORY_EXPERIMENT_PLAN.md` under `docs/development/`), measured storage projection documented, full suite green, committed and pushed.

### P6 — Run Confirmatory Matrix (Resumably) (`RBCO-160`)
- **Scope:** Execute the frozen confirmatory matrix using the resumable runner (outside git for large/raw artifacts if needed, with compact reproducible summary/manifests). Instrument and report feasibility, certified lower/upper risk bounds, empirical/simulated compromise frequency, task utility, reconfiguration cost, optimization runtime, peak memory, and resource-limited rate across all strata.
- **Acceptance criteria:** Confirmatory run completes with valid manifest, `rbco validate` and `rbco verify` passing on stored run(s), summary metrics recorded in `CONFIRMATORY_RESULTS_SUMMARY.md` (under `docs/development/`), full suite green, committed and pushed.

### P7 — Statistical Analysis, Ablations & Sensitivity (`RBCO-161`)
- **Scope:** Run paired comparisons within strata, justified 95% CIs, Holm multiple-comparison correction, paired effect sizes (`d_z` and rank-biserial), plus ablations (uncertainty radius/budget $\Gamma_U$ sweeps, $\lambda$ churn trade-off, static vs receding-horizon, bound vs Monte Carlo) and sensitivity analysis (including uncertainty-set misspecification). Keep all negative/null/resource-limited results intact.
- **Acceptance criteria:** Automated analysis script + `STATISTICAL_AND_ABLATION_ANALYSIS.md` (under `docs/research/`) with full tables and negative results preserved, tests passing, committed and pushed.

### P8 — Scripted Publication Figures & Tables (`RBCO-162`)
- **Scope:** Generate all manuscript SVG/PDF/PNG figures and LaTeX tables directly by script from the stored confirmatory/ablation results (zero hand-edited numbers).
- **Acceptance criteria:** Script(s) + generated assets under `reports/assets/` (or configured output) verified against stored results, tests passing, committed and pushed.

### P9 — One-Command Clean-Clone Reproduction (`RBCO-163`)
- **Scope:** Ensure a single command reproduces the confirmatory/audit tables, figures, manifests, and SHA-256 checksums, and verify it end-to-end in a fresh temporary clean clone of the repository.
- **Acceptance criteria:** `scripts/reproduce_all.py` (or unified command) runs cleanly in a fresh `git clone` and passes manifest/checksum verification; verification log/doc committed and pushed.

### P10 — Docker Build & Live Browser Command Center Verification (`RBCO-164`)
- **Scope:** Build and run the pinned Docker Compose deployment (`docker compose up --build -d`), verify `/api/health`, run a controller trace inside the container, open the A–H Command Center in a real browser (via browser subagent), exercise views A–H, and save screenshots as verification artifacts.
- **Acceptance criteria:** Container builds and passes healthcheck; real browser inspection verifies all A–H views render from stored checksummed events with zero console/page errors; screenshots saved and documented; committed and pushed.

### P11 — Evaluation, Limitations, Reproducibility & Claims Audit (`RBCO-165`)
- **Scope:** Write complete IEEE-style Evaluation, Limitations, and Reproducibility manuscript sections (`RBCO_MANUSCRIPT_DRAFT.md` under `docs/research/`), plus a strict Claims Audit (`CLAIMS_AUDIT.md` under `docs/research/`) mapping every scientific/engineering claim to an observed result, proof/certificate, or verified citation, with explicit evidence class tags.
- **Acceptance criteria:** Every claim traced; no unsupported formal/empirical claims; consistency tests passing; committed and pushed.

### P12 — Honest IEEE TIFS Readiness Review (`RBCO-166`)
- **Scope:** Write an unflinching IEEE TIFS readiness review (`IEEE_TIFS_READINESS_REVIEW.md` under `docs/research/`) detailing reviewer weaknesses (e.g., synthetic M1 fidelity gap, small exact BnB coordinate ceiling, proxy utility, missing MILP/GPU scale), what to add before submission, and what to drop/descope. Do not promise acceptance.
- **Acceptance criteria:** Complete review + final `HANDOFF.md` + refreshed `project_status.py` (`90/90` + all post-90 milestones documented), full suite green, `check_repository.py` 10/10 PASS, committed and pushed.
