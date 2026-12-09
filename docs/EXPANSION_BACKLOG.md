# RBCO expansion backlog

This file is the work queue for the rest of the 90-milestone programme.
`docs/development/RBCO_90_MILESTONE_PROGRESS.md` is the source of truth for
what is already published; this file lists only what is not.

## How to use it

Take the first item that is not `done` or `blocked`. For each item:

1. audit the named modules and tests (an item whose content already exists is
   removed from this list and the removal is recorded in the ledger);
2. implement the smallest correct change that meets the acceptance test, with
   the tests in the same commit;
3. run the focused tests, the full suite, and `scripts/check_repository.py`;
4. one conventional-commit subject per milestone, `RBCO-NNN` in the body;
5. push, then update the ledger row, the phase log, and the counts.

An item is only `done` when its acceptance test passes in the repository and
its result comes from code that ran here. No number in a document is typed by
hand from memory.

## Audit baseline (2026-12-09)

Checked against the repository before this list was written:

| Area | Present | Missing |
|---|---|---|
| Exact risk, polynomial, branch and bound, certificate, verifier | yes | — |
| Propagation simulation and sampling | yes | — |
| Uncertainty serialization and budget arithmetic | yes | — |
| Scenario generators | no | graph families, sizes, seeds |
| Outer schedule search | no | the paper's reallocation problem is unimplemented |
| Baselines | no | static, greedy, random, risk-agnostic |
| Experiment runner and manifests | no | `experiments/` is empty |
| Vectorised Monte Carlo | no | `numpy` is installed but unused by `src/` |
| Scaling measurements | partial | `scripts/benchmark_robust_optimizer.py` covers 10 fixed cases, no curves |
| Ablations and sensitivity | no | — |
| Dataset adapters and cache | no | `data/` is empty |
| Visualisation | no | `frontend/` is empty |
| Figure and table generation | no | — |
| One-command reproduction | no | — |

Storage: nothing in the list needs a download. All scenarios are generated,
so the 120 GB artifact ceiling stays unused; the cache in EB-08 is for the
user's local `MachineLearningCVE` CSVs, which stay out of git.

## Items

| ID | Milestone | Goal (one line) | Acceptance test | Size | Status |
|---|---|---|---|---|---|
| EB-01 | RBCO-097 | Seeded scenario generators for four graph families | same seed gives the same graph, schedule and uncertainty set; coordinate count equals the propagation edge count; every family validates against the model contract | 2 | done (a058fd0) |
| EB-02 | RBCO-098 | Certified outer schedule search with a capability floor | for a small instance the search returns the proven-best schedule of its enumeration, and its robust risk is no worse than every baseline on the same scenario | 3 | done (9470a4d) |
| EB-03 | RBCO-099 | Four baselines behind one interface | each baseline returns a valid schedule; static and greedy are deterministic; random is seeded; risk-agnostic differs from robust exactly on a fixture where nominal and worst case disagree | 2 | done (1f5bd46) |
| EB-04 | RBCO-100 | Experiment runner with manifests and resumable results | one command runs a grid, writes config, seed, commit hash and output path, and a second run resumes without repeating finished cells | 2 | done (c8f110f) |
| EB-05 | RBCO-101 | Vectorised Monte Carlo estimator with CPU batching | estimate agrees with `evaluate_fixed_tensor_risk_exact` within a stated tolerance on small instances, and batches to a fixed memory ceiling | 2 | done (8231e8a) |
| EB-06 | RBCO-102 | Scaling curves for graph size, agent count and horizon | the script writes timing and memory rows from a real run; the table in the report is generated from them | 2 | done (622c4b9) |
| EB-07 | RBCO-103 | Sensitivity and ablation sweeps with statistics | multiple seeds produce a mean, a confidence interval and an effect size per grid cell, all from stored results | 2 | done (59f524a) |
| EB-08 | RBCO-104 | Dataset adapter and checksummed local cache | an edge-list CSV loads through an adapter, the cache records a SHA-256 and byte count, and the total is checked against the 120 GB ceiling | 2 | next |
| EB-09 | RBCO-105 | Certificate binding for the outer schedule search | a schedule certificate re-verifies, and a forged schedule is rejected | 2 | done (a63440e) |
| EB-10 | RBCO-106 | Command-center backend over stored runs | a local HTTP server returns runs, allocations and certificates as JSON; no new dependency | 2 | done (7e601ee) |
| EB-11 | RBCO-107, RBCO-108 | Command-center frontend for replay and comparison | a static page renders the graph, replays propagation, shows a risk heatmap, and compares baselines | 3 | done, split into data model (64b8171) and page (95eac64) |
| EB-12 | RBCO-109, RBCO-110, RBCO-111 | Figure and table generators from stored results | vector figures and LaTeX tables are written from result files only, in a black-and-white-safe style | 2 | done, split into SVG (013fb08), LaTeX (2c11239) and drivers (1f52d61) |
| EB-13 | RBCO-112 | One-command reproduction | one script (scripts/reproduce_all.py, written by this item) regenerates every figure and table from a clean checkout and fails if a stored result is missing | 2 | done (f8eca02) |
| EB-14 | RBCO-113 | Repeated scaling measurements with spread | each timing point is measured several times and the report gives the mean, sample standard deviation and range | 2 | done (80d6228) |

## Second audit (2026-12-09, after RBCO-113)

Checked against the tree: `src/rbco/cli.py` absent (four `scripts/` entry
points, no installed command); no verification that a stored row can be
recomputed; `read_results` checks the header only, not the values; no module
uses the certificate witness to attribute the worst case to coordinates; no
code turns a global budget into an admissible deviation plan; `statistics`
has only the normal interval; `figures` has bars and a budget curve but no
scaling curve; no Markdown report; `/api/runs` lists runs but no route compares
two runs; and `README.md` still says "no runtime dependencies" and "No
allocation optimization" while both are false.

The gate for each item: the check below fails before the change and passes
after it.

| ID | Milestone | Goal (one line) | Acceptance test | Size | Status |
|---|---|---|---|---|---|
| EB-15 | RBCO-114 | Installed `rbco` command with `info` and `run` | `python -m rbco --help` lists both commands; `rbco run` writes a resumable grid through the existing runner; an unknown command exits 2 and a failed grid exits non-zero with one error line | 2 | queued |
| EB-16 | RBCO-115 | `rbco replay` recomputes a stored cell and compares it | an honest row re-runs and matches; an edited risk value in `results.csv` is reported by cell and field, with exit status 3 | 2 | queued |
| EB-17 | RBCO-116 | Results-schema validation for stored runs | a well-formed run validates; a wrong header, a non-rational fraction, a status outside the allowed set, and a duplicated row are each rejected with the offending row number | 1 | queued |
| EB-18 | RBCO-117 | Attribution of the worst case to edge-time coordinates | the reported decomposition sums exactly to the worst-case risk; on the bilinear fixture each single-coordinate marginal is 0 and the interaction term is 1/4 | 2 | queued |
| EB-19 | RBCO-118 | Turn a global budget into an exact deviation plan | the plan sums exactly to the budget, every deviation is in [0, 1], the order is deterministic, and a budget above the coordinate count is rejected | 1 | queued |
| EB-20 | RBCO-119 | Seeded percentile bootstrap interval | the same seed gives the same interval, the interval contains the sample mean on a skewed fixture, and its width shrinks as the sample grows | 2 | queued |
| EB-21 | RBCO-120 | Scaling curve as vector SVG from stored rows | one polyline per sweep with increasing abscissa, tick labels matching the data order of magnitude, and a rejection of empty or negative input | 2 | queued |
| EB-22 | RBCO-121 | Markdown run report from stored results | the report lists every method, the cell count and the commit; a pipe in a label is escaped; a missing results file is an error | 2 | queued |
| EB-23 | RBCO-122 | Cross-run comparison route in the API | two stored runs return aligned rows over a real request; fewer than two run names give 400; an unknown run gives 404 | 2 | queued |
| EB-24 | RBCO-123 | Documentation consistency enforced by a check | the README dependency sentence matches `pyproject.toml` and every module named in its structure section imports; the check fails on a doctored copy and passes on the repository | 2 | queued |

## Backlog status (2026-12-09)

Items EB-01 to EB-14 are done; EB-15 to EB-24 are queued from the second
audit and each has a check that fails before the change.

Milestone IDs after EB-02 are placeholders in the numbering, not a promise:
the ledger assigns the real ID when the item is committed, and the mapping is
recorded in section 4 of the ledger. Sizes are commit estimates, not limits.

Each conditional item below still needs its dependency decision recorded in
`docs/_decisions.md` first.

Milestone IDs after EB-02 are placeholders in the numbering, not a promise:
the ledger assigns the real ID when the item is committed, and the mapping is
recorded in section 4 of the ledger. Sizes are commit estimates, not limits.

## Conditional items (only if a real gap appears)

- GPU backend for EB-05. `torch` is not installed and no CUDA wheel is
  available offline, so the vectorised estimator is CPU `numpy` and the GPU
  path is deferred. Adding it needs a pinned dependency, a download measured
  against the storage budget, and a measured speedup; without those it stays
  out.
- A second uncertainty family (ellipsoidal or moment-based) and a relaxation
  for large coordinate counts. Both are research extensions, not evaluation
  work; they are out of scope for this programme unless the ledger says
  otherwise.
