"""Stratum-specific paired analysis. No pooling in the hypothesis family."""
import csv
from collections import Counter
from itertools import groupby
from math import comb, log, sqrt
from pathlib import Path
from statistics import mean, stdev
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.service_run import METHODS, ROOT, OUT, load
from scripts.service_summary import HEAD, metrics
from rbco.experiments.statistics import student_t_quantile


def paired(ds):
    n = len(ds)
    wins = sum(x > 0 for x in ds)
    losses = sum(x < 0 for x in ds)
    nz = wins + losses
    p = min(1., 2*sum(comb(nz, k) for k in range(min(wins, losses)+1))/2**nz)
    pos = Counter(x for x in ds if x > 0)
    neg = Counter(-x for x in ds if x < 0)
    net = seen = 0
    for value in sorted(pos.keys() | neg.keys()):
        count = pos[value]+neg[value]
        net += (pos[value]-neg[value])*(seen+(count+1)/2)
        seen += count
    avg, sd = mean(ds), stdev(ds)
    t = student_t_quantile(.975, n-1)*sd/sqrt(n)
    h = sqrt(2*log(40)/n)
    return dict(n=n, wins=wins, ties=n-nz, losses=losses, delta=avg,
                t_low=avg-t, t_high=avg+t, bounded_low=max(-1, avg-h), bounded_high=min(1, avg+h),
                dz=avg/sd if sd else None, rank_biserial=net*2/(nz*(nz+1)) if nz else None, p=p)


def holm(rows):
    previous = 0
    for i, item in enumerate(sorted(rows, key=lambda d: d['p'])):
        previous = max(previous, min(1., (len(rows)-i)*item['p']))
        item['holm'] = previous


def analyze(cells):
    tests, outcomes = [], []
    for key, group in groupby(cells, lambda c: c['key'][:3]):
        strata = dict(zip(('family','size','foothold'), key))
        columns = list(zip(*(c['rows'] for c in group), strict=True))
        for rows in columns:
            outcomes.append({**strata, **dict(zip(HEAD, metrics(rows), strict=True))})
        proposed = columns[METHODS.index('robust')]
        for other in columns[:6]:
            pairs = [round(a['net']-b['net'], 6) for a,b in zip(proposed, other)
                     if 'net' in a and 'net' in b]
            if len(pairs) != 50:
                raise ValueError('Incomplete paired family: withhold inference')
            tests.append(dict(**strata, against=other[0]['method'], **paired(pairs)))
    if len(tests) != 96:
        raise ValueError('Expected all 96 comparisons')
    holm(tests)
    return tests, outcomes


def write_csv(path, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def generate(cells, out):
    tests, outcomes = analyze(cells)
    write_csv(out/'paired.csv', tests)
    write_csv(out/'strata.csv', outcomes)
    return tests, outcomes


if __name__ == '__main__':
    tests, _ = generate(load(), OUT)
    for m in METHODS[:6]:
        rows = [t for t in tests if t['against']==m]
        print(m, 'Holm',sum(t['holm']<=.05 for t in rows), 'ties',sum(t['ties'] for t in rows),
              'min/max', min(t['delta'] for t in rows),max(t['delta'] for t in rows))
