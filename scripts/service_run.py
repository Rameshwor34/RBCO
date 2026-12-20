"""Materialize or replay the frozen synthetic study. Raw checkpoints stay local."""
import argparse
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from rbco.experiments.service_study import METHODS, run_cell

FREEZE = 'af9f106c6126416559b3cf37144e7218b8036153'
EXPOSURE_FREEZE = 'exposure-r1-1'
PLAN = ROOT/'configs/confirmatory_plan.json'
OUT = ROOT/'reports/service'
EXPOSURE_PLAN = ROOT/'configs/exposure_plan.json'
EXPOSURE_OUT = ROOT/'reports/service-exposure'
ARCHIVE = 'cells.jsonl.gz'
FROZEN_INPUT_DIGEST = '59c1d98d14c743f7d5a218e643b17079da8e8ece76e595c32a2b59d750528fa1'


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()+b'\n'


def digest(data):
    return sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def inputs(expected_digest: str | None = None, plan: Path = PLAN):
    plan_path = Path(plan).resolve()
    plan_doc = json.loads(plan_path.read_bytes())
    protocol = plan_doc['protocol']
    files = [plan_path, ROOT/protocol, *sorted((ROOT/'src/rbco').rglob('*.py'))]
    hashes = {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in files}
    if expected_digest is not None and digest(encode(hashes)) != expected_digest:
        raise ValueError('Frozen input digest mismatch')
    keys = [(f, n, a, s) for f, sizes in plan_doc['sizes'].items() for n, a, s in
            product(sizes, plan_doc['footholds'], range(plan_doc['first_seed'], plan_doc['first_seed']+plan_doc['seed_count']))]
    return hashes, keys


def compute(key, measure):
    try:
        return run_cell(*key, measure=measure)
    except (ValueError, MemoryError) as error:
        if isinstance(error, ValueError) and 'exceeds the exact-evaluator limit' not in str(error):
            raise
        return {'key': key, 'error': str(error), 'rows': [
            {'method': m, 'status': 'resource_limit'} for m in METHODS]}


def scientific(cell):
    return {**cell, 'rows': [{k: v for k, v in row.items() if k not in ('ns', 'peak')}
                             for row in cell['rows']]}


def atomic(path, data):
    tmp = path.with_suffix(path.suffix+'.tmp')
    tmp.write_bytes(data)
    tmp.replace(path)


def checkpoint(path, key, stamp):
    if not path.exists():
        data = compute(key, True)
        atomic(path, encode(dict(stamp=stamp, cell=data, sha256=digest(encode(data)))))
    obj = json.loads(path.read_bytes())
    cell = obj['cell']
    if (obj['stamp'] != stamp or tuple(cell['key']) != key
            or digest(encode(cell)) != obj['sha256']):
        raise ValueError(f'Incompatible or corrupted checkpoint: {path}')
    return cell


def collect(work=None, out=None, plan=PLAN, freeze=FREEZE, expected_digest=None):
    if work is None:
        work = ROOT/'tmp/service-checkpoints'
    if out is None:
        out = OUT
    hashes, keys = inputs(expected_digest=expected_digest, plan=plan)
    stamp = {'freeze': freeze, 'inputs': digest(encode(hashes)), 'runner': digest(Path(__file__).read_bytes()),
             'python': platform.python_version(), 'platform': platform.platform(),
             'cpu_count': os.cpu_count(), 'cpu': platform.processor() or platform.machine()}
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    if (out/'manifest.json').exists():
        raise FileExistsError('Refusing to overwrite a completed study')
    cells = [checkpoint(work/f'{i:04}.json', key, stamp) for i, key in enumerate(keys)]
    raw = b''.join(map(encode, cells))
    blob = gzip.compress(raw, mtime=0)
    atomic(out/ARCHIVE, blob)
    manifest = dict(stamp, schema='service-v2', completed=datetime.now(timezone.utc).isoformat(),
                    source=git('rev-parse', 'HEAD').decode().strip(), cells=len(keys),
                    methods=METHODS, rows=sum(len(c['rows']) for c in cells),
                    archive_sha256=digest(blob), bytes_raw=len(raw), bytes_stored=len(blob),
                    scientific_sha256=digest(b''.join(encode(scientific(c)) for c in cells)))
    atomic(out/'manifest.json', json.dumps(manifest, indent=2, sort_keys=True).encode()+b'\n')


def load(out=OUT, replay=False, plan=PLAN, freeze=FREEZE, expected_digest=None):
    hashes, keys = inputs(expected_digest=expected_digest, plan=plan)
    m = json.loads((out/'manifest.json').read_bytes())
    blob = (out/ARCHIVE).read_bytes()
    if (m['archive_sha256'] != digest(blob) or m['freeze'] != freeze
            or m['runner'] != digest(Path(__file__).read_bytes())
            or m['inputs'] != digest(encode(hashes)) or m['methods'] != list(METHODS)
            or m['cells'] != len(keys) or m['rows'] != len(keys)*len(METHODS)):
        raise ValueError('Invalid study manifest or archive')
    cells = [json.loads(line) for line in gzip.decompress(blob).splitlines()]
    for key, cell in zip(keys, cells, strict=True):
        if tuple(cell['key']) != key or tuple(r['method'] for r in cell['rows']) != METHODS:
            raise ValueError(f'Unexpected cell or method order: {key}')
        if replay and encode(scientific(cell)) != encode(compute(key, False)):
            raise ValueError(f'Scientific replay mismatch: {key}')
    if m['scientific_sha256'] != digest(b''.join(encode(scientific(c)) for c in cells)):
        raise ValueError('Scientific digest mismatch')
    return cells


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collect', action='store_true')
    parser.add_argument('--out', type=Path, default=OUT)
    parser.add_argument('--work', type=Path, default=ROOT/'tmp/service-checkpoints')
    parser.add_argument('--plan', type=Path, default=PLAN)
    parser.add_argument('--freeze', type=str, default=FREEZE)
    args = parser.parse_args()
    if args.collect:
        collect(args.work, args.out, args.plan, args.freeze)
    print('Verified cells:', len(load(args.out, replay=True, plan=args.plan, freeze=args.freeze)))
