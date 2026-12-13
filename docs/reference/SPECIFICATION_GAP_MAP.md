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
| §6, proposed online algorithm | Refresh belief and uncertainty; solve a linearized risk-constrained MILP; use oracle plus fresh samples and a Hoeffding half-width; add cuts; on infeasibility use a lexicographic minimum-bound fallback on critical tasks, then utility-minus-churn; escalate violations. Recursive feasibility is not claimed. | A finite-candidate receding-horizon controller replans from observed compromise state, checks robust bounds over its finite schedule set, applies an explicit fallback, and persists each step. | Partial. This is not the PDF's MILP/cut loop: it has no belief-state update, fresh-sample Hoeffding acceptance, critical-task set, or violation escalation. The prototype does not claim recursive feasibility; the general dynamic-allocation hardness result remains unresolved. |
| §7, experiment program | Six named baselines plus proposed method. B4 is a sample-average chance constraint or CVaR comparator. Five topology families (ER, BA, Watts–Strogatz, stochastic block, layered DAG) plus public workflow traces; five attacker strategies; justified 95% CIs; paired nonparametric tests, Holm correction, effect sizes; full per-run provenance. | All seven method labels are registered in the resumable runner; B4 is a seeded sample-average CVaR proxy and B5 is a static robust schedule. Five synthetic topologies, three initial foothold strategies, event provenance, nominal bootstrap intervals, paired asymptotic signed-rank tests with per-metric Holm adjustment, and rank-biserial effects are present. | Partial. Greedy-adaptive and lateral-movement attackers, public workflow data/adapters, and broad-scale results are missing. The separate service-v2 freeze has 800 inputs, exact conditional sign tests and both nominal and bounded intervals. P3 tested coverage on simulated distributions only. Current task utility is synthetic. Intervals and signed-rank p-values are nominal/asymptotic; no finite-sample guarantee is claimed. |
| §8, evidence classes | Formal guarantee, analytical bound, simulation estimate, and observed result must not be mixed; the brief establishes none. | Experiment rows separate analytical risk bounds from selection evidence; controller logs identify simulation trajectories and analytical intervals; the A–H page shows those labels and provenance. | Partial. Some derived views and legacy report rows lack a uniform four-class field. Tests and generated simulations are not real-world observed results; no project-level theorem is claimed. |
| §9, architecture | Python scientific engine; Pyomo/CVXPY and MILP solver; experiment storage; FastAPI/WebSocket; React/TypeScript/Three.js; versioned schemas and provenance. | Python package, CLI, local files, read-only classic API plus bounded studio POSTs, verified controller-event store, offline canvas dashboard, and pinned Docker Compose deployment. | Partial. Host Chromium verification is recorded in `docs/development/deployment.md`. No MILP solver, GPU path, job queue/WebSocket, database event store, Three.js stack, or end-to-end typed schema exchange is implemented. Hosted Linux image build and browser checks passed; see `reports/verification/docker.json`. |
| §10, Command Center | Eight views (A–H), all values and motion driven by stored engine events; scientific and cinematic modes. | The offline A–H dashboard reads checksummed backend controller logs. Its network uses deterministic backend-projected points; risk, outcomes, allocations, utility/churn, fallback, and provenance are sourced from stored events. | Partial. The view is an event-backed perspective canvas, not a Three.js scene. The separate perspective studio adds orbit, editing, paired policy batches and controller runs. No job stream, general optimizer-backed what-if or independent certificate inspector. |
| §11, deliverables and storage | Thirteen deliverables; 80–110 GB is explicitly a planning target only; hard ceiling 120 GB. | The scoped service-v2 corpus is complete; the original full proposal is not. | Incomplete. The user approved compact measured storage instead of a bulk target. |

## Supplemental diagram comparison

| Image | Target represented | Current evidence and discrepancy |
|---|---|---|
| 01 — system architecture | Five product layers, GPU risk engine, API/streaming, Command Center, certificate ledger, reproducibility, 40+ GB storage plan. | Current code has a research core, CLI, loopback API, event log, report/bundle functions, A–H page, and pinned deployment. GPU/CUDA execution, streaming events, signed certificate workflow, append-only ledger, and a corpus are missing. The image's layer names do not exactly match PDF §9's five software layers; retain both. |
| 02 — mathematical model | A CVaR-based allocation objective and statistical certificate. | PDF §§3 and 5 define finite-horizon protected-resource compromise risk and separate the bound, estimate, and oracle routes; CVaR appears as an option for baseline B4 in §7. The image presents CVaR of loss as the working formulation. These are not silently interchangeable. The image itself says to align symbols with the paper before locking code. Model reconciliation remains open. |
| 03 — online algorithm | GPU scenario sampling, robust CVaR bound, MILP or greedy+local search, fresh-sample certificate, event loop and stated complexity targets. | The finite-candidate controller and event log run end to end for synthetic inputs. | The controller is not a MILP or the specified Monte Carlo/Hoeffding cut loop. GPU, strong cuts, critical-task fallback, and scale targets are unimplemented or unverified. |
| 04 — experiment program | 4 topology families × 3 attack models × 7 methods × 5 scales × 30 seeds = 12,600 synthetic method runs; three real traces are also named. | The brief instead lists five synthetic topology families and five attacker strategies. Six baselines plus proposed are integrated; a reduced two-size, seed-stratified design is documented. | The diagram and PDF factor sets conflict. The proposed matrix includes benchmark/workflow strata as candidates, but no source trace has been selected or adapted, and the completed service-v2 study is synthetic only. B4/B5 are implemented proxies; see [`EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md`](../development/EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md). |
| 05 — live operations UI | Live belief/network map, risk budget, event timeline, active reallocation and controls. | A–H event-backed views show stored graph snapshots, compromise state, bounds, probabilities/outcomes, grants, utility/churn, decisions, and provenance. | The studio launches bounded synthetic runs and replays completed steps. No live belief updates or mid-trajectory intervention. |
| 06 — what-if and certificate inspector | Before/after allocations, Pareto view, independently verified certificate, scenario controls. | Existing CLI and library can produce/verify finite certificates and reports. | There is no UI flow that runs a what-if optimization or independently verifies and inspects a certificate. |
| 07 — storage plan | A 46 GB plan (14+8+6+6+5+3+3+1), 40 GB floor, 120 GB hard ceiling. | No such corpus is currently present. The proposed 46 GB allocation and measurement/stop plan are documented in [`EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md`](../development/EXPERIMENT_BREADTH_STORAGE_PROPOSAL.md), but were superseded by the measured compact pilot and archive. The PDF's 80–110 GB is a planning estimate, not a minimum or quality gate. |
| 08 — milestones and gates | A 90-milestone ledger, all tests green, reproduction, corpus, independent certificates, end-to-end UI, CPU fallback, and docs. The 40/90 graphic is an intermediate illustration and says continue to 90/90. | The normalized ledger records commit/path-backed milestone acceptance and the generated status binds full-suite results to a source digest. B4/B5, controller, event log, trace, A–H event dashboard, and deployment rows are now implemented. | A complete ledger is an implementation bookkeeping measure, not scientific completion. The report does not rerun every historical probe; full workflow traces, empirical validation, broad-scale solver performance and publication evidence remain outstanding. |

## Source-warning index

The original PDF and diagrams are now in the repository, and
`docs/research/WP1_PROOF_OBLIGATION_REVIEW.md` has been reconciled to the
rendered PDF. The only active cached-source warning is the historical P3
storage pilot in `docs/development/STORAGE_PILOT_AUDIT.md` and its linked
pilot artifacts. Its central checklist is
[`development/SPEC_SOURCE_REVALIDATION.md`](../development/SPEC_SOURCE_REVALIDATION.md).
The finite-candidate WP3 controller is committed in
`src/rbco/reallocation/controller.py` and is deliberately described as a
prototype. It does not implement the PDF's MILP/cut algorithm or claim
recursive feasibility. Previously gated implementation work has been
authorized; unresolved mathematical and data limitations are listed above,
not treated as approval gates.

Historical pilot files under ignored `tmp/` and the existing Git commit
message are archival provenance. They are listed in
[`development/SPEC_SOURCE_REVALIDATION.md`](../development/SPEC_SOURCE_REVALIDATION.md)
and will not be treated as confirmatory evidence or rewritten.
