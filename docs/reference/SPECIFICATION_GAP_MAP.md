# RBCO specification and target-state gap map

This map compares the supplied two-page research brief and eight supplemental
target diagrams with the checked-out repository. The PDF is the original
source document; the diagrams are separate visual acceptance guidance. Where
they differ, both statements are preserved here until the project resolves
the design choice. A diagram or passing test is not evidence that a scientific
claim is established.

## Source bundle

- Original brief: [`source/RBCO_Risk_Bounded_Capability_Reallocation_Project_Brief.pdf`](source/RBCO_Risk_Bounded_Capability_Reallocation_Project_Brief.pdf), 2 pages, SHA-256 recorded in [`manifest.json`](manifest.json).
- Supplemental diagrams: [`target_diagrams/`](target_diagrams/), images 01–08; each content hash is recorded in the same manifest.
- The PDF was rendered page by page and visually inspected. Text extraction was used to locate sections, not as a substitute for the PDF.
- The manifest is checked by the repository status tooling. Changes to the PDF, diagrams, implementation, tests, or tracked evidence documents invalidate the generated status snapshot.

## Brief-to-repository comparison

| Brief section | Requirement or claim in the brief | Repository evidence now | Gap / state |
|---|---|---|---|
| §1, Executive overview | Concept stage; no implementation, proof, or result is claimed by the brief. | Engine and research code exist; repository tests cover finite cases. | Keep claims scoped to code-level and finite-instance evidence. Do not inherit the brief's proposed outcomes as results. |
| §§3–4, system and threat model | Dynamic typed graph; binary time-indexed grants; persistent compromise; jointly acting compromised neighbors; explicit uncertainty set; belief state and adaptive attacker; real-agent fidelity validation. | Typed graph/allocation and persistent synchronous propagation code; synthetic graph families and initial-foothold strategies. | Partial. Live belief updates, task/dependency churn, real workflow traces, empirical calibration, lateral movement, and fidelity validation are missing or incomplete. |
| §5, risk and evidence routes | Finite-horizon protected-resource risk; separate analytical bound, model-conditional Monte Carlo estimate, and worst-case oracle. The oracle is exact only if monotonicity is proven. | A page-rendered WP1 review maps §4 M1 and the box-plus-budget set to the implementation. It proves `p^hi` coordinatewise dominance and fixed-input M1 risk monotonicity; the walk bound is conditional on the independent edge-time kernel and fixed footholds. The fixed-schedule risk search has separate rational certificates. | Monotonicity alone does not make a budget-coupled oracle exact. PDF §4 leaves the foothold strategy layer; the walk-bound API conditions on a fixed initial set. Calibration and real-agent validity remain unestablished. See `docs/research/WP1_PROOF_OBLIGATION_REVIEW.md`. |
| §6, proposed online algorithm | Refresh belief and uncertainty; solve a linearized risk-constrained MILP; use oracle plus fresh samples and a Hoeffding half-width; add cuts; on infeasibility use a lexicographic minimum-bound fallback on critical tasks, then utility-minus-churn; escalate violations. Recursive feasibility is not claimed. | The finite candidate schedule search exists; the uncommitted controller prototype has been removed. WP1 review now has conditional results and records the general allocation-hardness claim as unresolved with an explicit fallback. | Major gap. No MILP/cut loop or specified critical-task fallback is implemented. The explicit work-order gate still blocks WP3 changes pending user confirmation. |
| §7, experiment program | Six named baselines plus proposed method. B4 is a sample-average chance constraint or CVaR comparator. Five topology families (ER, BA, Watts–Strogatz, stochastic block, layered DAG) plus public workflow traces; five attacker strategies; justified 95% CIs; paired nonparametric tests, Holm correction, effect sizes; full per-run provenance. | Four synthetic generator families; a resumable runner; normal-approximation and seeded percentile-bootstrap intervals; paired Cohen's d-z; tie-corrected asymptotic Wilcoxon signed-rank pair tests with per-metric Holm-adjusted p-values and rank-biserial effects; and v2 manifests with validated config hash, seeds, commit, package/in-package solver identifiers, interpreter, and host/hardware probe. Reports disclose bootstrap settings and inferential limitations. | Partial. B4 sample-average/CVaR and B5 static-robust are explicitly delabeled as not implemented. The full matrix, workflow traces, and attacker coverage are incomplete. Bootstrap intervals and signed-rank p-values are nominal/asymptotic; confirmatory stratum handling, coverage validation, and a seed-level inferential plan remain open. No finite-sample error-control guarantee is claimed by the reporting code. Core run-level provenance is implemented and validated; it does not close the separate matrix or artifact gaps. |
| §8, evidence classes | Formal guarantee, analytical bound, simulation estimate, and observed result must not be mixed; the brief establishes none. | Evidence-class guide and several separated code paths exist. | Partial. Evidence class is not carried consistently through stored rows and the Command Center. No project-level formal guarantee or empirical result is inferred here. |
| §9, architecture | Python scientific engine; Pyomo/CVXPY and MILP solver; experiment storage; FastAPI/WebSocket; React/TypeScript/Three.js; versioned schemas and provenance. | Python package, CLI, local result files, and a basic read-only Command Center API/page. | Partial. The target stack, GPU path, job/event API, typed persisted provenance, database-backed event store, and deployment are not present end to end. |
| §10, Command Center | Eight views (A–H), all values and motion driven by stored engine events; scientific and cinematic modes. | A basic canvas view and read-only routes exist. | Major gap. No 3D A–H workspace or event-driven replay. Browser-generated seeded transitions are not stored backend events. |
| §11, deliverables and storage | Thirteen deliverables; 80–110 GB is explicitly a planning target only; hard ceiling 120 GB. | Several deliverables are partial; there is no complete experiment corpus. | Incomplete. The separate user-approved delivery envelope is 40–50 GB, with 120 GB as the ceiling; this is a scoped target and does not imply that the PDF's larger planning range was met. |

## Supplemental diagram comparison

| Image | Target represented | Current evidence and discrepancy |
|---|---|---|
| 01 — system architecture | Five product layers, GPU risk engine, API/streaming, Command Center, certificate ledger, reproducibility, 40+ GB storage plan. | Current code has a research core, CLI, small API/page, certificates and local-run reports. GPU/CUDA execution, streaming event API, full UI, signed certificate workflow, append-only ledger, and corpus are missing. The image's layer names do not exactly match PDF §9's five software layers; retain both. |
| 02 — mathematical model | A CVaR-based allocation objective and statistical certificate. | PDF §§3 and 5 define finite-horizon protected-resource compromise risk and separate the bound, estimate, and oracle routes; CVaR appears as an option for baseline B4 in §7. The image presents CVaR of loss as the working formulation. These are not silently interchangeable. The image itself says to align symbols with the paper before locking code. Model reconciliation remains open. |
| 03 — online algorithm | GPU scenario sampling, robust CVaR bound, MILP or greedy+local search, fresh-sample certificate, event loop and stated complexity targets. | PDF §6 proposes a MILP, oracle plus fresh Monte Carlo/Hoeffding check, cuts, and a critical-task fallback. No integrated controller is accepted. GPU, cuts, fallback, and scale targets are not implemented or verified. |
| 04 — experiment program | 4 topology families × 3 attack models × 7 methods × 5 scales × 30 seeds = 12,600 synthetic method runs; three real traces are also named. | PDF §7 names five synthetic topology families, five attacker strategies, and public workflow traces. The proposed cut retains five topologies, five attackers, seven target method slots, two explicit sizes, and 30 initial seeds, plus the three trace strata: 13,650 target method-run rows. B4/B5 remain gated and unimplemented, so this is a proposed matrix, not an executable or complete result set. See [`EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md`](../development/EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md); confirmatory runs remain gated. |
| 05 — live operations UI | Live belief/network map, risk budget, event timeline, active reallocation and controls. | Current frontend is a basic canvas page and is not driven end to end by persisted live events. |
| 06 — what-if and certificate inspector | Before/after allocations, Pareto view, independently verified certificate, scenario controls. | Current tools can produce/verify finite certificates and reports, but there is no integrated what-if UI or stored-event-backed inspector. |
| 07 — storage plan | A 46 GB plan (14+8+6+6+5+3+3+1), 40 GB floor, 120 GB hard ceiling. | No such corpus is currently present. The proposed 46 GB allocation and measurement/stop plan are documented in [`EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md`](../development/EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md), but no serialized-corpus estimate is supported yet. The PDF's 80–110 GB is a planning estimate, not a minimum or quality gate. |
| 08 — milestones and gates | A 90-milestone ledger, all tests green, reproduction, corpus, independent certificates, end-to-end UI, CPU fallback, and docs. The 40/90 graphic is an intermediate illustration and says continue to 90/90. | The historical 79/90 report and EB-44 queue are from commit `5450f3c` and are superseded by the current generated status and normalized ledger. The current snapshot reports 77 accepted, 2 reopened (B4/B5), 1 in progress, and 10 queued; its checks bind accepted-row commit/path presence to a full-suite source digest but do not rerun each historical milestone probe. These ledger counts are bookkeeping, not a 90/90 completion claim. The generated report records the audited source revision, digest, and test state. |

## Source-warning index

The original PDF and diagrams are now in the repository, and
`docs/research/WP1_PROOF_OBLIGATION_REVIEW.md` has been reconciled to the
rendered PDF. The only active cached-source warning is the historical P3
storage pilot in `docs/development/STORAGE_PILOT_AUDIT.md` and its linked
pilot artifacts. Its central checklist is
[`development/SPEC_SOURCE_REVALIDATION.md`](../development/SPEC_SOURCE_REVALIDATION.md).
The uncommitted WP3 controller prototype was removed; no WP3 implementation is
accepted before the separate user-confirmation gate.

Historical pilot files under ignored `tmp/` and the existing Git commit
message are archival provenance. They are listed in
[`development/SPEC_SOURCE_REVALIDATION.md`](../development/SPEC_SOURCE_REVALIDATION.md)
and will not be treated as confirmatory evidence or rewritten.
