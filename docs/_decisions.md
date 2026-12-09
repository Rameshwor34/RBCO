# Decision log

One line per recorded decision: decision, alternatives, reason.

- 2026-12-09 — Commit subjects stay in the repository's conventional-commit form (`type: imperative summary`). Alternative: `RBCO-NNN: summary`. Reason: all 31 published milestones and the ledger rows use the conventional form, and the ledger is the source of truth for the mapping between an RBCO id and its commit.
- 2026-12-09 — Ledger rows are written in one `docs:` commit at the end of each phase. Alternative: one ledger update per milestone commit. Reason: a commit cannot contain its own hash, so the row hash can only be recorded after the push; this is the convention used by Phases 01 through 11.
- 2026-12-09 — No dataset downloads, GPU work, or new dependencies were added in Phases 10 and 11. Alternative: none needed. Reason: this repository is a pure exact-arithmetic Python library with no datasets, no model weights, and no runtime dependencies; the storage budget is not used.
- 2026-12-09 — The remaining milestones come from `docs/EXPANSION_BACKLOG.md`, ordered by dependency, instead of the exhausted Phase 13 to 30 candidate notes. Alternative: invent filler tests for modules that are already covered. Reason: the anti-padding rule forbids re-testing covered behaviour, and the backlog items each have a real acceptance test derived from the paper's planned evaluation section.
- 2026-12-09 — The vectorised Monte Carlo estimator (EB-05) is CPU numpy only. Alternative: install a CUDA `torch` build for the RTX 5060. Reason: `torch` is not installed, the CUDA wheel is roughly 2.5 GB against 14 GB free disk, and the contract forbids a dependency without a measured benefit; `numpy` is already installed and unused by `src/`.
