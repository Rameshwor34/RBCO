# Local container deployment

The checked-in container pins Python to `3.12.10`, NumPy to `2.5.5`, and the
build tool used during installation. The image runs as an unprivileged user,
with a read-only root filesystem and a named Docker volume for stored runs and
controller event logs. Compose publishes the UI on host loopback only
(`127.0.0.1:8765`). The health probe reads `/api/health`.

Build and start the Command Center:

```sh
docker compose up --build -d
docker compose ps
```

Open `http://127.0.0.1:8765`. The named volume starts empty. To create one
small synthetic controller trace for the stored-event dashboard, run:

```sh
docker compose exec rbco rbco control --family chain --seed 0 \
  --out /results/controller-demo
```

Then refresh the page and choose `controller-demo`. This produces one bounded
trajectory only; it does not launch the experiment matrix. The persistent
volume is named `rbco-results`. Back it up with Docker's volume tooling before
removal if its contents matter. Do not use `docker compose down -v` unless the
stored results are disposable.

The image process binds to `0.0.0.0` inside the container so Docker can route
requests to it. Compose maps the service to host loopback. If the image is run
outside this Compose file, review the network exposure before publishing its
port. The Python API remains read-only; run and control work use explicit CLI
commands.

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

**Docker gate remains open.** Both `docker compose version` and `docker compose build`
failed before execution: Docker CLI not found; no engine socket. With a working
Docker Compose v2 host, available registry access, browser dependencies and
port 8765 free, run `python scripts/check_deployment.py`. It builds under a
fresh project name, waits for health, runs both controllers and trace checks
inside the container, tests the UI and tears down only its disposable project
including its volume. Preserve output and image ID to close the gate. No image
was built, pushed or tested here. The base tag is version-pinned, not an
immutable digest. Container git metadata may be unavailable without .git.
