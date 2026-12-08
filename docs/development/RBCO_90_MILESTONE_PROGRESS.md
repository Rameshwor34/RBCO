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
| Python | `.\\.venv\\Scripts\\python.exe` (CPython 3.12.10) |
| Supported test invocation | `.\.venv\Scripts\python.exe -m unittest discover -s tests` (editable install) |
| Also valid | `$env:PYTHONPATH = 'src'; .\.venv\Scripts\python.exe -m unittest discover -s tests` |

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

## 6. Cumulative counts


- First programme completed: 60 commits.
- This programme: 21 of 90 committed (21 milestones + 9 recording and
  handoff commits).
- Cumulative: 81 of 150 committed.

## 5b. Replacement record

RBCO-067 originally proposed improving temporal graph schema and horizon
consistency validation. The audit found that validation already present in
``GraphSequence.__post_init__`` and ``GraphSnapshot.__post_init__``:
consecutive time indices from zero, the terminal-snapshot probability rule,
complete probability coverage, duplicate node/edge identifiers, endpoint
eligibility, capability ownership, self-loop permission, duplicate-channel
strictness, and node identity metadata stability. Re-implementing them
would have duplicated published behaviour, so the milestone was replaced
by a genuinely missing horizon-consistency boundary: opt-in propagation
channel identity, which the audit probe showed was accepted before the
change (``edge_id`` ``e1`` denoting ``src->a`` at t=0 and ``src->b`` at
t=1). The default stays lenient because an existing analytical regression
fixture deliberately encodes a shared identifier across a multi-hop path
(``test_repeated_edge_id_at_different_times_is_distinct_coordinates``).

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

## 8. Remaining uncommitted changes

At the end of the Phase 04 session the working tree held only preserved
untracked paths, deliberately never staged:

- `tests/test_risk/test_robust_objective.py.step2.8.19-pre-zero-width-20261203-170257.bak`
- `tmp/` (scratch probe scripts, including `tmp/probe_channel_identity.py`
  and `tmp/probe_certificate_encoding.py` from Phase 06)

`MachineLearningCVE/*.csv` remains local and gitignored.

## 9. How to resume

1. Read this ledger.
2. Run `.\.venv\Scripts\python.exe -m unittest discover -s tests`.
3. Run `.\.venv\Scripts\python.exe scripts/check_repository.py`.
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

## 13. Session handoff (2026-12-08, end of Phase 07)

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

