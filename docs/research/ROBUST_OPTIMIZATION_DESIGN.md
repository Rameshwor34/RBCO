# Certified Robust-Risk Optimization Design

## Status and scope

The current implementation constructs an exact multilinear polynomial for
the horizon-wide protected-resource risk. Exact Bernstein box bounds and a
small-instance branch-and-bound implementation are available. The optimizer
returns an exact-optimum, epsilon-optimality, or resource-limited certificate;
an exact optimum is claimed only when its lower and upper bounds coincide.
The branch-and-bound and certificate checks use exact rational arithmetic for
the polynomial values represented in the input object. This is not a formal
verification of the Python implementation, the probability calibration, or
the propagation model.

The objective is

\[
R^\star=\max_{d\in\mathcal D}R(d),\qquad
\mathcal D=\{d\in[0,1]^N:\textstyle\sum_i d_i\leq\Gamma_U\}.
\]

The set is compact and nonempty, and the polynomial \(R\) is continuous, so
the maximum exists. The polynomial is multilinear. Protected-event risk is
coordinate-wise nondecreasing because increasing any fixed edge-time
probability can only add successful attempts under a common-uniform coupling.
Neither property implies convexity or concavity. In particular,
\(R(d_1,d_2)=d_1d_2\) on \(d_1+d_2\leq1\) has an interior maximum \(1/4\) at
\((1/2,1/2)\), whereas all three vertices of that feasible triangle have
value zero. A vertex-only search is therefore invalid in general.

## Exact Bernstein bounds on a box

Let \(B=\prod_{i=1}^N[\ell_i,u_i]\subseteq[0,1]^N\), with rational endpoints,
and set \(d_i=\ell_i+(u_i-\ell_i)t_i\), \(t_i\in[0,1]\). Substituting this
affine map into a polynomial gives \(Q(t)\). For coordinate degrees
\(m_i\), define the tensor-product Bernstein basis

\[
B_{\alpha,m}(t)=
\prod_{i=1}^N
\binom{m_i}{\alpha_i}t_i^{\alpha_i}(1-t_i)^{m_i-\alpha_i},
\qquad 0\leq\alpha_i\leq m_i.
\]

In one dimension the power-to-Bernstein identity is

\[
t^k=\sum_{\alpha=k}^{m}
\frac{\binom{\alpha}{k}}{\binom{m}{k}}
\binom{m}{\alpha}t^\alpha(1-t)^{m-\alpha}.
\]

It follows by factoring out \(t^k\) and applying the binomial theorem to
\((t+(1-t))^{m-k}=1\). Applying this identity in every coordinate to
\(Q(t)=\sum_{k\leq m}q_k t^k\) gives

\[
Q(t)=\sum_{\alpha\leq m}b_\alpha B_{\alpha,m}(t),
\qquad
b_\alpha=
\sum_{k\leq\alpha}q_k
\prod_{i=1}^N
\frac{\binom{\alpha_i}{k_i}}{\binom{m_i}{k_i}}.
\]

Every univariate Bernstein basis factor is nonnegative on \([0,1]\), and
\(\sum_{\alpha_i=0}^{m_i}\binom{m_i}{\alpha_i}
t_i^{\alpha_i}(1-t_i)^{m_i-\alpha_i}=1\). Their tensor products are therefore
nonnegative and sum to one. Thus \(Q(t)\) is a convex combination of the
coefficients \(b_\alpha\), proving

\[
\min_\alpha b_\alpha\leq Q(t)\leq\max_\alpha b_\alpha
\quad\text{for every }t\in[0,1]^N.
\]

The risk representation in this repository is deliberately multilinear:
each subset bitmask identifies a monomial in which a coordinate occurs zero
or one times. It cannot represent higher-degree powers in a coordinate.
For this degree-one-per-coordinate case, the tensor Bernstein coefficients
are exactly box-corner values:

\[
Q(t)=\sum_{T\subseteq[N]}b_T
\prod_{i\in T}t_i\prod_{i\notin T}(1-t_i),
\qquad b_T=Q(\mathbf 1_T).
\]

In addition to the convex-hull argument, the min and max of a multilinear
function on a box are attained at corners: holding all but one coordinate
fixed makes the function affine in that coordinate, so an endpoint can be
chosen without decreasing a maximum or increasing a minimum; repeat over all
coordinates. The corner values are therefore exact full-box extrema. They
also bound the objective on any subset of the box, including
\(B\cap\mathcal D\).

The implemented primitive operates only on deviation boxes contained in
\([0,1]^N\), matching the uncertainty-set domain. Negative endpoints and
general higher-degree polynomials are intentionally unsupported, rather than
silently treated as multilinear inputs.

For a coefficient array \(a_S\) in power-monomial bitmask order, affine
substitution is performed one coordinate at a time. For each pair of masks
not containing/containing bit \(i\), update

\[
a_{S}\leftarrow a_{S}+\ell_i a_{S\cup\{i\}},\qquad
a_{S\cup\{i\}}\leftarrow(u_i-\ell_i)a_{S\cup\{i\}}.
\]

The resulting power coefficients \(q_S\) in \(t\) are converted to vertex
values by the subset zeta transform

\[
b_T=\sum_{S\subseteq T}q_S.
\]

Both transformations use \(O(N2^N)\) exact rational operations and
\(O(2^N)\) storage. No floating-point outward-rounding assumption is
needed. Inputs already normalized to Python floats by the uncertainty-set
type are interpreted as their exact binary rational values, consistently
with the fixed-tensor exact evaluator.

## Branch-and-bound design

The feasible domain \(\mathcal D\) is contained in the root box
\([0,1]^N\). Search partitions this rectangular superset rather than
explicitly partitioning the budget polytope. Each box
\(B=\prod_i[\ell_i,u_i]\) is infeasible exactly when
\(\sum_i\ell_i>\Gamma_U\), since that sum is the minimum possible coordinate
sum in the box. The strict comparison is important: equality is feasible.
Every other box may intersect \(\mathcal D\), and its full-box Bernstein
upper bound is also a valid upper bound on the intersection.

Subdividing coordinate \(j\) at \(m\), where \(\ell_j<m<u_j\), creates the
closed children \([\ell_j,m]\) and \([m,u_j]\), leaving all other intervals
unchanged. They are subsets of the parent and their union is the parent;
their shared boundary is harmless overlap. Repeated subdivision therefore
cannot omit a feasible point. The certificate stores only the binary tree,
not per-node box endpoints. The verifier derives the fixed root
\([0,1]^N\) and reconstructs every child box from its parent split.

At each feasible box, search evaluates its lower corner and a deterministic
budget-filled point as exact rational candidates. Both satisfy the box
bounds and global budget. The maximum value seen is a valid global lower
bound because it is the value at an explicitly feasible witness. Search
bisects a widest nonzero interval, with coordinate order as a stable
tie-breaker. This candidate heuristic affects speed only; it is not used as
an upper-bound argument.

For each terminal feasible box, search stores its exact Bernstein corner
maximum. An infeasible terminal box has no bound and can be dropped because
its infeasibility follows from the minimum-sum test. The global upper bound
is the maximum of the stored upper bounds over all feasible terminal boxes
(and the witness lower bound). Since the verifier reconstructs every
terminal box from a full binary partition of the root, this aggregation
covers all of \(\mathcal D\).

The verifier does not call the optimizer or its Bernstein conversion
routine. For every terminal feasible box it directly contracts the
multilinear power coefficients against that box's lower and upper endpoints
to obtain all corner values, then recomputes their maximum using exact
`Fraction` arithmetic. The identity of Bernstein coefficients with
multilinear corner values proves this is the same mathematical upper bound,
but the verifier uses a different calculation from the search. It also
checks the witness, partition splits, infeasibility decisions, counters,
aggregate bounds, and status. This is implementation-level independent
cross-checking, not formal verification of Python or the `Fraction`
implementation.

For an absolute tolerance \(\epsilon>0\), report epsilon-optimal completion
only when the feasible incumbent \(L\) and global certified upper bound
\(U\) satisfy \(U-L\leq\epsilon\). This is not a proof that the exact
maximum equals \(L\). Rational subdivision, continuity on the compact
domain, and feasible lower corners give a convergent route to any positive
tolerance; worst-case work remains exponential and can be very large.
An exact-equality claim needs a separate proof or certificate.

The implementation reports `exact_optimum` only when the independently
verifiable bounds satisfy \(U=L\). A positive gap no larger than the requested
tolerance is reported as `epsilon_optimal`; a larger gap after reaching the
node limit is `resource_limit` and is not an epsilon-optimality claim.
`verify_robust_risk_certificate` checks the polynomial hash and coordinate
order, the witness, each partition split, infeasible leaves, every bounded
leaf's recomputed Bernstein upper bound, aggregate counters, and the final
gap. Its proof applies to the exact polynomial and budget encoded by the
verified input, not to the statistical calibration of that polynomial.
The certificate distinguishes infeasible boxes, boxes closed by the gap
test, and boxes left on the frontier by the node limit; it records explored
boxes, both pruning counts, resource-limited leaves, subdivisions, the
requested tolerance, coordinate order, arithmetic model, and polynomial
SHA-256 identity.

`bernstein_box_bounds` is also available as a standalone primitive. The
optimizer defaults to at most eight coordinates and 4096 partition nodes;
both limits are configurable. If the node limit prevents the gap target
from being met, the result remains a valid lower/upper bound but is not
epsilon-optimal. Both modules retain exponential worst-case complexity.
There is no configured maximum tree-depth limit; certificate construction is
iterative, and the benchmark reports the maximum observed depth.

## Small synthetic benchmark

Run the deterministic graph-level benchmark from the repository root with:

```powershell
$env:PYTHONPATH = 'src'; python scripts\benchmark_robust_optimizer.py
```

The script builds a chain with one edge in each transition and a parallel-edge
graph with all edges in one transition, constructs each exact polynomial, and
times only the optimizer. Both families use nominal probabilities zero,
upper probabilities one, and \(\Gamma_U=1\). There is no random sampling or
dataset access. The analytical optima are \(1/N^N\) for the chain, by
AM-GM, and \(1\) for the parallel-edge family. The harness asserts that every
reported certificate interval contains that independently known optimum and
verifies each certificate.

The harness reports graph/polynomial setup, root-bound calculation, optimizer
search, verifier, and total elapsed times separately. It also reports
coefficient sparsity, degree, initial root bound and incumbent, all leaf
counts, and maximum observed tree depth. It performs one timing run per
instance; the topologies are deterministic, so no random seed applies.
Algorithm version is `bernstein-bnb-v1`; limits are eight coordinates
(explicitly set to six for this suite) and 4096 explored nodes, with absolute
tolerance \(1/1000\).

One uninstrumented run on CPython 3.12.10 / Windows 11 produced these results:

| Family | N/H | Nonzero / degree | Exact \(R^*\) | Root U / initial L | Final L | Final U | Gap / epsilon | Nodes / leaves (I,G,R); splits/depth | Setup / root-bound s | Optimizer s | Verifier s | Total s | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Chain | 2/2 | 1/2 | 1/4 | 1/0 | 1/4 | 32897/131072 | 129/131072 / 1/1000 | 765 / 225,158,0; 382/20 | 0.000674/0.000125 | 0.064854 | 0.003651 | 0.069641 | epsilon_optimal |
| Parallel | 2/1 | 3/2 | 1 | 1/1 | 1 | 1 | 0 / 1/1000 | 1 / 0,1,0; 0/0 | 0.000225/0.000052 | 0.000174 | 0.000070 | 0.000565 | exact_optimum |
| Chain | 3/3 | 1/3 | 1/27 | 1/0 | 605/16384 | 1 | 15779/16384 / 1/1000 | 4095 / 982,1056,10; 2047/26 | 0.000255/0.000070 | 0.516268 | 0.043039 | 0.560944 | resource_limit |
| Parallel | 3/1 | 7/3 | 1 | 1/1 | 1 | 1 | 0 / 1/1000 | 1 / 0,1,0; 0/0 | 0.000278/0.000077 | 0.000252 | 0.000102 | 0.000764 | exact_optimum |
| Chain | 4/4 | 1/4 | 1/256 | 1/0 | 1/256 | 1 | 255/256 / 1/1000 | 4095 / 968,1071,9; 2047/25 | 0.000377/0.000127 | 0.818812 | 0.094014 | 0.914695 | resource_limit |
| Parallel | 4/1 | 15/4 | 1 | 1/1 | 1 | 1 | 0 / 1/1000 | 1 / 0,1,0; 0/0 | 0.000388/0.000126 | 0.000367 | 0.000165 | 0.001124 | exact_optimum |
| Chain | 5/5 | 1/5 | 1/3125 | 1/0 | 81/262144 | 1 | 262063/262144 / 1/1000 | 4095 / 1091,949,8; 2047/20 | 0.000706/0.000248 | 2.781932 | 0.972250 | 3.760326 | resource_limit |
| Parallel | 5/1 | 31/5 | 1 | 1/1 | 1 | 1 | 0 / 1/1000 | 1 / 0,1,0; 0/0 | 0.002129/0.001369 | 0.010933 | 0.003960 | 0.018863 | exact_optimum |
| Chain | 6/6 | 1/6 | 1/46656 | 1/0 | 0 | 1/1024 | 1/1024 / 1/1000 | 2085 / 671,372,0; 1042/17 | 0.005555/0.001500 | 5.468276 | 0.665511 | 6.145425 | epsilon_optimal |
| Parallel | 6/1 | 63/6 | 1 | 1/1 | 1 | 1 | 0 / 1/1000 | 1 / 0,1,0; 0/0 | 0.004327/0.001808 | 0.004532 | 0.002314 | 0.013678 | exact_optimum |

With the same node limit and absolute tolerance \(1/1000\), the chain cases at
3--5 coordinates did not meet the requested gap. Their root Bernstein upper
bound is 1 while the initial budget-filled witness is 0; the chain polynomial
has only one nonzero monomial, but its product structure is poorly bounded
near the interior optimum by the initial box and the incumbent heuristic.
The six-coordinate case meets the absolute tolerance with a zero lower bound
because \(1/1024<1/1000\); it is not a useful relative-accuracy guarantee.
Parallel-edge cases attain the known optimum at the initial feasible corner
and close at the root. This small suite demonstrates that sparsity alone does
not predict search effort. It is not evidence of general scalability.

Optional Python-allocation measurements are available with
`python scripts\benchmark_robust_optimizer.py --measure-memory`. This mode
uses `tracemalloc`, which materially changes run time, and is restricted to
two and three coordinates. In the corresponding run, peak traced allocations
for the chain/parallel cases were 288441/3517 bytes at two coordinates and
1062673/4218 bytes at three coordinates. The trace is active only around
optimizer execution; these values are Python-traced allocation peaks, not
process RSS, and no memory estimate is reported for larger cases. Timings are
single-run observations on one machine, not performance guarantees.

## Alternative global methods

| Method | Guarantee and rational data | Scaling and certificate |
|---|---|---|
| Bernstein branch-and-bound | Exact rational local upper bounds and feasible lower bounds; yields a certified epsilon-optimal result when the gap test passes. | Exponential worst-case region count. A subdivision tree, exact local bounds, feasible witnesses, and global gap can be independently checked. |
| Rational interval branch-and-bound | Exact interval arithmetic gives valid enclosures; rational coefficients and endpoints are supported. | Dependency overestimation can make bounds loose; subdivision is still exponential in difficult cases. A box tree and recomputed interval operations form the proof record. |
| CAD / real quantifier elimination | Can decide polynomial inequalities over rational inputs and, in principle, characterize an exact algebraic optimum. | Doubly exponential worst-case variable dependence and substantial practical overhead. The algebraic decomposition/elimination proof is the certificate; generally unsuitable beyond tiny dimensions. |
| Sum-of-squares / moment relaxations | A mathematically valid relaxation can give upper bounds under its stated positivity and compactness assumptions. | SDP solvers are usually floating point; a solver status is not a proof. A usable rational certificate needs independently verified polynomial identities and positive-semidefinite/positivity evidence. Hierarchy convergence does not imply practical finite convergence. |
| Vertex enumeration or a grid without bounds | Neither provides a general exact global guarantee here. | The chain counterexample defeats feasible-polytope vertex enumeration. A grid needs a separate certified interpolation/Lipschitz error bound and still scales exponentially. |

These alternatives do not justify substituting a heuristic or floating-point
solver result for a certified upper bound. The fixed-tensor exact evaluator
remains useful as an independent check at rational probability tensors; it is
not itself an optimizer or a box-bound certificate.

## Separation of errors and claims

Keep the following quantities separate in future APIs and reports:

1. Calibration uncertainty in \(\hat p,\bar p,\Gamma_U\).
2. Robust-optimization gap \(U-L\).
3. Monte Carlo sampling error for any sampled fixed-tensor estimate.
4. Numerical approximation or arithmetic error.

Exact polynomial coefficients and exact rational box bounds address
arithmetic for the represented input values. They do not validate the
calibration model, establish scalability, or imply an exact robust optimum.

## Independent Verification & Trust Boundary (Phase 3 Audit)

### Mathematical Assumptions, Definitions, and Lemmas

- **Definition (Multilinear Representation):** `RobustRiskPolynomial`
  represents $R(d)=\sum_{S\subseteq[N]}a_S\prod_{i\in S}d_i$ in exact
  `Fraction` arithmetic over $d\in[0,1]^N$, subject to $\sum_{i=1}^N d_i\le\Gamma_U$.
  Because every coordinate has degree at most $1$, `bernstein_box_bounds` is
  specialized to degree-one tensor-product Bernstein polynomials.
- **Lemma (Box Feasibility Equivalence):** For any axis-aligned box
  $B=\prod_{i=1}^N[\ell_i,u_i]\subseteq[0,1]^N$, $B\cap\mathcal D=\emptyset$
  if and only if $\sum_{i=1}^N \ell_i>\Gamma_U$.
  *Proof:* If $\sum_i\ell_i>\Gamma_U$, every $d\in B$ satisfies
  $\sum_i d_i\ge\sum_i\ell_i>\Gamma_U$, so $B\cap\mathcal D=\emptyset$.
  Conversely, if $\sum_i\ell_i\le\Gamma_U$, then $\ell\in B\cap\mathcal D$.
- **Proposition (Partition Coverage and Bound Aggregation):** Every
  subdivision bisects a coordinate $k$ with $\ell_k < s < u_k$ into
  $[\ell_k, s]$ and $[s, u_k]$, whose union is $[\ell_k, u_k]$. By induction
  from $[0,1]^N$, the union of all leaves equals $[0,1]^N$, and every
  feasible point $d\in\mathcal D$ lies in at least one non-infeasible leaf
  $B\in\mathcal L_{\text{feas}}$. Therefore:
  \[
  L_{\text{global}} = R(d_{\text{witness}})
  \le R^\star
  \le \max_{B\in\mathcal L_{\text{feas}}} U(B)
  = U_{\text{global}}.
  \]

### Independent Verifier Architecture and Trust Boundary

`verify_robust_risk_certificate` validates a certificate without rerunning
branch-and-bound:

1. Verifies `coordinate_order == polynomial.coordinates` and
   `polynomial_sha256 == robust_polynomial_sha256(polynomial)` (covering
   coordinates, probability/deviation coefficients, and $\Gamma_U$).
2. Reconstructs the box tree from $[0,1]^N$, checking every split index
   ($0\le k < N$), split value ($\ell_k < s < u_k$), infeasibility pruning
   ($\sum \ell_i > \Gamma_U$), and bounded-leaf feasibility ($\sum \ell_i\le\Gamma_U$).
3. Recomputes each bounded leaf's upper bound directly via
   `_multilinear_corner_values` (an independent corner-evaluation pass that
   does not import `bernstein_box_bounds`).
4. Verifies `witness_deviations` $\in[0,1]^N$, $\sum d_{\text{witness}}\le\Gamma_U$,
   and `polynomial.evaluate_deviations(witness) == lower_bound`.
5. Checks `max(feasible_leaf_upper_bounds) >= lower_bound`,
   `global_upper_bound == max(feasible_leaf_upper_bounds)`, node/subdivision/pruning
   counters, and termination-status consistency (including
   `resource_limited_boxes == 0` for `exact_optimum` and `epsilon_optimal`).

**Trust boundary:** The certificate proves that $L_{\text{global}} \le R^\star \le U_{\text{global}}$
holds for the exact `RobustRiskPolynomial` and $\Gamma_U$ encoded by `polynomial_sha256`.
Trusted components are Python's `fractions.Fraction`, `hashlib.sha256`,
`RobustRiskPolynomial.evaluate_deviations`, and `verify_robust_risk_certificate`.
The certificate does **not** prove statistical calibration of $\hat p, \bar p, \Gamma_U$,
nor is the entire RBCO codebase formally verified.

### Scalability Diagnosis and Open Research Problems

- **Empirical observation (DFS bottleneck):** `maximize_robust_risk` uses
  LIFO depth-first search (`stack.pop()`). On `chain` instances with
  $N\in\{3,4,5\}$ and `max_nodes=4096`, DFS spends its node budget subdividing
  one subtree while leaving unvisited right-hand boxes at `upper_bound = 1`,
  resulting in `resource_limit` with `gap` near $1$.
- **Open research problems:**
  1. Best-first (priority-queue) node selection by upper bound to tighten
     $U_{\text{global}}$ more rapidly on coupled chain topologies.
  2. Stronger feasible incumbent heuristics (e.g., coordinate-exchange or
     continuous gradient-ascent warm starts) isolated from the exact
     certificate path.
  3. Exploiting polynomial sparsity or graph-structural decomposition for
     larger $N$.
