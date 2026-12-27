# RBCO handoff — studio/mission-control · 2026-12-20

**Branch** studio/mission-control (tracking origin/studio/mission-control), HEAD dbd949f (pushed, tag bound-ui-3) with R1–E2 work uncommitted on top. Latest merged milestone RBCO-174. The scoped synthetic study is complete; the full original vision is not. Both-remotes push is blocked: only `origin` exists; no mirror URL has been supplied, so the two-remote protocol cannot be completed.

## Resume here

Run the green gate before every push:
  .\.venv\Scripts\python.exe -m unittest discover -s tests        # 1572 tests OK
  .\.venv\Scripts\python.exe scripts/check_repository.py          # 10 passed, 0 failed
Then commit logical changes (one per commit, subject `type: summary`, body carries `RBCO-NNN` on its own line), push to origin/studio/mission-control, and tag significant bounds (`git tag -a bound-<NNN>`). Do not force-push or push a red tree.

Server: `.\.venv\Scripts\python.exe -m rbco_studio.server --port 8765`, then http://127.0.0.1:8765/. Browser check: `scripts/check_browser.cjs http://127.0.0.1:8765 tmp\browser`.

`src/rbco_studio` is exploratory and separate from the frozen benchmark.

1. `python -I -S scripts/reproduce_service.py` verifies all 800 inputs, 12,800 rows and canonical report assets. Scientific hash: `f1d1849aaf7cbb3ace3e2d58a412403065d33f792da03171e6f37cd73b47cb39`. Keep the archived service revision for replay; never silently update its digest.
2. `python scripts/project_status.py --refresh` regenerates docs/development/RBCO_90_MILESTONE_PROGRESS.md and docs/EXPANSION_BACKLOG.md and binds the run to the source digest.
3. Docker evidence in reports/verification/. Hosted Ubuntu only; no Windows verification. No published image.

## Completed in this session (uncommitted as of this note)

- R1 exposure workload family: `exposure_scenario` generator and registry entry, `exposure_tasks` in the service model, `exposure-r1-1` frozen archive (100 cells / 1600 rows), `configs/exposure_plan.json`, `scripts/exposure_summary.py`, `docs/development/EXPOSURE_RESULTS_SUMMARY.md`, archive contract tests. Distribution: feasible 88 / infeasible 12 / uncertified 0; never filtered by the proposed method; old proxy retained as control.
- `scripts/service_run.py` refactor (`inputs`/`collect`/`load`/gate, `--plan/--freeze/--out/--work/--collect`) and refreshed archived manifest/runner digests; `reports/service/SHA256SUMS` updated.
- E2 credibility guards: `analytical_bound` task-utility evidence label, manifest method-count/duplicate validation, per-value what-if evidence columns, provenance required-field verification.
- E1 critical-task fallback path and resource-limit taxonomy, rendered in `frontend.py`.
- U5 provenance bundle fields (`PROVENANCE_FIELDS`, `REPRODUCTION_FIELDS`, `FILE_FIELDS`) and nested required-field verification.

## Disposition and acceptance criteria

- R1: complete — exposure distribution reported (feasible 88 / infeasible 12 / uncertified 0), never filtered by proposed method, old proxy retained as control.
- R2–R8: not started. Per the work order, hold and record facts rather than synthesise substitutes:
  - R2 held-out evaluation endpoint: no independently calibrated evaluation model; no predeclared equivalence margin. Stop — do not implement equivalence testing against undeclared data.
  - R3 calibration and trace adapter: no rights-cleared workflow trace exists. Record this fact and stop — do not synthesise a trace and call it calibration.
  - R4 policy-level risk bound: not derived; online results remain simulation-only and labelled as such in the UI.
  - R5 uncertainty-set sensitivity: negative stress result (70 dynamic vs 62 fixed failures) retained in `docs/research/STATISTICAL_AND_ABLATION_ANALYSIS.md`; no radius selected on the final evaluation set.
  - R6 scaling grid: no separate scaling grid measured; GPU only if end-to-end measurements justify it.
  - R7 statistics hardening: seeds within strata treated as the frozen design; no re-randomisation or adjusted rejections beyond the recorded strata.
  - R8 source-grounded novelty comparison: related-work review scoped to implemented code (14 references), not a systematic passage-level comparison. Present a reduction to a known formulation as application engineering where it suffices.
- P1–P3 historical: a84a38f, 11b261f, 98a5708. Six inaccessible historical objects matched by subject and touched files, retaining old hashes. The 90-row ledger verifies commit/path presence, not scientific validity.
- P4–P9: service-v2 approved in place of the blocked bulk plan. The old proxy is a control. Require nonconstant rewards, exact small checks, disjoint pilot, frozen design before outcomes, verified archive, complete stratified and negative results, regenerated figures and clean replay. These apply to the reduced design only. No general benchmark claims.
- P10 passed on Linux as above. P11–P12 scoped draft and audit delivered, not a submission. For post-90 rows use the follow_up section of the ledger; the latest commit is identified by its unique RBCO-NNN subject prefix, not a self-referential hash.
- Out of scope for this freeze: public or live agent data (no validated inputs or rights), broad scales (generator limits), general MILP and policy guarantees (different solver and proof needed), adaptive threats and partial observation (different model), GPU (no measured benefit), live 3D platform (read-only replay only), bulk storage (superseded) and publication (insufficient evidence). Requirements to reopen research claims are in the readiness review. No full Windows or laptop replication.

## Milestone log

- RBCO-179 docs: regenerate status and backlog; record R2–R8 stop facts in HANDOFF.
- RBCO-178 add: E1 critical-task fallback path and resource-limit taxonomy.
- RBCO-177 add: E2 evidence-class labels, provenance fields and what-if evidence columns.
- RBCO-176 refactor: service_run freeze/collect/load gate and refreshed archived digests.
- RBCO-175 add: R1 exposure workload family and frozen exposure-r1 archive.
- RBCO-174 Add studio access and audience walkthrough to the README gallery. Five README checks passed. The guide distinguishes the local app from the static capture and step risk from full-horizon risk.

- RBCO-173 Record hosted studio deployment verification. Ubuntu CI 49077723404 passed at 4818a68. Same image, distinct containers, persistent traces, build revision comparison and both browser flows. No Windows verification.

- RBCO-172 Interactive simulation studio and controller replay. Six focused tests and host Chromium passed: camera, graph editing, launch, policy comparison, saved runs, controller and classic replay. Windows untested.

- RBCO-171 README demo gallery. Two browser PNGs embedded; five README checks passed. Next: interactive studio.

- RBCO-170: archived check-run receipt and closed the Docker gate.
- RBCO-169: verified two containers, persistent traces and browser, run 49073759264.
- RBCO-168: added hosted verification. Initial run 49073610103 failed;
  diagnostic storage redirect inaccessible. Superseded by RBCO-169.
- RBCO-167 Readiness review, ledger reconciliation and final verification — docs/research/IEEE_TIFS_READINESS_REVIEW.md; gate: digest-bound full suite, repository checks and clean replay.
- RBCO-166 Evaluation manuscript and bounded claims audit — docs/research/CLAIMS_AUDIT.md; 12000 witness checks and raw counter assertions passed.
- RBCO-165 Browser replay evidence and Docker integration gate (image unverified) — docs/development/deployment.md; host Chromium 131 A-H passed; no Docker CLI or engine.
- RBCO-164 Offline scientific and artifact reproduction — scripts/reproduce_service.py; isolated CPython replay and checksum verification passed.
- RBCO-163 Generate four SVG figures and four TeX tables from stored outcomes — scripts/service_figures.py; Figure regeneration test passed; PNG and PDF exports rendered via Chromium 131.
- RBCO-162 Paired inference, ties and sensitivity diagnostics — docs/research/STATISTICAL_AND_ABLATION_ANALYSIS.md; 3 analysis tests; 96 tests and 256 stratum summaries.
- RBCO-161 Resumable study and verified compact outcomes — reports/service/manifest.json; 800 inputs replayed, 12800 rows, archive integrity and resume tests.
- RBCO-160 Freeze service-v2 protocol, methods and compact pilot — docs/development/CONFIRMATORY_EXPERIMENT_PLAN.md; 192 pilot cells; service and policy tests.
- RBCO-159 Independent service and exact two-step certificate — docs/research/TASK_PROXY_AND_TOPOLOGY_AUDIT.md; 4 service tests passed.
