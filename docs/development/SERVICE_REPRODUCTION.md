# Offline reproduction: service-v2

From a fresh checkout with CPython 3.11 (reference 3.11.2), run:

```sh
python -I -S scripts/reproduce_service.py
```

No installation, network, GPU, or pre-existing results directory needed.
The flags disable user paths and site packages; this subset is standard
library only. The wider package and test suite still require NumPy 2.x.
Use LF checkout for hashed inputs. The command fails closed on checksum,
frozen input, order, count, scientific replay or derived file mismatch.
It re-executes all methods and simulations, compares all non-profiling
fields, then regenerates summary, CSV, SVG and TeX in memory or a temporary
directory. The success line prints the scientific digest from the verified
manifest. An index stored alongside the data detects accidental change,
not adversarial replacement of the repository. Git history anchors the freeze.

For a *new measurement* use `python scripts/service_run.py --collect --out tmp/new-study --work tmp/new-cells`.
One writer only. Repeat the command after interruption with the same paths;
completed manifests cannot be overwritten. Use a fresh pair of directories
for an independent measurement. Compare scientific_sha256, not the gzipped
file or the profiled memory/timing fields. The manifest records the engine
commit and runner file digest separately; the collection script was added
after freezing the policy code. OS scheduling and allocation peaks vary.
The standard v3 CLI cannot parse this new schema. Use `python scripts/service_run.py`
to validate the archived scientific fields. Never pass this archive to a v3
Command Center or interpret controller replays as the service study.

For optional presentation exports, with playwright-core 1.49.1 on the Node
module path and CHROMIUM pointing to a Chromium 131 executable, run
`node scripts/render_service.cjs`. Four PNG and PDF files each go under the
ignored reports/assets/service output. Browser fonts and PDF metadata are
not canonical. TeX fragments are tabular environments; use a wide table.

**Observed clean-clone check:** at 02816a98160084d1a80d2511b042cc0e56c89b55,
`git clone --no-local` to a temporary directory followed by the isolated
command above verified 800 cells, 12,800 rows and all canonical derivatives.
Scientific SHA-256 `f1d1849aaf7cbb3ace3e2d58a412403065d33f792da03171e6f37cd73b47cb39`.
The clone remained clean. No independent hardware replication is implied.
