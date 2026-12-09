# RBCO 90-milestone progress ledger

Maintained by the engineering programme. Only milestones whose commit
exists and whose verification passed are marked complete.

## 1. Repository state

| Item | Value |
|---|---|
| Repository | `C:\Users\LENOVO\Desktop\RBCO` |
| Branch | `main` |
| Remote | `origin` = `https://github.com/Rameshwor34/RBCO.git` |
| Author | `Rameshwor Poudel <p.rameshwarpoudel20342074@gmail.com>` |
| Python | `..\.venv\Scripts\python.exe` (CPython 3.12.10) |
| Supported test invocation | `..\.venv\Scripts\python.exe -m unittest discover -s tests` (editable install) |
| Also valid | `$env:PYTHONPATH = 'src'; ..\.venv\Scripts\python.exe -m unittest discover -s tests` |

Preserved and never staged: the `.bak` regression fixture under
`tests/test_risk/`, the local `MachineLearningCVE` CSVs, the two
`refs/backup/pre-publication-*` references, and
`refs/backup/pre-email-rewrite-20261207-222421` from the 2026-12-07
author-email rewrite.

## 2. Baseline measured at the start of this programme

- HEAD before this programme: `38bb514` (end of the 60-commit programme).
- `python -m unittest discover -s tests` full suite: **593 tests, OK**.
- `scripts/check_repository.py`: **7 passed, 0 failed**.

- First programme complete: 60 commits across 10 parts, all published to
  `origin/main`, all hashes recorded in
  `docs/development/RBCO_60_MILESTONE_FINAL_REPORT.md`.

## 3. Programme definition

See the programme instruction for the 30-phase × 3-commit definition.
The intended milestone range is RBCO-061 through RBCO-150. The first
programme covered RBCO-001 through RBCO-060. Cumulative target: 150.

## 4. Milestone ledger

| # | Phase | Milestone | Commit | Subject | Files | Tests | Status |
|---:|---|---|---|---|---|---|---|
| 1 | 1 | Model invariants contract and domain assertion | 0aa9fa0 | docs: add RBCO model invariants contract module | src/rbco/model.py, docs/development/RBCO_90_MILESTONE_PROGRESS.md | import + contract assertion probe (passed); full suite 593 OK | committed, published (origin/main includes fd33b40) |
| 2 | 1 | Structured model-domain validator | 1d4dafc | feat: add structured model-domain validation layer | src/rbco/model_validation.py | validation probe (passed); full suite 619 OK | committed, published (origin/main includes afe384e) |
| 3 | 1 | Independent small-instance model consistency fixtures | 7e3a973 | test: add independent RBCO model consistency fixtures | tests/test_risk/test_model_consistency.py | 26 new fixtures (passed); full suite 619 OK | committed, published (origin/main tip b744950) |
| 4 | 2 | Strengthen probability-domain validation at materialization boundary | 722e781 | fix: strengthen propagation probability domain validation | src/rbco/uncertainty/types.py | materialization probe (passed); full suite 636 OK | committed, published (origin/main includes a5179e8) |
| 5 | 2 | Strengthen probability-domain validation and exact normalization boundaries | a9a8de0 | test: cover exact probability boundary conditions | tests/test_risk/test_probability_boundaries.py | 17 new fixtures (passed); full suite 636 OK | committed, published (origin/main includes 8a96c52) |
| 6 | 2 | Document binary-float interpretation and exact rational guarantees | e793ff4 | docs: specify probability representation and exactness guarantees | docs/research/probability_representation.md | 1 doc (passed); full suite 636 OK | committed, published (origin/main includes e2777b1) |
| 7 | 3 | Propagation channel identity validation (replacement) | 54c175d | fix: validate propagation channel identity when requested | src/rbco/graphs/types.py, tests/test_propagation/test_channel_identity.py | 15 new fixtures (passed); full suite 651 OK | committed, published (origin/main includes 54c175d) |
| 8 | 3 | Independent temporal graph construction fixtures | 41e28bd | test: add independent temporal graph reference fixtures | tests/test_propagation/test_temporal_graph_reference.py | 10 new fixtures (passed); full suite 661 OK | committed, published (origin/main includes 41e28bd) |
| 9 | 3 | Temporal graph diagnostics | b315fdb | feat: add temporal propagation model diagnostics | src/rbco/graphs/diagnostics.py, tests/test_propagation/test_temporal_diagnostics.py | 14 new fixtures (passed); full suite 675 OK | committed, published (origin/main includes b315fdb) |
| 10 | 4 | Deterministic compromise-state identity | 34f261b | refactor: standardize compromise state representation | src/rbco/propagation/types.py, tests/test_propagation/test_state_identity.py | 17 new fixtures (passed); full suite 692 OK | committed, published (origin/main includes 34f261b) |
| 11 | 4 | Exhaustive small-state transition equivalence | e35bfab | test: verify exhaustive small-state transition equivalence | tests/test_propagation/test_exhaustive_transition.py | 6 fixtures, 96+128+16+32 enumerated cases (passed); full suite 698 OK | committed, published (origin/main includes e35bfab) |
| 12 | 4 | Explicit state-space resource accounting | 356406b | feat: add explicit state-space resource accounting | src/rbco/propagation/state_space.py, tests/test_propagation/test_state_space.py | 22 new fixtures (passed); full suite 720 OK | committed, published (origin/main includes 356406b) |
| 13 | 5 | Canonical protected-event horizon evaluation | 9b54bdc | fix: clarify protected-resource event evaluation | src/rbco/risk/protected_event.py, src/rbco/risk/exact.py, src/rbco/risk/robust_objective.py, src/rbco/risk/__init__.py | behaviour-preserving consolidation; full suite 720 OK unchanged | committed, published (origin/main includes 9b54bdc) |
| 14 | 5 | Independent protected-event reference fixtures | 9da0898 | test: add independent protected-event reference tests | tests/test_risk/test_protected_event_reference.py | 13 fixtures, 16 enumerated attempt vectors each (passed); full suite 733 OK | committed, published (origin/main includes 9da0898) |
| 15 | 5 | Protected-event horizon semantics specification | 215563c | docs: formalize protected-event horizon semantics | docs/research/protected_event_semantics.md | 1 doc; repository checks 7 passed, 0 failed | committed, published (origin/main includes 215563c) |
| 16 | 6 | Single protected-resource rule set (replacement) | d01ea24 | refactor: consolidate protected-resource domain validation | src/rbco/risk/_validation.py, src/rbco/model.py, src/rbco/model_validation.py, tests/test_risk/test_protected_domain.py | 13 parity fixtures (passed); full suite 746 OK | committed, published (origin/main includes d01ea24) |
| 17 | 6 | Portable certificate encoding (replacement) | 4500d61 | feat: add canonical certificate encoding | src/rbco/risk/robust_certificate.py, src/rbco/risk/__init__.py | encoding probe at depth 4001 (passed); full suite 746 OK | committed, published (origin/main includes 4500d61) |
| 18 | 6 | Encoding losslessness and tamper rejection | 697afa3 | test: verify certificate encoding round trips and rejects tampering | tests/test_risk/test_certificate_encoding.py | 15 tamper cases + 3 status round trips (passed); full suite 758 OK | committed, published (origin/main includes 697afa3) |
| 19 | 7 | Exact risk for deterministic configurations (replacement) | f8a179e | fix: report exact risk for deterministic configurations | src/rbco/risk/estimator.py, src/rbco/risk/__init__.py | single-simulation path; full suite 758 OK | committed, published (origin/main includes f8a179e) |
| 20 | 7 | Certificate fingerprint over the canonical encoding | 5c2fa55 | feat: add a certificate fingerprint over the canonical encoding | src/rbco/risk/robust_certificate.py, src/rbco/risk/__init__.py, tests/test_risk/test_certificate_digest.py | 7 digest fixtures, 16 mutated fields, 1500-level partition (passed); full suite 765 OK | committed, published (origin/main includes 5c2fa55) |
| 21 | 7 | Sampled estimator against the exact event walk (replacement) | 4a43eb1 | test: tie the sampled estimator to the exact protected-event walk | tests/test_risk/test_estimator_reference.py | 16 fixtures, 8 enumerated assignments (passed); full suite 781 OK | committed, published (origin/main includes 4a43eb1) |
| 22 | 8 | Exact interval enclosure collapses on zero-width leaves and skips budget-infeasible leaves (re-scoped) | c8dfc7c | test: verify the interval enclosure collapses on zero-width leaves and skips budget-infeasible leaves | tests/test_risk/test_interval_bounds.py | 6 new fixtures: zero-width degeneracy equals point value and Bernstein bound, box validation, monotone x*y certificate has zero slack on every leaf, check_leaf_bounds visits a budget-infeasible bounded leaf and rejects a truly over-bound leaf; full suite 787 OK | committed, published (origin/main includes c8dfc7c) |
| 23 | 8 | Coverage audit and verifier disagree on a budget-infeasible bounded leaf (replacement) | c2a8578 | test: demonstrate the coverage audit and verifier can disagree on a budget-infeasible bounded leaf | tests/test_risk/test_partition_disagreement.py | 3 new fixtures: forged 3-leaf partition passes coverage but fails verifier on budget-infeasible bounded leaf, 2-leaf wrong-bound forgery, sound 3-leaf both accept; full suite 790 OK | committed, published (origin/main includes c2a8578) |
| 24 | 8 | Exact fixed-tensor evaluator is coordinate-wise monotone (replacement) | 830e6a5 | test: tie the exact fixed-tensor evaluator to the polynomial's coordinate-wise monotonicity | tests/test_risk/test_exact_monotonicity.py | 5 new fixtures: cross-graph monotonicity at 4 starts x 3 deltas, initial-compromised boundary, 0-to-1/2-to-1 chain, blocked-allocation trivial case, below-cap check; full suite 795 OK | committed, published (origin/main includes 830e6a5) |
| 25 | 9 | Exact Bernstein bound equals an independent corner oracle and the interval enclosure on a zero-width box (replacement) | 7c3ae42 | test: pin the exact Bernstein box bound to an independent multilinear corner oracle and to the interval enclosure on one zero-width case | tests/test_risk/test_bernstein_identity.py, docs/research/ROBUST_OPTIMIZER_DETERMINISM_PROBE.md | 3 new fixtures: 12 hand-built 4-coordinate boxes and 40 random boxes up to 4 coordinates where the production coefficients equal an independent corner enumeration, plus one zero-width box where the interval enclosure equals the Bernstein lower and upper bound; full suite 798 OK | committed, published (origin/main includes 7c3ae42) |
| 26 | 10 | Benchmark audit sweep pinned to its verified certificates and analytical optima | 339479c | test: pin the benchmark audit sweep and run the skipped benchmark tests | tests/test_benchmarks/test_audit_sweep.py, tests/test_benchmarks/__init__.py | 5 new fixtures: the five documented cases, every certificate verified with its analytical optimum enclosed, the mixed interior optimum at 1/2, the single node-limited case as resource_limit with a gap above the tolerance, and summary aggregates matching the rows. The package marker also makes eight previously skipped benchmark schema tests run; full suite 811 OK | committed, published (origin/main includes 339479c) |
| 27 | 10 | Benchmark memory report and process RSS helper contract (re-scoped) | 91853ce | test: pin the benchmark memory report and the process RSS helper contract | tests/test_benchmarks/test_memory_report.py | 7 new fixtures: tracing limited to N in {2, 3}, a positive tracemalloc peak on every row, RSS as a positive count or `unavailable` and never zero, every row still verified, the measure-memory and audit-sweep combination, and the helper returning a positive byte count or None; full suite 818 OK | committed, published (origin/main includes 91853ce) |
| 28 | 10 | Curated facade exports the certificate encoding and digest (re-scoped) | 5a606f0 | feat: export the certificate encoding and digest from the curated facade and pin the facade contract | src/rbco/api/__init__.py, tests/test_public_api_contract.py | 6 new fixtures: no module is exported, every exported class or function is defined outside the facade, the risk package exports only its own definitions, the facade re-exports the same objects, the certificate lifecycle is exported, and a facade-only encode/decode/digest/verify round trip; full suite 825 OK | committed, published (origin/main includes 5a606f0) |
| 29 | 11 | Bernoulli sampler consumption contract | 6808b94 | test: pin the Bernoulli sampler to one draw per edge in identifier order | tests/test_propagation/test_sampler_contract.py | 5 new fixtures: the result is read-only, the draw sequence equals one manual draw per edge in identifier order at five seeds, declaration order does not change the outcomes, 200 seeds at endpoint probabilities never flip, and a snapshot without probabilities is rejected; full suite 830 OK | committed, published (origin/main includes 6808b94) |
| 30 | 11 | v1 schema compatibility with a foreign writer (re-scoped) | 2629466 | test: pin cross-writer compatibility for the v1 uncertainty schema | tests/test_uncertainty/test_schema_compatibility.py | 5 new fixtures: a non-canonical payload with whitespace, unreduced rational pairs and a non-ASCII identifier decodes, re-encodes to the same bytes and digest, coordinate lists may arrive in another order, surrounding whitespace is not part of the schema, and an unknown schema is still rejected; full suite 835 OK | committed, published (origin/main includes 2629466) |
| 31 | 11 | Diagnostics count agrees with the polynomial domain (re-scoped) | a85dc34 | test: tie the graph diagnostics coordinate count to the polynomial domain | tests/test_propagation/test_diagnostics_domain.py | 4 new fixtures: a reused-identifier chain, an empty middle transition, a transition with no edges, and a terminal edge that must stay out of the domain; each compares the diagnostic count with the uncertainty size and the polynomial coordinates; full suite 839 OK | committed, published (origin/main includes a85dc34) |
| 32 | 12 | Empty protected set is exactly zero risk on every path | c98b83e | test: pin the empty protected set to exactly zero risk on every evaluation path | tests/test_risk/test_empty_protected_set.py | 10 new fixtures: the canonical walk never reports the event for either assignment while the same trajectory does reach the vault, the exact evaluator returns 0 against a 1/2 anchor for a named resource, the polynomial has all-zero coefficients and evaluates to 0 at three feasible deviations, branch and bound certifies an exact zero optimum that re-verifies and re-validates, and the estimator returns an exact zero-width result versus a positive sampled estimate for a named resource; full suite 857 OK | committed, published (origin/main includes c98b83e) |
| 33 | 12 | Model-domain validator reports every violation when a coordinate is missing (defect fix) | 5b39c38 | fix: report every model-domain violation when a coordinate is missing | src/rbco/model_validation.py, tests/test_risk/test_validation_error_order.py | 8 new fixtures: the missing-coordinate KeyError path, canonical missing/unexpected order, horizon first and coordinate limit last, edge-declaration and caller-order independence, repeated-call determinism, protected issues in sorted order, and a valid domain reporting nothing under two declaration orders; full suite 857 OK | committed, published (origin/main includes 5b39c38) |
| 34 | 13 | Seeded scenario generators for four graph families | a058fd0 | feat: add seeded scenario generators for four graph families | src/rbco/scenarios/, tests/test_scenarios/ | 23 new fixtures: chain/fanout/layered/mesh shapes, model-domain validity of every family, seeded equality and seed sensitivity, exact budget Fraction, coordinate count equal to the propagation edge count, request validation, provenance JSON, and one end-to-end polynomial plus certificate; full suite 880 OK | committed, published (origin/main includes a058fd0) |
| 35 | 13 | Certified schedule search over an explicit candidate set | 9470a4d | feat: add a certified capability-schedule search over an explicit candidate set | src/rbco/reallocation/, tests/test_reallocation/ | 20 new fixtures: hand-computed 9/16 worst case for the granted schedule against a certified zero-risk optimum, tie handling, resource-limited ambiguity, capability floor, candidate validation, JSON summary; full suite 900 OK | committed, published (origin/main includes 9470a4d) |
| 36 | 13 | Four baselines behind one like-for-like comparison | 1f5bd46 | feat: add four schedule baselines behind one like-for-like comparison | src/rbco/baselines/, tests/test_baselines/ | 15 new fixtures: static, greedy, random (seeded), and risk-agnostic rules; on the quiet-edge/loud-edge fixture the nominal-only rule certifies 1 and the proposed method certifies 0.4, with every other result at or above that bound; full suite 915 OK | committed, published (origin/main includes 1f5bd46) |
| 37 | 14 | Resumable experiment runner with manifests and cell fingerprints | c8f110f | feat: add a resumable experiment runner with manifests and cell fingerprints | src/rbco/experiments/, scripts/run_experiments.py, tests/test_experiments/, .gitignore | 21 new fixtures: grid product, fingerprint sensitivity, manifest config/commit/paths, five-method rows, resume without duplicates, partial-grid completion, manifest guard, header schema; full suite 936 OK | committed, published (origin/main includes c8f110f) |
| 38 | 14 | Batched numpy Monte Carlo estimator | 8231e8a | feat: add a batched numpy Monte Carlo estimator with CPU-only batching | src/rbco/risk/vectorized.py, tests/test_risk/test_vectorized_estimator.py, pyproject.toml | 17 new fixtures: exact 7/16 agreement within the Hoeffding radius including the both-paths overlap, five seeds, endpoint probabilities, blocked schedule, batch-size invariance, tensor override, rejections; numpy pinned as a declared dependency; full suite 964 OK | committed, published (origin/main includes 8231e8a) |
| 39 | 14 | Measured scaling curves and report | 622c4b9 | docs: record the measured scaling curves for the exact, search and sampling stages | src/rbco/benchmarks/scaling.py, scripts/scaling_benchmark.py, tests/test_benchmarks/test_scaling.py, docs/development/RBCO_SCALING_REPORT.md | 11 harness fixtures; measured table from a real run: exact 0.001 s at N=4 to 0.860 s at N=12, search 43 to 115 nodes on N=3..5, batched estimator about 90 ns per trial with 0.189864 against an exact 0.1898540843 at radius 0.001358; full suite 964 OK | committed, published (origin/main includes 622c4b9) |
| 40 | 15 | Mean, interval and paired effect-size statistics over stored runs | 59f524a | feat: add mean, interval and paired effect-size statistics over stored runs | src/rbco/experiments/statistics.py, tests/test_experiments/test_statistics.py | 20 new fixtures: exact rational parsing, inverse normal CDF values and symmetry, hand-computed two-value interval, paired 1/2 and 1/4 differences giving d_z = 0.375/(0.25/sqrt 2), win/loss/tie accounting, method skipping, magnitude labels, and an end-to-end summarization of a stored run; full suite 984 OK | committed, published (origin/main includes 59f524a) |
| 41 | 15 | Edge-list loader and checksummed data cache | f5c8a9d | feat: load edge-list CSVs into scenarios and account for a local data cache | src/rbco/datasets/, tests/test_datasets/ | 25 fixtures: derived nodes, structure, grants, model validity, row-order independence, digest against hashlib, nested totals, ceiling and warning bands; full suite 1009 OK | committed, published |
| 42 | 15 | Verifiable certificate for the chosen schedule | a63440e | feat: add a verifiable certificate for the chosen capability schedule | src/rbco/reallocation/certificate.py, tests/test_reallocation/test_certificate.py | 12 fixtures: fresh certificate verifies, digest stability, foreign candidate set, out-of-product schedule, tampered bound, better competitor, false optimality claim, tampered robust certificate; full suite 1021 OK | committed, published |
| 43 | 15 | Local JSON API over stored runs | 7e601ee | feat: serve stored runs, results and summaries over a local JSON API | src/rbco/command_center/, tests/test_command_center/ | 17 fixtures: discovery, routes, summaries, unknown path and run, traversal attempts, method refusal, loopback-only binding; full suite 1038 OK | committed, published |
| 44 | 16 | Scenario data model and routes | 64b8171 | feat: describe a scenario as JSON and route it from the command-centre API | src/rbco/command_center/scenarios.py, tests/test_command_center/test_scenarios.py | 15 fixtures: node types, declared endpoints, stored probabilities, grants, JSON round trip, family list, seeded request, 404 and 400 paths; full suite 1053 OK | committed, published |
| 45 | 16 | Offline command-centre page | 95eac64 | feat: serve an offline command-centre page with a seeded replay and comparison table | src/rbco/command_center/frontend.py, tests/test_command_center/test_frontend.py | 8 fixtures: content types, drawing surfaces, script balance, own routes only, no network references, alias, unknown asset; full suite 1061 OK | committed, published |
| 46 | 16 | SVG baseline and budget figures | 013fb08 | feat: draw the baseline comparison and the budget curve as vector SVG | src/rbco/figures/svg.py, tests/test_figures/test_svg.py | 17 fixtures parsing the XML: one bar and hatch per method, width order, interval marks, ink palette, escaped labels, monotone axes, rejections; full suite 1078 OK | committed, published |
| 47 | 17 | LaTeX comparison table | 2c11239 | feat: write the comparison table as LaTeX from stored summary rows | src/rbco/figures/tables.py, tests/test_figures/test_tables.py | 8 fixtures: every special character escaped, booktabs rules, row count, caption and label escaping, digit control, rejections; full suite 1086 OK | committed, published |
| 48 | 17 | Budget curve from real certificates and run assets | 1f52d61 | feat: compute the budget curve from real certificates and write run assets | src/rbco/figures/evidence.py, tests/test_figures/test_evidence.py | 9 fixtures: one point per budget, zero-budget witness equals the exact nominal risk, monotone bounds, unique and range checks, figure marks, assets from a real run, missing-file failure; full suite 1095 OK | committed, published |
| 49 | 17 | One-command reproduction | f8eca02 | feat: rebuild every stored figure and table with one command | src/rbco/figures/reproduction.py, scripts/reproduce_all.py, tests/test_figures/test_reproduction.py | 8 fixtures: run discovery, three assets written and parsed, five budget marks, each missing input, script exit statuses 2 and 0; full suite 1103 OK | committed, published |
| 50 | 18 | Repeated scaling measurements with spread | 80d6228 | feat: repeat the scaling measurements and report their spread | src/rbco/benchmarks/scaling.py, scripts/scaling_benchmark.py, tests/test_benchmarks/test_repeats.py, docs/development/RBCO_SCALING_REPORT.md | 8 fixtures on hand-computed spreads; measured five repetitions show about 50% relative spread and 0.88 s to 4.30 s at twelve coordinates, recorded in the report; full suite 1112 OK | committed, published |

## 5. Phase completion log

Phase 01 (RBCO-061 through RBCO-063): completed and published.
- RBCO-061: model invariants contract module (src/rbco/model.py).
- RBCO-062: structured model-domain validation layer (src/rbco/model_validation.py).
- RBCO-063: independent small-instance model consistency fixtures (tests/test_risk/test_model_consistency.py).
- Full suite: 619 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main = 7daf79f.

Phase 02 (RBCO-064 through RBCO-066): completed and published.
- RBCO-064: materialization output validator (src/rbco/uncertainty/types.py).
- RBCO-065: exact probability boundary condition tests (tests/test_risk/test_probability_boundaries.py).
- RBCO-066: probability representation and exactness guarantees (docs/research/probability_representation.md).
- Full suite: 636 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main = e2777b1.

Phase 03 (RBCO-067 through RBCO-069): completed and published.
- RBCO-067: opt-in propagation channel identity validation (src/rbco/graphs/types.py); replacement, see 5b.
- RBCO-068: independent temporal graph construction fixtures (tests/test_propagation/test_temporal_graph_reference.py).
- RBCO-069: temporal propagation model diagnostics (src/rbco/graphs/diagnostics.py).
- Full suite: 675 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains 54c175d, 41e28bd, b315fdb.

Phase 04 (RBCO-070 through RBCO-072): completed and published.
- RBCO-070: deterministic state identity and ordered projections (src/rbco/propagation/types.py).
- RBCO-071: exhaustive small-state transition equivalence (tests/test_propagation/test_exhaustive_transition.py).
- RBCO-072: state-space accounting and limits (src/rbco/propagation/state_space.py).
- Full suite: 720 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains 34f261b, e35bfab, 356406b.

Phase 05 (RBCO-073 through RBCO-075): completed and published.
- Audit finding: the protected-event walk was duplicated verbatim in
  `src/rbco/risk/exact.py` and `src/rbco/risk/robust_objective.py`, so the
  horizon rule was defined twice; the proposed milestone was therefore
  delivered as a consolidation of that definition, not as a third copy.
- RBCO-073: canonical protected-event evaluator (src/rbco/risk/protected_event.py).
- RBCO-074: independent reference fixtures driven through the published
  simulator transition rather than the walk's own arithmetic
  (tests/test_risk/test_protected_event_reference.py).
- RBCO-075: protected-event horizon semantics note
  (docs/research/protected_event_semantics.md).
- Full suite: 733 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains 9b54bdc, 9da0898, 215563c.

Phase 06 (RBCO-076 through RBCO-078): completed and published.
- Audit finding, recorded before any code was written: both proposed
  subjects already existed. The pruning boundary was already pinned by
  `tests/test_risk/test_pruning_verification.py`
  (budget-equality feasibility, forged infeasible leaves),
  `test_termination_invariants.py`, and
  `test_robust_optimizer_audit.py` (an independent exact bilinear
  maximum); monotonicity was already covered by
  `tests/test_risk/test_risk_monotonicity.py`. Certificate verification
  was already independent of the optimizer's own bounds:
  `verify_robust_risk_certificate` recomputes every box corner with
  `_multilinear_corner_values` instead of reusing Bernstein coefficients,
  `risk/interval_bounds.py` supplies a second, different enclosure, and
  `risk/result_validation.py` re-evaluates the witness with a separate
  multilinear evaluator. Both subjects were therefore replaced; see 5b.
- RBCO-076: one protected-resource rule set
  (src/rbco/risk/_validation.py), with the model contract and the coded
  diagnostics layer as adapters over it.
- RBCO-077: canonical certificate encoding, integer-pair exact values and
  a flat pre-order partition (src/rbco/risk/robust_certificate.py).
- RBCO-078: round-trip, re-verification and tamper-rejection fixtures
  (tests/test_risk/test_certificate_encoding.py).
- Full suite: 758 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains d01ea24, 4500d61, 697afa3.

Phase 07 (RBCO-079 through RBCO-081): completed and published.
- Audit finding, recorded before any code was written: of the three recorded
  starting points, two were already answered and one was a real defect.
  (a) The interval-at-zero-samples question cannot arise, because
  `RiskEstimate` rejects `trials < 1`; the real defect next to it was that
  a configuration with no sampling variance was still reported as a sampled
  result with a positive-width interval. (b) The Bernstein-corner
  coincidence is not an unstated gap: `docs/research/ROBUST_OPTIMIZATION_DESIGN.md`
  already states it twice (the degree-one coefficient identity and the
  verifier's reliance on it), and `test_bernstein.py`,
  `test_bernstein_audit.py`, and `test_multilinear_box_oracle.py` pin it
  against independent corner evaluation. (c) The certificate fingerprint
  existed only for the polynomial, not for the certificate, so two proofs
  could not be compared by digest at all.
- RBCO-079: the estimator recognises a configuration whose every transition
  probability is exactly zero or one, decides the event with a single
  simulation, and reports an exact zero-width result
  (`configuration_is_deterministic` in src/rbco/risk/estimator.py).
- RBCO-080: `certificate_sha256` over the canonical encoding, with the
  stability, field-sensitivity, and depth-independence fixtures in
  tests/test_risk/test_certificate_digest.py.
- RBCO-081: assignment-enumeration reference for the sampled estimator, with
  closed-form anchors, interval bracketing, per-assignment agreement with the
  canonical walk, and the trial-count and radius claims
  (tests/test_risk/test_estimator_reference.py).
- Full suite: 781 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains f8a179e, 5c2fa55, 4a43eb1.

Phase 08 (RBCO-082 through RBCO-084): completed and published.
- Audit finding, recorded before any code was written: of the three recorded
  starting points, one was kept and re-scoped, one was replaced, and one was
  replaced because its content already existed. The full audit record is in
  section 5c.
- RBCO-082: the interval enclosure is shown to collapse to a degenerate [v, v]
  interval equal to the point value on a zero-width box, and a hand-built
  certificate partition containing both a zero-width bounded leaf and a
  budget-infeasible leaf demonstrates that check_leaf_bounds visits only the
  bounded leaf, computes a zero-slack enclosure equal to the leaf bound and to
  the Bernstein corner value, and skips the infeasible leaf by kind
  (tests/test_risk/test_interval_bounds.py).
- RBCO-083: a forged certificate whose partition is a valid unit-box dissection
  passes the coverage audit but is rejected by the verifier on a
  budget-infeasible bounded leaf, demonstrating that the coverage audit is not
  a substitute for the verifier's budget-infeasibility check
  (tests/test_risk/test_partition_disagreement.py).
- RBCO-084: the exact fixed-tensor evaluator is coordinate-wise nondecreasing on
  the unit box because the protected event is upward-closed in the attempt set,
  so increasing any single transition probability toward 1 never decreases the
  exact risk (tests/test_risk/test_exact_monotonicity.py).
- Full suite: 795 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains c8dfc7c, c2a8578, 830e6a5.

Phase 09 (RBCO-085 through RBCO-087): completed and published.
- Audit finding, recorded before any code was written: all three recorded
  starting points described content that already existed and was already
  tested, so one milestone was re-scoped to the one genuinely missing
  cross-module invariant and two were replaced by recorded audit postures. The
  full audit record is in section 5d.
- RBCO-085: the production Bernstein coefficients equal an independently
  enumerated corner list on 12 hand-built 4-coordinate boxes and on 40 seeded
  random boxes up to 4 coordinates, and the interval enclosure equals the
  Bernstein lower and upper bound on a zero-width box
  (tests/test_risk/test_bernstein_identity.py); the determinism probe is
  recorded in docs/research/ROBUST_OPTIMIZER_DETERMINISM_PROBE.md.
- RBCO-086 and RBCO-087: replaced by the recorded audit postures in section 5d;
  no new code, because the audited content already existed and was tested.
- Full suite: 798 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains 7c3ae42.

Phase 10 (RBCO-088 through RBCO-090): completed and published.
- Audit finding, recorded before any code was written: all three starting
  points were kept. The audit found a repository defect (the benchmark test
  package had no `__init__.py`, so eight tests never ran), an unpinned audit
  sweep, an unpinned memory report, and an incomplete facade export set. The
  full audit record is in section 5e.
- RBCO-088: the five audit-sweep cases are pinned to their verified
  certificates and their analytical optima, and the benchmark test package is
  discoverable again (tests/test_benchmarks/test_audit_sweep.py).
- RBCO-089: the memory report and the process RSS helper contract are pinned
  (tests/test_benchmarks/test_memory_report.py).
- RBCO-090: the curated facade exports the certificate encoding and digest,
  and its contract is pinned including a facade-only round trip
  (src/rbco/api/__init__.py, tests/test_public_api_contract.py).
- Full suite: 825 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains 339479c, 91853ce, 5a606f0.

Phase 11 (RBCO-091 through RBCO-093): completed and published.
- Audit finding, recorded before any code was written: all three starting
  points were kept. The audit found that `estimator.py` is already covered
  end-to-end and is recorded as an audit posture, and that the three audited
  modules each had one genuinely missing contract. The full audit record is
  in section 5f.
- RBCO-091: the sampler is pinned to one draw per edge in identifier order,
  a read-only result, declaration-order independence, endpoint stability, and
  rejection of a snapshot without probabilities
  (tests/test_propagation/test_sampler_contract.py).
- RBCO-092: a v1 payload written by a different writer decodes to the same
  set and re-encodes to the same bytes and digest
  (tests/test_uncertainty/test_schema_compatibility.py).
- RBCO-093: the diagnostics coordinate count and reuse flags are tied to the
  uncertainty set and the polynomial built from the same sequence
  (tests/test_propagation/test_diagnostics_domain.py).
- Full suite: 839 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains 6808b94, 2629466, a85dc34.

Phase 12 (RBCO-094 through RBCO-096): completed and published.
- Audit finding, recorded before any code was written: of the three recorded
  starting points, one was replaced by a real defect, one became a genuine
  cross-path contract test, and one was already covered and is recorded as an
  audit posture. The full audit record is in section 5g.
- RBCO-094: with no protected node the canonical walk, the exact evaluator,
  the polynomial, the certificate search and the estimator all report exactly
  zero, while the same inputs with a named protected resource report a
  positive risk (tests/test_risk/test_empty_protected_set.py).
- RBCO-095: `validate_model_domain` crashed with `KeyError` on the first
  missing coordinate instead of reporting it; the probability-agreement loop
  now skips a coordinate it has already reported, and the deterministic order
  of the whole report is pinned
  (tests/test_risk/test_validation_error_order.py).
- RBCO-096 (snapshot metadata stability): audited and already covered; no new
  code, recorded as an audit posture in section 5g.
- Full suite: 857 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains c98b83e and 5b39c38.

Phase 13 (RBCO-097 through RBCO-099): completed and published. First phase
drawn from `docs/EXPANSION_BACKLOG.md`.
- RBCO-097: `rbco.scenarios` adds a validated `Scenario` and four seeded
  families (chain, fanout, layered, mesh), each checked against the model
  contract.
- RBCO-098: `rbco.reallocation` evaluates every schedule in the Cartesian
  product of the caller's candidate allocations, certifies each worst case
  with the existing branch and bound, and reports `is_proven_optimal` only
  when no competitor's lower bound can beat the chosen upper bound.
- RBCO-099: static, greedy, random and risk-agnostic baselines plus the
  proposed method, all evaluated by the same exact certificate.
- Full suite: 915 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains a058fd0, 9470a4d, 1f5bd46.

Phase 14 (RBCO-100 through RBCO-102): completed and published.
- RBCO-100: `rbco.experiments` runs a resumable grid and writes a manifest
  (config, seeds, commit, paths) plus CSV rows keyed by cell fingerprint.
- RBCO-101: `rbco.risk.vectorized` runs batched Monte Carlo with numpy and is
  calibrated against the exact evaluator; `numpy` is now a declared runtime
  dependency.
- RBCO-102: the scaling harness and `RBCO_SCALING_REPORT.md` record measured
  curves for the exact evaluator, the certified search, and the batched
  estimator.
- Full suite: 964 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains c8f110f, 8231e8a, 622c4b9.

Phase 15 (RBCO-104 through RBCO-106): completed and published.
- RBCO-104: `rbco.datasets` loads an edge-list CSV into a validated scenario
  and checksums a local data directory against the 120 GB ceiling.
- RBCO-105: `rbco.reallocation.certificate` binds the chosen schedule and its
  robust certificate into a verifiable, forgery-resistant object.
- RBCO-106: `rbco.command_center.api` serves runs, results and summaries as
  JSON over loopback with no new dependency.
- Full suite: 1038 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains f5c8a9d, a63440e, 7e601ee.

Phase 16 (RBCO-107 through RBCO-109): completed and published.
- RBCO-107: a scenario is described as JSON and routed from the API, with 404
  and 400 for a bad family and a bad parameter.
- RBCO-108: an offline command-centre page draws the scenario, steps the
  horizon with a seeded replay and fills the comparison table.
- RBCO-109: `rbco.figures` writes SVG baseline and budget figures by hand, with
  hatching for black-and-white safety.
- Full suite: 1078 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains 64b8171, 95eac64, 013fb08.

Phase 17 (RBCO-110 through RBCO-112): completed and published.
- RBCO-110: LaTeX comparison tables with escaping.
- RBCO-111: the budget curve is computed from real certificates and a stored
  run's assets are written in one step.
- RBCO-112: `scripts/reproduce_all.py` rebuilds every asset from stored results
  and fails with status 2 when an input is missing.
- Full suite: 1103 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains 2c11239, 1f52d61, f8eca02.

Phase 18 started (RBCO-113): repeated scaling measurements with spread.
- RBCO-113: `summarise_repeats` and `--repeats`; the report records a measured
  five-repetition table and states that the spread is about 50% relative.
- Full suite: 1112 tests, OK. Repository checks: 7 passed, 0 failed.
- Remote: origin/main contains 80d6228.

## 6. Cumulative counts

- First programme completed: 60 commits.
- This programme: 50 of 90 committed (50 milestones + recording and handoff
  commits).
- Cumulative: 110 of 150 committed.
- Every item in `docs/EXPANSION_BACKLOG.md` is now done. The next milestones
  must be chosen from the conditional list or from a fresh audit; the backlog
  is no longer a queue with remaining entries.
- Phase 12 published two code milestones and one audit posture. The audit was
  also the last pass over the originally recorded candidate list, so the
  remaining 57 milestones of this programme come from
  `docs/EXPANSION_BACKLOG.md`, ordered by dependency.

## 5b. Replacement record

RBCO-067 originally proposed improving temporal graph schema and horizon
consistency validation. The audit found that validation already present in
`GraphSequence.__post_init__` and `GraphSnapshot.__post_init__`:
consecutive time indices from zero, the terminal-snapshot probability rule,
complete probability coverage, duplicate node/edge identifiers, endpoint
eligibility, capability ownership, self-loop permission, duplicate-channel
strictness, and node identity metadata stability. Re-implementing them
would have duplicated published behaviour, so the milestone was replaced
by a genuinely missing horizon-consistency boundary: opt-in propagation
channel identity, which the audit probe showed was accepted before the
change (`edge_id` `e1` denoting `src->a` at t=0 and `src->b` at
t=1). The default stays lenient because an existing analytical regression
fixture deliberately encodes a shared identifier across a multi-hop path
(`test_repeated_edge_id_at_different_times_is_distinct_coordinates`).

Phase 06 proposed two subjects, and the audit found both already
implemented and tested (see the Phase 06 entry in section 5). They were
replaced by two equally substantial gaps, recorded here as required.

RBCO-076 was to harden the optimizer's monotonicity and pruning reasoning.
That reasoning was already exercised: `test_pruning_verification.py` pins
the exact budget boundary (a box whose lower bounds sum to exactly
`gamma_u` stays feasible) and forges an infeasible leaf on a feasible box,
`test_termination_invariants.py` sweeps node limits against the certified
gap, and `test_robust_optimizer_audit.py` compares certificates with an
independently derived exact bilinear maximum including interior stationary
points. The replacement closes a duplication the audit did find: the
protected-resource rule set existed in three places
(`model._assert_protected_event_coverage`,
`model_validation._validate_protected_event_coverage`, and
`risk._validation.validate_protected_resources`), so the model contract,
its reporting layer, and the evaluators could drift apart. It now has one
implementation returning deterministic issues, with each consumer as a
thin adapter, pinned by a parity table.

RBCO-077 was to check that certificate verification is independent of the
optimizer's bounds. It already was, in three different ways (corner
re-evaluation, interval enclosure, separate witness evaluator). The
replacement addresses what the audit showed was actually impossible: a
certificate could not leave the process that produced it, because the
partition, bounds and witness had no portable form, so a proof could not
be stored, shipped, or re-verified later. The encoding is canonical,
integer-pair exact, and depth-independent by construction.

RBCO-078 was therefore re-scoped to pin that encoding: not a serializer
smoke test, but evidence that a decoded certificate still passes all three
independent checks and that fifteen classes of corrupted payload are
rejected rather than silently decoded.

Phase 07 proposed three subjects. The audit kept one, re-scoped one, and
replaced one.

RBCO-079 proposed checking the estimator's interval semantics at zero
samples. That case cannot arise: `RiskEstimate.__post_init__` and
`estimate_risk` both reject `trials < 1`, so no zero-sample result exists to
have semantics for. The audit found the adjacent defect instead, and the
milestone was re-scoped to it. When every transition probability is exactly
zero or one, `sample_attempt_outcomes` returns the same outcome on every
draw, so the estimator was running `trials` identical simulations and then
reporting a positive-width Hoeffding interval for a quantity the input
already fixes. It now recognises that case, decides the event with one
simulation, and reports an exact zero-width result: the truthful claim, and
`trials` times less work.

RBCO-080 proposed a certificate fingerprint, deliberately left out of
RBCO-077 to keep that milestone to lossless encoding. The audit confirmed
the gap: `robust_polynomial_sha256` bound a polynomial, but nothing
identified a proof, and comparing two decoded certificates uses frozen-
dataclass `==`, which recurses through the partition and can exhaust the
stack on exactly the deep trees the flat encoding was written to survive.
Delivered as `certificate_sha256` over the canonical JSON text.

RBCO-081 proposed stating the Bernstein-corner coincidence as a contract.
The audit found it already stated: `docs/research/ROBUST_OPTIMIZATION_DESIGN.md`
gives the degree-one coefficient identity, the corner-attainment argument,
and the verifier's explicit reliance on the identity, while
`test_bernstein.py`, `test_bernstein_audit.py`, and
`test_multilinear_box_oracle.py` pin the coincidence against independent
corner evaluation. Restating it would have added no evidence, so the
milestone was replaced by the missing verification link on the other side of
the risk stack: nothing compared the sampled estimator with the exact event
walk. `tests/test_risk/test_estimator_reference.py` now anchors an
assignment enumeration with two closed-form families, brackets the
enumerated risk with the reported intervals, checks every deterministic
assignment against `protected_event_occurs`, and pins both the
single-simulation exact path and the Hoeffding radius formula.

Phase 09 proposed three subjects. The audit found that all three described
content that already existed and was already tested, so only one milestone
needed new code and the other two are recorded as audit postures.

RBCO-085 proposed checking the degree-one Bernstein coefficient identity and
whether the optimizer's branching is consistent with the multilinear structure
the certificate encodes. The identity is already stated in
`docs/research/ROBUST_OPTIMIZATION_DESIGN.md` and already pinned by
`test_bernstein.py`, `test_bernstein_audit.py` (including its 5,760-case
random sweep) and `test_multilinear_box_oracle.py`, and the branching is
already pinned as strict exact-midpoint splitting by `test_partition_audit.py`
and `test_termination_invariants.py`. The milestone was re-scoped to the one
cross-module invariant that nothing asserted: that the interval enclosure and
the Bernstein corner bounds agree exactly on a zero-width box, and that the
Bernstein coefficients equal an independently enumerated corner list.

RBCO-086 proposed checking whether the sampled feasible-point check in
`result_validation.py` is a meaningful necessary condition. It already is, and
that module's docstring already says so; the rejection path is already
exercised end-to-end by `test_certificate_encoding.py`,
`test_interval_bounds.py`, and `test_partition_disagreement.py`. No missing
failure mode was found, so the milestone is replaced by the audit record in
section 5d rather than by new code.

RBCO-087 proposed checking whether the public API surface leaks internal
modules. `src/rbco/risk/__init__.py` declares an explicit `__all__`, and
`src/rbco/api/` is a single curated facade module; no private module is
reachable by an undocumented re-export. No gap was found, so the milestone is
replaced by the audit record in section 5d rather than by new code.

Phase 10 proposed three subjects, and the audit kept all three. Two were
re-scoped to the observable contract that was actually missing, and one
repository defect had to be fixed before any of the new tests could run.

RBCO-088 proposed pinning the benchmark script's reproducibility claims. The
script is correct: the audit sweep reproduces section 3 of
`docs/development/RBCO_BENCHMARK_REPORT.md` exactly, including the mixed
fixture at `1/2` and the 64-node chain case at `9/256..1`. The audit found two
defects instead. `tests/test_benchmarks/` had no `__init__.py`, so
`unittest discover` skipped the whole directory and eight existing schema
tests had never run. And no test ran `--audit-sweep` at all, so the report's
section 3 claims were unpinned. Both are fixed by RBCO-088.

RBCO-089 proposed pinning `src/rbco/benchmarks/`. The helper is small and its
docstring is accurate, but nothing tested its contract, and the
`--measure-memory` path behind section 4 of the report was unpinned too. The
milestone was re-scoped to that path plus the helper's return contract.

RBCO-090 proposed checking whether the exported symbols form a coherent
public contract. The facade was coherent but incomplete: it did not export
`certificate_to_dict`, `certificate_from_dict`, `certificate_to_json`,
`certificate_from_json`, or `certificate_sha256`. A caller using only
`rbco.api` could obtain and verify a certificate but could not store,
reload, or fingerprint one, which contradicts the portability added by
RBCO-077 and RBCO-080. The milestone was re-scoped to closing that gap and
pinning the contract.

Phase 11 proposed three subjects, and the audit kept all three. Each module
had one genuinely missing contract. `src/rbco/risk/estimator.py`, also named
in the handoff, was audited and found already covered, so it is recorded as an
audit posture rather than given a milestone.

RBCO-091 proposed the sampling path in `src/rbco/propagation/engine.py`.
Seeded replay of `simulate_horizon`, the H+1 state count, terminal exclusion,
and the sampler at endpoint probabilities were already pinned. What was not
pinned is the contract that makes seeded replay portable: the sampler returns
a read-only mapping, consumes exactly one draw per edge in identifier order,
and therefore returns the same outcomes whatever order the edges are declared
in. The milestone was re-scoped to that contract.

RBCO-092 proposed canonical schema compatibility in
`src/rbco/uncertainty/serialization.py`. Round trips, unknown-schema
rejection, key sets, malformed pairs, duplicates, list lengths, ranges, and
the budget domain were already pinned, but every test decoded this writer's
own output. The milestone was re-scoped to a payload written by a different
writer: other key order, whitespace, unreduced rational pairs, another
coordinate order, and a non-ASCII identifier.

RBCO-093 proposed `src/rbco/graphs/diagnostics.py`. Counts, review flags,
`as_dict`, the frozen result, and the count against `expected_coordinates`
were already pinned. What was not pinned is that the diagnostics agree with
the uncertainty set and the polynomial built from the same sequence. The
milestone was re-scoped to that cross-module identity.

## 5c. Phase 08 audit record (2026-12-08, before implementation)

Phase 08 proposed three subjects (interval_bounds, partition_audit, and the
exact-tensor-vs-polynomial consistency). Each was audited before any code
was written; findings below.

RBCO-082 proposed checking `interval_bounds.py` on budget-infeasible boxes
and zero-width coordinates, and whether its interval semantics match the
degree-one Bernstein bound. Audit findings:

- The per-box interval enclosure `interval_enclosure` is already pinned by
  `tests/test_risk/test_multilinear_box_oracle.py` against the production
  Bernstein bounds on random boxes (including zero-width boxes via
  `test_zero_width_box_collapses_to_a_point_value`, interior lattice values,
  and corner attainment), and by `tests/test_risk/test_interval_bounds.py`
  for corner containment, looseness on the full unit box, and invalid-argument
  rejection. The leaf-level cross-check `check_leaf_bounds` is exercised by
  `tests/test_risk/test_certificate_encoding.py` (every decoded certificate
  re-passes it) and by `tests/test_risk/test_interval_bounds.py` (a real
  search certificate, a forged over-bound leaf, a shared-subtree forgery, and
  wrong types).
- What is genuinely missing is narrow and concrete: (1) `interval_enclosure`
  itself is never shown to collapse to a degenerate `[v, v]` interval equal to
  the point evaluation on a zero-width box (the box oracle shows the Bernstein
  bound collapses, and shows the enclosure *contains* production bounds, but
  does not assert the enclosure's own zero-width degeneracy); and (2) no test
  exercises `check_leaf_bounds` on a certificate partition that contains both
  a zero-width bounded leaf and a budget-infeasible leaf, demonstrating that
  the enclosure visit skips the infeasible leaf by kind, computes a
  zero-slack enclosure on the zero-width leaf equal to its bound, and that
  this equals the Bernstein leaf bound on that box.
- The budget-infeasible-box question is partly a category mismatch: the
  interval enclosure does not know about the deviation budget at all, and
  `check_leaf_bounds` skips infeasible leaves by leaf kind, not by budget.
  Budget-infeasibility is the verifier's concern, already pinned by
  `tests/test_risk/test_pruning_verification.py`. So the real gap is the
  zero-width behaviour and the three-module integration on a concrete
  partition.

RBCO-083 proposed checking whether `partition_audit.py`'s coverage audit and
`verify_robust_risk_certificate` can disagree about a split that leaves a gap
or an overlap that is not a shared boundary. Audit findings:

- The two modules require the same strict-split condition
  (`lower[i] < split_value < upper[i]`) and the same leaf-kind categories
  (`infeasible`, `gap_pruned`, `resource_limit`).
- The coverage audit's extra geometric checks (exact `total_volume == 1` and
  every leaf box inside `[0, 1]**N`) are implied by construction by the
  verifier's strict-split chain from the unit box: a strict split of a box
  partitions it exactly, so any tree of strict splits from `[0,1]**N` covers
  the unit box exactly once. A verifier-passing partition therefore always
  has volume 1, and no box can leave the unit cube. The coverage audit's
  volume accrual is therefore a *different computation* of the *same*
  geometric property the verifier already enforces by structural induction, not
  an independent gate for geometric fraud. Its value is that it accrues leaf
  volumes rather than inducing over the split structure, so a bug in the
  verifier's structural reasoning would still be caught.
- The two modules *can* disagree in one direction: the coverage audit does
  not check leaf bounds, the witness, or per-leaf budget-infeasibility, so it
  can pass on a forged certificate whose partition is a valid unit-box
  dissection but whose bounded leaf is actually budget-infeasible (which the
  verifier rejects as "retains an infeasible box as a bounded leaf"). The
  converse cannot occur: a verifier-passing partition cannot fail the coverage
  audit's geometric checks.
- The positive agreement (both pass on real certificates of all three statuses)
  is already tested by
  `tests/test_risk/test_certificate_encoding.py`
  `test_decoded_certificates_are_re_verified_independently`, and the
  coverage-audit-specific forgeries (shared subtree, boundary split,
  inconsistent counts, unknown leaf kind) are pinned by
  `tests/test_risk/test_partition_audit.py`.
- The genuinely missing piece is the concrete disagreement case: a forged
  certificate whose partition passes the coverage audit but fails the verifier
  on a budget-infeasible bounded leaf, demonstrating that the coverage audit is
  not a substitute for the verifier's budget-infeasibility check.

RBCO-084 proposed checking whether anything verifies that
`evaluate_fixed_tensor_risk_exact` and `build_robust_risk_polynomial` agree on
the same graph. Audit finding: this content already exists, and is tested
comprehensively. `tests/test_risk/test_robust_objective.py` defines
`assert_matches_fixed_tensor`, which asserts `polynomial.evaluate_deviations`,
`polynomial.evaluate_probabilities(tensor)`, and
`evaluate_fixed_tensor_risk_exact` all return the same value, and uses it in
11 test methods spanning one-coordinate, parallel, two-transition chain,
multi-transition synchronous, blocked allocation, repeated edge-id-at-distinct-
time, initial compromised, terminal-state, float/fraction parameter, input
non-mutation, and coordinate-limit cases. `tests/test_risk/test_exact.py`
adds 18 fixtures for the exact evaluator itself (zero edges, initial
compromised, hand-computed probabilities, synchronous propagation, compromise
persistence, terminal-state protected event, repeated edge IDs, terminal-edge
exclusion, incomplete/extra coordinate rejection, invalid probability values,
zero/one boundaries, float-as-exact-binary, production-call isolation, input
non-mutation, and the configurable/enforced coordinate cap). The agreement is
also present across the integration and public-validation test modules. The
exact-tensor-vs-polynomial consistency question is therefore already answered.
RBCO-084 is replaced; see the Phase 08 entry in section 5.

## 5d. Phase 09 audit record (2026-12-08, before implementation)

Phase 09 proposed three subjects (the Bernstein degree-one identity together
with the optimizer's branching, the result-validation sampled feasible-point
check, and the public API surface). Each was audited before any code was
written; findings below.

RBCO-085 proposed checking the degree-one Bernstein coefficient identity and
whether the optimizer's branching decisions are consistent with the
multilinear structure the certificate encodes. Audit findings:

- The coefficient identity is already authoritative and already pinned three
  times. `docs/research/ROBUST_OPTIMIZATION_DESIGN.md` states the degree-one
  identity and the verifier's reliance on it, and `test_bernstein.py`,
  `test_bernstein_audit.py` (including its 5,760-case random sweep), and
  `test_multilinear_box_oracle.py` compare the production coefficients with
  independent corner evaluation, including zero-width boxes and coordinate
  permutations.
- Branching consistency is structural, not an unstated gap. Every split is a
  strict split of the box at an exact midpoint, the two child boxes partition
  the parent, and the certificate records both the split coordinate and the
  split value (`test_partition_audit.py`, `test_termination_invariants.py`).
- What is genuinely missing is one cross-module invariant that no module
  asserted: the interval enclosure and the Bernstein corner bounds must agree
  exactly on a zero-width box, and the Bernstein coefficients must equal an
  independently enumerated corner list for both hand-built and seeded boxes.
  `tests/test_risk/test_bernstein_identity.py` now pins that with 12
  hand-built 4-coordinate boxes, 40 random boxes up to 4 coordinates, and one
  zero-width box where `interval_enclosure(point, point)` equals the Bernstein
  lower and upper bound.
- Determinism was a note, not a defect. `test_certificate_digest.py`
  `test_repeated_search_produces_one_digest` already pins digest equality
  across two searches, and `docs/research/ROBUST_OPTIMIZER_DETERMINISM_PROBE.md`
  records how to probe it across processes and what that claim does not cover.

RBCO-086 proposed checking whether the sampled feasible-point check in
`result_validation.py` is exhaustive enough to be a meaningful necessary
condition. Audit findings:

- The check is deliberately a necessary condition, not a decision procedure.
  It recomputes the witness with a separately written mask-loop evaluator,
  re-derives the reported gap, and rejects a status the gap does not support.
  Its docstring states that it is not a proof of global optimality.
- It is already tested end-to-end. `test_certificate_encoding.py` re-verifies
  every decoded certificate through the full validator, and
  `test_partition_disagreement.py` and `test_interval_bounds.py` exercise the
  rejection path on forged leaves.
- No missing failure mode was found, so RBCO-086 is replaced by this audit
  posture rather than implemented as a code change.

RBCO-087 proposed checking whether the exported symbols form a coherent public
contract or leak internal modules. Audit findings:

- `src/rbco/risk/__init__.py` declares an explicit `__all__`, so the exported
  names are a written contract rather than whatever an import happens to
  bring in.
- `src/rbco/api/` is a single curated facade module, and the integration and
  public-validation tests drive the pipeline through it.
- No private module is reachable from `rbco.risk` or `rbco.api` by an
  undocumented re-export. No gap was found; RBCO-087 is replaced by this audit
  posture.

## 5e. Phase 10 audit record (2026-12-08, before implementation)

Phase 10 proposed three subjects (the curated facade contract, the benchmark
memory helpers, and the benchmark script's reproducibility claims). Each was
audited before any code was written; findings below.

RBCO-088 proposed pinning the benchmark script's reproducibility claims.
Audit findings:

- Running the script by hand reproduced section 3 of
  `docs/development/RBCO_BENCHMARK_REPORT.md` exactly: chain-n2 gives
  `1/4..32897/131072`, parallel-n2 with `1/2` gives
  `29/64..476163/1048576`, the mixed fixture gives `1/2` as its certified
  lower bound, the 64-node chain case gives `9/256..1` as `resource_limit`,
  and the one-node parallel case gives `1/1` as `exact_optimum`.
- A repository defect was found: `tests/test_benchmarks/` contained no
  `__init__.py`. `python -m unittest discover -s tests` therefore skipped the
  whole directory, so the eight schema tests in
  `tests/test_benchmarks/test_output_schema.py` had never run in the suite and
  the recorded count of 798 did not include them. Every other test package in
  `tests/` has a marker module.
- A coverage gap was found: no test ran `--audit-sweep`, so the five-case
  table and the summary aggregates in section 3 were unpinned.

RBCO-089 proposed pinning `src/rbco/benchmarks/`. Audit findings:

- `process_rss_bytes` has a documented contract: a positive byte count, or
  `None` when the platform has no supported measurement, and never zero.
  Nothing tested it.
- The `--measure-memory` path that section 4 of the report documents was also
  unpinned: no test checked the `tracemalloc` header, the coordinate-count
  restriction to `(2, 3)`, the positive peak on every row, or the RSS column
  format.
- The genuine gap is therefore the observable contract of the memory report
  and of the helper, not new measurement code.

RBCO-090 proposed checking whether the exported symbols form a coherent
public contract. Audit findings:

- `rbco.api.__all__` is explicit, unique, and contains no module, and every
  exported class or function is defined in a subpackage rather than in the
  facade.
- The export set was incomplete in one concrete way: `rbco.api` did not
  export `certificate_to_dict`, `certificate_from_dict`,
  `certificate_to_json`, `certificate_from_json`, or `certificate_sha256`.
  A caller who follows the facade docstring can optimize and verify a proof,
  but cannot store it, load it back, or fingerprint it, which defeats the
  portability added by RBCO-077 and RBCO-080.
- The genuine gap is that export set plus a contract test that pins it.

## 5f. Phase 11 audit record (2026-12-09, before implementation)

Phase 11 proposed four modules (the propagation sampling path, the canonical
uncertainty schema, the graph diagnostics, and the estimator boundary). Each
was audited before any code was written; findings below.

RBCO-091 (sampling path, `src/rbco/propagation/engine.py`). Audit findings:

- `tests/test_propagation/test_engine.py` already pins seeded replay of
  `simulate_horizon`, the H+1 state count, terminal-snapshot exclusion,
  disappearance and reappearance, the two-transition chain, the exact
  outcome-key contract, boolean outcome rejection, and the sampler at the
  probabilities 0.0 and 1.0.
- Three parts of the sampler contract were untested: the result is a
  `MappingProxyType`, so a caller cannot mutate sampled outcomes; the sampler
  consumes one `random()` draw per edge in identifier order; and the outcomes
  are therefore independent of edge declaration order. Seed replay is only
  portable because of those three facts, and none of them was stated by a
  test.
- A snapshot with `propagation_probabilities=None` is rejected by the
  sampler, but no test covered that path.

RBCO-092 (canonical schema, `src/rbco/uncertainty/serialization.py`). Audit
findings:

- `test_serialization.py` and `test_deserialization.py` already pin canonical
  order, exact binary rationals, exact budget preservation, deterministic
  ASCII JSON, digest stability, every rejection path, empty sets, and round
  trips.
- Every one of those tests decodes JSON produced by this writer. Nothing
  checks the promise that a `rbco.uncertainty.budgeted.v1` payload written by
  another implementation decodes to the same set: different key order,
  whitespace, unreduced rational pairs such as `2/4`, another coordinate
  order, or a non-ASCII identifier.

RBCO-093 (diagnostics, `src/rbco/graphs/diagnostics.py`). Audit findings:

- `test_temporal_diagnostics.py` already pins every count, every review flag,
  the frozen result, `as_dict`, type rejection, and
  `coordinate_count == len(expected_coordinates(sequence))`.
- Nothing ties the diagnostic counts to the two objects the risk pipeline
  actually builds from the same sequence: the uncertainty set and the robust
  risk polynomial. The module docstring claims the coordinate count is the
  size N of the uncertainty domain; that claim was not checked against the
  domain.

Estimator (`src/rbco/risk/estimator.py`). Audit finding: already covered by
`test_estimator.py` (exact paths, seeded replay, rejections),
`test_estimator_reference.py` (enumeration reference, deterministic
configurations, trial counting), and `test_certificate_digest.py`. No missing
contract was found, so no milestone was written for it; it is recorded here
as an audit posture.

## 7. Remote publication log

Phase 01 (RBCO-061 through RBCO-063): pushed to origin/main.
- origin/main = 7daf79f (includes fd33b40, afe384e, b744950).
- All three milestone row hashes are verifiable objects in the repository.
- Verified after push: local == remote == 7daf79f.

Phase 02 (RBCO-064 through RBCO-066): pushed to origin/main.
- origin/main = fd0f969 (includes a5179e8, 8a96c52, e2777b1, 3d05cf8, fd0f969).
- All three milestone row hashes are verifiable objects in the repository.
- Verified after push: local == remote == fd0f969.

Phase 03 (RBCO-067 through RBCO-069): pushed to origin/main.
- origin/main contains 54c175d, 41e28bd, and b315fdb.
- Row hashes are the published commits themselves, so they are verifiable
  from any clone of the remote branch.
- Verified after push: local == remote, and each hash is contained in
  origin/main.

Phase 04 (RBCO-070 through RBCO-072): pushed to origin/main.
- origin/main contains 34f261b, e35bfab, and 356406b.
- Row hashes are the published commits themselves, so they are verifiable
  from any clone of the remote branch.
- Verified after push: each hash is contained in origin/main.

Phase 05 (RBCO-073 through RBCO-075): pushed to origin/main.
- origin/main contains 9b54bdc, 9da0898, and 215563c.
- Row hashes are the published commits themselves, so they are verifiable
  from any clone of the remote branch.
- Verified after push: each hash is contained in origin/main.

Phase 06 (RBCO-076 through RBCO-078): pushed to origin/main.
- Push range 4d5655c..697afa3 (main -> main).
- origin/main contains d01ea24, 4500d61, and 697afa3.
- Row hashes are the published commits themselves, so they are verifiable
  from any clone of the remote branch.
- Verified after push: local == remote == 697afa3, and each of the three
  hashes is contained in origin/main (checked with
  `git merge-base --is-ancestor`).
- Repository checks 7 passed, 0 failed before the push.

Phase 07 (RBCO-079 through RBCO-081): pushed to origin/main.
- Push range dd32f06..4a43eb1 (main -> main).
- origin/main contains f8a179e, 5c2fa55, and 4a43eb1.
- Row hashes are the published commits themselves, so they are verifiable
  from any clone of the remote branch.
- Verified after push: local == remote == 4a43eb1, and each of the three
  hashes is contained in origin/main (checked with
  `git merge-base --is-ancestor`).
- Repository checks 7 passed, 0 failed before the push.

Phase 08 (RBCO-082 through RBCO-084): pushed to origin/main.
- Push range 79b8313..830e6a5 (main -> main).
- origin/main contains c8dfc7c, c2a8578, and 830e6a5.
- Row hashes are the published commits themselves, so they are verifiable
  from any clone of the remote branch.
- Verified after push: local == remote == 830e6a5, and each of the three
  hashes is contained in origin/main (checked with
  `git merge-base --is-ancestor`).
- Repository checks 7 passed, 0 failed before the push.

Phase 09 (RBCO-085, with RBCO-086 and RBCO-087 recorded as audit postures):
pushed to origin/main.
- Push range 21d40b2..7c3ae42 (main -> main).
- origin/main contains 7c3ae42.
- The row hash is the published commit itself, so it is verifiable from any
  clone of the remote branch.
- Verified after push: local == remote == 7c3ae42, and
  `git merge-base --is-ancestor 7c3ae42 origin/main` returned exit 0.
- Repository checks 7 passed, 0 failed before the push; full suite 798 OK.

Phase 10 (RBCO-088 through RBCO-090): pushed to origin/main.
- Push ranges de43758..339479c, 339479c..91853ce, and 91853ce..5a606f0.
- origin/main contains 339479c, 91853ce, and 5a606f0.
- Row hashes are the published commits themselves, so they are verifiable
  from any clone of the remote branch.
- Verified after push: each of the three hashes is contained in origin/main
  (checked with `git merge-base --is-ancestor`).
- Repository checks 7 passed, 0 failed before each push; full suite 811, then
  818, then 825 tests, OK.

Phase 11 (RBCO-091 through RBCO-093): pushed to origin/main.
- Push ranges 4370254..6808b94, 6808b94..2629466, and 2629466..a85dc34.
- origin/main contains 6808b94, 2629466, and a85dc34.
- Row hashes are the published commits themselves, so they are verifiable
  from any clone of the remote branch.
- Verified after push: each of the three hashes is contained in origin/main
  (checked with `git merge-base --is-ancestor`).
- Repository checks 7 passed, 0 failed before each push; full suite 830, then
  835, then 839 tests, OK.

Phase 13 (RBCO-097 through RBCO-099): pushed to origin/main.
- Push range 435f714..a058fd0, a058fd0..9470a4d, and 9470a4d..1f5bd46.
- origin/main contains a058fd0, 9470a4d, and 1f5bd46.
- Repository checks 7 passed, 0 failed before each push; full suite 880, 900,
  then 915 tests, OK.

Phase 14 (RBCO-100 through RBCO-102): pushed to origin/main.
- Push range 1f5bd46..c8f110f, c8f110f..8231e8a, and c8f110f..622c4b9.
- origin/main contains c8f110f, 8231e8a, and 622c4b9.
- Repository checks 7 passed, 0 failed before each push; full suite 936, 964,
  then 964 tests, OK.

Phase 15 (RBCO-104 through RBCO-106): pushed to origin/main.
- Push range b2a773f..f5c8a9d, f5c8a9d..a63440e, and a63440e..7e601ee.
- Repository checks 7 passed, 0 failed before each push; full suite 1009, 1021,
  then 1038 tests, OK.

Phase 16 (RBCO-107 through RBCO-109): pushed to origin/main.
- Push range 7e601ee..64b8171, 64b8171..95eac64, and 95eac64..013fb08.
- Repository checks 7 passed, 0 failed before each push; full suite 1053, 1061,
  then 1078 tests, OK.

Phase 17 (RBCO-110 through RBCO-112): pushed to origin/main.
- Push range 013fb08..2c11239, 2c11239..1f52d61, and 1f52d61..f8eca02.
- Repository checks 7 passed, 0 failed before each push; full suite 1086, 1095,
  then 1103 tests, OK.

Phase 18 (RBCO-113): pushed to origin/main.
- Push range f8eca02..80d6228.
- Repository checks 7 passed, 0 failed; full suite 1112 tests, OK.

Phase 12 (RBCO-094, RBCO-095, with RBCO-096 recorded as an audit posture):
pushed to origin/main.
- Push range 50632ef..c98b83e and c98b83e..5b39c38 (main -> main).
- origin/main contains c98b83e and 5b39c38.
- Row hashes are the published commits themselves, so they are verifiable
  from any clone of the remote branch.
- Verified after push: `git push` reported `50632ef..5b39c38  main -> main`.
- Repository checks 7 passed, 0 failed before the push; full suite 857 OK.

## 8. Remaining uncommitted changes

At the end of the Phase 04 session the working tree held only preserved
untracked paths, deliberately never staged:

- `tests/test_risk/test_robust_objective.py.step2.8.19-pre-zero-width-20261203-170257.bak`
- `tmp/` (scratch probe scripts, including `tmp/probe_channel_identity.py`
  and `tmp/probe_certificate_encoding.py` from Phase 06)

`MachineLearningCVE/*.csv` remains local and gitignored.

## 9. How to resume

1. Read this ledger.
2. Run `..\.venv\Scripts\python.exe -m unittest discover -s tests`.
3. Run `..\.venv\Scripts\python.exe scripts/check_repository.py`.
4. Note the last milestone marked `committed` and `published`.
5. Begin the next incomplete milestone.

## 10. Session handoff (2026-12-07 end of session)

Superseded by section 11; retained for the record.

**State carried forward.** Last completed milestone: RBCO-072. Phases 01
to 04 are complete and published. Milestones committed: 12 of 90.
Cumulative across both programmes: 72 of 150. Full suite 720 tests, OK.
Repository checks 7 passed, 0 failed.

**Published heads at handoff.**

| Item | Value |
|---|---|
| `origin/main` | `141ff41` |
| Phase 04 milestones | `34f261b`, `e35bfab`, `356406b` |
| Phase 03 milestones | `54c175d`, `41e28bd`, `b315fdb` |
| Phase 02 milestones | `722e781`, `a9a8de0`, `e793ff4` (published as `a5179e8`, `8a96c52`, `e2777b1`) |
| Phase 01 milestones | `0aa9fa0`, `1d4dafc`, `7e3a973` (published as `fd33b40`, `afe384e`, `b744950`) |
| Programme start HEAD | `38bb514` |

**Next action: Phase 05, RBCO-073 through RBCO-075 (protected-resource
risk semantics).** Proposed subjects:

- RBCO-073 `fix: clarify protected-resource event evaluation`
- RBCO-074 `test: add independent protected-event reference tests`
- RBCO-075 `docs: formalize protected-event horizon semantics`

**Audit starting points for Phase 05** (not yet done; recorded so the next
session does not re-derive them):

- The protected-event definition lives in three places that must agree:
  `_event_for_assignment` in `src/rbco/risk/exact.py`,
  `_protected_event_for_assignment` in `src/rbco/risk/robust_objective.py`,
  and the simulator's terminal-state convention in
  `tests/test_propagation/test_terminal_horizon.py`.
- Both evaluators return True as soon as the protected set intersects the
  compromised set, including at t=0 before any transition. A protected node
  already compromised initially therefore gives risk exactly 1; this is
  tested in `tests/test_risk/test_analytical_regression.py`.
- `validate_protected_resources` in `src/rbco/risk/_validation.py` and
  `_assert_protected_event_coverage` in `src/rbco/model.py` overlap; check
  whether one delegates to the other before adding a third.
- If a milestone's proposed content already exists, replace it and record the
  replacement in section 5b, as was done for RBCO-067.

**Workflow that was in use, and should continue.** One milestone at a time:
implement, run the focused tests plus the full suite, commit with a
conventional subject, then amend or follow with the ledger row, push the
phase's three milestone commits, verify each hash is contained in
`origin/main`, and record publication. Run `check_repository.py` before every
push. Never force-push, never rewrite published history, never stage the
`.bak` fixture, `tmp/`, or any dataset.

## 11. Session handoff (2026-12-08, end of Phase 05)

Superseded by section 12; retained for the record.

**State carried forward.** Last completed milestone: RBCO-075. Phases 01 to
05 are complete and published. Milestones committed: 15 of 90. Cumulative
across both programmes: 75 of 150. Full suite 733 tests, OK. Repository
checks 7 passed, 0 failed.

**Published heads.** `origin/main` contains `9b54bdc`, `9da0898`, and
`215563c`. At the time of this note the remote head was `41116b3`, the
ledger recording commit that immediately precedes this one; a commit cannot
name its own hash, so the head is written that way deliberately rather than
recorded as a ref that is stale by construction.

**Correction made this session.** Section 10 had recorded `origin/main` as
`4e51dd1`, one commit behind the actual head, because the handoff commit
itself moved the ref. Fixed in `362ec54`.

**Next action: Phase 06, RBCO-076 through RBCO-078.** The phase's subjects
are not fixed yet and must be audited before work starts. Recorded starting
points, none yet investigated:

- `src/rbco/risk/robust_optimizer.py`: whether the branch-and-bound search
  exploits the monotonicity of the protected event, and whether its pruning
  certificate assumes anything the event definition does not give it.
- `src/rbco/risk/robust_certificate.py`: whether certificate verification
  is independent of the optimizer's own bounds.
- `src/rbco/model.py` versus `src/rbco/risk/_validation.py`: the two
  duplicated protected-resource domain checks noted in
  `docs/research/protected_event_semantics.md`; merging them is a plausible
  milestone if the audit finds no larger gap.

If a proposed milestone's content already exists, replace it with an equally
substantial missing improvement and record the replacement in section 5b, as
was done for RBCO-067.

## 12. Session handoff (2026-12-08, end of Phase 06)

Superseded by section 13; retained for the record.

**State carried forward.** Last completed milestone: RBCO-078. Phases 01 to
06 are complete and published. Milestones committed: 18 of 90. Cumulative
across both programmes: 78 of 150. Full suite 758 tests, OK. Repository
checks 7 passed, 0 failed.

**Published heads.** `origin/main` contains `d01ea24`, `4500d61`, and
`697afa3`. At the time of this note the remote head was `697afa3`, but the
commit this note lives in follows it, so the authority for the head is the
ref itself, not this line; a commit cannot name its own hash.

**What Phase 06 changed, in one line each.** The protected-resource rule
set now has one implementation with three adapters; certificates encode to
canonical JSON with exact integer-pair values and a flat pre-order
partition; and that encoding is pinned as lossless, re-verifiable and
tamper-evident.

**Next action: Phase 07, RBCO-079 through RBCO-081.** Subjects are not yet
fixed and must be audited before work starts. Recorded starting points,
none yet investigated:

- `src/rbco/risk/estimator.py`: `RiskEstimate` and the sampling estimator.
  Whether its reported interval semantics hold at zero samples, and
  whether its sampling loop is consistent with the exact evaluator it
  cross-checks.
- A certificate fingerprint over the new canonical encoding, so two proofs
  can be compared by digest without comparing trees. Deliberately left out
  of RBCO-077 to keep that milestone's scope to lossless encoding; it is a
  plausible standalone milestone if the audit finds nothing larger.
- `src/rbco/risk/bernstein.py`: for a multilinear polynomial the degree-one
  Bernstein coefficients coincide with the corner values, so the Bernstein
  bound and the verifier's corner maximum agree exactly. That coincidence
  is relied on by the verifier's `node.upper_bound != local_upper_bound`
  check but is not stated anywhere as a contract; a note or a test may be
  the right milestone.

If a proposed milestone's content already exists, replace it with an equally
substantial missing improvement and record the replacement in section 5b.

## 13. Session handoff (2026-12-08, end of Phase 07 audit)

Superseded by section 14; retained for the record.

**State carried forward.** Last completed milestone: RBCO-081. Phases 01 to
07 are complete and published. Milestones committed: 21 of 90. Cumulative
across both programmes: 81 of 150. Full suite 781 tests, OK. Repository
checks 7 passed, 0 failed.

**Published heads.** `origin/main` contains `f8a179e`, `5c2fa55`, and
`4a43eb1`. As in sections 11 and 12, this note cannot name the commit that
contains it; the ref itself is the authority for the head.

**What Phase 07 changed, in one line each.** A configuration with no
sampling variance is now decided once and reported as exact rather than as
an interval; a certificate has a SHA-256 fingerprint over its canonical
encoding; and the sampled estimator is now bracketed by an
assignment-enumeration reference driven by the canonical protected-event
walk.

**Next action: Phase 08, RBCO-082 through RBCO-084.** Subjects are not yet
fixed and must be audited before work starts. Recorded starting points, none
yet investigated:

- `src/rbco/risk/interval_bounds.py`: the second, different enclosure used
  to cross-check certificate leaves. Whether it is exercised on
  budget-infeasible boxes and on zero-width coordinates, and whether its
  stated interval semantics match the degree-one Bernstein bound it is
  compared against.
- `src/rbco/risk/partition_audit.py`: the coverage audit walks the partition
  separately from the verifier. Whether the two can disagree about a split
  that leaves a gap, or about an overlap that is not a shared boundary.
- `docs/research/probability_representation.md` records that the fixed-tensor
  exact evaluator and the polynomial builder both read stored floats as
  exact binary rationals. Whether anything verifies the two agree on the same
  graph is the consistency question for the exact tensor path, analogous to
  what RBCO-081 just did for the sampled path.

If a proposed milestone's content already exists, replace it with an equally
substantial missing improvement and record the replacement in section 5b, as
was done for RBCO-067, Phase 06, and Phase 07.

## 14. Session handoff (2026-12-09, end of Phase 11)

**State carried forward.** Last completed milestone: RBCO-093. Phases 01 to
11 are complete and published. Milestones committed: 31 of 90. Cumulative
across both programmes: 91 of 150. Full suite 839 tests, OK. Repository
checks 7 passed, 0 failed.

**Published heads.** `origin/main` contains `f8a179e`, `5c2fa55`,
`4a43eb1`, `c8dfc7c`, `c2a8578`, `830e6a5`, `7c3ae42`, `339479c`,
`91853ce`, `5a606f0`, `6808b94`, `2629466`, and `a85dc34`. As in sections
11, 12, and 13, this note cannot name the commit that contains it, and the
Phase 11 recording commit that follows the handoff prose is not named
either; the ref itself is the authority for the head.

**What Phase 08 changed, in one line each.** The interval enclosure is now
pinned to collapse exactly on zero-width boxes and to skip budget-infeasible
leaves by kind; the coverage audit and the verifier are shown to disagree on a
budget-infeasible bounded leaf; and the exact fixed-tensor evaluator is pinned
as coordinate-wise monotone in each transition probability.

**What Phase 09 changed, in one line each.** The Bernstein box bound is now
pinned to an independently enumerated corner oracle on hand-built and seeded
boxes, and to the separately written interval enclosure on a zero-width box;
the determinism probe is recorded as a procedure with its scope limits; and two
proposed milestones are recorded as audit postures because their content
already existed and was already tested.

**What Phase 10 changed, in one line each.** The benchmark test package is
discoverable again, so eight schema tests that had never run now run; the
five-case audit sweep is pinned to its verified certificates and analytical
optima; the memory report and the process RSS helper contract are pinned; and
the curated facade now exports the certificate encoding and digest, with a
contract test and a facade-only round trip.

**What Phase 11 changed, in one line each.** The Bernoulli sampler is pinned
to one draw per edge in identifier order, with a read-only result; a v1
uncertainty payload written by another implementation decodes to the same set
and re-encodes to the same digest; and the diagnostics coordinate count is
tied to the uncertainty set and the polynomial built from the same sequence.

**Phase 08 audit record.** All three starting points were investigated before
implementation; the full audit is in section 5c. Summary:

- RBCO-082 (interval_bounds): kept and re-scoped to the genuinely missing
  zero-width behaviour and three-module integration.
- RBCO-083 (partition_audit disagreement): replaced by a concrete
  disagreement milestone.
- RBCO-084 (exact-tensor vs polynomial agreement): replaced because the content
  already existed; replaced by a monotonicity property test.

**Phase 08 milestones, final.**

- RBCO-082 `test: verify the interval enclosure collapses on zero-width leaves
  and skips budget-infeasible leaves` (kept, re-scoped).
- RBCO-083 `test: demonstrate the coverage audit and verifier can disagree on
  a budget-infeasible bounded leaf` (replacement).
- RBCO-084 `test: tie the exact fixed-tensor evaluator to the polynomial's
  coordinate-wise monotonicity` (replacement, content already existed).

**Phase 09 audit record.** All three starting points were investigated before
implementation; the full audit is in section 5d. Summary:

- RBCO-085 (Bernstein and robust_optimizer): kept and re-scoped to the one
  genuinely missing cross-module invariant, the zero-width identity between the
  Bernstein bound and the interval enclosure.
- RBCO-086 (result_validation sampled feasible-point check): replaced by a
  recorded audit posture; the necessary-condition check is already stated and
  already tested end-to-end, and no missing failure mode was found.
- RBCO-087 (public API surface): replaced by a recorded audit posture; neither
  `rbco.risk` nor `rbco.api` leaks internal modules.

**Phase 09 milestones.**

- RBCO-085 `test: pin the exact Bernstein box bound to an independent
  multilinear corner oracle and to the interval enclosure on one zero-width
  case` (replacement, published as `7c3ae42`).

**Phase 10 audit record.** All three starting points were investigated before
implementation; the full audit is in section 5e. Summary:

- RBCO-088 (benchmark script): kept, and found a real defect first. The
  benchmark test package had no `__init__.py`, so eight tests were skipped by
  discovery, and `--audit-sweep` was not tested at all.
- RBCO-089 (memory helpers): kept and re-scoped to the memory report path and
  the helper's documented return contract.
- RBCO-090 (facade contract): kept and re-scoped; the facade was coherent but
  did not export the certificate encoding or digest.

**Phase 10 milestones.**

- RBCO-088 `test: pin the benchmark audit sweep and run the skipped benchmark
  tests` (kept, published as `339479c`).
- RBCO-089 `test: pin the benchmark memory report and the process RSS helper
  contract` (kept, re-scoped, published as `91853ce`).
- RBCO-090 `feat: export the certificate encoding and digest from the curated
  facade and pin the facade contract` (kept, re-scoped, published as
  `5a606f0`).

**Phase 11 audit record.** All four recorded modules were investigated before
implementation; the full audit is in section 5f. Summary:

- RBCO-091 (propagation sampling): kept and re-scoped to the draw-consumption
  contract.
- RBCO-092 (canonical schema): kept and re-scoped to a foreign writer's
  payload.
- RBCO-093 (graph diagnostics): kept and re-scoped to the identity with the
  uncertainty set and the polynomial.
- `estimator.py`: audited and already covered; recorded as an audit posture
  with no milestone.

**Phase 11 milestones.**

- RBCO-091 `test: pin the Bernoulli sampler to one draw per edge in identifier
  order` (kept, re-scoped, published as `6808b94`).
- RBCO-092 `test: pin cross-writer compatibility for the v1 uncertainty
  schema` (kept, re-scoped, published as `2629466`).
- RBCO-093 `test: tie the graph diagnostics coordinate count to the polynomial
  domain` (kept, re-scoped, published as `a85dc34`).

**Next action: Phase 12, RBCO-094 through RBCO-096.** The first audit pass at
the end of Phase 11 checked three candidate modules and found two already
covered, which is recorded here so the next session does not repeat it:

- `src/rbco/risk/protected_event.py`: `iter_compromised_states` is already
  pinned against the simulator transition for every assignment on a small
  graph, including the initial state and the terminal edge, by
  `tests/test_risk/test_protected_event_reference.py` (RBCO-074).
- `src/rbco/allocations/types.py`: 52 fixtures across
  `tests/test_allocations/` already cover grant shapes, identifier rules,
  duplicate grants, ownership, horizon boundaries, horizon mismatch in both
  directions, per-transition capability checks, and reachability.
- The verifier side of `src/rbco/risk/robust_certificate.py` already has
  traversal, cycle, shared-subtree, deep-partition, node-limit, forgery
  corpus, and re-verification coverage in `tests/test_risk/`.

So Phase 12 must be chosen by a fresh audit of modules that genuinely lack a
contract, not by re-testing the above. Remaining candidates worth auditing
first: `src/rbco/risk/protected_event.py`'s agreement with
`evaluate_fixed_tensor_risk_exact` on the same assignment for a graph with no
protected node, `src/rbco/graphs/types.py` snapshot metadata stability, and
`src/rbco/model_validation.py` issue ordering.

If a proposed milestone's content already exists, replace it with an equally
substantial missing improvement and record the replacement in section 5b, as
was done for RBCO-067 and for Phases 06 through 11.

**Workflow unchanged.** One milestone at a time: implement, run the focused
tests plus the full suite, commit with a conventional subject, push the phase's
three milestone commits, verify each hash is contained in `origin/main`, and
record publication in a `docs:` commit. Run `check_repository.py` before every
push. Never force-push, never rewrite published history, never stage the
`.bak` fixture, `tmp/`, or any dataset.

## 5g. Phase 12 audit record (2026-12-09, before implementation)

Phase 12 proposed three subjects (protected-event agreement with
`evaluate_fixed_tensor_risk_exact` on a graph with no protected node, snapshot
metadata stability in `graphs/types.py`, and issue ordering in
`model_validation.py`). Each was audited before any code was written; findings
below.

RBCO-094 (no protected node). Audit finding: no defect, but five untested
branches on one documented semantics. The model contract states the
protected-resource rules for "every protected identifier", so an empty set
satisfies them vacuously. The audit probe showed that the exact evaluator
returns 0, the polynomial has all-zero coefficients, the optimizer reports
`exact_optimum` with equal zero bounds, and the estimator returns an exact
zero-width result; nothing asserted any of that, and nothing tied the zero to
an input whose trajectory really does reach the resource. The milestone was
re-scoped to that agreement across all five paths.

RBCO-095 (issue ordering). Audit finding: a real defect. `validate_model_domain`
promises "reports every violation found", but its probability-agreement loop
indexed `nominal_probabilities[coordinate]` for every expected coordinate,
including coordinates the same pass had just reported as missing, so the
validator raised `KeyError` instead of returning the error list. The audit
probe reproduced it on a two-transition graph. The milestone was re-scoped to
the defect fix plus a pinned report order.

RBCO-096 (snapshot metadata stability). Audit finding: already covered.
`tests/test_graph_types.py`
`test_identity_metadata_is_checked_after_disappearance` and
`tests/test_propagation/test_graph_schema_audit.py`
`test_node_identity_metadata_must_be_stable` already pin that a node keeps its
`node_type` and `compromise_eligible` designation across a disappearance and
reappearance. No missing failure mode was found, so the milestone is replaced
by this audit record rather than by new code.

## 15. Session handoff (2026-12-09, end of Phase 12)

**State carried forward.** Last completed milestone: RBCO-096 (recorded as an
audit posture; the last published code milestone is RBCO-095). Phases 01 to 12
are complete and published. Milestones committed: 33 of 90. Cumulative across
both programmes: 93 of 150. Full suite 857 tests, OK. Repository checks 7
passed, 0 failed. Local `main` equals `origin/main` after the Phase 12 push.

**Where the remaining work comes from.** The originally recorded candidate
list is now exhausted and audited. The remaining 57 milestones of this
programme are defined in `docs/EXPANSION_BACKLOG.md`, which was built from the
paper's planned evaluation section and the repository audit: scenario
generators, the outer schedule search, baselines, an experiment runner, a
vectorised Monte Carlo estimator, scaling measurements, ablations, dataset
adapters, a certificate extension, a visualisation command center, paper
assets, and one-command reproduction. Every item lists its acceptance test and
size; an item whose content already exists is removed from the backlog rather
than implemented twice, and the removal is recorded here.

**First action at the next session.** Read `docs/EXPANSION_BACKLOG.md`, take its
first item that is not `done`, and run the per-item loop (audit, implement,
test, commit, push, ledger).

## 16. Session handoff (2026-12-09, end of Phase 14)

**State carried forward.** Last completed milestone: RBCO-102. Phases 01 to 14
are complete and published. Milestones committed: 39 of 90. Cumulative: 99 of
150. Full suite 964 tests, OK. Repository checks 7 passed, 0 failed. Local
`main` equals `origin/main` after the Phase 14 push (`622c4b9`).

**What Phases 13 and 14 added.** A scenario layer (four seeded families), the
outer schedule search with an explicit candidate set and a provable-optimality
flag, four baselines evaluated like for like, a resumable experiment runner
with manifests, a batched numpy Monte Carlo estimator calibrated against the
exact evaluator, and a measured scaling report.

**New dependency.** `numpy>=2.0,<3` is declared in `pyproject.toml` for
`rbco.risk.vectorized`. It was already installed at 2.5.5; no download was
needed and the storage budget stays unused. A CUDA `torch` backend was
considered and rejected without a measured benefit; see `docs/_decisions.md`.

**Next action: EB-07 (RBCO-103), the sensitivity and ablation sweep.** Build a
statistics layer over stored experiment rows: per grid cell, a mean, a
confidence interval and an effect size against the static baseline, computed
from the CSV the runner wrote, with tests on a hand-computed table. Then EB-08
(dataset adapter and checksummed cache), EB-09 (schedule certificate
binding), EB-10 to EB-12 (command-centre backend, frontend, figure and table
generators), and EB-13 (one-command reproduction).

**Progress after this handoff.** EB-07 (RBCO-103, statistics over stored runs)
is published as `59f524a`; row 40, the counts (40 of 90, 100 of 150), and the
backlog status were recorded in the docs commit that follows it. Phase 15
continues with EB-08 (RBCO-104) and EB-09 (RBCO-105).

## 17. Session handoff (2026-12-09, end of Phase 18 start)

**State carried forward.** Last completed milestone: RBCO-113. Milestones
committed: 50 of 90. Cumulative: 110 of 150. Full suite 1112 tests, OK.
Repository checks 7 passed, 0 failed. Local `main` equals `origin/main` after
the RBCO-113 push (`80d6228`).

**What Phases 15 to 18 added.** An edge-list dataset adapter with a checksummed
size-accounted cache; a verifiable outer schedule certificate; a dependency-free
JSON API over stored runs, a scenario data model, and an offline command-centre
page; SVG figures and LaTeX tables written from stored results; a budget curve
computed from real certificates; one-command reproduction; and repeated scaling
measurements whose measured spread is now in the report.

**Backlog state.** Every item in `docs/EXPANSION_BACKLOG.md` is done. There is no
remaining queued item, so the next milestone must come from a fresh audit of the
repository or from the conditional list (GPU backend, second uncertainty family,
relaxation for larger coordinate counts). Those conditional items each need a
dependency decision, and the GPU one needs a measured benefit before it may be
added; do not start one without recording that decision in `docs/_decisions.md`.

**Measured numbers that matter.** The repeated scaling runs show about 50%
relative spread, so only order-of-magnitude claims are supported: exact
evaluation is exponential in the coordinate count, the certified search is
sub-second at three to five coordinates, and the batched estimator costs tens to
hundreds of nanoseconds per trial with a peak set by the batch size.

