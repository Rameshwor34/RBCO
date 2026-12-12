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
docker compose exec rbco control --family chain --seed 0 \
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
