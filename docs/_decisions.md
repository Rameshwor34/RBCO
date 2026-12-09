# Decision log

One line per recorded decision: decision, alternatives, reason.

- 2026-12-09 — Commit subjects stay in the repository's conventional-commit form (`type: imperative summary`). Alternative: `RBCO-NNN: summary`. Reason: all 31 published milestones and the ledger rows use the conventional form, and the ledger is the source of truth for the mapping between an RBCO id and its commit.
- 2026-12-09 — Ledger rows are written in one `docs:` commit at the end of each phase. Alternative: one ledger update per milestone commit. Reason: a commit cannot contain its own hash, so the row hash can only be recorded after the push; this is the convention used by Phases 01 through 11.
- 2026-12-09 — No dataset downloads, GPU work, or new dependencies were added in Phases 10 and 11. Alternative: none needed. Reason: this repository is a pure exact-arithmetic Python library with no datasets, no model weights, and no runtime dependencies; the storage budget is not used.
