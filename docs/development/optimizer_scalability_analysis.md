# Optimizer scalability analysis

**Scope:** measured behaviour of `rbco.risk.robust_optimizer` on the
analytical benchmark families at `scripts/benchmark_robust_optimizer.py`.
Every number below is copied from an actual run on the machine and
commands stated. Nothing here is extrapolated to other dimensions or other
machines, and no asymptotic claim is made.

## 1. Environment

| Item | Value |
|---|---|
| Command | `PYTHONPATH=src .venv/Scripts/python.exe scripts/benchmark_robust_optimizer.py` |
| Python | 3.12.10 |
| Platform | Windows-11-10.0.26300-SP0 |
| Timed runs per case | 1 |
| Optimizer | `bernstein-bnb-v1` |
| Tolerance | 1/1000 |
| Node limit | 4096 |
| Budget | `gamma_u = 1` |
| Probabilities | `p_hat = 0`, `p_bar = 1` |

Timings are wall-clock, single-run, on an unsynchronised desktop. They are
indicative, not a controlled experiment: there is no repetition, no CPU
isolation, and no background-load control.

## 2. Families

- **chain** — `n` edges in series across `n` transitions, so the protected
  node is reached only if every edge fires. Analytical optimum
  `(gamma_u/n)^n`.
- **parallel** — `n` edges from the source to the protected node inside one
  transition. Analytical optimum `1 - (1-p_1)(1-p_hat)^(n-1)` with
  `p_1 = p_hat + (p_bar-p_hat) * min(1, gamma_u)`.

Both optima are checked in the run itself: the script raises unless
`lower_bound <= analytical optimum <= upper_bound` for every case.

## 3. Results

`expl` = explored boxes, `sub` = subdivisions, `depth` = maximum tree
depth, `s` = optimizer seconds.

| Case | Coord | Deg | Analytical optimum | Lower bound | Upper bound | Gap | Expl | Sub | Depth | Status | s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| chain-2 | 2 | 2 | 1/4 | 1/4 | 32897/131072 | 129/131072 | 765 | 382 | 20 | epsilon_optimal | 0.067 |
| parallel-2 | 2 | 2 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | exact_optimum | 0.0002 |
| chain-3 | 3 | 3 | 1/27 | 605/16384 | 1 | 15779/16384 | 4095 | 2047 | 26 | resource_limit | 0.565 |
| parallel-3 | 3 | 3 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | exact_optimum | 0.0003 |
| chain-4 | 4 | 4 | 1/256 | 1/256 | 1 | 255/256 | 4095 | 2047 | 25 | resource_limit | 0.894 |
| parallel-4 | 4 | 4 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | exact_optimum | 0.0004 |
| chain-5 | 5 | 5 | 1/3125 | 81/262144 | 1 | 262063/262144 | 4095 | 2047 | 20 | resource_limit | 2.651 |
| parallel-5 | 5 | 5 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | exact_optimum | 0.0026 |
| chain-6 | 6 | 6 | 1/46656 | 0 | 1/1024 | 1/1024 | 2085 | 1042 | 17 | epsilon_optimal | 4.790 |
| parallel-6 | 6 | 6 | 1 | 1 | 1 | 0 | 1 | 0 | 0 | exact_optimum | 0.0044 |

Run total: 15,140 explored boxes, 7,565 subdivisions, 7,575 terminal
leaves, maximum depth 26, slowest case 4.79 s. Status histogram:
`exact_optimum:5, epsilon_optimal:2, resource_limit:3`.

Memory run (`--measure-memory`, coordinate counts 2 and 3 only):

| Case | Expl | Peak traced bytes | Process RSS bytes | Optimizer s |
|---|---|---|---|---|
| chain-2 | 765 | 288,145 | 29,065,216 | 0.306 |
| parallel-2 | 1 | 4,109 | 29,155,328 | 0.001 |
| chain-3 | 4095 | 1,065,161 | 29,999,104 | 2.552 |
| parallel-3 | 1 | 4,170 | 30,318,592 | 0.004 |

`peak_traced_bytes` is Python allocations seen by `tracemalloc`.
`process_rss_bytes` is the whole process, including the interpreter and all
imported modules, so the difference between the two is mostly constant
overhead and must not be read as optimizer growth.

## 4. What the numbers support

1. The certificate always brackets the analytical optimum, including the
   cases where the node limit is exhausted before the tolerance is met.
2. A tight root bound can certify optimality immediately: the parallel
   family needs one explored box because its root Bernstein upper bound
   already equals the optimum in this parameterisation. Node counts are a
   property of the bound's tightness at the root, not of dimension alone.
3. When the root bound is loose (the chain family), the search subdivides
   along the coupled budget and reaches the 4096-node limit for
   `n = 3, 4, 5`, reporting `resource_limit` with an honest non-zero gap
   rather than claiming epsilon-optimality. For `n = 6` the bound tightens
   fast enough that 2,085 boxes suffice to reach the tolerance.
4. Observed optimizer time for these cases ranges from ~0.2 ms to ~4.8 s
   and rises with the number of explored boxes in this sample.

## 5. What the numbers do not support

- **No asymptotic claim.** Ten cases, one run each, one machine, one
  parameterisation. The 4096-node ceiling also truncates the large-budget
  branch, so the runtime of the unmet cases measures the limit, not the
  algorithm.
- **No claim that node count is monotone in dimension.** `chain-6` needed
  fewer boxes than `chain-3` under the same limit because the bound
  quality, not the dimension, dominated.
- **No claim about other budgets, probabilities, tolerances, or
  topologies.** Only `gamma_u = 1`, `p_hat = 0`, `p_bar = 1`,
  `epsilon = 1/1000` are measured here. The audit sweep
  (`--audit-sweep`) covers five other parameter points and is the right
  place to extend this table.
- **No comparison with other solvers or other bounding schemes.** None
  were run.

## 6. Reproducing

```bash
PYTHONPATH=src python scripts/benchmark_robust_optimizer.py
PYTHONPATH=src python scripts/benchmark_robust_optimizer.py --audit-sweep
PYTHONPATH=src python scripts/benchmark_robust_optimizer.py --measure-memory
PYTHONPATH=src python scripts/benchmark_robust_optimizer.py --list-cases
```

`tests/test_benchmarks/test_output_schema.py` pins the output schema,
deterministic identifiers, and rational formatting on the two-case quick
set so this report cannot silently go stale in structure.
