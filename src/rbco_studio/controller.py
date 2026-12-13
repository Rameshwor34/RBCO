"""Bridge checksummed v1 controller events to spatial replay, not Monte Carlo."""
from fractions import Fraction
from hashlib import sha256
import math
from pathlib import Path

from rbco.experiments.runner import problem_for_scenario, config_sha256, TASK_MODEL_VERSION
from rbco.reallocation import run_receding_horizon, write_event_log
from rbco.scenarios import build_scenario


def launch(root, cfg, revision):
    if not isinstance(cfg,dict) or set(cfg) != {'family','budget','seed'}:
        raise ValueError('Expected a family, budget and seed')
    family, budget, seed = cfg['family'], cfg['budget'], cfg['seed']
    if (family not in ('chain','mesh') or type(seed) is not int or not 0 <= seed <= 999999
            or type(budget) is not int or not 1 <= budget <= 100):
        raise ValueError('Use chain or mesh, a 1–100% budget and seed 0–999999')
    problem = problem_for_scenario(build_scenario(family,seed))
    result = run_receding_horizon(problem, risk_budget=Fraction(budget,100), seed=seed,
                                  max_nodes=128)
    config = dict(cfg, simulation_seed=seed, max_nodes=128)
    metadata = dict(config, source_commit=revision, task_model=TASK_MODEL_VERSION,
                    config_sha256=config_sha256(config), attacker='none')
    key = 'control-'+sha256(str(sorted(metadata.items())).encode()).hexdigest()[:20]
    path = Path(root)/key/'events.jsonl'
    if path.parent.is_symlink():
        raise ValueError('Invalid controller directory')
    if not path.exists():
        if len(list(Path(root).glob('control-*/events.jsonl'))) >= 50:
            raise ValueError('Controller archive full. Back up and move old control-* runs.')
        write_event_log(path,problem,result,metadata=metadata)
    return key


def spatial(log):
    header, events = log['header'],log['events']
    meta = header['run_metadata']
    nodes = []
    kinds = {'protected_resource':'vault','api':'gateway','memory':'database'}
    for snap in header['graph']:
        for item in snap['nodes']:
            if item['node_id'] not in [n['name'] for n in nodes]:
                kind = kinds.get(item['node_type'], item['node_type'])
                nodes.append(dict(name=item['node_id'], type=kind,
                                  initial=item['node_id'] in header['initial_compromised_node_ids']))
    ids = {n['name']: i for i,n in enumerate(nodes)}
    for i,n in enumerate(nodes):
        angle = math.pi+2*math.pi*i/len(nodes)
        if meta.get('family')=='chain':
            n.update(x=-.78+1.56*i/max(1,len(nodes)-1), y=.17*(-1)**i,z=-.44*(-1)**i)
        else:
            n.update(x=.72*math.cos(angle),y=-.28*math.sin(angle),z=.7*math.sin(angle))
    frames=[]
    for t,event in enumerate(events):
        links, grants, attempts, fired = [], [], [], []
        for edge in header['graph'][t]['edges']:
            if edge['kind'] != 'propagation':
                continue
            i = len(links)
            links.append([ids[edge['source_id']],ids[edge['target_id']],edge['probability']])
            if [edge['capability_owner_id'],edge['capability_id']] in event['grants']:
                grants.append(i)
                if edge['source_id'] in event['compromised_before']:
                    attempts.append(i)
                    if event['edge_outcomes'][edge['edge_id']]:
                        fired.append(i)
        # Preserve exact fractions as strings across the JS safe integer boundary.
        evidence = {k: str(Fraction(*v)) if v is not None else 'unavailable'
                    for k,v in event.items() if k in ('risk_lower_bound','risk_upper_bound',
                                                      'risk_budget','task_utility')}
        if t==0:
            frames.append(dict(step=0,edges=links,grants=grants,attempts=[],fired=[],
                               compromised=[ids[k] for k in event['compromised_before']]))
        frames.append(dict(step=t+1, edges=links, grants=grants, attempts=attempts, fired=fired,
                           compromised=[ids[k] for k in event['compromised_after']],
                           event={**event,**evidence}))
    return dict(controller=True, id=log['event_id'], revision=meta.get('source_commit','unavailable'),
                config=dict(name=log['event_id'],nodes=nodes,steps=len(events)),frames=frames,
                header_sha256=header['header_sha256'])
