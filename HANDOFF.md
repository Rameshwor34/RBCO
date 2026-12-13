# RBCO handoff — RBCO-174 · 2026-12-13

**Branch** arena/5f243ba4-rbco. **P10 verified** on hosted Ubuntu at
`d914120` (run 49073759264). This is not Windows verification. Do not submit.
The scoped synthetic study is complete; the full original vision is not.

## Resume here

Studio: `./Start-Demo.ps1` or `docker compose up --build --wait -d`, then
http://localhost:8765/. Use `/classic` for A–H. See `docs/development/deployment.md`.
`src/rbco_studio` is exploratory and separate from the frozen benchmark.
Studio CI passed at `4818a68` (49077723404), see
`reports/verification/studio-docker.json`. Hosted Ubuntu only; Windows Desktop
launch and visual review remain local checks. No published image.

1. `python -I -S scripts/reproduce_service.py` from a clean checkout verifies
   all 800 inputs, 12,800 rows and canonical report assets. Scientific hash:
   `f1d1849aaf7cbb3ace3e2d58a412403065d33f792da03171e6f37cd73b47cb39`.
   See `docs/development/SERVICE_REPRODUCTION.md`. The frozen digest covers
   the full src/rbco Python tree, not just policy code. Keep the archived revision for
   replay; never silently update its digest after changing implementations.
2. For the full engineering suite use complete Git history and an editable
   install with NumPy 2.x. `python -m unittest discover -s tests`, then
   `python scripts/check_repository.py`. After edits, stage sources and use
   `python scripts/project_status.py --refresh`. Generated snapshot stores
   the base revision at test time; the content digest binds the tested tree.
3. Docker evidence: `reports/verification/docker.json` and
   `docs/development/deployment.md`. Hosted artifact 16658833279 contains
   the logs and screenshots; download before 2026-12-20 05:53 UTC if needed.
   Reproduce with `python scripts/check_deployment.py` on a Docker host.
   The image was not published. Re-run after changing deployment inputs.
4. Keep the review decision and negative findings visible. Start with
   `docs/research/IEEE_TIFS_READINESS_REVIEW.md`, `docs/research/CLAIMS_AUDIT.md`
   and `docs/research/RBCO_MANUSCRIPT_DRAFT.md`.

## Disposition and acceptance criteria

- P1–P3 historical: a84a38f, 11b261f, 98a5708. Six inaccessible historical
  objects were matched by subject and touched files, retaining old hashes.
  The 90-row ledger verifies commit/path presence, not scientific validity.
  Prior targeted literature metadata is not a systematic full-text survey.
- P4–P9: service-v2 approved in place of the blocked bulk plan. The old
  proxy is a control. Require nonconstant rewards, exact small checks,
  disjoint pilot, frozen design before outcomes, verified archive, complete
  stratified and negative results, regenerated figures and clean replay.
  These apply to the reduced design only. No general benchmark claims.
- P10 passed on Linux as above. P11–P12 scoped draft and audit delivered, not a
  submission. For post-90 rows use the follow_up section of the ledger;
  the latest commit is identified by its unique RBCO-174: subject prefix,
  not a self-referential hash. Verify remote equality before continuing.
- Out of scope for this freeze: public or live agent data (no validated
  inputs or rights), broad scales (generator limits), general MILP and
  policy guarantees (different solver and proof needed), adaptive threats
  and partial observation (different model), GPU (no measured benefit),
  live 3D platform (read-only replay only), bulk storage (superseded) and
  publication (insufficient evidence). Requirements to reopen research
  claims are in the readiness review. No full Windows or laptop replication.

## Milestone log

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
