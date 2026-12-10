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
| EB-15 | RBCO-114 | Installed `rbco` command with `info` and `run` | `python -m rbco --help` lists both commands; `rbco run` writes a resumable grid through the existing runner; an unknown command exits 2 and a failed grid exits non-zero with one error line | 2 | done (c406f8c) |
| EB-16 | RBCO-115 | `rbco replay` recomputes a stored cell and compares it | an honest row re-runs and matches; an edited risk value in `results.csv` is reported by cell and field, with exit status 3 | 2 | done (55b375c) |
| EB-17 | RBCO-116 | Results-schema validation for stored runs | a well-formed run validates; a wrong header, a non-rational fraction, a status outside the allowed set, and a duplicated row are each rejected with the offending row number | 1 | done (c888933) |
| EB-18 | RBCO-117 | Attribution of the worst case to edge-time coordinates | the reported decomposition sums exactly to the worst-case risk; on the bilinear fixture each single-coordinate marginal is 0 and the interaction term is 1/4 | 2 | done (7275ddf) |
| EB-19 | RBCO-118 | Turn a global budget into an exact deviation plan | the plan sums exactly to the budget, every deviation is in [0, 1], the order is deterministic, and a budget above the coordinate count is rejected | 1 | done (32df7f3) |
| EB-20 | RBCO-119 | Seeded percentile bootstrap interval | the same seed gives the same interval, the interval contains the sample mean on a skewed fixture, and its width shrinks as the sample grows | 2 | done (c98c940) |
| EB-21 | RBCO-120 | Scaling curve as vector SVG from stored rows | one polyline per sweep with increasing abscissa, tick labels matching the data order of magnitude, and a rejection of empty or negative input | 2 | done (1d0cb69) |
| EB-22 | RBCO-121 | Markdown run report from stored results | the report lists every method, the cell count and the commit; a pipe in a label is escaped; a missing results file is an error | 2 | done (88e854e) |
| EB-23 | RBCO-122 | Cross-run comparison route in the API | two stored runs return aligned rows over a real request; fewer than two run names give 400; an unknown run gives 404 | 2 | done (858eda6) |
| EB-24 | RBCO-123 | Documentation consistency enforced by a check | the README dependency sentence matches `pyproject.toml` and every module named in its structure section imports; the check fails on a doctored copy and passes on the repository | 2 | done (b8ab7c7) |

## Third audit (2026-12-09, after RBCO-123)

Checked against the tree: `rbco` has four commands and none of them
compares stored runs, replays a whole run, inspects a certificate file, or
validates an uncertainty-set file; `validate_results` reads `results.csv`
and never looks at `manifest.json`, so a manifest that disagrees with its
own cell list passes; `from_canonical_json` stops at the first problem
instead of reporting all of them; `compare_runs` averages every stored row
and only counts the shared cells, so two runs with different cell sets are
not compared like for like; the diagnostics module has no route and no
command; the worst-case attribution returns contributions but never ranks
them; and the results route returns every row with no paging, so a large
run cannot be fetched in pieces.

The gate for each item: the check below fails before the change and passes
after it.

| ID | Milestone | Goal (one line) | Acceptance test | Size | Status |
|---|---|---|---|---|---|
| EB-25 | RBCO-124 | Validate `manifest.json` as well as the rows | every missing or inconsistent field is reported by name; a cell list that disagrees with `cell_count`, an unknown schema version, and a config family absent from the cells are each rejected; the command exits 4 on a doctored manifest and 0 on a stored run | 2 | done (4716345) |
| EB-26 | RBCO-125 | Compare stored runs from the command line | two runs print one aligned row per method with both means and the shared cell count; one name, a duplicate name and an unknown run each exit 2 | 2 | done (0bdd59b) |
| EB-27 | RBCO-126 | Replay a whole stored run | every cell is replayed and the match and mismatch counts are reported; an edited row is named by cell, method and field; the command exits 3 on a mismatch, 0 on an honest run, and prints the recorded and current commit | 2 | done (7b1054d) |
| EB-28 | RBCO-127 | Report every defect in a canonical uncertainty file | an unknown schema, a missing key, a duplicate coordinate, a probability outside [0, 1] and a length mismatch are each reported with a location; the command exits 4 on a doctored file and 0 on a canonical one | 2 | done (9ba2ea2) |
| EB-29 | RBCO-128 | Show the temporal diagnostics from the command line | `diagnose chain --seed 0` prints the horizon, the coordinate count and the review flags; `--json` gives the same facts as an object; an unknown family exits 2 | 1 | done (4bcca26) |
| EB-30 | RBCO-129 | Compare two runs over their shared cells only | with runs that differ in one cell, the restricted means come from the shared cells alone and differ from the unrestricted values; the default stays unchanged | 1 | done (91cf8e5) |
| EB-31 | RBCO-130 | Serve the scenario diagnostics as JSON | the route returns the coordinate count and the review flags; an unknown family gives 404 and a non-integer seed gives 400 | 1 | done (76d6f77) |
| EB-32 | RBCO-131 | Check the installed numeric backend against the declared range | `rbco info --json` names the declared requirement and whether the installed version satisfies it; a version outside the range makes the command exit 1 and print the range; an unreadable version is reported as unknown, not as satisfied | 1 | done (e1df822) |
| EB-33 | RBCO-132 | Page the stored rows in the API | `limit` returns at most that many rows with the total, `offset` moves the window, and a negative or non-integer value gives 400 | 1 | done (022b1d0) |
| EB-34 | RBCO-133 | Verify a stored certificate file | a valid file exits 0 and prints the status; an altered file exits 3 and names the failed check; a file that is not JSON exits 2 | 2 | done (2b5ee77) |

## Backlog status (2026-12-09)

Items EB-01 to EB-34 are done. The queue is empty. Every item landed with a
check that failed before its change; each hash above is the commit that
carries the item.

## Fourth audit (2026-12-10, after RBCO-133, re-scoped to the project brief)

The brief asks for graph families beyond the four toy shapes, explicit
attacker strategies, a conservative analytical bound, the B1-B6 baseline
set, a receding-horizon algorithm with an explicit fallback, and a platform
that renders stored engine output. The tree has four shape families, four
baselines, a one-shot certified search, no analytical bound, and a read-only
API without a 3D view. These twenty items close that gap before the
programme is called complete.

The gate for each item: the check below fails before the change and passes
after it.

| ID | Milestone | Goal (one line) | Acceptance test | Size | Status |
|---|---|---|---|---|---|
| EB-35 | RBCO-134 | Erdős-Rényi and Barabási-Albert families | the same seed gives an equal scenario; 0% gives only the vault edges, 100% is complete both ways, BA has exactly n-1 base edges; an over-limit graph is rejected | 2 | done (ef5e21d) |
| EB-36 | RBCO-135 | Watts-Strogatz and stochastic-block families | 0% rewiring keeps the ring, rewiring keeps every edge count, a one-block graph is complete and a zero-probability block graph has only vault edges | 2 | done (6ad800b) |
| EB-37 | RBCO-136 | Centrality of the initial snapshot | degree, betweenness and PageRank match hand-computed fixtures; ties break by node id; a single node scores zero betweenness | 2 | done (c599496) |
| EB-38 | RBCO-137 | Attacker strategies for the initial foothold | random, centrality and exhaustive worst-case pick a set of the requested size from eligible nodes; the same seed repeats; the worst case is never below the centrality choice | 2 | done (3b028c5) |
| EB-39 | RBCO-138 | Choose the attacker from the command line | `rbco run --attacker centrality` stores the choice in the manifest and changes the initial set; an unknown attacker exits 2 | 2 | done (e40c8d2) |
| EB-40 | RBCO-139 | Union bound over time-expanded walks | the bound is at least the exact risk on every fixture and equal on a single walk; a disabled edge removes its walks | 2 | done (d0e3775) |
| EB-41 | RBCO-140 | B2 centrality-hardening baseline | the baseline revokes the grants that touch the top-k central nodes and its certified bound is reported like the others | 2 | done (c547a16) |
| EB-42 | RBCO-141 | B5 static-robust baseline | one schedule is certified once and reported as the no-receding-horizon variant; its result differs from the static row | 1 | done (4341bbb) |
| EB-43 | RBCO-142 | B4 sample-average baseline | a seeded sample gives a CVaR value that is between the nominal and worst-case risks and repeats exactly | 2 | done (5450f3c) |
| EB-44 | RBCO-143 | Baseline registry with the brief labels | `rbco baselines` lists B1-B6 and the proposed method, and every label maps to a stored method name | 1 | queued |
| EB-45 | RBCO-144 | Receding-horizon reallocation | each step chooses from the current candidates, applies the choice, and reports the trajectory; an infeasible step is reported, never silent | 2 | queued |
| EB-46 | RBCO-145 | Event log for reallocation steps | the JSONL log records step, grants, revocations and the accepted risk; a reader returns the same events; a corrupt line is rejected | 2 | queued |
| EB-47 | RBCO-146 | Print the event log timeline | `rbco trace --file` prints one line per step with grants and risk; a missing file exits 2 | 1 | queued |
| EB-48 | RBCO-147 | Run configuration file | `rbco run --config` reads a validated JSON grid, rejects an unknown key, and stores the file digest in the manifest | 2 | queued |
| EB-49 | RBCO-148 | Reporting and asset commands | `rbco report` writes the Markdown report and `rbco assets` rebuilds the figure, table and budget curve; a missing results file exits 2 | 2 | queued |
| EB-50 | RBCO-149 | Report and validation routes | `/api/runs/<id>/report` returns Markdown and `/api/runs/<id>/validation` returns the issues; a doctored file names the row; an unknown run gives 404 | 2 | queued |
| EB-51 | RBCO-150 | 3D graph explorer | the served page holds a canvas view driven by `/api/scenarios/<family>`; the projection returns finite screen points for every node; the asset loads without a network call | 2 | queued |
| EB-52 | RBCO-151 | Attacker choice in the API | `/api/scenarios/<family>?attacker=` returns the chosen foothold set; an unknown attacker gives 400; the defaults stay unchanged | 1 | queued |
| EB-53 | RBCO-152 | Pinned deployment | a Dockerfile and compose file pin Python and the one dependency; a health check calls `/api/health`; the files pass the repository checks | 2 | queued |
| EB-54 | RBCO-153 | Reproducibility bundle | `rbco bundle --run --out` writes the manifest, report, figures and a checksum index; the index verifies every file; a missing run exits 2 | 2 | queued |

## Backlog status (2026-12-10)

Items EB-01 to EB-40 are done. EB-41 to EB-54 are queued above; when they
are done the ledger records 90 of 90 milestones. Every item still lands
with a check that failed before its change. The queue is ordered so each
item can use the layer below it.

The remaining milestones are ordered by dependency: the families, then the
attacker layer, then the bound and the baselines, then the receding-horizon
algorithm and its log, then the reporting and platform layers.

Milestone IDs after EB-02 are placeholders in the numbering, not a promise:
the ledger assigns the real ID when the item is committed, and the mapping is
recorded in section 4 of the ledger. Sizes are commit estimates, not limits.

Each conditional item below still needs its dependency decision recorded in
`docs/_decisions.md` first.
