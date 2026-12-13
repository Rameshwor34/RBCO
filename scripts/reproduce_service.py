"""One-command offline replay, including verification of stored measurements."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.service_run import ROOT, OUT, ARCHIVE, digest, load
from scripts.service_summary import summary
from scripts import service_analysis, service_figures

SUMMARY = ROOT/'docs/development/CONFIRMATORY_RESULTS_SUMMARY.md'
INDEX = OUT/'SHA256SUMS'


def index():
    files = [SUMMARY, OUT/ARCHIVE, OUT/'manifest.json', OUT/'paired.csv', OUT/'strata.csv',
             *sorted((OUT/'assets').glob('*')), ROOT/'configs/confirmatory_plan.json',
             ROOT/'docs/development/CONFIRMATORY_EXPERIMENT_PLAN.md',
             *sorted((ROOT/'scripts').glob('service_*.py')), Path(__file__).resolve()]
    return ''.join(f'{digest(p.read_bytes())}  {p.relative_to(ROOT).as_posix()}\n' for p in files)


def verify():
    if INDEX.read_text(encoding='utf-8') != index():
        raise ValueError('Distribution checksum mismatch')
    cells = load(replay=True)
    if SUMMARY.read_bytes() != summary(cells).encode():
        raise ValueError('Summary mismatch')
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        service_analysis.generate(cells, d)
        service_figures.generate(cells, d/'assets')
        for file in d.rglob('*'):
            if file.is_file() and file.read_bytes() != (OUT/file.relative_to(d)).read_bytes():
                raise ValueError(f'Regeneration mismatch: {file.name}')
    manifest = json.loads((OUT/'manifest.json').read_bytes())
    print('Verified distribution, scientific replay, summary, strata, tests, SVG and TeX')
    print('Cells:', len(cells), 'Rows:', manifest['rows'], 'Scientific SHA-256:', manifest['scientific_sha256'])


if __name__ == '__main__':
    verify()
