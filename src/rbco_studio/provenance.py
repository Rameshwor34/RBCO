"""Provenance bundles and replay for stored studio runs.

A bundle is a zip with three content files and a SHA-256 manifest.  The
manifest covers run.json, config.json and provenance.json; the run digest is
also the archive id, so a bundle cannot be re-labelled without failing.
"""
from __future__ import annotations

import hashlib
import io
import json
import platform
import zipfile
from pathlib import Path

from .engine import Archive, encode, simulate

BUNDLE_SCHEMA = 'rbco-studio-bundle-v1'
FILES = ('run.json', 'config.json', 'provenance.json', 'checksums.sha256')
PROVENANCE_FIELDS = ('schema', 'revision', 'run_sha256', 'config_sha256', 'seeds',
                     'numpy', 'python', 'reproduction', 'files')
REPRODUCTION_FIELDS = ('command', 'expected_run_sha256')
FILE_FIELDS = ('run', 'config', 'provenance', 'checksums')


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def config_sha256(config: dict) -> str:
    return _sha(encode(config))


def run_provenance(run: dict, results_root: str | Path | None = None) -> dict:
    """Return the provenance contract for a stored run.

    The run id is the digest of its canonical JSON, so the id and the run file
    must agree.  Config and seeds are copied, not recomputed, because the
    stored artifact is the evidence; replaying the command reproduces it.
    """
    config = run['config']
    seeds = [config['seed']] if 'seed' in config else []
    command = f"python -m rbco_studio.replay_run {run['id']}"
    if results_root is not None:
        command += f" --results {Path(results_root)}"
    return {
        'schema': 'rbco-studio-provenance-v1',
        'revision': run['revision'],
        'run_sha256': run['id'],
        'config_sha256': config_sha256(config),
        'seeds': seeds,
        'numpy': run['numpy'],
        'python': platform.python_version(),
        'reproduction': {
            'command': command,
            'expected_run_sha256': run['id'],
        },
        'files': {
            'run': 'run.json',
            'config': 'config.json',
            'provenance': 'provenance.json',
            'checksums': 'checksums.sha256',
        },
    }


def build_bundle(run: dict, results_root: str | Path | None = None) -> bytes:
    """Build a deterministic zip bundle for a stored run."""
    run_json = encode(run)
    config_json = encode(run['config'])
    provenance_json = encode(run_provenance(run, results_root))
    checksums = ''.join(
        f"{_sha(payload)}  {name}\n"
        for name, payload in (
            ('run.json', run_json),
            ('config.json', config_json),
            ('provenance.json', provenance_json),
        )
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as bundle:
        bundle.writestr('run.json', run_json)
        bundle.writestr('config.json', config_json)
        bundle.writestr('provenance.json', provenance_json)
        bundle.writestr('checksums.sha256', checksums.encode())
    return buffer.getvalue()


def verify_bundle(data: bytes, expected_id: str | None = None) -> dict:
    """Verify a bundle's manifest, run/config agreement and id binding."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as bundle:
            names = set(bundle.namelist())
            if names != set(FILES):
                return {'ok': False, 'error': 'Bundle file set mismatch'}
            listed = {}
            for line in bundle.read('checksums.sha256').decode('utf-8').splitlines():
                if not line.strip():
                    continue
                digest, name = line.split('  ', 1)
                listed[name] = digest
            if set(listed) != set(FILES) - {'checksums.sha256'}:
                return {'ok': False, 'error': 'Bundle manifest does not cover exactly the content files'}
            for name, digest in listed.items():
                if _sha(bundle.read(name)) != digest:
                    return {'ok': False, 'error': f'Checksum mismatch: {name}'}
            run = json.loads(bundle.read('run.json'))
            config = json.loads(bundle.read('config.json'))
            provenance = json.loads(bundle.read('provenance.json'))
            if run.get('id') != provenance.get('run_sha256'):
                return {'ok': False, 'error': 'Run id and provenance run_sha256 differ'}
            if expected_id is not None and run.get('id') != expected_id:
                return {'ok': False, 'error': 'Bundle does not match the requested run id'}
            if run.get('config') != config:
                return {'ok': False, 'error': 'Embedded config differs from run config'}
            if config_sha256(config) != provenance.get('config_sha256'):
                return {'ok': False, 'error': 'Config digest does not match provenance'}
            if provenance.get('schema') != 'rbco-studio-provenance-v1':
                return {'ok': False, 'error': 'Unknown provenance schema'}
            missing = [key for key in PROVENANCE_FIELDS if key not in provenance]
            reproduction = provenance.get('reproduction')
            if isinstance(reproduction, dict):
                missing.extend(key for key in REPRODUCTION_FIELDS if key not in reproduction)
            else:
                missing.append('reproduction')
            files = provenance.get('files')
            if isinstance(files, dict):
                missing.extend(key for key in FILE_FIELDS if key not in files)
            else:
                missing.append('files')
            if missing:
                return {'ok': False, 'error': 'Provenance missing: ' + ', '.join(missing)}
            return {'ok': True, 'run_sha256': run['id'], 'files': sorted(names),
                    'provenance': provenance}
    except (zipfile.BadZipFile, KeyError, ValueError, TypeError) as exc:
        return {'ok': False, 'error': str(exc)}


def replay_record(results_root: str | Path, run_id: str) -> dict:
    """Replay a stored run from its config and compare the canonical record."""
    archive = Archive(results_root)
    stored = archive.read(run_id)
    replayed = simulate(stored['config'], stored['revision'])
    expected = {key: value for key, value in stored.items() if key != 'id'}
    return {
        'run_sha256': run_id,
        'matches': encode(expected) == encode(replayed),
        'stored_sha256': _sha(encode(expected)),
        'reproduced_sha256': _sha(encode(replayed)),
    }