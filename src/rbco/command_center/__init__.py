"""A local, dependency-free command centre over stored experiment runs.

The router is a pure function of method and path; the HTTP server is a thin
stdlib wrapper. Serving binds to loopback unless remote binding is explicitly
enabled by the caller.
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
