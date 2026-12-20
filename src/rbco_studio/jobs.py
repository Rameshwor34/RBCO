"""Server-side studio jobs with honest progress and cancellation.

A job runs a fixed number of studio simulations, storing each result in the
archive.  Progress is derived from completed work, never scheduled, and a
cancel is observed between runs; the current run is allowed to finish.
"""
from __future__ import annotations

import secrets
import threading
import time

from .engine import Archive, simulate, validate

JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()
MAX_COUNT = 50


def _public(job: dict) -> dict:
    result = job['result']
    return {'id': job['id'], 'status': job['status'], 'total': job['total'],
            'completed': job['completed'], 'progress': job['progress'],
            'run_ids': list(job['run_ids']),
            'result': None if result is None else dict(result),
            'error': job['error'], 'cancel_requested': job['cancel_requested'],
            'updated': job['updated']}


def start_job(root, revision: str, config: dict, count: int, engine_lock: threading.Lock) -> dict:
    validate(config)
    if not isinstance(count, int) or not 1 <= count <= MAX_COUNT:
        raise ValueError(f'Job count must be an integer from 1 to {MAX_COUNT}')
    job = {
        'id': secrets.token_hex(16),
        'status': 'running',
        'total': count,
        'completed': 0,
        'progress': 0.0,
        'run_ids': [],
        'result': None,
        'error': None,
        'cancel_requested': False,
        'updated': time.time(),
    }
    with JOBS_LOCK:
        JOBS[job['id']] = job
    threading.Thread(target=_worker, args=(root, revision, config, count, engine_lock, job),
                     daemon=True).start()
    return _public(job)


def get_job(job_id: str) -> dict | None:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        return _public(job) if job else None


def cancel_job(job_id: str) -> dict | None:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if job is None:
            return None
        job['cancel_requested'] = True
        return _public(job)


def _worker(root, revision: str, config: dict, count: int, engine_lock: threading.Lock,
            job: dict) -> None:
    try:
        for index in range(count):
            run_config = dict(config, seed=config.get('seed', 0) + index)
            with engine_lock:
                run = simulate(run_config, revision)
                stored = Archive(root).save(run)
            job['completed'] = index + 1
            job['progress'] = (index + 1) / count
            job['run_ids'].append(stored['id'])
            job['updated'] = time.time()
            if job['cancel_requested']:
                job['status'] = 'cancelled'
                job['result'] = {'cancelled': True, 'completed': job['completed'],
                                 'run_ids': list(job['run_ids'])}
                return
        job['status'] = 'finished'
        job['progress'] = 1.0
        job['result'] = {'cancelled': False, 'completed': count,
                         'run_ids': list(job['run_ids'])}
    except Exception as exc:  # keep the failure observable, never a fake success
        job['status'] = 'failed'
        job['error'] = str(exc)
        job['progress'] = job['completed'] / count if count else 0.0
    finally:
        job['updated'] = time.time()