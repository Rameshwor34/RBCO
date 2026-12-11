# WP1 source-verified proof-obligation review

**Review status:** XHIGH review complete against the supplied original PDF.
This note separates conditional mathematical results from claims the brief
does not define well enough to prove. It does not claim that the PDF's
concept-stage methods have been validated on real agent networks.

## Source and scope

The reviewed source is the two-page
[`RBCO_Risk_Bounded_Capability_Reallocation_Project_Brief.pdf`](../reference/source/RBCO_Risk_Bounded_Capability_Reallocation_Project_Brief.pdf),
SHA-256 `656c062904f2e46129dd1150a3b8bb23adaaf37a9a8e67a0a8e18fc2cd0970fe`.
Both pages were rendered with Poppler and visually inspected. PDF section
references below mean the numbered headings on those two pages. The expanded
sections 20–21 in `propagation_model_specification.md` are repository-authored
formalization; they are not sections present in the PDF.

Relevant source text:

- PDF §4 states M1 as persistent compromise with conditionally independent
  propagation attempts from several compromised neighbours, and defines a
  box-plus-budget uncertainty set around fitted probabilities.
- PDF §5 says the union bound over time-expanded walks is valid under M1 if
  `p^hi` dominates the uncertainty set. It separately says the worst-case
  oracle is exact only if risk monotonicity is proven.
- PDF §6 calls allocation NP-hardness “expected” and explicitly leaves the
  reduction to be shown. The brief gives a high-level objective but does not
  define the feasible-set encoding, utility, churn cost, or decision version.

## 1. Upper-envelope dominance and the walk bound

**Status: CLOSED for coordinatewise dominance; the walk-bound result is
conditional on fixed footholds and the independent M1 transition kernel.**

The §4 set includes the box constraints

`p^lo_i <= p_i <= p^hi_i` for every edge-time coordinate `i`.

Therefore, for every `p` in the set, `p <= p^hi` coordinatewise. This is a
direct consequence of set membership, not a statistical claim. The vector
`p^hi` need not itself satisfy the coupled budget constraint and need not be
an admissible tensor. It is an upper envelope, not automatically the
worst-case feasible point or the exact robust risk.

For a fixed graph sequence, deterministic allocation schedule, initial
compromise set, and protected set, let `W` contain all granted causal
time-expanded walks from an initial foothold to a protected node. A walk uses
strictly increasing transition times because the model is synchronous. If a
protected node is first compromised at time `t`, the successful attempt that
reached it has a compromised predecessor; tracing that predecessor backward
through the first time it was compromised yields one such walk. Thus the
protected-event indicator is bounded by the union of the walk-success
events.

Under the per-edge-time conditional Bernoulli attempt model, each walk's
success probability is the product of its edge-time probabilities. The
coordinatewise box constraint gives

`Pr_p(w succeeds) = product(i in w, p_i) <= product(i in w, p^hi_i)`.

The union bound then gives

`R_H(x,p) <= min(1, sum(w in W, product(i in w, p^hi_i)) )`

for every admissible `p`; taking the supremum over the uncertainty set
preserves the inequality. Overlap between walks can make this bound loose.
The derivation does not need independence between different walks, but it
does use the model's independent edge-time transition attempts to factor the
probability along each walk.

The implemented `walk_union_bound` uses the upper probabilities and refuses
to return a truncated walk sum. Its inputs fix `S_0`; it does not integrate
over a foothold distribution or maximize over an attacker-selected `S_0`.
Accordingly, the proof closes the bound for a fixed initial set. A risk claim
that also covers PDF §4's random or adversarial foothold strategy must add
the corresponding expectation or supremum over initial sets. This is a
separate model layer, not implied by `p^hi` dominance.

The proof is a human-checkable argument for the stated model, not a
machine-checked theorem and not validation of M1 against real systems.

## 2. Monotonicity of finite-horizon risk

**Status: CLOSED for a fixed M1 model instance, allocation schedule, and
initial state. This does not, by itself, close exactness of a particular
worst-case search procedure.**

Fix the graph sequence, schedule, initial state, and protected set. Take two
valid probability tensors `p` and `q` with `p_i <= q_i` for every edge-time
coordinate. Couple their M1 runs using the same independent
`Uniform(0,1)` variable `U_i` for each attempt coordinate; the attempt fires
under a tensor when `U_i < p_i` or `U_i < q_i`, respectively. Every attempt
that fires under `p` then also fires under `q`.

Induct on transition time. Initially the compromised sets are equal. If the
set under `p` is contained in the set under `q` at time `t`, every granted
attempt from a node compromised under `p` that succeeds under `p` also has a
source compromised under `q` and succeeds under `q`. Both processes retain
all previously compromised nodes. The containment therefore holds at
`t+1`. It follows at every time through `H` that the protected-event under
`p` is contained in the protected-event under `q`, and hence

`R_H(x,p) <= R_H(x,q)`.

This argument depends on fixed schedules and the M1 per-edge-time
conditional-attempt semantics. It does not cover correlated or state-adaptive
probability selection, recovery, or an allocation policy that changes in
response to the coupled trajectories.

Monotonicity alone does **not** make the PDF's budgeted worst-case oracle
exact. The uncertainty set couples coordinates through a global budget, so
its box upper corner may be infeasible; a monotone function can still have
an interior maximizer on that coupled domain. Exactness needs a global
optimization procedure with a valid optimality certificate, or another
argument specific to the uncertainty set. The current fixed-schedule risk
search has separate rational lower/upper certificates and distinguishes
`exact_optimum`, `epsilon_optimal`, and `resource_limit`; those certificates
apply to the encoded risk polynomial and do not implement the PDF's outer
allocation oracle.

## 3. Allocation NP-hardness

**Status: PARTIAL. A natural static one-shot restriction is NP-hard by a
Set Cover reduction. NP-hardness of the full dynamic allocation problem
remains `UNRESOLVED-FALLBACK-DOCUMENTED` because the PDF does not fix its
formal input and feasible-set encoding.**

Here is the restricted decision problem and reduction. Start from Set Cover
with universe `U = {e_1, ..., e_n}`, sets `S_1, ..., S_m` whose union is `U`,
and limit `k`. Use a static grant bit `x_i` for each set capability `c_i`;
the same bit controls every occurrence of that capability across the
horizon. Create one initially compromised source. For each element `e`,
create a private directed path from the source to a protected resource
`r_e`. The path has one edge for every set `S_i` containing `e`; that edge
requires capability `c_i`. Put successive path edges in successive
transitions, give every propagation edge probability one, and use a
singleton uncertainty set. Different element paths share only the source.

The path to `r_e` succeeds exactly when all capabilities for sets
containing `e` are granted. With risk budget zero, a safe allocation must
revoke at least one such capability for every `e`. Thus the revoked set
`C = {i : x_i = 0}` is a set cover. Conversely, any set cover `C` gives a
safe allocation by revoking precisely those capabilities. Set `U(x)` to the
number of retained set capabilities and `lambda = 0`; ask whether a safe
allocation can retain at least `m-k` capabilities. This decision is yes
exactly when the Set Cover instance has a cover of size at most `k`. The
construction has size linear in the incidence-list representation and uses
horizon at most the largest element frequency. It proves NP-hardness of
this explicitly defined static subproblem.

The reduction assumes that repeated uses of one capability share a single
static decision variable and that such one-shot schedules are admitted by
the feasible-set definition. Those choices are consistent with the brief's
binary grants and B5 one-shot baseline, but the PDF does not formalize
`X_t`, temporal consistency, `U`, `C`, or a decision-problem encoding. It
therefore does not support promoting this restricted result to an
unqualified theorem about every intended dynamic formulation.

**Fallback for the full problem:** keep the general NP-hardness claim
unproven; report the restricted Set Cover result and the missing formal
definitions. Use finite-instance exact/certified search where its returned
certificate supports that label, and otherwise use an explicitly labeled
heuristic with measured runtime and no approximation or optimality claim.

## WP1 gate disposition

The source-level questions are now individually classified: upper-envelope
dominance is closed; M1 risk monotonicity is closed under the stated
fixed-input semantics; walk-bound validity is conditional on those semantics
and a fixed foothold; and only the static one-shot hardness result is closed,
with the full dynamic hardness claim carrying the fallback above. No
recursive-feasibility, real-agent fidelity, calibration, or outer optimizer
guarantee is established. WP3 implementation remains separately gated by the
project work order and user confirmation.
