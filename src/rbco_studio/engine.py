"""Bounded synthetic M1 laboratory. Monte Carlo estimates, not certificates."""
import hashlib
import json
import math
import random
import re
from collections import Counter
from pathlib import Path
from uuid import uuid4

import numpy as np

from rbco.allocations.types import CapabilityAllocation
from rbco.graphs.types import GraphSnapshot, NetworkNode, NodeType, PropagationEdge
from rbco.propagation.engine import sample_attempt_outcomes, transition
from rbco.propagation.types import CompromiseState

TRIALS = 1024
POLICIES = ('Budget-aware', 'Open grants', 'Minimum grants')
KINDS = {'agent': NodeType.AGENT, 'database': NodeType.DATABASE, 'tool': NodeType.TOOL,
         'gateway': NodeType.API, 'vault': NodeType.PROTECTED_RESOURCE}


def validate(cfg):
    if not isinstance(cfg, dict) or set(cfg) != {'name','nodes','edges','seed','steps','budget','policy'}:
        raise ValueError('Invalid scenario fields')
    def label(s):
        return isinstance(s, str) and re.fullmatch(r'[\w .-]{1,32}', s) and s.strip()
    if not label(cfg['name']) or cfg['policy'] not in POLICIES:
        raise ValueError('Check the scenario name and policy')
    for k, lo, hi in [('seed',0,999999), ('steps',2,48), ('budget',1,100)]:
        if type(cfg[k]) is not int or not lo <= cfg[k] <= hi:
            raise ValueError(f'{k} must be an integer from {lo} to {hi}')
    nodes, edges = cfg['nodes'], cfg['edges']
    if not isinstance(nodes, list) or not 3 <= len(nodes) <= 24:
        raise ValueError('Use 3–24 nodes')
    if not isinstance(edges, list) or not 1 <= len(edges) <= 64:
        raise ValueError('Use 1–64 links')
    for n in nodes:
        if (not isinstance(n, dict) or set(n) != {'name','type','initial','x','y','z'}
                or not label(n['name']) or n['type'] not in tuple(KINDS) or type(n['initial']) is not bool
                or any(type(n[k]) not in (float,int) or not -2 <= n[k] <= 2 for k in 'xyz')):
            raise ValueError('Check node type, label (1–32 letters, digits, spaces, . - _) and position')
    if len({n['name'] for n in nodes}) != len(nodes):
        raise ValueError('Give each node a unique label')
    kinds = [n['type'] for n in nodes]
    if kinds.count('vault') != 1 or 'agent' not in kinds or not any(n['initial'] for n in nodes):
        raise ValueError('One vault, at least one agent and an initial compromise are required')
    if nodes[kinds.index('vault')]['initial']:
        raise ValueError('The vault must start clean')
    seen = set()
    for edge in edges:
        if not isinstance(edge, list) or len(edge)!=3:
            raise ValueError('Invalid link')
        a,b,p = edge
        if (any(type(i) is not int or not 0 <= i < len(nodes) for i in (a,b)) or a==b
                or (a,b) in seen or type(p) not in (float,int) or not 0 <= p <= 1):
            raise ValueError('Use distinct directed links with probabilities between 0 and 1')
        seen.add((a,b))
    if not any(b==kinds.index('vault') for _,b in seen):
        raise ValueError('Add an incoming link to the vault')


def estimate(cfg, draws, enabled):
    nodes = cfg['nodes']
    infected = np.tile(np.array([n['initial'] for n in nodes]), (draws.shape[1],1))
    target = next(i for i,n in enumerate(nodes) if n['type']=='vault')
    counts = [0]
    for step in draws:
        after = infected.copy()
        for i,(a,b,p) in enumerate(cfg['edges']):
            if i in enabled:
                after[:,b] |= infected[:,a] & (step[:,i] < p)
        infected = after
        counts.append(int(infected[:,target].sum()))
    return counts


def select_grants(cfg):
    """Return the granted link indices for a validated scenario."""
    links = cfg['edges']
    # Keep at least one grant per served target. Revoke highest-p links first.
    # Selection and evaluation use disjoint streams, shared across policies.
    planning, _ = np.random.SeedSequence(cfg['seed']).spawn(2)
    enabled = set(range(len(links)))
    incoming = Counter(b for _,b,_ in links)
    if cfg['policy'] != 'Open grants':
        pilot = np.random.default_rng(planning).random((cfg['steps'],128,len(links)))
        for i in sorted(enabled, key=lambda i: -links[i][2]):
            _,b,_ = links[i]
            if incoming[b] <= 1:
                continue
            if cfg['policy']=='Budget-aware' and estimate(cfg,pilot,enabled)[-1]/128 <= cfg['budget']/100:
                break
            enabled.remove(i)
            incoming[b] -= 1
    return enabled


def simulate(cfg, revision):
    validate(cfg)
    nodes, links = cfg['nodes'], cfg['edges']
    enabled = select_grants(cfg)
    _, evaluation = np.random.SeedSequence(cfg['seed']).spawn(2)
    draws = np.random.default_rng(evaluation).random((cfg['steps'],TRIALS,len(links)))
    counts = estimate(cfg, draws, enabled)
    # Each link is a distinct capability of its source agent (or the first
    # agent, for tools and resources without their own grant domain).
    owner = next(i for i,n in enumerate(nodes) if n['type']=='agent')
    edges = tuple(PropagationEdge(str(i),str(a),str(b),f'link-{i}',
                  str(a if nodes[a]['type']=='agent' else owner)) for i,(a,b,_) in enumerate(links))
    graph_nodes = tuple(NetworkNode(str(i), KINDS[n['type']], True,
                        frozenset(e.capability_id for e in edges if e.capability_owner_id==str(i)))
                        for i,n in enumerate(nodes))
    alloc = CapabilityAllocation({(edges[i].capability_owner_id,edges[i].capability_id) for i in enabled})
    snap = GraphSnapshot(0,graph_nodes,edges,{str(i):p for i,(_,_,p) in enumerate(links)})
    state = CompromiseState.initial(snap,[str(i) for i,n in enumerate(nodes) if n['initial']])
    frames = []
    rng = random.Random(cfg['seed'])
    for t, hits in enumerate(counts):
        attempts, fired = [], []
        if t:
            outcomes = sample_attempt_outcomes(snap,rng)
            attempts = [i for i in sorted(enabled) if state.is_compromised(edges[i].source_id)]
            fired = [i for i in attempts if outcomes[str(i)]]
            state = transition(snap,alloc,state,outcomes)
        frames.append(dict(step=t, hits=hits, compromised=sorted(map(int,state.compromised_node_ids)),
                           attempts=attempts, fired=fired))
    return dict(schema='rbco-studio-v1', evidence='simulation_estimate', revision=revision,
                config=cfg, frames=frames, grants=sorted(enabled), trials=TRIALS,
                half_width=math.sqrt(math.log(40)/(2*TRIALS)), numpy=np.__version__)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


class Archive:
    def __init__(self, root):
        self.root = Path(root)/'studio'
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, record):
        data = encode(record)
        key = hashlib.sha256(data).hexdigest()
        path = self.root/(key+'.json')
        tmp = self.root/(uuid4().hex+'.tmp')
        tmp.write_bytes(data)
        tmp.replace(path)
        for stale in self.paths()[100:]:
            stale.unlink(missing_ok=True)
        return dict(record, id=key)

    def paths(self):
        return sorted((p for p in self.root.glob('*.json') if re.fullmatch('[a-f0-9]{64}',p.stem)),
                      key=lambda p:p.stat().st_mtime_ns, reverse=True)

    def read(self, key):
        if not re.fullmatch('[a-f0-9]{64}',key):
            raise ValueError('Invalid run ID')
        data = (self.root/(key+'.json')).read_bytes()
        if hashlib.sha256(data).hexdigest()!=key:
            raise ValueError('Run integrity check failed')
        return dict(json.loads(data), id=key)
