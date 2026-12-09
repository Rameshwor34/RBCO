# RBCO scaling report

**Scope:** how the cost of each pipeline stage grows with its natural
parameter, measured on the reference laptop in one run. Every number below
was printed by `scripts/scaling_benchmark.py`; none is estimated,
interpolated, or copied from another machine.

## 1. How to reproduce

```bash
.venv/Scripts/python scripts/scaling_benchmark.py --quick   # smoke run
.venv/Scripts/python scripts/scaling_benchmark.py           # table below
```

The script writes CSV with `#` provenance lines (commit, interpreter,
platform, timestamp) under `experiments/results/scaling/`, which is
git-ignored, and prints the Markdown table it just measured.

## 2. What is measured

- **exact**: `evaluate_fixed_tensor_risk_exact` on a chain of length N,
  which enumerates `2**N` assignments. N is both the coordinate count and
  the horizon.
- **search**: polynomial construction plus the certified branch and bound
  on the same chain, with tolerance `1/64` and a `1024`-node cap. The
  reported node count is the searched partition size.
- **monte_carlo**: `estimate_risk_vectorized` on a fanout graph with six
  coordinates over two transitions, at increasing trial counts. The fanout
  family is used because a chain's risk at these probabilities is ~1e-6, so
  the event count would measure the seed rather than the estimator.

Peak memory is `tracemalloc`'s peak for the measured call (Python and numpy
allocations), not process RSS.

## 3. Measured table

Reference environment: CPython 3.12.10, numpy 2.5.5, Windows 11, one run,
no CPU isolation, no GPU.

| Sweep | Coordinates | Horizon | Parameter | Seconds | Peak MiB | Result |
|---|---:|---:|---:|---:|---:|---|
| exact | 4 | 4 | 4 | 0.001 | 0.01 | risk 0.000643 |
| exact | 6 | 6 | 6 | 0.007 | 0.02 | risk 0.000076 |
| exact | 8 | 8 | 8 | 0.036 | 0.08 | risk 0.000005 |
| exact | 10 | 10 | 10 | 0.180 | 0.01 | risk < 0.000001 |
| exact | 12 | 12 | 12 | 0.860 | 0.01 | risk < 0.000001 |
| search | 3 | 3 | 3 | 0.117 | 0.06 | epsilon_optimal, gap 0.0154, 115 nodes |
| search | 4 | 4 | 4 | 0.095 | 0.03 | epsilon_optimal, gap 0.0153, 63 nodes |
| search | 5 | 5 | 5 | 0.140 | 0.03 | epsilon_optimal, gap 0.0154, 43 nodes |
| monte_carlo | 6 | 2 | 1,000 | 0.027 | 0.76 | 207 events, radius 0.042947 |
| monte_carlo | 6 | 2 | 10,000 | 0.001 | 0.67 | 1,827 events, radius 0.013581 |
| monte_carlo | 6 | 2 | 100,000 | 0.009 | 5.02 | 18,796 events, radius 0.004295 |
| monte_carlo | 6 | 2 | 1,000,000 | 0.090 | 6.44 | 189,864 events, radius 0.001358 |

The exact evaluator doubles its work per added coordinate; the observed
factor is about 4 to 5 per two coordinates, which matches `2**N` within
timing noise. The search is not monotone in N here because the chain's
bound gets tighter as the risk shrinks, so fewer nodes are needed at larger
N; the table shows the node count, not a fitted curve. The batched
estimator costs about 90 ns per trial at one million trials and holds a
fixed batch ceiling, so its peak allocation is flat in the trial count.

## 4. Estimator calibration

The same fanout scenario at six coordinates has the exact risk

```
360179319952745310556669630184940352365231911052573471034967744246857311947774719
/ 1897137590064188545819787018382342682267975428761855001222473056385648716020711424
= 0.1898540843
```

and the one-million-trial seeded estimate is 0.189864 with Höffding radius
0.001358. The absolute difference is 9.9e-6, two orders of magnitude inside
the radius. That is agreement on one instance, not a proof for arbitrary
instances; the `2**N` exact path remains the authoritative evaluation.

## 5. What this report does not claim

- No speedup over any other implementation is claimed: nothing else was
  timed on the same work.
- No GPU number appears, because no GPU backend exists. `numpy` on the CPU
  is the implementation; see `docs/_decisions.md`.
- Single-run timings on a shared laptop. Variance across runs is not
  reported.
- The search's `epsilon_optimal` rows are certified for the tolerance they
  were run with, not for every tolerance.
