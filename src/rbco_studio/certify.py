"""Exact worst-case certificates for studio scenarios, with four audits.

The studio Monte Carlo engine reports *estimates*. This module calls the
frozen research engine (``rbco.risk``) to *certify* the worst-case
probability that the vault is compromised within a look-ahead ``H``, over a
globally budgeted uncertainty set, for the grants chosen by the scenario's
allocation policy.

Exact relevance reduction
-------------------------
The research engine is exponential in the number of edge-time coordinates
(16 for the exact polynomial, 8 for branch and bound). A coordinate
``(link, t)`` is kept only when all of the following hold:

* the link is granted (an ungranted link never fires);
* its source can be compromised by the beginning of transition ``t``
  (forward reachability from the initial foothold over granted links);
* its target is not an initial foothold (it is already compromised); and
* its target can reach the vault in the remaining ``H - t - 1`` transitions.

The protected-event indicator does not depend on a dropped coordinate in
any attempt outcome, so its Möbius coefficients involving that coordinate
are zero and ``R(d)`` is unchanged as a function of the kept coordinates.
Because ``R`` is nondecreasing in every ``d_i`` and independent of the
dropped ones, budget spent on a dropped coordinate never increases ``R``;
the robust maximum over the reduced set therefore equals the maximum over
the full set. ``tests/test_studio_certify.py`` checks this identity
against the unreduced polynomial on instances inside the caps.

Nothing here substitutes a Monte Carlo estimate for a certificate. Above a
cap the response is a refusal that names the cap and the coordinate count.
"""
from __future__ import annotations

from fractions import Fraction
import time

from rbco.allocations.types import CapabilityAllocation, CapabilityAllocationSchedule
from rbco.graphs.types import GraphSequence, GraphSnapshot, NetworkNode, PropagationEdge
from rbco.risk import (
    DEFAULT_MAX_BNB_COORDINATES,
    DEFAULT_MAX_BNB_NODES,
    DEFAULT_MAX_EXACT_COORDINATES,
    CertificateVerificationLimitError,
    build_robust_risk_polynomial,
    certificate_sha256,
    maximize_robust_risk,
    robust_polynomial_sha256,
    verify_robust_risk_certificate,
)
from rbco.risk.interval_bounds import check_leaf_bounds
from rbco.risk.partition_audit import audit_partition_coverage
from rbco.risk.result_validation import validate_optimizer_result
from rbco.uncertainty.types import BudgetedProbabilityUncertaintySet, EdgeTimeCoordinate

from .calibration import lookup
from .engine import KINDS, select_grants, validate

MAX_HORIZON = 6
TOLERANCE = Fraction(1, 1000)
FIELDS = {'scenario', 'horizon', 'radius', 'gamma', 'calibration'}


def relevant_coordinates(cfg, grants, horizon):
    """Return sorted ``(link, t)`` pairs that can affect the vault event."""
    nodes, links = cfg['nodes'], cfg['edges']
    vault = next(i for i, n in enumerate(nodes) if n['type'] == 'vault')
    initial = {i for i, n in enumerate(nodes) if n['initial']}
    granted = [(i, links[i][0], links[i][1]) for i in sorted(grants)]
    # reach[t]: nodes that may be compromised at the start of transition t.
    reach = [set(initial)]
    for _ in range(horizon):
        reach.append(reach[-1] | {b for _, a, b in granted if a in reach[-1]})
    # back[k]: nodes from which the vault is reachable in at most k steps.
    back = [{vault}]
    for _ in range(horizon):
        back.append(back[-1] | {a for _, a, b in granted if b in back[-1]})
    return [(i, t) for t in range(horizon) for i, a, b in granted
            if a in reach[t] and b not in initial and b in back[horizon - t - 1]]


def build_problem(cfg, grants, horizon, radius, gamma, calibration=None, reduce=True):
    """Build the research-engine inputs for one studio scenario.

    ``reduce=False`` keeps every edge-time coordinate; it exists so tests
    can check the reduction against the unreduced model.
    """
    nodes, links = cfg['nodes'], cfg['edges']
    agent = next(i for i, n in enumerate(nodes) if n['type'] == 'agent')
    owner = [a if nodes[a]['type'] == 'agent' else agent for a, _, _ in links]
    if reduce:
        keep = relevant_coordinates(cfg, grants, horizon)
    else:
        keep = [(i, t) for t in range(horizon) for i in range(len(links))]
    caps = {}
    for i, _ in keep:
        caps.setdefault(owner[i], set()).add(f'link-{i}')
    graph_nodes = tuple(NetworkNode(str(i), KINDS[n['type']], True, frozenset(caps.get(i, ())))
                        for i, n in enumerate(nodes))
    pair = None if calibration is None else (calibration['p_hat'], calibration['p_upper'])
    snapshots, allocations, nominal, upper = [], [], {}, {}
    for t in range(horizon):
        edges, probs = [], {}
        for i, s in keep:
            if s != t:
                continue
            a, b, p = links[i]
            edge_id = f'e{i}'
            edges.append(PropagationEdge(edge_id, str(a), str(b), f'link-{i}', str(owner[i])))
            p_hat = float(p) if pair is None else pair[0]
            p_bar = min(1.0, p_hat * (1 + radius)) if pair is None else pair[1]
            probs[edge_id] = p_hat
            coordinate = EdgeTimeCoordinate(edge_id, t)
            nominal[coordinate] = p_hat
            upper[coordinate] = p_bar
        snapshots.append(GraphSnapshot(t, graph_nodes, tuple(edges), probs))
        allocations.append(CapabilityAllocation(
            {(str(owner[i]), f'link-{i}') for i, s in keep if s == t and i in grants}))
    snapshots.append(GraphSnapshot(horizon, graph_nodes, (), None))
    budget = min(Fraction(gamma), Fraction(len(nominal)))
    uncertainty = BudgetedProbabilityUncertaintySet(nominal, upper, float(budget))
    vault = str(next(i for i, n in enumerate(nodes) if n['type'] == 'vault'))
    initial = {str(i) for i, n in enumerate(nodes) if n['initial']}
    return (GraphSequence(tuple(snapshots)), CapabilityAllocationSchedule(tuple(allocations)),
            {vault}, uncertainty, initial, keep)


def _frac(value):
    value = Fraction(value)
    return {'exact': f'{value.numerator}/{value.denominator}', 'value': float(value)}


def _audit(name, check):
    try:
        ok, detail = check()
        return {'name': name, 'verdict': 'pass' if ok else 'fail', 'detail': detail}
    except CertificateVerificationLimitError as error:
        return {'name': name, 'verdict': 'limit', 'detail': str(error)}
    except (ValueError, TypeError) as error:
        return {'name': name, 'verdict': 'fail', 'detail': str(error)}


def check_request(body):
    if not isinstance(body, dict) or set(body) != FIELDS:
        raise ValueError('Expected scenario, horizon, radius, gamma and calibration')
    validate(body['scenario'])
    h, r, g = body['horizon'], body['radius'], body['gamma']
    if type(h) is not int or not 1 <= h <= MAX_HORIZON:
        raise ValueError(f'Look-ahead must be an integer from 1 to {MAX_HORIZON}')
    if type(r) not in (int, float) or not 0 <= r <= 4:
        raise ValueError('Uncertainty radius must be between 0 and 4')
    if type(g) not in (int, float) or not 0 <= g <= 16:
        raise ValueError('Budget Γ must be between 0 and 16')
    calibration = body['calibration']
    if calibration is not None and (type(calibration) is not str or len(calibration) > 64):
        raise ValueError('Calibration must be null or a dataset row id')


def certify(body):
    """Certify, or refuse with the cap that applies. Never estimates."""
    check_request(body)
    cfg, horizon = body['scenario'], body['horizon']
    calibration = None if body['calibration'] is None else lookup(body['calibration'])
    grants = select_grants(cfg)
    keep = relevant_coordinates(cfg, grants, horizon)
    full = len(cfg['edges']) * horizon
    base = dict(horizon=horizon, radius=body['radius'], gamma=body['gamma'],
                calibration=calibration, grants=sorted(grants),
                coordinates=len(keep), unreduced_coordinates=full,
                caps=dict(exact=DEFAULT_MAX_EXACT_COORDINATES, bnb=DEFAULT_MAX_BNB_COORDINATES,
                          nodes=DEFAULT_MAX_BNB_NODES),
                coordinate_labels=[dict(link=i, t=t, source=cfg['nodes'][cfg['edges'][i][0]]['name'],
                                        target=cfg['nodes'][cfg['edges'][i][1]]['name'])
                                   for i, t in keep])
    if len(keep) > DEFAULT_MAX_EXACT_COORDINATES:
        return dict(base, status='refused', evidence='none',
                    reason=(f'{len(keep)} relevant edge-time coordinates exceed the exact-evaluator '
                            f'cap of {DEFAULT_MAX_EXACT_COORDINATES}. Shorten the look-ahead or '
                            'reduce grants. No estimate is substituted.'))
    if not keep:
        return dict(base, status='epsilon_optimal', evidence='exact-certificate',
                    reason='No granted path reaches the vault within the look-ahead, so the '
                           'protected-event probability is exactly zero for every admissible d.',
                    lower=_frac(0), upper=_frac(0), gap=_frac(0), nominal=_frac(0),
                    tolerance=_frac(TOLERANCE), relative_gap=None,
                    witness=[], audits=[], partition=None, ms=0.0)
    started = time.perf_counter()
    sequence, schedule, protected, uncertainty, initial, _ = build_problem(
        cfg, grants, horizon, body['radius'], body['gamma'], calibration)
    polynomial = build_robust_risk_polynomial(sequence, schedule, protected, uncertainty, initial)
    certificate = maximize_robust_risk(polynomial, TOLERANCE)
    elapsed = (time.perf_counter() - started) * 1000
    nominal = polynomial.evaluate_deviations({c: Fraction(0) for c in polynomial.coordinates})

    def verify():
        verify_robust_risk_certificate(polynomial, certificate)
        return True, 'Certificate, partition bounds and witness verified for this polynomial'

    def coverage():
        report = audit_partition_coverage(certificate)
        return report.is_complete_partition, (f'{report.leaf_count} leaves tile the unit box; '
                                              f'depth {report.maximum_depth}')

    def leaves():
        report = check_leaf_bounds(polynomial, certificate)
        return report.is_sound, f'{report.checked_leaves} leaf bounds dominate their enclosures'

    def result():
        report = validate_optimizer_result(polynomial, certificate)
        return report.is_valid, '; '.join(report.problems) or 'Reported status follows from the gap'

    audits = [_audit('certificate', verify), _audit('partition', coverage),
              _audit('leaf bounds', leaves), _audit('result', result)]
    if certificate.termination_reason == 'max_coordinates':
        # Known frozen-source defect: the optimizer labels root-only bounds
        # above the branch-and-bound cap 'max_coordinates', while the
        # independent validator expects 'max_nodes'. Report, never mask.
        audits[3]['known_defect'] = ('rbco.risk.result_validation has no max_coordinates '
                                     'reason; see docs/research/STUDIO_EVIDENCE_CONTRACT.md')
    certified = (certificate.status in ('epsilon_optimal', 'exact_optimum')
                 and all(a['verdict'] == 'pass' for a in audits))
    order = {(c.edge_id, c.time_index): k for k, c in enumerate(certificate.coordinate_order)}
    witness = [dict(label, d=_frac(certificate.witness_deviations[order[(f"e{label['link']}", label['t'])]]))
               for label in base['coordinate_labels']]
    return dict(base, status=certificate.status, termination=certificate.termination_reason,
                evidence='exact-certificate' if certified else 'analytical-bound',
                lower=_frac(certificate.lower_bound), upper=_frac(certificate.upper_bound),
                gap=_frac(certificate.upper_bound - certificate.lower_bound), nominal=_frac(nominal),
                # The tolerance is absolute; at risks near it the relative gap is what matters.
                relative_gap=(None if certificate.upper_bound == 0 else
                              _frac((certificate.upper_bound - certificate.lower_bound) / certificate.upper_bound)),
                tolerance=_frac(TOLERANCE), witness=witness, audits=audits,
                partition=dict(explored=certificate.explored_boxes,
                               subdivisions=certificate.subdivisions,
                               pruned_infeasible=certificate.pruned_infeasible_boxes,
                               pruned_bound=certificate.pruned_by_bound_boxes,
                               resource_limited=certificate.resource_limited_boxes),
                polynomial_sha256=robust_polynomial_sha256(polynomial),
                certificate_sha256=certificate_sha256(certificate),
                ms=round(elapsed, 3))


def certificate_panel(body):
    """Return a certificate-only view: certify, or refuse with the cap named.

    ``/studio/certificate`` may return an analytical bound up to the exact
    cap. This endpoint is the certificate gate: it refuses a certificate
    above the branch-and-bound cap unless the result is an exact zero
    (epsilon-optimal) proof, and it never substitutes a Monte Carlo estimate.
    """
    result = certify(body)
    caps = result.get('caps') or {}
    bnb = caps.get('bnb', DEFAULT_MAX_BNB_COORDINATES)
    exact = caps.get('exact', DEFAULT_MAX_EXACT_COORDINATES)
    coords = result.get('coordinates', 0)
    if result.get('status') == 'refused':
        return dict(result, panel='refused', certificate=False)
    if coords > bnb and result.get('evidence') != 'exact-certificate':
        return dict(result, panel='bound-only', certificate=False, status='refused',
                    reason=(f'{coords} relevant edge-time coordinates exceed the branch-and-bound '
                            f'certificate cap of {bnb}. The exact evaluator can return a bound up to '
                            f'{exact}, but a bound is not a certificate. No Monte Carlo estimate '
                            'is substituted.'))
    audits = result.get('audits') or []
    if result.get('evidence') != 'exact-certificate' or any(a.get('verdict') != 'pass' for a in audits):
        return dict(result, panel='bound-only', certificate=False,
                    status='bound' if result.get('evidence') == 'analytical-bound' else 'refused',
                    reason=('The search did not produce a verified exact certificate inside the caps '
                            '(resource limit or a known frozen-source defect). The interval is a bound, '
                            'not a certificate, and no Monte Carlo estimate is substituted.'))
    return dict(result, panel='certificate', certificate=True, status='certificate', reason=None)
