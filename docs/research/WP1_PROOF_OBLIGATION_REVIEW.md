# WP1 proof obligations — unresolved

**Status: NOT REVIEWED AGAINST THE ORIGINAL PDF. No proof or formal guarantee is claimed here.**

The former working draft was based on cached extraction text and cited section
numbers absent from the supplied two-page PDF. Its derivations and closure
labels have been removed from the active review so they do not pre-judge the
source-verified assessment.

The following items remain open and require the user's requested xhigh review
against the original brief before any implementation depends on them:

| Obligation | Current status | Source review required |
|---|---|---|
| Coordinatewise dominance of `p^hi` over the admissible uncertainty set | UNRESOLVED | Confirm the uncertainty-set definition and what endpoint dominance does or does not establish under PDF §5. |
| Monotonicity of finite-horizon risk `R_H` in edge-time probabilities `p_ij` | UNRESOLVED | Confirm the propagation assumptions in PDF §§3–5 and determine whether the worst-case oracle is exact or only a bound/heuristic. |
| NP-hardness reduction for the allocation problem | UNRESOLVED | PDF §6 does not fully specify the outer objective/constraints; identify any claim supportable by the stated problem and document a fallback if not. |

WP3 implementation, including changes to the exact-search coordinate limit,
remains behind these review obligations. No proof has been attempted in this
replacement note.
