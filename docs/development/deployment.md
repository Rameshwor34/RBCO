# Local container deployment

The checked-in container pins Python to `3.12.10`, NumPy to `2.5.5`, and the
build tool used during installation. The image runs as an unprivileged user,
with a read-only root filesystem and a named Docker volume for stored runs and
controller event logs. Compose publishes the UI on host loopback only
(`127.0.0.1:8765`). The health probe reads `/api/health`.

## Run on Windows or Linux

Use the checkout containing `Start-Demo.ps1` (RBCO-172 or later). Start
Docker Desktop in Linux containers mode. In PowerShell, from the repository
folder, `./Start-Demo.ps1` builds, waits for health and opens your browser.
The script passes the Git revision for clean source inputs. If scripts are
blocked, or on Linux, use Compose v2 directly:

```sh
docker compose up --build --wait -d
docker compose ps
```

Open `http://localhost:8765/` on the **same computer**. The built-in demo
works with an empty volume. An expired cloud preview does not affect it.
If the UI is old, verify the checkout, rebuild and reload with Ctrl+F5.
For startup failures check `docker compose logs rbco` and port 8765.
Stop with `docker compose down` (preserves the volume).

1. Play the mesh or scrub the timeline. Drag to orbit, scroll to zoom,
   click a node for its adjacent links. C toggles orbit, F fullscreen.
   The canvas projects XYZ coordinates in perspective on the CPU; positions,
   glows and repeated pulses are visual encodings, not additional observations.
2. Network editor opens the draft in 2D. Drag nodes; click to edit roles or
   initial compromise. Add nodes and directed links, or select an existing
   link to change its probability. Keep 3–24 nodes, at least one agent and
   one foothold, one clean vault with an incoming link, and 1–64 links.
   Save draft keeps one copy in browser storage. Run simulation evaluates
   the draft; the monitor and event log refer to the prior run until then.
3. Experiments compares three fixed-grant heuristics on 1–10 paired seeds.
   Each POST returns a completed run, not a streaming trajectory. Stop between
   runs or export the batch. Budget-aware uses a separate 128-trial pilot;
   it and Minimum grants prune redundant incoming links in decreasing order
   of probability. They retain at least one per served destination. There is
   no task utility guarantee. The chart estimates cumulative vault compromise
   over 1,024 trials. Budget badges compare point estimates only. The info
   button shows uncertainty. These runs are **not** service-v2 or certificates.
4. Run history reopens the latest 100 distinct simulations under `/results/studio`
   (oldest evicted). Export important records. It also loads validated controller
   logs such as `chain` and `mesh`, and launches bounded chain/mesh controllers
   with the setup seed and budget (up to 50 `control-*` logs). Decision bounds
   apply to the indicated look-ahead only. Spatial JSON is a projection;
   keep `events.jsonl` for verification. `/classic` retains the A–H dashboard.

`not_observed` means no protected event occurred in that trajectory. A source
commit of `unavailable` means no Git revision was supplied at build time;
the image excludes `.git`. Rebuilding does not rewrite old provenance.

To create one
small synthetic controller trace for the stored-event dashboard, run:

```sh
docker compose exec rbco rbco control --family chain --seed 0 \
  --out /results/controller-demo
```

Then open Run history and choose `controller-demo`. This produces one bounded
trajectory only; it does not launch the experiment matrix. The persistent
volume is named `rbco-results`. Back it up with Docker's volume tooling before
removal if its contents matter. Do not use `docker compose down -v` unless the
stored results are disposable.

The image process binds to `0.0.0.0` inside the container so Docker can route
requests to it. Compose maps the service to host loopback. If the image is run
outside this Compose file, review the network exposure before publishing its
port. Only the classic API is read-only. The studio accepts bounded JSON
POSTs with a per-process token from `/studio/bootstrap`. This prevents simple
cross-origin form submissions but is **not authentication**. Use only with
trusted local users and a dedicated trusted results directory. Do not expose
this development server publicly. An editable Python install must be refreshed
after the entry point changes; `python -m rbco_studio serve` is equivalent
to the new `rbco serve`. `python -m rbco serve` remains the classic server.

The Chromium check now also exercises editing, running, comparing, history,
controller launch and 3D replay. Use a disposable results root for testing:
it writes simulations and controller events.

## Verified studio image — RBCO-172

[Run 49077723404](https://github.com/Rameshwor34/RBCO/actions/runs/49077723404)
passed on Ubuntu 24.04 at `4818a68e528e3dd2545de5fb157faf4ac74f0605`.
The [receipt](../../reports/verification/studio-docker.json) records the build,
two containers with the same image, isolation checks, persisted chain and mesh
hashes, and Chromium verification of both interfaces. The smoke test checked
controller revision stamping and exercised graph editing, simulation, paired
comparison, history, spatial controller replay, controller launch and A–H.
This was a local image in CI, not a registry publication or Windows test.

[CI artifact](https://github.com/Rameshwor34/RBCO/actions/runs/49077723404/artifacts/16661135973)
expires 2026-12-20 06:40 UTC subject to retention. The receipt uses check-run
150965483965 and API metadata, not an independent download of the archived PNGs.
The README shows a separate host capture. The older receipt below applies to
the previous classic deployment.

## Verified image — RBCO-169, evidence recorded in RBCO-170

[Hosted run 49073759264](https://github.com/Rameshwor34/RBCO/actions/runs/49073759264)
passed at d91412011ee1de62c6efc8523ecabd5885c97900 on Ubuntu 24.04
with Docker 28.0.4 and Compose 2.38.2. The running image ID was
`sha256:a730b9faaaca52e531d9db99ad4f725b24110ae033de1e215b3588dd408ab354`.
This is a local image ID, **not** a published registry digest.

Both container IDs, runtime inspection verdicts, versions and trace/PNG
hashes are in [the recorded receipt](../../reports/verification/docker.json),
extracted from check-run 150952992742 and the artifact metadata API.
The runner built the image, passed health and runtime checks twice, and
replayed chain and mesh across container recreation with unchanged hashes.
Chromium checked A–H, forward and rewind without recorded errors. The
workflow completed cleanup before issuing the success receipt.

[Download the CI evidence](https://github.com/Rameshwor34/RBCO/actions/runs/49073759264/artifacts/16658833279)
through 2026-12-20 05:53 UTC (subject to GitHub access and retention).
The workspace could read the receipt, not the redirected archive bytes;
no local archive checksum verification or screenshot inspection is claimed.
The PNGs below are older host-only screenshots. To regenerate evidence,
use the disposable verification command below. This was one Linux build,
not a Windows Docker Desktop test, security audit or reproducible-image proof.

## Verification record (RBCO-165)

**Host only, not image evidence.** At 02816a9 the installed CLI generated
chain seed 7 and mesh seed 9 controller logs. The host `rbco serve` health
route returned ok. Node 22.22.3, playwright-core 1.49.1, headless Chromium
131.0.6778.0: the browser check passed for all eight panels, both log choices,
all six steps and rewind. It checked nonempty canvases, backend projection
responses, rendered grant/evidence/churn/status/provenance and recorded no
console, HTTP or page errors. Screenshots of the final steps:
[chain](../../reports/verification/chain.png) and
[mesh](../../reports/verification/mesh.png). These show the legacy controller,
not the independent service benchmark. Not a test of all visual semantics,
accessibility, mobile layouts, or security.

To repeat locally with playwright-core resolvable by Node and CHROMIUM set
to the browser executable (or Playwright's default browser installed):

```sh
rbco control --family chain --seed 7 --out tmp/command/chain
rbco control --family mesh --seed 9 --out tmp/command/mesh
rbco serve --host 127.0.0.1 --port 8765 --results tmp/command
# In another terminal:
node scripts/check_browser.cjs
```

**Historical local limitation (RBCO-165).** Both `docker compose version` and `docker compose build`
failed before execution: Docker CLI not found; no engine socket. With a working
Docker Compose v2 host, available registry access, browser dependencies and
port 8765 free, run `python scripts/check_deployment.py`. It builds under a
fresh project name, waits for health, runs both controllers and trace checks
inside the container, tests the UI and tears down only its disposable project
including its volume. Preserve output and image ID to close the gate. No image
was built in that host-only check. The base tag is version-pinned, not an
immutable digest. Container git metadata may be unavailable without .git.

## RBCO-168 — container evidence protocol

The Docker verification workflow runs the smoke test on a hosted Ubuntu
runner on deployment-related pushes. No registry login, image publication,
or deployment is required. For a local run use the same command from a clean
checkout: `python scripts/check_deployment.py`. Requires Compose v2 with
`up --wait`, a running Linux engine, free loopback port 8765 and the Node
browser prerequisites above. Use a local Docker context with no Compose
overrides. The CLI creates an isolated project and removes its own local
image, containers, network and test volume on teardown.

A successful test records the running image ID and two distinct container
IDs, verifies pinned runtime versions and UID/GID, health, loopback port,
read-only filesystem, dropped capabilities, no-new-privileges and a writable
results volume. It generates logs in the first container and requires the
same hashes after forced recreation. The second container runs both trace
checks and serves the browser test. The evidence directory printed at startup
contains Compose logs, trace summaries, screenshots and, only on complete
success including teardown, verified.json. The hosted job retains artifacts
for seven days. Download the artifact for the exact commit before expiry;
a failed job or screenshots alone are insufficient. Container `git_commit()`
may be unavailable; the outer record identifies the host checkout separately.

### RBCO-169: hosted evidence

Run 49073610103 failed its combined verification step. Artifact download
redirected to storage inaccessible from the workspace, so no cause is
inferred. The follow-up pins the same Chromium 131.0.6778.0 and Playwright
1.49.1 used in the host test instead of relying on the changing system Chrome.
No error filters are applied. Inspect the successful job’s **Deployment
receipt** notice for revision, image ID, isolation checks, trace and screenshot
hashes, and browser result. A receipt is printed only after a complete run.
