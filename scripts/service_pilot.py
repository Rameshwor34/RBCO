"""Disjoint design pilot: net precision and serialized payload, never confirmatory."""
import json
from statistics import stdev
from rbco.experiments.service_study import run_cell
from rbco.experiments.statistics import student_t_quantile


def pilot():
    for family, lower in [('erdos-renyi', 3), ('barabasi-albert', 3),
                          ('watts-strogatz', 4), ('stochastic-block', 3)]:
        for n in (lower, lower+1):
            for attacker in ('random', 'degree'):
                differences, sizes = [], []
                for seed in range(2000, 2012):
                    cell = run_cell(family, n, attacker, seed, True)
                    rows = {r['method']: r for r in cell['rows']}
                    differences.append(rows['robust']['net']-rows['fixed-robust']['net'])
                    sizes.append(len(json.dumps(cell, sort_keys=True, separators=(',', ':')).encode())+1)
                sd = stdev(differences)
                widths = [student_t_quantile(.975, k-1)*sd/k**.5 for k in (30, 40, 50)]
                print(family, n, attacker, max(sizes), round(sd, 4), *(round(w, 4) for w in widths))


if __name__ == '__main__':
    pilot()
