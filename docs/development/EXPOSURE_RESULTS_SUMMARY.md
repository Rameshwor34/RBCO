# Exposure workload results summary (R1)

Generated from the frozen exposure archive at `reports/service-exposure`.
Status is reported per instance across all methods; results are never filtered on the proposed method.

Cells: 100. Rows: 1600.
freeze: exposure-r1-1.
Generated: 2026-12-20T09:42:37.806578+00:00.

## Instance distribution

| status | cells | share |
|---|---|---|
| feasible | 88 | 0.880 |
| infeasible | 12 | 0.120 |
| uncertified | 0 | 0.000 |

feasible: at least one certified open-loop row with risk within the budget.
infeasible: every row is abstained or certified above the budget.
uncertified: no certified feasible row, and at least one row lacks a certificate or hit a resource limit.

## Per-method counts (same instances, all methods)

| method | certified feasible | infeasible | uncertified |
|---|---|---|---|---|
| static | 71 | 29 | 0 |
| degree-hardening | 69 | 31 | 0 |
| nominal | 79 | 21 | 0 |
| sample-cvar | 81 | 19 | 0 |
| fixed-robust | 88 | 12 | 0 |
| greedy | 88 | 12 | 0 |
| robust | 88 | 12 | 0 |
| no-churn | 88 | 12 | 0 |
| high-churn | 88 | 12 | 0 |
| half-gamma | 85 | 15 | 0 |
| box | 88 | 12 | 0 |
| tight | 88 | 12 | 0 |
| loose | 86 | 14 | 0 |
| no-fallback | 88 | 0 | 12 |
| replan | 0 | 0 | 100 |
| constant-reward | 88 | 12 | 0 |

## Sanity check: old two-service proxy (control)

The old four families remain in `reports/service` as the labelled control. The exposure family above sometimes forces the first grant through the foothold; odd seeds keep the original proxy tasks, so the family is not uniformly infeasible.

