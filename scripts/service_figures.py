"""Deterministic archival SVG and TeX sources from validated raw service cells."""
from html import escape
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.service_analysis import analyze, OUT, load
from scripts.service_summary import HEAD, metrics

INK, BLUE, RED = '#132941', '#006b70', '#ac441a'


def plot(title, subtitle, rows, labels, limits, ticks, interval=False):
    height = 145+32*len(rows)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}" width="900" height="{height}">',
           f'<title>{escape(title)}</title><desc>{escape(subtitle)}</desc>',
           '<rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Arial, sans-serif" font-size="15">']

    def text(x, y, s, color=INK, anchor='start', size=15):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>')

    def line(x, y, end, bottom, color, width):
        svg.append(f'<path d="M{x} {y} L{end} {bottom}" stroke="{color}" stroke-width="{width}"/>')

    def scale(v):
        return round(235+488*(v-limits[0])/(limits[1]-limits[0]), 3)

    text(20, 31, title, size=22)
    text(20, 57, subtitle, size=14)
    for i, label in enumerate(labels):
        text(20+390*i, 85, ('●  ' if i==0 else '■  ')+label, [BLUE, RED][i])
    for tick in ticks:
        line(scale(tick), 100, scale(tick), height-35, '#748496' if tick==0 else '#d4dde3', 1)
        text(scale(tick), height-13, f'{tick:g}', anchor='middle', size=13)
    for i, (label, values) in enumerate(rows):
        y = 115+i*32
        text(20, y+5, label)
        line(scale(min(values)), y, scale(max(values)), y, BLUE if interval else '#96a7ac', 2)
        x = scale(values[0])
        svg.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{BLUE}"/>')
        if interval:
            for v in values[1:]:
                line(scale(v), y-4, scale(v), y+4, BLUE, 2)
        else:
            svg.append(f'<rect x="{scale(values[1])-3}" y="{y-3}" width="6" height="6" fill="{RED}"/>')
        text(880, y+5, f'{values[0]:.3f}' if interval else '  /  '.join(f'{v:.3f}' for v in values), anchor='end')
    return '\n'.join(svg+['</g></svg>',''])


def tex(head, rows):
    lines = ['\\begin{tabular}{l'+'r'*(len(head)-1)+'}', r'\hline']
    for i, row in enumerate([head]+rows):
        lines.append(' & '.join(str(x) if not isinstance(x,float) else f'{x:.4f}' for x in row)+r' \\')
        if not i:
            lines.append(r'\hline')
    return '\n'.join(lines+[r'\hline', r'\end{tabular}', ''])


def assets(cells):
    tests, strata = analyze(cells)
    results = [dict(zip(HEAD, metrics(rows))) for rows in zip(*(c['rows'] for c in cells))]
    primary = [t for t in tests if t['against']=='fixed-robust']
    abbr = {'erdos-renyi':'ER','barabasi-albert':'BA','watts-strogatz':'WS','stochastic-block':'SBM'}
    labels = ['{} {} / {}'.format(abbr[t['family']], t['size'], t['foothold']) for t in primary]
    risk_rows = [(r['method'], ((r['N']-r['met'])/r['N'], r['stress failures']/r['N']))
                 for r in results if r['exact']]
    data = {
        'F1-budget.svg': plot('Threshold failures under specified and shifted probabilities',
            'Share above 0.20; 800 synthetic inputs per policy. Stress uses upper + 0.10, clipped to 1.',
            risk_rows, ['Certified worst case', 'Out-of-set stress'], (0,.35), [0,.1,.2,.3]),
        'F2-paired.svg': plot('Feasible net service: dynamic minus fixed robust',
            'Mean difference by graph, size and foothold. Marginal intervals; 50 paired seeds per row.',
            [(label,(t['delta'],t['t_low'],t['t_high'])) for label,t in zip(labels,primary)],
            ['Mean and nominal 95% paired t interval'], (0,.30), [0,.05,.1,.15,.2,.25,.3], True),
        'F3-reward.svg': plot('Reward before and after feasibility and change costs',
            'Means over 800 inputs. An infeasible decision scores zero after adjustment.',
            [(r['method'], (float(r['U']),float(r['Y']))) for r in results if r['exact']],
            ['Unadjusted synthetic reward', 'Feasible net service'], (0,1), [0,.2,.4,.6,.8,1]),
        'F4-nominal.svg': plot('Nominal event frequency and model risk',
            'Means over 800 inputs. Simulation uses 512 draws per input, not 512 independent scenarios.',
            [(r['method'], (float(r['MC']),float(r['risk']))) for r in results[:7]],
            ['Simulated at nominal probabilities', 'Certified worst case'], (0,.18), [0,.05,.1,.15]),
        'T3-paired.tex': tex(['Stratum','Delta','Low','High','Wins','Ties','Losses'],
                             [[label]+[t[k] for k in ('delta','t_low','t_high','wins','ties','losses')]
                              for label,t in zip(labels,primary)]),
    }
    for name, subset, keys in [('T1-main',results[:7],['method','met','risk','U','C','Y','MC']),
                               ('T2-variants',results[6:],['method','met','risk','U','C','Y','MC']),
                               ('T4-cost',results,['method','ms','bytes','fallback','limited rate'])]:
        data[name+'.tex'] = tex(keys, [[r[k] for k in keys] for r in subset])
    return data


def generate(cells, out):
    out.mkdir(exist_ok=True, parents=True)
    for name, content in assets(cells).items():
        (out/name).write_bytes(content.encode())


if __name__ == '__main__':
    generate(load(), OUT/'assets')
