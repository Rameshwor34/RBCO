# RBCO × Kilobuff Desktop — six-page work order

**Audience:** Kilobuff Desktop (autonomous coding agent).
**Repository:** `C:\Users\LENOVO\Desktop\RBCO`, branch `main`, HEAD `e523353` (merge of PR #3), latest milestone `RBCO-174`, 2026-12-13.
**Read this whole file before the first edit.** It is the contract, the target, the ledger and the backlog.

---

## Page 1 — Operating contract

### 1.1 Mission

RBCO already computes exact risk on small instances, runs a frozen synthetic service study, and ships an interactive 3D studio. The mission now is to make the studio a **credible simulation engine**: every number on screen carries its evidence class, every run is reproducible from a stored artifact, and no claim outruns what the code computes. Do not weaken a check to make a screen look better.

### 1.2 Non-negotiables

1. **One logical change per commit.** Subject `type: imperative summary` (`add:`, `fix:`, `refactor:`, `docs:`, `test:`). Body carries the milestone id `RBCO-NNN` on its own line. No empty commits. No force-push. No history rewrite.
2. **Failing test first** for every behaviour change. Write the acceptance test, watch it fail for the right reason, then implement the minimum that passes.
3. **No silent substitution.** If a policy, metric or flag is not implemented, the code refuses or labels it. Never map an unimplemented option onto a different one.
4. **Backward compatibility.** `results.csv` v1/v2/v3, `manifest.json`, the archived service revision and its scientific hash must keep replaying. Add fields; do not rename or reorder existing ones. Never silently update the archived digest.
5. **Exactness rule.** Feasibility, box bounds and gap comparisons use `fractions.Fraction`. Probabilities are stored floats; exactness is relative to `Fraction.from_float` of the stored value. State this wherever a number is shown.
6. **Evidence classes.** Every metric is one of: `exact-certificate`, `analytical-bound`, `simulation-estimate`, `observed-measurement`, `assumption`. A Monte Carlo estimate is never described as a guarantee. The studio currently shows a Hoeffding half-width; that is a simulation estimate, not a certificate.
7. **Never stage** `tests/test_risk/test_robust_objective.py.step2.8.19-pre-zero-width-20261203-170257.bak` or anything under `tmp/`.
8. **Do not hand-edit generated docs.** `docs/EXPANSION_BACKLOG.md` and `docs/development/RBCO_90_MILESTONE_PROGRESS.md` come from `scripts/project_status.py`. Regenerate with `--refresh`.

### 1.3 Gate before every push

```bash
PATH="/c/Users/LENOVO/Desktop/RBCO/.venv/Scripts:$PATH" python -m unittest discover -s tests -p 'test_<area>*.py' -v
PATH="/c/Users/LENOVO/Desktop/RBCO/.venv/Scripts:$PATH" python -m unittest discover -s tests
python scripts/check_repository.py      # expect 10 passed, 0 failed
git diff --check                        # expect empty (LF→CRLF warnings are harmless)
```

Push only when all four pass and `git status --short` shows nothing unintended. If a check fails, fix the cause. Do not skip, weaken or hide it.

### 1.4 Push protocol — two remotes, frequent

Only `origin` (`https://github.com/Rameshwor34/RBCO.git`) exists today. Add the user's own mirror once, then push both after **every** green gate:

```bash
git remote add mirror <USER_MIRROR_URL>          # once; ask the user for the URL
git fetch origin && git rebase origin/main       # upstream receives PR merges
git push origin main && git push mirror main
```

Use a retry loop (4 attempts, 3 s apart) for network failures. Never push a red tree. Never push a partial gate. Upstream merges arrive as PRs; always fetch and rebase before pushing, and never force.

**Significant bound.** A bound is significant when a claim becomes newly checkable: a new certificate class, a new experiment stratum, a new UI surface that reads real stored data, a completed audit. At each bound:

```bash
git tag -a bound-<NNN> -m "bound <NNN>: <what is now checkable>"
git push origin bound-<NNN> && git push mirror bound-<NNN>
```

Target cadence: one commit per 30–90 minutes, one push per commit, one tag per bound.

### 1.5 Reporting

After each push, write three lines: what changed, what the gate showed (test count, check verdict), what is next. Do not claim a UI behaviour you did not see render. If you could not open a browser, say so.

---

## Page 2 — End goal and UI specification

### 2.1 What "credible simulation engine" must mean

The engine must answer, end to end and on demand: *given this agent network, this capability schedule and this uncertainty budget, what is the worst-case compromise probability, which schedule should we run, and how do we know the number is right?* Six layers, each with a stored artifact:

| Layer | Responsibility | Artifact |
|---|---|---|
| Scenario compiler | Build a validated graph from a preset, seed, size and topology | run config |
| Simulator | Synchronous transition, persistent compromise, authorized attempts, sampled outcomes | run frames |
| Risk engine | Exact fixed-tensor risk, Möbius polynomial, Bernstein bounds, branch and bound, certificate, four independent audits | certificate JSON |
| Optimizer | Certified finite-candidate schedule search, utility/churn objective, fallback | selection fields |
| Controller | Receding horizon replan from observed state, per-step grants, risk interval | `events.jsonl` |
| Study + statistics | Frozen protocol, resumable grid, replay, paired tests, coverage | `results.csv`, report, figures |

Credibility rules the UI must enforce:

- A number without an evidence class is not shown.
- A certificate is shown with its partition, gap, witness and digest, and with the four audit verdicts.
- A run is shown with revision, config SHA-256, seeds, solver versions and hardware probe.
- A screen that cannot get real data shows an explicit empty state, never a placeholder number.
- No arithmetic in the browser beyond formatting and projection. The server computes; the page renders.

### 2.2 Current studio and the required additions

The studio (`src/rbco_studio`) has four pages: **Simulation** (3D orbitable canvas, playback, event log, risk monitor with Hoeffding half-width), **Network editor** (add node, edit links, save draft), **Experiments** (three policies, paired streams, 1,024 trials), **Run history** (saved runs, controller replay, classic A–H link). It is exploratory and separate from the frozen benchmark. Keep it that way.

Add these surfaces, in this order:

1. **Evidence badge system.** One component, one vocabulary. Every numeric tile, table cell and chart axis carries a badge: `certificate`, `bound`, `estimate`, `observed`, `assumption`. Hovering or focusing shows the definition and the source field. A test fails if a numeric element lacks a badge.
2. **Certificate panel.** For graphs inside the caps (8 coordinates for branch and bound, 16 for the exact evaluator), call the robust optimizer and show: risk interval, gap, status, partition size, witness `d*`, polynomial digest, and the four audit verdicts as separate badges. Above the cap, show the refusal and the reason. Never substitute the Monte Carlo estimate silently.
3. **What-if optimizer view.** Candidate schedules ranked by risk, task utility and reconfiguration cost; the chosen schedule; the rejected alternatives with their binding constraint. Reads stored selection fields; no client-side scoring.
4. **Limits and resource-limit taxonomy.** A permanent panel listing the coordinate caps, the 256-schedule candidate cap, float storage, no calibration, no MILP, no recursive feasibility, single-machine timings. Distinguish `infeasible`, `resource_limit` and `unknown` in every status cell.
5. **Provenance and export.** Revision, run SHA-256, config hash, seeds, NumPy version, reproduction command, and a bundle export with `checksums.sha256`.
6. **Stored study browser.** Browse the frozen service study: 800 inputs, 12,800 rows, strata, paired differences, negative results, figures. Read-only; no recomputation in the browser.
7. **Live job stream.** Long runs report progress by polling or server-sent events, with cancel. No fake progress bars.
8. **Accessibility and failure states.** Tab order, focus rings, `aria-live` errors, empty states for every panel, 360 px layout, colour never the only signal.

### 2.3 UI engineering rules

- Keep the server dependency-free: standard library only, loopback by default, token-guarded POST, 16 KiB request cap, one lock around the engine.
- Routes stay explicit and testable. Add `/studio/certificate`, `/studio/whatif`, `/studio/limits`, `/studio/study`, `/studio/jobs/{id}`.
- Every endpoint returns `{"error": "..."}` with a non-200 status on failure. The page shows the message verbatim; it never swallows it.
- Tests: one router test per endpoint (happy path, unknown id, malformed artifact), one DOM-free test per panel asserting the data contract, one test that the limits panel matches the code constants, one test that every numeric element carries a badge.
- No CDN, no build step, no framework. One HTML file, one CSS file, ES modules.

---

## Page 3 — Work done so far (1 of 2)

### 3.1 Programme state

- 90/90 historical milestones accepted in `docs/development/RBCO_90_MILESTONE_LEDGER.json`; the ledger verifies commit and path presence, not scientific validity.
- Post-90 milestones `RBCO-154` … `RBCO-174` are recorded in the ledger `follow_up` section and in `HANDOFF.md`.
- Latest: `RBCO-174` (README studio walkthrough), `RBCO-173` (hosted studio verification), `RBCO-172` (interactive studio), `RBCO-171` (demo gallery), `RBCO-170` (Docker gate closed), `RBCO-169` (two containers, persistent traces, browser), `RBCO-167` (readiness review), `RBCO-166` (claims audit), `RBCO-164` (offline reproduction), `RBCO-163` (figures and tables), `RBCO-162` (paired inference), `RBCO-161` (800 inputs, 12,800 rows), `RBCO-160` (frozen service-v2 plan), `RBCO-159` (task audit, exact two-step certificate), `RBCO-158` (storage pilot), `RBCO-157` (task proxy audit).
- Reference bundle: brief PDF in-tree, SHA-256 verified; 8/8 target diagrams hash-verified; gap map at `docs/reference/SPECIFICATION_GAP_MAP.md`.

### 3.2 WP1 — model and proof obligations

- Typed model: nodes `agent`, `tool`, `api`, `memory`, `database`, `protected_resource`; snapshots `G_t` with propagation edges, relationship edges, fixed per-transition probabilities.
- Synchronous semantics: an attempt fires only if the source is compromised at the start of the transition and the capability owner holds the grant; newly compromised nodes wait one transition; compromise persists; the terminal snapshot adds no transition.
- Protected event: "protected resource compromised at some time in `0..H`", including initial and terminal states.
- Uncertainty set: `p_i = p̂_i + (p̄_i − p̂_i)·d_i`, `0 ≤ d_i ≤ 1`, `Σ d_i ≤ Γ_U`, one horizon-wide budget over all edge-time coordinates.
- Robust risk `max_d R(d)` is multilinear, coordinate-wise nondecreasing, continuous, **not convex**. Permanent regression fixture: `max_{d1+d2≤1} d1·d2 = 1/4` at `(1/2, 1/2)` while every vertex gives 0.
- Proof review (`docs/research/WP1_PROOF_OBLIGATION_REVIEW.md`): upper-envelope dominance and fixed-input M1 monotonicity are conditional; the fixed-foothold walk bound and the restricted Set Cover reduction carry explicit assumptions; general dynamic-allocation hardness is open.

### 3.3 WP2 — simulator and risk engine

- Exact fixed-tensor evaluation in `src/rbco/risk/exact.py`; Möbius transform to a polynomial in `d`; Bernstein box bounds; branch and bound with rational certificates; partition audit; leaf-bound check; result validation. Four independent verification layers, none a wrapper around the optimizer's own conclusion.
- Caps: `DEFAULT_MAX_BNB_COORDINATES = 8`, exact evaluator 16, 4096 nodes.
- Monte Carlo: batched NumPy estimator (`src/rbco/risk/vectorized.py`) with a documented walk bound (`src/rbco/risk/walk_bound.py`), conditional on M1 and a fixed foothold.
- Cross-checks: exhaustive grid, polytope vertex enumeration, analytical KKT optima (`tests/test_risk/test_bruteforce_crosscheck.py`).
- Coverage study: 1000 trials, `n ∈ {10,20,30,50}`, five bounded distributions. Normal-z and percentile bootstrap undercover (0.921–0.929 at `n = 30` under skew and zero-inflation); student-t and studentized bootstrap restore 93–97.5% at `n ≥ 30`. Documented in `docs/research/INTERVAL_COVERAGE_ANALYSIS.md`.

### 3.4 WP3 — optimizer and controller

- Finite-candidate search over supplied schedules, exact certification per candidate, cap 256 schedules, utility/churn objective.
- Receding-horizon controller (`src/rbco/reallocation/controller.py`): replans from observed state, applies the one-active-grant-per-transition proxy, records fallback status.
- Checksummed JSONL event log (`src/rbco/reallocation/events.py`): graph, exact risk fractions, grants, sampled outcomes, provenance. `rbco trace` validates and prints per-step grants, risk interval, fallback and evidence class.
- Not implemented: the brief's MILP/cut loop, critical-task fallback, recursive-feasibility guarantee, policy-level risk bound.

---

## Page 4 — Work done so far (2 of 2)

### 4.1 WP4 — study, baselines, statistics

- Baseline registry: B1 `static`, B2 `centrality-hardening`, B3 `greedy`, B4 `sample-average`, B5 `static-robust`, B6 `risk-agnostic`, plus `robust-certified`. `rbco baselines` prints the labels and validates the label→name map.
- Task audit (`docs/research/TASK_PROXY_AND_TOPOLOGY_AUDIT.md`): the old one-active-grant proxy is a control; the service-v2 model has independent rewards, eligibility and change costs; degenerate families are excluded from optimizer-advantage claims.
- Frozen protocol (`docs/development/CONFIRMATORY_EXPERIMENT_PLAN.md`, `configs/confirmatory_plan.json`): 800 inputs, 12,800 rows, 96 tests, 256 stratum summaries, disjoint pilot, frozen before outcomes.
- Results (`docs/development/CONFIRMATORY_RESULTS_SUMMARY.md`): 435 positive primary differences, 365 ties; 717 of 800 selected pairs have zero risk; 70 dynamic versus 62 fixed stress failures; 32 misses; zero resource limits.
- Statistics (`docs/research/STATISTICAL_AND_ABLATION_ANALYSIS.md`): paired differences, Holm correction, bounded intervals, sign tests, effect sizes, sensitivity diagnostics; all null and negative results kept.
- Reproduction: `scripts/reproduce_service.py` verifies all 800 inputs, 12,800 rows and canonical assets from a clean checkout; scientific hash `f1d1849aaf7cbb3ace3e2d58a412403065d33f792da03171e6f37cd73b47cb39`; see `docs/development/SERVICE_REPRODUCTION.md`.
- Figures and tables: four SVG figures and four TeX tables generated from stored outcomes (`scripts/service_figures.py`); PNG and PDF exports rendered via Chromium 131.

### 4.2 WP5 — studio, Command Center, deployment

- Studio (`src/rbco_studio`): `engine.py` (bounded synthetic M1 laboratory, 1,024 trials, three policies, Hoeffding half-width), `controller.py` (launch and spatial replay), `server.py` (token-guarded, loopback, one lock), `templates.py` (presets), `web/` (index, scene, studio, icons, CSS).
- Studio pages: Simulation, Network editor, Experiments, Run history. Keyboard shortcuts F, C, Space. Classic A–H Command Center remains at `/classic`.
- Command Center (`src/rbco/command_center`): dependency-free JSON router, read-only `RunStore`, scenario payloads, diagnostics, attacker-selected footholds, run comparison, Markdown reports, backend projection.
- CLI: `info`, `run`, `replay`, `validate`, `validate-uncertainty`, `compare`, `verify`, `diagnose`, `certificate`, `control`, `trace`, `baselines`, `report`, `assets`, `bundle`, `serve`.
- Deployment: `Dockerfile`, `.dockerignore`, `compose.yaml`, pinned versions, loopback host port, health probe. Hosted Ubuntu verification passed at `d914120` (run 49073759264) and studio CI at `4818a68` (run 49077723404); receipts in `reports/verification/docker.json` and `reports/verification/studio-docker.json`. Windows Desktop launch and visual review remain local checks. No published image.

### 4.3 WP6 — manuscript and audit

- `docs/research/RBCO_MANUSCRIPT_DRAFT.md`: evaluation draft, not a submission.
- `docs/research/CLAIMS_AUDIT.md`: C1–C12, each assertion with class (A/N/S/O/D), verification route and boundary. 12,000 exact witness checks and raw counter assertions passed.
- `docs/research/IEEE_TIFS_READINESS_REVIEW.md`: eight ordered reviewer objections, editorial disposition, and the release-versus-submission split. Decision: retain as a reproducible small-instance research artifact; do not submit.
- `docs/research/RELATED_WORK_AND_NOVELTY_REVIEW.md`: 14 primary references opened and verified; novelty scoped to implemented code; not a systematic review.

### 4.4 Known defects and debt

- The studio risk headline is a Monte Carlo estimate with a Hoeffding half-width; no certificate is shown anywhere in the studio.
- No evidence-class badge system; the classic dashboard shows evidence text, the studio does not.
- No what-if optimizer view, no certificate inspector, no limits panel, no stored-study browser, no live job stream.
- `frontend/` at the repository root is empty; the real frontend lives in `src/rbco_studio/web/` and `src/rbco/command_center/frontend.py`. Remove the empty directory.
- Only one git remote; the mirror is not configured.
- No continuous-integration workflow in the repository; hosted verification ran as a one-off.
- Windows Desktop launch and visual review of the studio are unrecorded.

---

## Page 5 — Work remaining (1 of 2): scientific credibility

These close the readiness-review objections. Each is one or more commits with its own failing test and push. Do not reorder: later items depend on the workload family in R1.

### R1 — Workload family that sometimes requires exposure

- Add a service workload where constraints sometimes force a risky grant; the current family lets a zero-risk pair always exist (717 of 800 pairs).
- Report the full distribution of feasible, infeasible and uncertified instances. Never filter on the proposed method's results.
- Keep the current family as a sanity check.
- Deliverable: a new frozen protocol revision, its config, and a results summary that states the distribution.

### R2 — Held-out evaluation endpoint

- Define an independent evaluation loss: service loss under a separately calibrated model, including the cost of refusing or delaying work.
- Compare against the best feasible static and greedy policies with identical information and budgets.
- Predeclare a practical equivalence margin before any equivalence test.
- Deliverable: protocol section, analysis script, results table with the margin.

### R3 — Calibration and trace adapter

- Build an adapter for rights-cleared workflow traces with stable identifiers, timestamps, task outcomes and independently labelled security outcomes.
- Separate tuning and evaluation by workflow, not by repeated draws from one workflow.
- Report calibration curves, uncertainty-set inclusion and failures on held-out workflows.
- Document consent, redaction, retention and release constraints.
- If no rights-cleared trace exists, record that fact and stop. Do not synthesise a substitute and call it calibration.

### R4 — Policy-level risk bound

- Condition on observations, allocate remaining risk across histories, and handle unverified fallback explicitly.
- Check the bound by exhaustive small policy trees.
- Until then, keep online results simulation-only and say so in the UI.
- Deliverable: derivation document, exhaustive-tree test, and a labelled status in the studio.

### R5 — Uncertainty-set sensitivity

- Add sensitivity to correlated attempts, delayed detection and systematic calibration error.
- Report the negative stress result (70 dynamic versus 62 fixed failures) prominently.
- Never select a radius on the final evaluation set.
- Deliverable: sensitivity section with tables and the negative result intact.

### R6 — Scaling grid

- Measure time, RSS, certificate gap and limit rate across horizon, sparsity, candidate count and uncertainty dimension on a separate grid.
- Compare a scalable conservative approximation with the exact oracle on overlapping sizes.
- GPU work only if end-to-end measurements, including transfers and precision, justify it.
- Deliverable: scaling script, CSV with provenance lines, and an analysis document.

### R7 — Statistics hardening

- Treat seeds within a stratum as correlated, not independent workflows.
- Randomise timing order; design for precision under ties.
- Report adjusted rejections against greedy, nominal and sample-CVaR, and state that a non-rejection is not equivalence.
- Deliverable: revised analysis with the corrected assumptions and a limitations paragraph.

### R8 — Source-grounded novelty comparison

- Re-open every comparative source; record the precise passage and date.
- Compare directly to attack-graph risk analysis, capability enforcement, chance-constrained planning and robust optimization on the same assumptions.
- If a reduction to a known formulation suffices, present it as application engineering.
- Deliverable: revised related-work section with a passage-level table.

---

## Page 6 — Work remaining (2 of 2): the studio as a simulation engine

Each item is a separate commit series. Do not start a UI surface before its data endpoint exists and is tested. Keep the studio exploratory and separate from the frozen benchmark.

### U1 — Evidence badge system

One component, five classes, one vocabulary. Badge every numeric tile, table cell and chart axis. Focus and hover show the definition and source field. Test: a scan of the rendered DOM fails if any numeric element lacks a badge.

### U2 — Certificate panel

Call the robust optimizer for graphs inside the caps. Show interval, gap, status, partition size, witness, digest and four audit badges. Above the cap, show the refusal and the reason. Test: a graph at 8 coordinates certifies; a graph at 9 refuses with the cap named; the Monte Carlo estimate is never shown in place of a certificate.

### U3 — What-if optimizer view

Rank candidate schedules by risk, utility and churn; show the chosen schedule and the binding constraint on each rejected alternative. Read stored selection fields only. Test: the ranking matches the stored CSV order and scores.

### U4 — Limits and status taxonomy

Generate the limits panel from code constants. Distinguish `infeasible`, `resource_limit` and `unknown` in every status cell. Test: the panel and the constants agree; each status renders its own label.

### U5 — Provenance and export

Revision, run SHA-256, config hash, seeds, NumPy version, reproduction command, bundle export with `checksums.sha256`. Test: export then verify round-trips; a tampered file fails verification.

### U6 — Stored study browser

Browse the frozen study: 800 inputs, 12,800 rows, strata, paired differences, negative results, figures. Read-only. Test: row counts and stratum counts match the stored manifest.

### U7 — Live job stream

Progress and cancel for long runs. No fake progress. Test: a cancelled job stops and reports `cancelled`; a finished job reports its stored run id.

### U8 — Accessibility and failure states

Tab order, focus rings, `aria-live` errors, empty states, 360 px layout, colour never the only signal. Test: every panel has an empty state; the 360 px layout has no horizontal scroll.

### E1 — Engine hardening

- Extend the service model to exposure-requiring workloads (R1) and keep the old proxy as a labelled control.
- Add a critical-task fallback path and label it.
- Add a resource-limit taxonomy so `resource_limit` is distinguishable from `infeasible` and `unknown`.
- Add a per-value evidence tag to every CSV field that can carry an estimate.
- Raise a cap only with a measured justification and a certificate-time budget.

### E2 — Credibility guards

- A test that fails if any studio numeric element lacks an evidence class.
- A test that fails if the limits panel and the code constants disagree.
- A test that fails if a stored run replays with a different method count than the registry.
- A test that fails if a manifest lacks any provenance field.
- A test that fails if the studio shows a certificate for a graph above the cap.

### Definition of done

1. R1–R8 deliverables exist with evidence paths, and the readiness review is re-run against them.
2. The studio serves every surface from real stored artifacts, with no placeholder numbers and no unlabelled number.
3. `python -m unittest discover -s tests` green; `scripts/check_repository.py` 10/10; `git diff --check` clean.
4. Every push went to both remotes; every significant bound is tagged.
5. The claims audit covers every new claim, and no claim exceeds its class.
6. `HANDOFF.md` states the true state, including what is still unverified.

### First ten commits

1. `test: assert every studio numeric element carries an evidence class` (failing).
2. `add: add the evidence badge component and its vocabulary`.
3. `add: expose the certificate endpoint for graphs inside the caps`.
4. `add: render the certificate panel with four audit badges`.
5. `add: refuse certificates above the coordinate cap with the reason`.
6. `add: expose the what-if ranking endpoint`.
7. `add: render the what-if optimizer view`.
8. `add: generate the limits panel from code constants`.
9. `test: assert the limits panel matches the code constants`.
10. `docs: record the studio evidence contract and the new endpoints`.

Push after each. Tag `bound-ui-1` after commit 5 and `bound-ui-2` after commit 9.
