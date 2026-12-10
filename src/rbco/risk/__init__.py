"""Fixed-probability risk evaluation."""

from rbco.risk.estimator import (
    RiskEstimate,
    configuration_is_deterministic,
    estimate_risk,
    protected_event_occurred,
)
from rbco.risk.exact import (
    DEFAULT_MAX_EXACT_COORDINATES,
    evaluate_fixed_tensor_risk_exact,
)
from rbco.risk.protected_event import (
    iter_compromised_states,
    protected_event_occurs,
)
from rbco.risk.bernstein import (
    BernsteinBoxBounds,
    bernstein_box_bounds,
)
from rbco.risk.robust_certificate import (
    BernsteinPartitionNode,
    CertificateVerificationLimitError,
    RobustRiskOptimizationCertificate,
    certificate_from_dict,
    certificate_from_json,
    certificate_sha256,
    certificate_to_dict,
    certificate_to_json,
    robust_polynomial_sha256,
    verify_robust_risk_certificate,
)
from rbco.risk.attribution import (
    CoordinateContribution,
    WorstCaseDecomposition,
    attribute_worst_case,
)
from rbco.risk.robust_objective import (
    RobustRiskPolynomial,
    build_robust_risk_polynomial,
)
from rbco.risk.robust_optimizer import (
    DEFAULT_MAX_BNB_COORDINATES,
    DEFAULT_MAX_BNB_NODES,
    maximize_robust_risk,
)
from rbco.risk.walk_bound import (
    DEFAULT_WALK_LIMIT,
    Walk,
    WalkBound,
    walk_union_bound,
)

__all__ = [
    "RiskEstimate",
    "configuration_is_deterministic",
    "estimate_risk",
    "protected_event_occurred",
    "DEFAULT_MAX_EXACT_COORDINATES",
    "evaluate_fixed_tensor_risk_exact",
    "BernsteinBoxBounds",
    "bernstein_box_bounds",
    "RobustRiskPolynomial",
    "build_robust_risk_polynomial",
    "iter_compromised_states",
    "protected_event_occurs",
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
    "DEFAULT_MAX_BNB_COORDINATES",
    "DEFAULT_MAX_BNB_NODES",
    "maximize_robust_risk",
    "DEFAULT_WALK_LIMIT",
    "Walk",
    "WalkBound",
    "walk_union_bound",
]
