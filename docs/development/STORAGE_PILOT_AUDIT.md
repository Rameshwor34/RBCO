# P3 storage pilot audit — stop finding

**Pilot provenance:** `SPEC SOURCE: cached extraction, unverified against original PDF`

**Run class:** `pilot approximation, not a confirmatory-run configuration`

**Disposition:** P3 storage estimate is unresolved; do not use this pilot to size or generate the final corpus.

## Coordinate-limit evidence

The code sets `DEFAULT_MAX_BNB_COORDINATES = 8` in
`src/rbco/risk/robust_optimizer.py`. `solve_reallocation` accepts an explicit
`max_coordinates` override in `src/rbco/reallocation/search.py`; a separate
`DEFAULT_MAX_EXACT_COORDINATES = 16` guard is enforced by the fixed-tensor
path. `src/rbco/risk/exact.py` documents `2**N` assignment work and permits a
caller-configured coordinate limit.

This is code-level evidence that eight is the default operating/performance
limit, while sixteen is the separate fixed-tensor guard. It does not establish
correctness or completeness above eight; those configurations remain
unvalidated. The exact-search limit was not changed. The pilot manifest uses a
reduced Barabási–Albert case with seven coordinates and `gamma_u = 1/2`,
explicitly marked pilot-only. Watts–Strogatz was skipped at twelve
coordinates and its storage-only analogue is stochastic-block.

## Measured files

Each measured byte count below is the CSV header plus five method rows for one
small topology/seed/configuration. Watts–Strogatz is estimated from the
stochastic-block slice. The estimate is only for this pilot's summary CSV
format.

| Topology | Evidence | Result CSV bytes |
|---|---|---:|
| Layered | Measured, one pilot cell | 902 |
| Erdős–Rényi | Measured, one pilot cell | 922 |
| Barabási–Albert | Measured, reduced seven-coordinate pilot cell | 942 |
| Stochastic block | Measured, one pilot cell | 1,011 |
| Watts–Strogatz | Estimated from stochastic block for storage only | 1,011 |
| **Five-topology summary total** | **Four measured plus one estimated** | **4,788** |

The stored pilot directory contains only `results.csv` (3,552 bytes) and
`manifest.json` (1,082 bytes), 4,634 bytes combined. The five-topology total
above adds the estimated Watts–Strogatz slice; it is not an on-disk file.
Several pilot risk rows are zero, and these rows are not scientific results.

## 45 GB comparison and stop condition

The five-topology summary-only estimate is 4,788 bytes (`0.000004788` decimal
GB), versus the 45 GB planning envelope. It is more than 99.9999% below that
envelope, far outside the 40% deviation threshold. This is a stop finding, not
a valid estimate of the requested corpus: the pilot and current experiment
runner store result summaries and manifests, not scenario tensors, public
traces, replay streams, local models, or the planned Zarr/Parquet data. The
runner documentation explicitly says it writes no dataset or binary artifact.

No 40–50 GB corpus estimate can be supported from these bytes. P3 needs an
approved escalation and a representative serialized-chunk measurement before
large output is generated. This report does not authorize confirmatory runs,
WP3 changes, B4/B5 implementation, or the WP5 rebuild.
