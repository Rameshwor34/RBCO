# Service-v2 analysis — evidence and counterevidence

Run `python scripts/service_analysis.py`. `reports/service/paired.csv` contains
all 96 conditional sign tests, wins/ties/losses, paired mean differences,
nominal t and bounded intervals, d_z, midrank signed rank-biserial, raw and
Holm p. Empty effects denote zero denominator, not a zero estimate.
`reports/service/strata.csv` records every method and diagnostic in each
stratum. Use the generated `docs/development/CONFIRMATORY_RESULTS_SUMMARY.md`
for descriptive averages only. Seeds reused across strata are not replications.

## What the paired tests actually answer

For the prespecified feasible net score Y, robust minus fixed-robust means
range from 0.078 to 0.203, with 365 ties and 435 positive differences across
the descriptive grid. Ten of 16 stratum means are below the planning scale
0.10. All primary nominal t half-widths are ≤0.068, but all 16 distribution-free
intervals include zero. For D in [-1,1], the two-sided Hoeffding tail is at
most 2 exp(−n h²/2) under independent draws; h≈0.384 at n=50. This is far
wider than the pilot's t target. Neither interval accounts for multiplicity.

With m nonzero pairs and k wins, the exact sign p is twice the lower
Binomial(m,1/2) tail through min(k,m−k), capped at 1. Holm uses the running
maximum of (96−i+1)p_(i), capped at 1. It tolerates dependence between tests
if their individual p-values are valid. Model seeds are pseudorandom; population
inference is conditional on interpreting them as independent replicates within
a stratum. All 16 contrasts per comparator reject at adjusted 0.05 against
static, degree-hardening and fixed-robust. **None** reject against nominal,
sample-CVaR or greedy (697, 741 and 753 ties respectively). This is neither
equivalence nor evidence of independent superiority. The common objective
structurally disallows a loss to any feasible candidate; conditional sign
symmetry is not a compelling scientific null here. Significance mainly
reflects how often there are enough non-ties. No additional tests were added.

## Diagnostics, not additional hypotheses

- Dynamic choice improves the selected objective but increases changes vs
  fixed-robust (2.570 vs 1.4125). Nominal wins on mean raw reward (0.778125
  vs 0.757375). The feasibility indicator assigns zero even to a small miss.
- Removing the churn term raises changes to 2.945; lambda=0.10 cuts them
  to 1.7875 with reward 0.710. Constant selection rewards yield 0.582875
  on actual service rewards. This control keeps v2 eligibility, not v1 edges.
- Half-budget selection misses 32 common thresholds. Full box misses none
  and lowers stress failures to 27 from 70, at lower mean reward. A tighter
  threshold gives 33 stress failures; looser gives 107. Stress evaluates a
  specific constructed tensor, not incident prevalence or calibrated coverage.
- No-fallback is identical in decisions: with ≥2 eligible owners at each
  step and one known foothold, one can choose a clean owner twice (not
  necessarily the same owner), so a zero-risk pair always exists. This
  benchmark cannot evaluate fallback quality for the dynamic optimizer.
- Open-loop mean nominal probability 0.003226, simulated 0.003376, common
  robust maximum averaged over inputs 0.011119. Replan simulated 0.001436,
  using different draws and perfect state. No causal or certified feedback
  improvement follows. A reset budget is not a remaining-horizon guarantee.
- All resource-limit rates were zero on deliberately small supported sizes.
  Selection timing includes Python allocation tracing. No scaling extrapolation.
