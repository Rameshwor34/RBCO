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
)

__all__ = [
    "DEFAULT_MAX_SCHEDULES",
    "ReallocationProblem",
    "ReallocationResult",
    "ScheduleAssessment",
    "allocation_supersets",
    "result_summary",
    "solve_reallocation",
    "SCOPE",
    "ScheduleCertificate",
    "candidate_set_sha256",
    "certificate_digest",
    "issue_schedule_certificate",
    "verify_schedule_certificate",
]
