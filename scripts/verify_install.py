"""Verify that a built installation is complete and importable.

The development checkout can pass its tests while the *distributable*
package is broken: a missing subpackage, a module that only imports when the
repository root happens to be on `sys.path`, or a file excluded by package
discovery. This script installs the project into a throwaway directory with
`pip install --no-deps --target`, imports it from there in a fresh
interpreter, runs a small evaluation, and checks that `rbco` resolved to the
throwaway copy rather than to the checkout.

No network access is required: the build uses the already-installed
setuptools (`--no-build-isolation`) and installs no dependencies.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]

SMOKE = r"""
import json
import sys
from fractions import Fraction
from pathlib import Path

import rbco
import rbco.api
from rbco.api import (
    BudgetedProbabilityUncertaintySet,
    CapabilityAllocation,
    CapabilityAllocationSchedule,
    EdgeTimeCoordinate,
    GraphSequence,
    GraphSnapshot,
    NetworkNode,
    NodeType,
    PropagationEdge,
    build_robust_risk_polynomial,
    evaluate_fixed_tensor_risk_exact,
    maximize_robust_risk,
    verify_robust_risk_certificate,
)

target = Path(sys.argv[1]).resolve()
resolved = Path(rbco.__file__).resolve().parent
assert resolved.is_relative_to(target), f"imported {resolved}, expected {target}"

owner = NetworkNode("owner", NodeType.AGENT, True, frozenset({"invoke"}))
source = NetworkNode("source", NodeType.AGENT, True)
vault = NetworkNode("vault", NodeType.PROTECTED_RESOURCE, True)
graph = GraphSequence(
    (
        GraphSnapshot(
            0,
            (owner, source, vault),
            (PropagationEdge("e", "source", "vault", "invoke", "owner"),),
            {"e": 0.25},
        ),
        GraphSnapshot(1, (owner, source, vault), (), None),
    )
)
schedule = CapabilityAllocationSchedule(
    (CapabilityAllocation({("owner", "invoke")}),)
)
coordinate = EdgeTimeCoordinate("e", 0)
uncertainty = BudgetedProbabilityUncertaintySet(
    {coordinate: 0.25},
    {coordinate: 0.75},
    1.0,
)

fixed = evaluate_fixed_tensor_risk_exact(
    graph, schedule, ("vault",), {coordinate: Fraction(1, 4)}, ("source",)
)
polynomial = build_robust_risk_polynomial(
    graph, schedule, ("vault",), uncertainty, ("source",)
)
certificate = maximize_robust_risk(polynomial, Fraction(1, 1000))
verify_robust_risk_certificate(polynomial, certificate)

print(json.dumps({
    "version": rbco.__version__,
    "package": str(resolved),
    "fixed_risk": str(fixed),
    "lower_bound": str(certificate.lower_bound),
    "upper_bound": str(certificate.upper_bound),
    "status": certificate.status,
}))
"""


def main() -> int:
    target = Path(tempfile.mkdtemp(prefix="rbco-install-"))
    try:
        install = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--quiet",
                "--no-deps",
                "--no-build-isolation",
                "--target",
                str(target),
                str(REPOSITORY),
            ],
            capture_output=True,
            text=True,
            cwd=str(REPOSITORY),
        )
        if install.returncode != 0:
            print("FAIL installation")
            print(install.stdout[-2000:])
            print(install.stderr[-2000:])
            return 1
        print(f"PASS installed into a throwaway directory: {target}")

        smoke = subprocess.run(
            [sys.executable, "-c", SMOKE, str(target)],
            capture_output=True,
            text=True,
            cwd=str(target),
            env={**os.environ, "PYTHONPATH": str(target)},
        )
        if smoke.returncode != 0:
            print("FAIL smoke evaluation")
            print(smoke.stdout[-2000:])
            print(smoke.stderr[-4000:])
            return 1
        print(f"PASS imported and evaluated from the installed copy: {smoke.stdout.strip()}")
        return 0
    finally:
        shutil.rmtree(target, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
