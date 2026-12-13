# RBCO-158 — P5 pre-freeze decision: blocked

Reproduce with `python scripts/preflight_matrix.py --sample` from an editable
installation. This is **input accounting and a storage pilot**, not a frozen
plan, solver success estimate, precision study or confirmatory comparison.

## Feasibility of the storage proposal

Observed generator and task-adapter outcomes on scenario seeds 0–29, before
any attacker choice or optimization. Sizes are agents except layered width.
All other parameters are generator defaults. Every row sums to 30.

| Family | Size | Multiple schedules | Single schedule | No task | Above 16 coordinates |
|---|---:|---:|---:|---:|---:|
| Erdős–Rényi | 3 | 23 | 0 | 7 | 0 |
| Erdős–Rényi | 6 | 8 | 0 | 0 | 22 |
| Barabási–Albert | 4 | 30 | 0 | 0 | 0 |
| Barabási–Albert | 8 | 0 | 0 | 0 | 30 |
| Watts–Strogatz | 4 | 30 | 0 | 0 | 0 |
| Watts–Strogatz | 8 | 0 | 0 | 0 | 30 |
| Stochastic block | 4 | 30 | 0 | 0 | 0 |
| Stochastic block | 8 | 0 | 0 | 0 | 30 |
| Layered | 2 | 0 | 30 | 0 | 0 |
| Layered | 4 | 0 | 0 | 0 | 30 |

Only 121/300 inputs have multiple schedules. Of 150 upper-tier inputs,
142 fail **before** certification. These are not solver `resource_limit`
results. Do not drop them, resample to replace them, or raise either ceiling.
The only upper-tier stratum with any choices has eight, below the proposed
30. The absent trace adapters and two missing attacker strategies further
prevent the proposal's 13,650 method rows. No power calculation on a
surviving subset would validate that design.

## Serialized pilot, not a full budget

Linux, Python 3.11.2, NumPy 2.4.6, engine e55eb37. Default Erdős–Rényi,
seed 1001 (outside proposal), five coordinates, generator foothold, default
CLI settings. Temporary run passed validate, verify and controller trace.
Measured bytes in one invocation:

| Payload | Bytes |
|---|---:|
| Manifest | 2,000 |
| CSV including header and seven method rows | 2,472 |
| Controller JSONL with graph, uncertainty and two transitions | 5,469 |
| Seven recomputed canonical certificate encodings with LF separators | 12,308 |

The certificate stream is measured in memory, separate from the CLI files.
The header contains the shared input; it is not counted again. Paths and
host metadata can change byte counts. This is **not** a representative
both-tier sample. No valid extrapolation to all storage buckets is possible;
the 45 GB deviation gate is unevaluated. Do not generate bulk data.

## Decision needed before P5 freeze

For a task-utility study, first add independent tasks with eligible owners,
mandatory service, differentiated optional rewards and explicit change costs.
Require small enumerated fixtures with different feasible utility values and
risk/churn trade-offs. Retain the existing proxy as a control. Alternatively,
restrict the research question to conditional risk and churn at fixed proxy
feasibility, without a utility-improvement claim. In either case, redesign
sizes within measured support or develop and validate a separately labelled
scalable method. Re-run preflight, storage and independent precision pilots;
predeclare invalid-input accounting and all exclusions before any outcomes.
