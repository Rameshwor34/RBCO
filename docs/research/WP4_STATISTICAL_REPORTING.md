# WP4 statistical reporting method

## Current interval method

The run report and paper-asset generator use nominal 95% percentile-bootstrap
intervals for reported means. The risk metrics are bounded in `[0, 1]` and can
be concentrated near a boundary, where a symmetric normal-approximation
interval can extend outside the metric range. The percentile bootstrap uses
the observed resampling distribution instead. Reports record the confidence
level, number of resamples, and seed; the current default is 2,000 resamples
with seed 0.

For a paired treatment-control comparison, the resampling unit is the matched
cell difference. Both methods therefore stay paired in every bootstrap draw.
For a per-method summary, the resampling unit is the stored cell row.

## Scope and limits

These are nominal bootstrap intervals, not finite-sample coverage guarantees
or formal risk certificates. With fewer than two cells, the report leaves the
interval unavailable instead of emitting a zero-width interval. Small samples
can still produce unstable bootstrap limits.

Summaries currently pool all cells in a run. When the run includes several
topology or parameter strata, the pooled interval is descriptive; it is not a
stratum-specific confirmatory estimate. Confirmatory analysis must report
those strata separately and establish that the seed-level sampling design
matches the inferential claim. The current report does not perform that
validation.

The normal approximation remains available for exploratory consumers. The
paper run report and stored-run paper assets explicitly request the percentile
bootstrap and disclose its settings. The Markdown run report also emits
pairwise Wilcoxon signed-rank comparisons, with zero differences discarded,
tie correction, and a normal approximation to the test statistic. It applies
the Holm step-down adjustment to the available method pairs for each metric
reported. The signed-rank location interpretation assumes symmetric paired
differences; the p-values are asymptotic approximations and are not exact
finite-sample results.

The reporting code does not assert a finite-sample error-control guarantee.
The Holm family is defined per metric over the method pairs present in the
run; absent methods are not silently imputed.
Missing baselines, pooled topology/parameter strata, and an unvalidated
seed-level inferential design limit confirmatory interpretation. A
study-level analysis plan and coverage/assumption checks remain open WP4 work.
