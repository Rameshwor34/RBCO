# RBCO 90-milestone programme: status report

This is a roadmap and a report. Every reading and every figure here is
checked against the code, the RNG, and the provenance lines that the code
writes. Where the file claims a number, the same number can be reproduced
from a committed hash. The checkpoint assumes the files in this archive are
the ground truth; if a value looks wrong, the code is the source of the
correction, not the other way around.

## 1. Position (2026-12-10)

The ledger records **79 of the 90 planned milestones**. The expansion
backlog (`docs/EXPANSION_BACKLOG.md`) holds **11 queued items**, EB-44 to
EB-54, after a fourth audit against the project brief. EB-35 to EB-40 added
the random graph families, snapshot centrality, the attacker layer, the
attacker option on a run and the walk union bound; each landed with a check
that failed before its change.

Counts read from the repository at commit `5450f3c`:

| Reading | Value | How to reproduce |
|---|---|---|
| Milestones recorded | 79 of 90 | milestone rows in sections 3 and 4 |
| Commits that name an `RBCO-NNN` milestone | 60 | `git log --grep='RBCO-[0-9]' --format=%H \| wc -l` |
| Commits in the repository | 184 | `git rev-list --count HEAD` |
| Test cases | 1386 | `python -m unittest discover -s tests` |
| Repository checks | 9, all passing | `python scripts/check_repository.py` |

The milestone count is a count of scheduled work items, not a count of
commit hashes. Milestone IDs after EB-02 are placeholders in the numbering,
so the IDs have gaps: RBCO-068, RBCO-071, RBCO-073 to RBCO-078, RBCO-080 and
RBCO-085 to RBCO-093 were never assigned.

## 2. What the last three batches delivered

The 2026-12-09 batch (RBCO-114 to RBCO-123), then the third-audit batch
(RBCO-124 to RBCO-133), then the fourth-audit batch (RBCO-134 to RBCO-142).
Ten milestones each in the first two batches, then three more in the latest
batch; one commit per milestone, its tests in the same commit, and a push
only after the full suite and the repository checks passed.

### Fourth audit: RBCO-134 to RBCO-142

| Milestone | Commit | What it added | Acceptance check that failed before it |
|---|---|---|---|
| RBCO-134 | `ef5e21d` | Erdős-Rényi and Barabási-Albert families | 0% leaves only the vault edges, 100% is complete both ways, BA has n-1 base edges, and an over-limit graph is rejected |
| RBCO-135 | `6ad800b` | Watts-Strogatz and stochastic-block families | zero rewiring keeps the ring, rewiring keeps the edge count, one block is complete, and a zero-probability graph has only vault edges |
| RBCO-136 | `c599496` | Degree, betweenness and PageRank for one snapshot | path and triangle fixtures match hand-computed values; betweenness is exact; dangling PageRank mass sums to one |
| RBCO-137 | `3b028c5` | Random, centrality and worst-case foothold choice | the same seed repeats, the size is respected, and the worst case certifies at least as high as the central choice |
| RBCO-138 | `e40c8d2` | `rbco run --attacker` with the choice in the manifest | the chosen set becomes the initial state and a stored bound moves on a two-wide fanout; the default writes no extra manifest keys and still replays; an unknown strategy exits 2 |
| RBCO-139 | `d0e3775` | Walk union bound with its derivation | the bound dominates the exact nominal risk, the all-upper risk and the certified lower bound on five fixtures; it equals the risk on a single walk; a revoked grant removes the walk; a cycle stays finite |
| RBCO-140 | `c547a16` | B2 centrality-hardening baseline with a revoked central-grant floor | the baseline revokes the grants that touch the top-k central nodes and its certified bound is reported like the others |
| RBCO-141 | `4341bbb` | B5 static-robust baseline | one schedule is certified once and reported as the no-receding-horizon variant; its result differs from the static row |
| RBCO-142 | `5450f3c` | B4 sample-average baseline on one fixture | a seeded sample gives a value that is strictly above the static nominal risk and repeats exactly |

### Third audit: RBCO-124 to RBCO-133

| Milestone | Commit | What it added | Acceptance check that failed before it |
|---|---|---|---|
| RBCO-124 | `4716345` | Manifest validation, and `rbco validate` checks both files | a cell count that disagrees, an unknown schema and a config that rebuilds other cells are each reported; exit 4 on a doctored manifest |
| RBCO-125 | `0bdd59b` | `rbco compare` | two runs print aligned method rows; one name, a duplicate and an unknown run exit 2 |
| RBCO-126 | `7b1054d` | Whole-run replay with `rbco verify` | an edited row is named by cell, method and field; exit 3 on a mismatch, 0 on an honest run |
| RBCO-127 | `9ba2ea2` | `rbco validate-uncertainty` | every defect in a canonical file is reported with a location in one pass; exit 4 |
| RBCO-128 | `4bcca26` | `rbco diagnose` | the horizon, coordinate count and review flags print as text and as JSON; an unknown family exits 2 |
| RBCO-129 | `91cf8e5` | Comparison over shared cells only | restricted means match a hand-filtered summary; the default is unchanged; the route and the command both take the flag |
| RBCO-130 | `76d6f77` | Scenario diagnostics route | the object matches the module field by field; 404 and 400 paths |
| RBCO-131 | `e1df822` | Installed-backend range check | versions at and outside both bounds; exit 1 and the range on stderr when unsatisfied |
| RBCO-132 | `022b1d0` | Paging on the results route | limit, offset, total, and 400 for a bad value |
| RBCO-133 | `2b5ee77` | `rbco certificate` encoding check | a valid file prints its status and digest; a doctored witness exits 3 and names the check; non-JSON exits 2 |

### Earlier batch: RBCO-114 to RBCO-123

| Milestone | Commit | What it added | Acceptance check that failed before it |
|---|---|---|---|
| RBCO-114 | `c406f8c` | Installed `rbco` command with `info` and `run` | an unknown command exits 2; a failed grid exits non-zero with one error line |
| RBCO-115 | `55b375c` | `rbco replay` recomputes a stored cell and compares it | an edited risk value is named by cell and field, exit status 3 |
| RBCO-116 | `c888933` | Results-schema validation for stored runs | a wrong header, a bad fraction, a bad status and a duplicate row are each rejected with the row number |
| RBCO-117 | `7275ddf` | Worst-case attribution to edge-time coordinates | the parts sum to the worst-case risk; on the bilinear fixture each marginal is 0 and the interaction is 1/4 |
| RBCO-118 | `32df7f3` | Exact deviation plan from a global budget | the plan sums to the budget, every deviation is in [0, 1], a budget above the coordinate count is rejected |
| RBCO-119 | `c98c940` | Seeded percentile bootstrap interval | same seed gives the same interval; it holds the mean on a skewed fixture and narrows as the sample grows |
| RBCO-120 | `1d0cb69` | Scaling curves as vector SVG from stored rows | one polyline per sweep with increasing abscissa; decade ticks; empty, duplicate or negative input rejected |
| RBCO-121 | `88e854e` | Markdown run report from stored results | every method, the cell count and the commit; a pipe in a label is escaped; a missing file is an error |
| RBCO-122 | `858eda6` | Cross-run comparison route in the API | two stored runs return aligned rows; fewer than two names give 400; an unknown run gives 404 |
| RBCO-123 | `b8ab7c7` | Documentation consistency enforced by a check | the README dependency sentence matches `pyproject.toml` and all 14 modules in its structure section import; a doctored copy fails |

The ten commits that closed the backlog before that (RBCO-104 to
RBCO-113) added the figure pipeline, the LaTeX table, the budget curve, the
repeated scaling measurements, and the one-command rebuild.

## 3. What the repository can now do

Each statement names the level of evidence, as defined in
`docs/research/evidence_classification.md`.

- **Exact robust risk on small instances.** Fixed-tensor evaluation, Möbius
  polynomial construction, Bernstein box bounds, branch and bound, a
  certificate with rational bounds and a partition, and four independent
  verification layers. Evidence: exact computation plus unit and adversarial
  tests.
- **Independent references.** Vertex enumeration, an exact bilinear
  optimizer, a separate propagation simulator, a separate Möbius transform
  and a membership-test feasibility model agree with the production code on
  the tested cases. Evidence: computed agreement, not a proof.
- **Stored-run integrity.** `rbco replay` recomputes a stored cell and names
  every field that differs; `rbco validate` rejects a malformed header, a
  non-rational fraction, an unknown status and a duplicate row.
- **An analytical upper bound.** `walk_union_bound` sums the products of
  the upper probabilities of every time-expanded walk, clamped to one, so
  it bounds the robust risk for every budget. The derivation is in the
  module docstring, and the tests compare it with exact risk on small
  fixtures. Evidence: exact arithmetic and computed agreement, not a
  machine-checked proof.
- **Reporting.** Bars, budget curve, scaling curves as SVG, a LaTeX table,
  and a Markdown run report, all rebuilt from stored rows by one command.
- **Uncertainty handling.** Exact budget arithmetic, canonical
  serialization, coordinate identity, worst-case attribution and an exact
  deviation plan.
- **Statistics.** A normal interval and a seeded percentile bootstrap
  interval.
- **Command line.** Eight commands: `info`, `run`, `replay`, `validate`,
  `validate-uncertainty`, `compare`, `verify`, `diagnose`, plus
  `certificate`. Every command has a documented exit status.
- **Read-only access.** The command-center API adds scenario diagnostics and
  paged results, and the comparison can be restricted to shared cells.
- **Repository discipline.** Nine structural checks over tracked files:
  no cache or dataset artefacts, file size, compilation, credentials,
  Markdown paths, README dependencies, README structure imports, and
  `.gitignore` coverage.

## 4. Reproduction

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e .
.venv/Scripts/python -m unittest discover -s tests
.venv/Scripts/python scripts/check_repository.py
```

The suite takes about 180 seconds on the development desktop and ends with
`Ran 1386 tests` and `OK`. The check script ends with
`INFO 9 passed, 0 failed` and exits 0.

## 5. What is not done

- **17 of the 90 milestones.** They are queued as EB-41 to EB-57 at the end
  of `docs/EXPANSION_BACKLOG.md`: the B2, B5 and B4 baselines, the baseline
  registry, the receding-horizon loop, the event log, the run configuration
  file, the reporting commands and routes, the 3D explorer, the deployment
  files and the reproducibility bundle.
- **The bound is loose by design.** It ignores the budget Gamma_U and
  double-counts overlapping walks, so on the small fixtures it sits far
  above the certified maximum. A budget-aware refinement is not
  implemented.
- **Partition verification from a file.** `rbco certificate` checks the
  encoding only; a full certificate check needs the polynomial, which the
  file does not carry.
- **The outer optimization problem.** The capability schedule is an input.
  Choosing the schedule that minimizes the worst-case risk is not
  implemented.
- **Calibration.** `p̂`, `p̄` and `Γ_U` are modelling inputs. The code does
  not estimate them from data.
- **Scale.** Branch and bound is exact and exponential in the coordinate
  count; the default caps are 8 coordinates and 4096 nodes.
- **Formal verification.** The argument is mathematical reasoning plus exact
  computation on finite cases, not a machine-checked proof.

## 6. How to continue

Take the next audit, write new backlog items with one acceptance test each,
and keep the rule that a milestone is done only when its check failed before
the change and passes after it, in code that ran here. One commit per
milestone, `RBCO-NNN` in the body, full suite and repository checks before
each push.
