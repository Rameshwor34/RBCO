# Certified Robust-Risk Optimization Design

## Status and scope

The current implementation constructs an exact multilinear polynomial for
the horizon-wide protected-resource risk. Exact Bernstein box bounds and a
small-instance branch-and-bound implementation are available. The optimizer
returns an exact-optimum, epsilon-optimality, or resource-limited certificate;
an exact optimum is claimed only when its lower and upper bounds coincide.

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
affine map into a multilinear polynomial gives a multilinear polynomial
\(Q(t)\). Its tensor-product degree-one Bernstein representation is

\[
Q(t)=\sum_{T\subseteq[N]}b_T
\prod_{i\in T}t_i\prod_{i\notin T}(1-t_i),
\qquad b_T=Q(\mathbf 1_T).
\]

Each Bernstein basis factor is nonnegative on the unit box, and the basis
factors sum to one. Thus \(Q(t)\) is a convex combination of the \(b_T\):

\[
\min_T b_T\leq R(d)\leq\max_T b_T\quad\text{for all }d\in B.
\]

The bounds are exact extrema over the full box because a multilinear
function attains a maximum and a minimum at box vertices. They also bound
the objective over any subset of the box, including \(B\cap\mathcal D\).
The box calculation does not itself test whether that intersection is
empty; for this budgeted domain, it is empty exactly when
\(\sum_i\ell_i>\Gamma_U\).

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

The deterministic branch-and-bound begins with the unit box and maintains a
partition tree of rational boxes. A box is discarded as infeasible when
\(\sum_i\ell_i>\Gamma_U\). Otherwise its lower corner \(\ell\) and a
deterministic budget-filled point are checked as feasible rational incumbent
candidates; its Bernstein upper bound is valid for every feasible point in
the box. The search bisects a widest nonzero coordinate, with stable
coordinate-order tie breaking. Each split creates two children whose union
covers the parent.

The certificate verifier reconstructs the tree from the unit box, checks
every split and infeasibility decision, recomputes each bounded leaf's
Bernstein coefficients, evaluates the recorded feasible witness, and
aggregates the leaf bounds. It does not rerun the branch-and-bound search.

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

One uninstrumented run on CPython 3.12.10 / Windows 11 produced:

| Family | Coordinates / transitions | Status | Explored boxes | Certified gap | Optimizer seconds |
|---|---:|---|---:|---:|---:|
| Chain | 2 / 2 | epsilon_optimal | 765 | 129/131072 | 0.049184 |
| Parallel | 2 / 1 | exact_optimum | 1 | 0 | 0.000118 |
| Chain | 3 / 3 | resource_limit | 4095 | 15779/16384 | 0.336247 |
| Parallel | 3 / 1 | exact_optimum | 1 | 0 | 0.000177 |
| Chain | 4 / 4 | resource_limit | 4095 | 255/256 | 0.543005 |
| Parallel | 4 / 1 | exact_optimum | 1 | 0 | 0.000248 |
| Chain | 5 / 5 | resource_limit | 4095 | 262063/262144 | 0.857475 |
| Parallel | 5 / 1 | exact_optimum | 1 | 0 | 0.000388 |
| Chain | 6 / 6 | epsilon_optimal | 2085 | 1/1024 | 1.473605 |
| Parallel | 6 / 1 | exact_optimum | 1 | 0 | 0.004145 |

With the same node limit and absolute tolerance \(1/1000\), the chain cases at
3--5 coordinates did not meet the requested gap. The six-coordinate case
met the absolute tolerance despite a zero lower bound; its result should not
be read as a useful relative-accuracy guarantee. Parallel-edge cases attain
their known optimum at a feasible corner and close at the root.

Optional Python-allocation measurements are available with
`python scripts\benchmark_robust_optimizer.py --measure-memory`. This mode
uses `tracemalloc`, which materially changes run time, and is restricted to
two and three coordinates. In the corresponding run, peak traced allocations
for the chain/parallel cases were 289312/3517 bytes at two coordinates and
1062225/4218 bytes at three coordinates. These are Python-traced allocation
peaks, not process RSS, and no memory estimate is reported for larger cases.
Timings are single-run observations on one machine, not performance
guarantees. The experiments demonstrate that problem structure can dominate
search effort; they do not establish scalability.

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
