# Original-source verification and remaining review checklist

## Source presence and provenance

The original PDF is present at
[`docs/reference/source/RBCO_Risk_Bounded_Capability_Reallocation_Project_Brief.pdf`](../reference/source/RBCO_Risk_Bounded_Capability_Reallocation_Project_Brief.pdf).
It is a two-page document. Both pages were rendered and visually inspected;
the manifest records its SHA-256 and the hashes of all eight diagrams.
[`SPECIFICATION_GAP_MAP.md`](../reference/SPECIFICATION_GAP_MAP.md) records
the PDF-to-code and diagram-to-code comparison.

## Cached-extraction markers still active

This artifact was drafted from the cached extraction and has not yet
been reconciled with the supplied PDF. The original PDF's presence alone does
not clear these warnings.

| Location | Why the warning remains | Required action |
|---|---|---|
| `docs/research/WP1_PROOF_OBLIGATION_REVIEW.md` | Proof labels cite sections 16, 20.3–20.4, and 21.5 that do not exist in the supplied two-page brief. | After the user's xhigh switch, compare each proof obligation to PDF §§5–6 and determine whether it is in scope, partial, or not specified. Do not attempt a proof at High. |
| `docs/development/STORAGE_PILOT_AUDIT.md` | It preserves the pilot's source disclaimer because the measurement artifacts were created from cached extraction before the PDF was supplied. | Keep the warning attached to the pilot; replace only with a new source-verified, approved storage pilot. |

## Historical or ignored artifacts

These do not define current source status, but remain as immutable or
pilot-only provenance. They must not be used as confirmatory results.

| Location | Treatment |
|---|---|
| `tmp/storage-pilot-measured/manifest.json` and `tmp/storage-pilot-measured/results.csv` | Ignored pilot artifacts; retain the `pilot-approximation` and cached-source provenance until a confirmatory design is approved. |
| `tmp/storage-pilot/manifest.json` | Failed initial pilot configuration; preserve the failure reason and do not treat it as a run result. |
| `tmp/storage_pilot_run.py` | Pilot-only runner; retain its provenance labels. |
| Git commit `451d27e` (`chore: verify local Git index writes`) | Historical commit; do not rewrite. |

## Regeneration and audit

The generated status and backlog report the in-tree PDF hash and diagram
count. `scripts/project_status.py --refresh` reruns the full test suite and
regenerates those reports. `scripts/check_repository.py` validates the source
manifest and rejects stale generated reports. The manifest and source assets
are included in the source-state digest so a changed PDF or diagram invalidates
the recorded test snapshot.
