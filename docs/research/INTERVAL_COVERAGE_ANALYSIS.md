# Interval-Coverage Gap Analysis (P3)

**Milestone:** `RBCO-156`  
**Status:** Complete (assumptions, certificate guarantees, non-guarantees, brute-force cross-checks, and empirical CI coverage study).

---

## 1. Two Distinct Interval Concepts in RBCO

RBCO produces two fundamentally different kinds of intervals that must never be conflated:

1. **Deterministic worst-case risk certificate intervals** $[\text{LB}, \text{UB}] \subseteq [0, 1]$ from `rbco.risk.robust_optimizer.maximize_robust_risk`: enclose the model-conditional global maximum $R^* = \max_{d \in \mathcal{D}} R_H(d)$ for a **single** scenario, schedule, and initial foothold.
2. **Statistical confidence intervals** $[\hat{L}, \hat{U}]$ from `rbco.experiments.statistics`: quantify sampling variability of the **mean** risk or paired risk difference across a finite number $n$ of random seeds within a scenario stratum.

Resolving the interval-coverage gap requires analyzing both layers separately and verifying each against an independent oracle.

---

## 2. Deterministic Bernstein Certificate: Assumptions, Guarantees, and Limits

### 2.1 Explicit Model & Domain Assumptions
Every certificate produced by `maximize_robust_risk` and verified by `verify_robust_risk_certificate`, `audit_partition_coverage`, `check_leaf_bounds`, and `validate_optimizer_result` conditions on:
1. **M1 synchronous persistent compromise dynamics:** Conditional independence of edge-time Bernoulli propagation attempts within and across transitions, persistent node compromise without recovery, and fixed initial compromised set $S_0$ (no foothold maximization inside a single certificate).
2. **Multilinear deviation objective:** $R_H(d)$ is obtained by exact subset Möbius inversion (`build_robust_risk_polynomial`) over $2^N$ truth-table evaluations of `protected_event_occurs` for the fixed schedule $x$.
3. **Upward-only box + budget polytope:** $\mathcal{D} = \{d \in [0, 1]^N : \sum_{i=1}^N d_i \le \Gamma_U\}$ with $p_i = \hat{p}_i + (p_i^{\text{hi}} - \hat{p}_i) d_i$.
4. **Exact rational arithmetic over IEEE-754 float64 inputs:** `BudgetedProbabilityUncertaintySet` normalizes `nominal_probabilities` and `upper_probabilities` to Python `float` (IEEE-754 float64), while preserving `_exact_gamma_u` as an exact `fractions.Fraction`. `build_robust_risk_polynomial` converts those stored float64 probabilities to exact binary rationals (`rbco.exact.exact_fraction`), matching `evaluate_fixed_tensor_risk_exact`. All subsequent polynomial, Bernstein, corner-evaluation, and partition-volume arithmetic uses exact `Fraction` values.

### 2.2 What the Certificate Guarantees
Under Assumptions 1–4:
- **Feasible lower bound (`lower_bound`):** `witness_deviations` satisfies $0 \le d^*_i \le 1$ and $\sum_i d^*_i \le \Gamma_U$ (`require_deviation_budget`), and $R_H(d^*) = \text{LB}$ (recomputed independently via `independent_multilinear_value`), hence $\text{LB} \le R^*$.
- **Sound global upper bound (`upper_bound`):** Every leaf box $B = \prod_{i=1}^N [l_i, u_i]$ in the partition tree is either:
  - `infeasible`, proven $\sum_i l_i > \Gamma_U$ so $B \cap \mathcal{D} = \emptyset$, or
  - `gap_pruned` / `resource_limit`, bounded above by the maximum of the degree-1 tensor-product Bernstein coefficients over $B$ (for multilinear polynomials, equal to $\max_{v \in \text{corners}(B)} R_H(v) \ge \sup_{d \in B} R_H(d) \ge \sup_{d \in B \cap \mathcal{D}} R_H(d)$).
  Thus $\text{UB} = \max_{\text{feasible leaves}} \text{UB}(B) \ge R^*$ **regardless of whether `status` is `exact_optimum`, `epsilon_optimal`, or `resource_limit`**.
- **Gap-free geometric unit-box coverage:** `audit_partition_coverage` independently reconstructs every leaf box from the root splits and verifies that $\sum_{\text{leaves}} \text{vol}(B) = 1$ with strict interior splits ($l_k < s < u_k$) and no cycles or shared nodes.
- **Independent interval-arithmetic ceiling:** `check_leaf_bounds` independently evaluates per-monomial interval arithmetic (`interval_enclosure`) on every bounded leaf and verifies `leaf.upper_bound <= enclosure_upper`.
- **Consistent termination semantics (`resolve_termination_status`):**
  - `exact_optimum` (`bounds_equal`) iff $\text{UB} - \text{LB} = 0$ and zero `resource_limit` leaves;
  - `epsilon_optimal` (`gap_tolerance`) iff $0 < \text{UB} - \text{LB} \le \varepsilon$ and zero `resource_limit` leaves;
  - `resource_limit` (`max_nodes` or `max_coordinates`) whenever $\text{UB} - \text{LB} > \varepsilon$.

### 2.3 What the Certificate Does NOT Guarantee
1. **Coordinate ceiling and root-only fallback:** Exact BnB defaults to `max_coordinates = 8` and `max_nodes = 4096`. For $N \in \{9, \dots, 16\}$ (up to `DEFAULT_MAX_EXACT_COORDINATES = 16`), `maximize_robust_risk` returns a root-only certificate (`subdivisions = 0`, `termination_reason = "max_coordinates"`) unless the root bound alone closes the gap within $\varepsilon$; above $N = 16$ it raises `ValueError`.
2. **No optimality guarantee under `resource_limit`:** The interval $[\text{LB}, \text{UB}]$ still encloses $R^*$, but the gap may be wide (up to $[0, 1]$).
3. **No outer combinatorial optimality beyond the supplied finite schedule set:** `solve_reallocation` searches only the caller's explicit Cartesian product (default limit `DEFAULT_MAX_SCHEDULES = 256`), and reports `is_proven_optimal = False` when certified intervals overlap.
4. **Float64 decimal representation mismatch:** Decimal inputs such as `0.1` passed to `BudgetedProbabilityUncertaintySet` become `Fraction(3602879701896397, 36028797018963968)` rather than `Fraction(1, 10)`; the certificate is exact for the stored binary float64 tensor, not the unrounded decimal string.
5. **No empirical probability calibration or foothold distribution coverage:** Real-world edge probabilities outside $[p^{\text{lo}}, p^{\text{hi}}]$, violations of $\Gamma_U$, or correlated propagation attempts invalidate the model-conditional bound.
6. **No finite-sample statistical coverage across scenarios.**

---

## 3. Brute-Force Cross-Checks on Small Instances

`tests/test_risk/test_bruteforce_crosscheck.py` cross-checks `maximize_robust_risk`, `bernstein_box_bounds`, and `interval_enclosure` against exhaustive rational grid enumeration, complete polytope extreme-point (vertex) enumeration of $\{d \in [0, 1]^N : \sum_i d_i \le \Gamma_U\}$, and exact analytical KKT interior optima:

- **Scenario-derived polynomials (`chain` $N=2..4$, `fanout` $N=2, 4$, `erdos-renyi` $N=4$):** Every feasible grid point and polytope vertex satisfies $R_H(d) \le \text{UB}$, and every `epsilon_optimal` certificate satisfies $\text{LB} + \varepsilon \ge \max_{\text{brute-force}} R_H(d)$.
- **Resource-limited and 9-coordinate certificates:** Both `max_nodes = 7` on `chain` ($N=4$) and `max_coordinates = 8` on a 9-coordinate polynomial pass `verify_robust_risk_certificate`, `audit_partition_coverage`, and `check_leaf_bounds`, and enclose all polytope extreme points.
- **Exact KKT interior optimum ($N=3$ chain $R(d) = d_0 d_1 d_2$, $\Gamma_U = 3/2$):** Unique interior global maximum $(1/2, 1/2, 1/2)$ with $R^* = 1/8$ is recovered exactly (`LB = 1/8`, `UB <= 1/8 + 1/256`), and sub-box Bernstein enclosures are bounded inside `interval_enclosure` and enclose all grid evaluations.
- **Float64-to-Fraction boundary:** Verified explicitly that `BudgetedProbabilityUncertaintySet` stores binary float64 probabilities while preserving `exact_gamma_u = Fraction(1, 3)`, and matches `evaluate_fixed_tensor_risk_exact`.

---

## 4. Statistical Confidence Interval Coverage Study

To quantify the gap between nominal 95% intervals and actual finite-sample empirical coverage on bounded $[0, 1]$ risks and $[-1, 1]$ paired differences, `src/rbco/experiments/coverage.py` (`scripts/run_coverage_study.py --trials 1000 --resamples 500 --seed 0`) evaluated five interval procedures across $n \in \{10, 20, 30, 50\}$ and five bounded distributions:

| Distribution | n | Method | Coverage | Left miss | Right miss | Mean width |
|---|---:|---|---:|---:|---:|---:|
| `symmetric_beta_2_2` | 10 | `normal_approximation` | 0.915 | 0.038 | 0.047 | 0.272 |
| `symmetric_beta_2_2` | 10 | `student_t` | 0.943 | 0.024 | 0.033 | 0.314 |
| `symmetric_beta_2_2` | 10 | `percentile_bootstrap` | 0.899 | 0.042 | 0.059 | 0.254 |
| `symmetric_beta_2_2` | 10 | `studentized_bootstrap` | 0.958 | 0.017 | 0.025 | 0.333 |
| `symmetric_beta_2_2` | 10 | `hoeffding_bounded` | 1.000 | 0.000 | 0.000 | 0.859 |
| `symmetric_beta_2_2` | 30 | `normal_approximation` | 0.944 | 0.022 | 0.034 | 0.159 |
| `symmetric_beta_2_2` | 30 | `student_t` | 0.950 | 0.019 | 0.031 | 0.166 |
| `symmetric_beta_2_2` | 30 | `percentile_bootstrap` | 0.932 | 0.031 | 0.037 | 0.155 |
| `symmetric_beta_2_2` | 30 | `studentized_bootstrap` | 0.952 | 0.018 | 0.030 | 0.166 |
| `symmetric_beta_2_2` | 30 | `hoeffding_bounded` | 1.000 | 0.000 | 0.000 | 0.496 |
| `skewed_beta_0.5_5` | 10 | `normal_approximation` | 0.857 | 0.007 | 0.136 | 0.128 |
| `skewed_beta_0.5_5` | 10 | `student_t` | 0.887 | 0.005 | 0.108 | 0.148 |
| `skewed_beta_0.5_5` | 10 | `percentile_bootstrap` | 0.849 | 0.017 | 0.134 | 0.119 |
| `skewed_beta_0.5_5` | 10 | `studentized_bootstrap` | 0.942 | 0.010 | 0.048 | 0.241 |
| `skewed_beta_0.5_5` | 10 | `hoeffding_bounded` | 1.000 | 0.000 | 0.000 | 0.859 |
| `skewed_beta_0.5_5` | 30 | `normal_approximation` | 0.925 | 0.006 | 0.069 | 0.078 |
| `skewed_beta_0.5_5` | 30 | `student_t` | 0.929 | 0.005 | 0.066 | 0.082 |
| `skewed_beta_0.5_5` | 30 | `percentile_bootstrap` | 0.921 | 0.011 | 0.068 | 0.076 |
| `skewed_beta_0.5_5` | 30 | `studentized_bootstrap` | 0.957 | 0.012 | 0.031 | 0.092 |
| `skewed_beta_0.5_5` | 30 | `hoeffding_bounded` | 1.000 | 0.000 | 0.000 | 0.496 |
| `skewed_beta_0.5_5` | 50 | `normal_approximation` | 0.924 | 0.011 | 0.065 | 0.062 |
| `skewed_beta_0.5_5` | 50 | `student_t` | 0.930 | 0.011 | 0.059 | 0.063 |
| `skewed_beta_0.5_5` | 50 | `percentile_bootstrap` | 0.923 | 0.020 | 0.057 | 0.060 |
| `skewed_beta_0.5_5` | 50 | `studentized_bootstrap` | 0.947 | 0.024 | 0.029 | 0.067 |
| `bimodal_beta_0.3_0.3` | 30 | `normal_approximation` | 0.945 | 0.022 | 0.033 | 0.283 |
| `bimodal_beta_0.3_0.3` | 30 | `student_t` | 0.954 | 0.019 | 0.027 | 0.295 |
| `bimodal_beta_0.3_0.3` | 30 | `percentile_bootstrap` | 0.945 | 0.025 | 0.030 | 0.275 |
| `bimodal_beta_0.3_0.3` | 30 | `studentized_bootstrap` | 0.974 | 0.011 | 0.015 | 0.296 |
| `zero_inflated_70pct` | 10 | `student_t` | 0.860 | 0.006 | 0.134 | 0.209 |
| `zero_inflated_70pct` | 10 | `studentized_bootstrap` | 0.802 | 0.007 | 0.191 | 0.279 |
| `zero_inflated_70pct` | 30 | `normal_approximation` | 0.923 | 0.007 | 0.070 | 0.109 |
| `zero_inflated_70pct` | 30 | `student_t` | 0.930 | 0.002 | 0.068 | 0.114 |
| `zero_inflated_70pct` | 30 | `percentile_bootstrap` | 0.929 | 0.009 | 0.062 | 0.106 |
| `zero_inflated_70pct` | 30 | `studentized_bootstrap` | 0.975 | 0.010 | 0.015 | 0.137 |
| `paired_diff_skewed` | 30 | `normal_approximation` | 0.934 | 0.019 | 0.047 | 0.074 |
| `paired_diff_skewed` | 30 | `student_t` | 0.946 | 0.018 | 0.036 | 0.078 |
| `paired_diff_skewed` | 30 | `percentile_bootstrap` | 0.928 | 0.022 | 0.050 | 0.072 |
| `paired_diff_skewed` | 30 | `studentized_bootstrap` | 0.952 | 0.021 | 0.027 | 0.079 |

### Key Findings & Confirmatory Protocol Decision (for P5/P7)
1. **Why `normal_approximation` and `percentile_bootstrap` undercover on skewed/small-n strata:** At $n=30$, both fall to `0.921–0.929` on `skewed_beta_0.5_5` and `zero_inflated_70pct` (with right-miss rates `0.062–0.069` vs nominal `0.025`) because sample means and standard errors correlate positively under skewness, and percentile bootstrap omits $t$-tail scaling.
2. **Why `studentized_bootstrap` works at $n \ge 30$ (and fails at $n=10$ under zero-inflation):** Second-order pivot scaling ($t^* = (\bar{X}^* - \bar{X}) / \widehat{\text{SE}}^*$) lifts $n=30$ coverage to `0.952–0.975` across all five distributions with modest width (`0.079–0.137`), though at $n=10$ with 70% exact zeros it drops to `0.802` because degenerate zero-variance resamples occur frequently.
3. **Why distribution-free `hoeffding_bounded` is impractical as primary CI:** Although guaranteed $\ge 95\%$ for any $[0,1]$ distribution, its width at $n=30$ is `0.496` (vs `0.082–0.092` for $t$ / bootstrap-$t$), masking real paired risk reductions of `0.02–0.10`.
4. **Frozen P5/P7 reporting rule:**
   - Require $n \ge 30$ seeds per stratum (never $n=10$).
   - Report **Student-$t$ (`student_t`)** and **seeded Studentized bootstrap (`studentized_bootstrap`, $B=2000$)** 95% CIs within each stratum, alongside **percentile bootstrap** for backward comparability with existing reports.
   - Label all three intervals explicitly as **asymptotic / nominal** (not distribution-free finite-sample guarantees) and flag any stratum where $>50\%$ of paired differences are exact zeros.
   - Pair CIs with tie-corrected Wilcoxon signed-rank tests + Holm multiplicity adjustment across the planned confirmatory family.
