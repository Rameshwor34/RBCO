"""Opt-in Docker Compose integration gate, with a dedicated disposable project."""
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


def main():
    project = 'rbco-smoke-' + uuid4().hex

    def compose(*args):
        subprocess.run(['docker', 'compose', '--project-name', project, *args],
                       cwd=ROOT, check=True)

    compose('config', '--quiet')
    compose('build', 'rbco')
    try:
        compose('up', '--wait', '--wait-timeout', '120', '-d')
        with urlopen('http://127.0.0.1:8765/api/health', timeout=5) as response:
            if json.load(response)['status'] != 'ok':
                raise RuntimeError('Unhealthy container')
        for family, seed in [('chain', '7'), ('mesh', '9')]:
            directory = '/results/'+family
            compose('exec', '-T', 'rbco', 'rbco', 'control', '--family', family,
                    '--seed', seed, '--out', directory)
            compose('exec', '-T', 'rbco', 'rbco', 'trace', '--file', directory+'/events.jsonl')
        subprocess.run(['node', 'scripts/check_browser.cjs'], cwd=ROOT, check=True)
    finally:
        # Only remove resources created under this fresh UUID, never the user's volume.
        compose('down', '--volumes')


if __name__ == '__main__':
    main()
