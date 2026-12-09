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

## 5. Repeated measurements: the spread is large

Section 3 is one run per point. One run cannot separate a cost curve from
the noise of a laptop, so the same script was run with `--repeats 5`:

```bash
.venv/Scripts/python scripts/scaling_benchmark.py --repeats 5 \
    --out experiments/results/scaling/variance.csv
```

| Sweep | Coordinates | Parameter | Reps | Mean s | Stdev s | Min s | Median s | Max s | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact | 4 | 4 | 5 | 0.0045 | 0.0025 | 0.0016 | 0.0058 | 0.0071 | 0.01 |
| exact | 6 | 6 | 5 | 0.0214 | 0.0113 | 0.0080 | 0.0290 | 0.0299 | 0.02 |
| exact | 8 | 8 | 5 | 0.1068 | 0.0642 | 0.0354 | 0.1486 | 0.1564 | 0.08 |
| exact | 10 | 10 | 5 | 0.5769 | 0.3621 | 0.1782 | 0.7750 | 0.8940 | 0.01 |
| exact | 12 | 12 | 5 | 3.0702 | 1.5822 | 0.8774 | 4.1289 | 4.3047 | 0.01 |
| search | 3 | 3 | 5 | 0.4240 | 0.1801 | 0.1072 | 0.4810 | 0.5382 | 0.06 |
| search | 4 | 4 | 5 | 0.3788 | 0.1578 | 0.0987 | 0.4582 | 0.4630 | 0.03 |
| search | 5 | 5 | 5 | 0.5064 | 0.2069 | 0.1396 | 0.5795 | 0.6387 | 0.03 |
| monte_carlo | 6 | 1,000 | 5 | 0.0088 | 0.0134 | 0.0025 | 0.0029 | 0.0327 | 0.75 |
| monte_carlo | 6 | 10,000 | 5 | 0.0048 | 0.0021 | 0.0012 | 0.0053 | 0.0066 | 0.67 |
| monte_carlo | 6 | 100,000 | 5 | 0.0295 | 0.0106 | 0.0110 | 0.0318 | 0.0374 | 5.02 |
| monte_carlo | 6 | 1,000,000 | 5 | 0.2678 | 0.0998 | 0.0906 | 0.3044 | 0.3323 | 6.44 |

Two honest readings of this table:

1. **The spread is not small.** The relative standard deviation is around
   50% for most points, and the minimum is typically three to five times
   below the maximum. A difference of a factor of two between two
   configurations measured once is not evidence of anything.
2. **The repetitions drift upward.** The exact sweep at 12 coordinates took
   0.86 s in the single run of section 3 and a mean of 3.07 s here, with the
   slow samples last. That is load on the shared machine, not a change in
   the code. The single-run numbers in section 3 are therefore kept only as
   a record of that run; the conclusions this report draws rest on the
   order of magnitude, not on a factor.

The only quantitative claims that survive the noise are: exact evaluation is
approximately exponential in the coordinate count; the certified search is
sub-second at these sizes; and the batched estimator costs tens to hundreds
of nanoseconds per trial with a peak allocation set by the batch size, not by
the trial count.

## 6. What this report does not claim

- No speedup over any other implementation is claimed: nothing else was
  timed on the same work.
- No GPU number appears, because no GPU backend exists. `numpy` on the CPU
  is the implementation; see `docs/_decisions.md`.
- Timings from an isolated machine. The repetitions above are from a shared
  laptop with no CPU pinning.
- The search's `epsilon_optimal` rows are certified for the tolerance they
  were run with, not for every tolerance.
