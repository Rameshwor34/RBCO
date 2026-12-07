# Final reproducible benchmark report

**Scope:** the measurements produced by
`scripts/benchmark_robust_optimizer.py` at the end of the sixty-milestone
programme. Every row below is copied from a run on the recorded machine with
the recorded command. Nothing is extrapolated.

## 1. Method

| Item | Value |
|---|---|
| Machine / OS | Windows 11 (10.0.26300), single desktop |
| Python | CPython 3.12.10 |
| Optimizer | `bernstein-bnb-v1`, exact rational arithmetic |
| Runs per case | 1 (no repetition, no CPU isolation) |
| Timed quantity | wall clock around `maximize_robust_risk` |
| Verification | `verify_robust_risk_certificate` on every certificate; each case also asserts `L ≤ analytical optimum ≤ U` before printing |
| Memory | `tracemalloc` peak (Python allocations only) and process RSS (whole process) reported separately |

Columns: `expl` explored boxes, `sub` subdivisions, `depth` maximum tree
depth, `s` optimizer seconds.

## 2. Default sweep — chain and parallel, `p̂ = 0`, `p̄ = 1`, `Γ_U = 1`, `ε = 1/1000`, node limit 4096

| Case | N | deg | analytical optimum | L | U | gap | expl | sub | depth | status | s |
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

Totals: 15,140 explored boxes, 7,565 subdivisions, 7,575 terminal leaves,
maximum depth 26, slowest case 4.79 s. Status histogram:
`exact_optimum:5, epsilon_optimal:2, resource_limit:3`.

## 3. Audit sweep — mixed budgets, tolerances, and node limits

| Case | topology | N | `Γ_U` | node limit | L | U | gap | status |
|---|---|---|---|---|---|---|---|---|
| chain-n2-γ1-ε1/1000 | chain | 2 | 1 | 4096 | 1/4 | 32897/131072 | 129/131072 | epsilon_optimal |
| parallel-n2-γ1/2-ε1/1000 | parallel | 2 | 1/2 | 4096 | 29/64 | 476163/1048576 | 1027/1048576 | epsilon_optimal |
| mixed-n3-γ1/2-ε1/1000 | mixed | 3 | 1/2 | 4096 | 1/2 | 134480383/268435456 | 262655/268435456 | epsilon_optimal |
| chain-n3-γ1-ε1/1000 | chain | 3 | 1 | 64 | 9/256 | 1 | 247/256 | resource_limit |
| parallel-n4-γ1-ε1/100 | parallel | 4 | 1 | 1 | 1 | 1 | 0 | exact_optimum |

The `mixed` case is the bilinear fixture: its true maximum is `1/2` at
`(d1, d2) = (1/2, 1/2)`, and every vertex gives 0. The optimizer finds a
point with risk exactly `1/2` and certifies it.

## 4. Memory measurements (`--measure-memory`, N ∈ {2, 3})

| Case | expl | tracemalloc peak (bytes) | process RSS (bytes) | optimizer s |
|---|---|---|---|---|
| chain-2 | 765 | 288,145 | 29,065,216 | 0.306 |
| parallel-2 | 1 | 4,109 | 29,155,328 | 0.001 |
| chain-3 | 4095 | 1,065,161 | 29,999,104 | 2.552 |
| parallel-3 | 1 | 4,170 | 30,318,592 | 0.004 |

`tracemalloc` under-reports (it sees Python objects only) and RSS
over-reports (it includes the interpreter and every imported module). The
`--measure-memory` flag also slows the optimizer, so those times are not
comparable with §2.

## 5. What the report supports

- The certificate brackets the closed-form optimum in every case, including
  the three where the node limit was reached before the tolerance.
- Root-bound quality, not dimension alone, determines search size: the
  parallel family certifies at the root with one explored box, while the
  chain family cannot.
- A non-vertex optimum is found and certified, not assumed away.
- Resource-limited results are reported as such with their honest gap.

## 6. What the report does not support

- No complexity or scaling law. Ten default cases plus five audit cases,
  one run each, one machine, one parameterisation per family.
- No comparison with another solver, another bound family, or another
  arithmetic model.
- No variance or confidence interval on any timing.
- No claim that the node-limited cases would converge within any time bound
  if the limit were raised.

## 7. Reproduction

```bash
.venv/Scripts/python scripts/benchmark_robust_optimizer.py
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --audit-sweep
.venv/Scripts/python scripts/benchmark_robust_optimizer.py --measure-memory
```

The output schema, identifiers, and rational formatting are pinned by
`tests/test_benchmarks/test_output_schema.py`.
