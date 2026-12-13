"""Build, exercise and remove a disposable RBCO Docker Compose deployment."""
import hashlib
import os
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
URL = 'http://127.0.0.1:8765'
FIXTURES = {'chain': (7, 4), 'mesh': (9, 2)}


def run(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def check_runtime(container):
    """Reject a healthy but incorrectly configured deployment."""
    host = container['HostConfig']
    checks = {
        'health': container['State']['Health']['Status'] == 'healthy',
        'user': container['Config']['User'] == '10001:10001',
        'read_only': host['ReadonlyRootfs'],
        'drop_all': 'ALL' in (host['CapDrop'] or []),
        'no_new_privileges': any(opt in ('no-new-privileges', 'no-new-privileges:true')
                                 for opt in host['SecurityOpt'] or []),
        'loopback': container['NetworkSettings']['Ports']['8765/tcp'] == [
            {'HostIp': '127.0.0.1', 'HostPort': '8765'}],
        'results_volume': any(m['Destination'] == '/results' and m['RW'] and m['Type'] == 'volume'
                              for m in container['Mounts']),
    }
    failures = [label for label, passed in checks.items() if not passed]
    if failures:
        raise RuntimeError('Container checks failed: ' + ', '.join(failures))
    return checks


def api(path):
    with urlopen(URL + '/api/' + path, timeout=5) as response:
        return json.load(response)


def main():
    project = 'rbco-smoke-' + uuid4().hex
    out = ROOT/'tmp'/project
    out.mkdir(parents=True)
    print('Deployment evidence:', out, flush=True)
    base = ['docker', 'compose', '--project-name', project, '--file', 'compose.yaml']

    def compose(*args):
        subprocess.run([*base, *args], cwd=ROOT, check=True)

    def inside(*args):
        return run(*base, 'exec', '-T', 'rbco', *args)

    def inspect_service():
        cid = run(*base, 'ps', '-q', 'rbco')
        container, = json.loads(run('docker', 'inspect', cid))
        checks = check_runtime(container)
        if api('health')['status'] != 'ok':
            raise RuntimeError('Unhealthy API')
        return {'id': container['Id'], 'image': container['Image'], 'checks': checks}

    record = {'project': project, 'revision': run('git', 'rev-parse', 'HEAD'),
              'docker': run('docker', 'version', '--format', '{{.Server.Version}}'),
              'compose': run(*base, 'version', '--short')}
    # Stamp this checkout for controller logs produced in the image.
    if run("git", "status", "--porcelain", "--", "src", "Dockerfile", "pyproject.toml", "compose.yaml"):
        raise RuntimeError("Commit deployment changes before stamping the image")
    os.environ["RBCO_REVISION"] = record["revision"]
    compose('config', '--quiet')
    compose('build', 'rbco')
    up = ['up', '--no-build', '--wait', '--wait-timeout', '120', '-d']
    try:
        compose(*up)
        record['first'] = inspect_service()
        print('Image:', record['first']['image'], flush=True)
        record['versions'] = inside('python', '-c',
            'import os,platform,numpy; print(platform.python_version(),numpy.__version__,os.getuid(),os.getgid())')
        if record['versions'] != '3.12.10 2.5.5 10001 10001':
            raise RuntimeError('Unexpected runtime: '+record['versions'])
        inside('python', '-m', 'pip', 'check')
        hashes = {}
        for family, (seed, _) in FIXTURES.items():
            directory = '/results/'+family
            print(inside('rbco', 'control', '--family', family, '--seed', str(seed), '--out', directory))
            if api('event-logs/'+family)['header']['run_metadata']['source_commit'] != record['revision']:
                raise RuntimeError('Incorrect controller revision')
            hashes[family] = inside('sha256sum', directory+'/events.jsonl').split()[0]

        # A new container must replay the exact saved logs from the same volume.
        compose(*up, '--force-recreate')
        second = record['second'] = inspect_service()
        if second['id'] == record['first']['id'] or second['image'] != record['first']['image']:
            raise RuntimeError('Expected a new container running the original image')
        logs = api('event-logs')['event_logs']
        if {e['event_id']: (e['seed'], e['steps']) for e in logs} != FIXTURES:
            raise RuntimeError('Unexpected fixture inventory')
        for family, expected in hashes.items():
            path = '/results/'+family+'/events.jsonl'
            if inside('sha256sum', path).split()[0] != expected:
                raise RuntimeError(f'Changed trace: {family}')
            trace = inside('rbco', 'trace', '--file', path)
            print(trace)
            (out/(family+'.log')).write_text(trace+'\n', encoding='utf-8')
        record['traces'] = hashes
        browser = subprocess.run(['node', 'scripts/check_browser.cjs', URL, str(out)],
                                 cwd=ROOT, text=True, stdout=subprocess.PIPE)
        print(browser.stdout, flush=True)
        browser.check_returncode()
        record['browser'] = browser.stdout.strip()
        record['screenshots'] = {name: hashlib.sha256((out/(name+'.png')).read_bytes()).hexdigest()
                                 for name in (*FIXTURES, 'studio')}
    finally:
        try:
            with (out/'compose.log').open('wb') as log:
                subprocess.run([*base, 'logs', '--no-color'], cwd=ROOT, stdout=log, check=False)
        finally:
            compose('down', '--volumes', '--rmi', 'local')
    # No success record on partial execution or failed cleanup.
    report = json.dumps(record, indent=2, sort_keys=True)
    (out/'verified.json').write_text(report+'\n', encoding='utf-8')
    print(report)


if __name__ == '__main__':
    main()
