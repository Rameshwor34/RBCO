# Certified Robust-Risk Optimization Design

## Status and scope

The current implementation constructs an exact multilinear polynomial for
the horizon-wide protected-resource risk. This document selects and derives
the first certified optimization primitive: exact Bernstein bounds on an
axis-aligned box. It does not specify a completed optimizer or claim a
worst-case risk result.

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

A future deterministic branch-and-bound can begin with the unit box and
maintain a partition tree of rational boxes. A box can be discarded as
infeasible when \(\sum_i\ell_i>\Gamma_U\). Otherwise its lower corner
\(\ell\) is feasible and supplies an exact rational incumbent candidate;
its Bernstein upper bound is a certified bound on every feasible point in
the box. Bisecting a nonzero-width coordinate creates two children whose
union covers the parent. A verifier can reconstruct the tree, recheck every
split and infeasibility decision, recompute each leaf's Bernstein
coefficients, and independently evaluate the recorded feasible witness.

For an absolute tolerance \(\epsilon>0\), report epsilon-optimal completion
only when the feasible incumbent \(L\) and global certified upper bound
\(U\) satisfy \(U-L\leq\epsilon\). This is not a proof that the exact
maximum equals \(L\). Rational subdivision, continuity on the compact
domain, and feasible lower corners give a convergent route to any positive
tolerance; worst-case work remains exponential and can be very large.
An exact-equality claim needs a separate proof or certificate.

The bound primitive implemented alongside this design is deliberately
smaller than this optimizer: it returns the exact Bernstein coefficients
and their minimum and maximum for one box. It does not split boxes, find
incumbents, enforce a global gap, or produce a certificate.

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
