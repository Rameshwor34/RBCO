"""Certified capability-schedule search over an explicit candidate set.

The inner risk stack answers "how bad can one schedule be?". This package
answers the outer question the paper's title asks: over the schedules the
caller offers, which one has the smallest certified worst case, and is that
choice proven?
"""

from rbco.reallocation.certificate import (
    SCOPE,
    ScheduleCertificate,
    candidate_set_sha256,
    certificate_digest,
    issue_schedule_certificate,
    verify_schedule_certificate,
)
from rbco.reallocation.search import (
    DEFAULT_MAX_SCHEDULES,
    ReallocationProblem,
    ReallocationResult,
    ScheduleAssessment,
    allocation_supersets,
    result_summary,
    solve_reallocation,
    schedule_reconfiguration_cost,
    schedule_task_utility,
)
from rbco.reallocation.controller import (
    RecedingHorizonResult,
    RecedingHorizonStep,
    run_receding_horizon,
)
from rbco.reallocation.events import (
    EVENT_LOG_NAME,
    EVENT_LOG_SCHEMA,
    ReallocationEventLog,
    read_event_log,
    write_event_log,
)

__all__ = [
    "DEFAULT_MAX_SCHEDULES",
    "ReallocationProblem",
    "ReallocationResult",
    "ScheduleAssessment",
    "allocation_supersets",
    "result_summary",
    "solve_reallocation",
    "schedule_reconfiguration_cost",
    "schedule_task_utility",
    "RecedingHorizonResult",
    "RecedingHorizonStep",
    "run_receding_horizon",
    "EVENT_LOG_SCHEMA",
    "EVENT_LOG_NAME",
    "ReallocationEventLog",
    "read_event_log",
    "write_event_log",
    "SCOPE",
    "ScheduleCertificate",
    "candidate_set_sha256",
    "certificate_digest",
    "issue_schedule_certificate",
    "verify_schedule_certificate",
]
