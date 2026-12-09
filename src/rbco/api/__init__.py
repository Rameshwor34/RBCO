"""Curated public surface of RBCO.

The subpackages remain importable directly; this module is the single
stable entry point for the evaluation pipeline, in the order a caller
needs it:

1. describe the network and its horizon (``graphs``);
2. describe who may do what at each transition (``allocations``);
3. describe the edge-time uncertainty (``uncertainty``);
4. propagate and evaluate risk (``propagation``, ``risk``);
5. build the exact robust-risk polynomial and optimize it;
6. verify the certificate, the partition, the leaf bounds, and the
   reported result.

Importing ``rbco.api`` imports the whole pipeline; nothing here performs
work at import time.
"""

from rbco.allocations import (
    CapabilityAllocation,
    CapabilityAllocationSchedule,
)
from rbco.exact import exact_fraction, exact_probability
from rbco.graphs import (
    EdgeType,
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
    RelationshipEdge,
)
from rbco.propagation import (
    CompromiseState,
    sample_attempt_outcomes,
    simulate_horizon,
    transition,
)
from rbco.risk import (
    DEFAULT_MAX_BNB_COORDINATES,
    DEFAULT_MAX_BNB_NODES,
    DEFAULT_MAX_EXACT_COORDINATES,
    BernsteinBoxBounds,
    BernsteinPartitionNode,
    CertificateVerificationLimitError,
    RiskEstimate,
    RobustRiskOptimizationCertificate,
    RobustRiskPolynomial,
    bernstein_box_bounds,
    build_robust_risk_polynomial,
    certificate_from_dict,
    certificate_from_json,
    certificate_sha256,
    certificate_to_dict,
    certificate_to_json,
    estimate_risk,
    evaluate_fixed_tensor_risk_exact,
    maximize_robust_risk,
    protected_event_occurred,
    robust_polynomial_sha256,
    verify_robust_risk_certificate,
)
from rbco.risk.interval_bounds import LeafBoundCheckReport, check_leaf_bounds
from rbco.risk.partition_audit import (
    PartitionCoverageReport,
    audit_partition_coverage,
)
from rbco.risk.result_validation import (
    OptimizerResultValidation,
    independent_multilinear_value,
    validate_optimizer_result,
)
from rbco.uncertainty import (
    BudgetedProbabilityUncertaintySet,
    EdgeTimeCoordinate,
)
from rbco.uncertainty.budget import (
    box_budget_infeasible,
    budget_exceeded,
    deviation_budget_sum,
    require_deviation_budget,
)
from rbco.uncertainty.serialization import (
    SCHEMA_VERSION,
    canonical_sha256,
    from_canonical_dict,
    from_canonical_json,
    to_canonical_dict,
    to_canonical_json,
)

__all__ = [
    # Model
    "EdgeType",
    "GraphSequence",
    "GraphSnapshot",
    "NetworkNode",
    "NodeType",
    "PropagationEdge",
    "RelationshipEdge",
    "CapabilityAllocation",
    "CapabilityAllocationSchedule",
    # Propagation
    "CompromiseState",
    "sample_attempt_outcomes",
    "simulate_horizon",
    "transition",
    # Uncertainty
    "BudgetedProbabilityUncertaintySet",
    "EdgeTimeCoordinate",
    "SCHEMA_VERSION",
    "canonical_sha256",
    "from_canonical_dict",
    "from_canonical_json",
    "to_canonical_dict",
    "to_canonical_json",
    "box_budget_infeasible",
    "budget_exceeded",
    "deviation_budget_sum",
    "require_deviation_budget",
    # Exact arithmetic
    "exact_fraction",
    "exact_probability",
    # Risk
    "DEFAULT_MAX_EXACT_COORDINATES",
    "DEFAULT_MAX_BNB_COORDINATES",
    "DEFAULT_MAX_BNB_NODES",
    "RiskEstimate",
    "estimate_risk",
    "protected_event_occurred",
    "evaluate_fixed_tensor_risk_exact",
    "BernsteinBoxBounds",
    "bernstein_box_bounds",
    "RobustRiskPolynomial",
    "build_robust_risk_polynomial",
    # Optimization and verification
    "BernsteinPartitionNode",
    "CertificateVerificationLimitError",
    "RobustRiskOptimizationCertificate",
    "certificate_to_dict",
    "certificate_from_dict",
    "certificate_to_json",
    "certificate_from_json",
    "certificate_sha256",
    "robust_polynomial_sha256",
    "verify_robust_risk_certificate",
    "maximize_robust_risk",
    "LeafBoundCheckReport",
    "check_leaf_bounds",
    "PartitionCoverageReport",
    "audit_partition_coverage",
    "OptimizerResultValidation",
    "independent_multilinear_value",
    "validate_optimizer_result",
]
