# Original-source verification and remaining review checklist

## Source presence and provenance

The original PDF is present at
[`docs/reference/source/RBCO_Risk_Bounded_Capability_Reallocation_Project_Brief.pdf`](../reference/source/RBCO_Risk_Bounded_Capability_Reallocation_Project_Brief.pdf).
It is a two-page document. Both pages were rendered and visually inspected;
the manifest records its SHA-256 and the hashes of all eight diagrams.
[`SPECIFICATION_GAP_MAP.md`](../reference/SPECIFICATION_GAP_MAP.md) records
the PDF-to-code and diagram-to-code comparison.

## WP1 source review completed

`docs/research/WP1_PROOF_OBLIGATION_REVIEW.md` was replaced after a
page-rendered review of the actual two-page PDF. The review maps its source
references to PDF §§4–6 and records conditional proofs, source limits, and an
explicit fallback for the under-specified full allocation-hardness claim.
The expanded §§20–21 in the repository's propagation model are identified as
repository-authored formalization, not sections of the source PDF.

## Cached-extraction markers still active

The original PDF's presence does not validate pilot measurements made before
it was supplied. The remaining active cached-source disclaimer is:

| Location | Why the warning remains | Required action |
|---|---|---|
| `docs/development/STORAGE_PILOT_AUDIT.md` and its linked pilot artifacts | Measurements were created from cached extraction before the source PDF was supplied; the run also uses a pilot-only approximation. | Keep `cached-extraction-source` and `pilot-approximation` labels attached. Replace the claim only with a source-verified, approved serialized-chunk pilot. |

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
