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

## Backlog status (2026-12-09)

Items EB-01 to EB-24 are done. The queue is empty. Every item landed with a
check that failed before its change; each hash above is the commit that
carries the item.

A further audit is needed before more milestones can be queued: the ledger
records 60 of the 90 planned milestones, so 30 remain unscheduled.

Milestone IDs after EB-02 are placeholders in the numbering, not a promise:
the ledger assigns the real ID when the item is committed, and the mapping is
recorded in section 4 of the ledger. Sizes are commit estimates, not limits.

Each conditional item below still needs its dependency decision recorded in
`docs/_decisions.md` first.
