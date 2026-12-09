"""A local, dependency-free command centre over stored experiment runs.

The router is a pure function of method and path; the HTTP server is a thin
stdlib wrapper. Nothing binds to anything except loopback.
"""

from rbco.command_center.scenarios import (
    available_families,
    diagnostics_payload,
    scenario_payload,
)
from rbco.command_center.api import (
    API_PREFIX,
    ApiError,
    RunStore,
    compare_runs,
    fixtures_query,
    handle,
    run_summary,
    serve,
)

__all__ = [
    "API_PREFIX",
    "ApiError",
    "RunStore",
    "compare_runs",
    "fixtures_query",
    "handle",
    "run_summary",
    "serve",
    "available_families",
    "diagnostics_payload",
    "scenario_payload",
]
