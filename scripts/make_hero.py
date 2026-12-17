"""Generate docs/media/hero.svg, the animated README banner. Deterministic."""
import math
from pathlib import Path
import random

OUT = Path(__file__).resolve().parents[1] / 'docs' / 'media' / 'hero.svg'
W, H = 1280, 440
rng = random.Random(20261217)

stars = ''.join(
    f'<circle cx="{rng.uniform(0, W):.0f}" cy="{rng.uniform(0, H):.0f}" r="{rng.choice((.6, .8, 1, 1.3, 1.7))}" '
    f'style="animation-delay:{rng.uniform(0, 6):.1f}s;animation-duration:{rng.uniform(2.5, 6):.1f}s"/>'
    for _ in range(170))

# A tilted ring of agents around an orchestrator, projected to 2D.
cx, cy = 860, 245
nodes = [('Orchestrator', 0, 0, 'hub')]
for i in range(10):
    a = 2 * math.pi * i / 10 + .3
    r = 1 if i % 2 else .62
    nodes.append((f'n{i}', math.cos(a) * r, math.sin(a) * r, 'agent'))
nodes.append(('Vault', 1.18, -.2, 'vault'))
nodes.append(('Gateway', -1.34, .14, 'gate'))


def xy(n):
    _, x, z, _ = n
    return cx + x * 300, cy + z * 118 - 6


edges = [(12, 9), (12, 1), (9, 0), (1, 0), (0, 4), (0, 6), (0, 2), (2, 3), (4, 5), (6, 7),
         (8, 11), (10, 11), (5, 10), (3, 4), (7, 8), (0, 8), (9, 10), (1, 2)]
attack = {(12, 9), (9, 0), (0, 8), (8, 11)}
paths, flows = [], []
for k, (a, b) in enumerate(edges):
    (x1, y1), (x2, y2) = xy(nodes[a]), xy(nodes[b])
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 26 - abs(x2 - x1) * .08
    d = f'M{x1:.0f} {y1:.0f}Q{mx:.0f} {my:.0f} {x2:.0f} {y2:.0f}'
    hot = (a, b) in attack
    colour = '#ff5a4f' if hot else ('#a77bff' if b == 11 else '#2fd5ff')
    paths.append(f'<path id="e{k}" d="{d}" stroke="{colour}" stroke-opacity="{.95 if hot else .5}" '
                 f'stroke-width="{2.2 if hot else 1.2}" filter="url(#glow)"/>')
    dur = 1.6 if hot else 3.8 + (k % 4) * .5
    for j in range(3 if hot else 1):
        flows.append(f'<circle r="{2.6 if hot else 1.8}" fill="{"#fff1ea" if hot else "#bff4ff"}" filter="url(#glow)">'
                     f'<animateMotion dur="{dur}s" begin="{-j * dur / 3 - k * .21:.2f}s" repeatCount="indefinite">'
                     f'<mpath href="#e{k}"/></animateMotion></circle>')

dots = []
for i, n in enumerate(nodes):
    x, y = xy(n)
    kind = n[3]
    colour = {'vault': '#a77bff', 'gate': '#ff5a4f', 'hub': '#2fd5ff'}.get(kind, '#ff5a4f' if i in (9,) else '#2fd5ff')
    if i in (0, 8) and kind != 'vault':
        colour = '#ff5a4f' if i == 8 else colour
    r = {'hub': 15, 'vault': 14, 'gate': 11}.get(kind, 8.5)
    dots.append(f'<ellipse cx="{x:.0f}" cy="{cy + 150:.0f}" rx="{r * 1.8:.0f}" ry="{r * .45:.0f}" fill="{colour}" opacity=".18"/>'
                f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x:.0f}" y2="{cy + 150:.0f}" stroke="{colour}" stroke-opacity=".12"/>'
                f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r * 2.6:.0f}" fill="url(#halo{colour[1:]})"/>'
                f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="url(#bead{colour[1:]})" stroke="{colour}" stroke-width="1.4"/>')
    if kind == 'vault':
        dots.append(f'<g transform="translate({x:.0f} {y:.0f})"><circle r="{r + 9}" fill="none" stroke="#a77bff" '
                    f'stroke-width="1.6" stroke-dasharray="14 9" class="spin"/><circle r="{r + 3}" fill="none" '
                    f'stroke="#d9c8ff" stroke-opacity=".6" class="pulse"/></g>')

grad = ''.join(
    f'<radialGradient id="halo{c}"><stop stop-color="#{c}" stop-opacity=".55"/><stop offset="1" stop-color="#{c}" stop-opacity="0"/></radialGradient>'
    f'<radialGradient id="bead{c}" cx=".35" cy=".3"><stop stop-color="#ffffff" stop-opacity=".9"/><stop offset=".35" stop-color="#{c}" stop-opacity=".55"/><stop offset="1" stop-color="#06101d"/></radialGradient>'
    for c in ('2fd5ff', 'ff5a4f', 'a77bff'))
grid = ''.join(f'<line x1="{x}" y1="{cy + 150}" x2="{cx + (x - cx) * 2.4:.0f}" y2="{H}" />' for x in range(420, 1320, 60))
grid += ''.join(f'<line x1="300" y1="{y}" x2="{W}" y2="{y}"/>' for y in (cy + 150, cy + 165, cy + 185, cy + 212))

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="RBCO: certified worst-case risk for stateful LLM-agent networks">
<style>
.st circle{{fill:#cfe8ff;animation:tw ease-in-out infinite alternate}}@keyframes tw{{from{{opacity:.15}}to{{opacity:.95}}}}
.spin{{transform-origin:0 0;animation:spin 9s linear infinite}}@keyframes spin{{to{{transform:rotate(360deg)}}}}
.pulse{{transform-origin:0 0;animation:pulse 2.4s ease-out infinite}}@keyframes pulse{{from{{transform:scale(1);opacity:.9}}to{{transform:scale(2.4);opacity:0}}}}
.drift{{animation:drift 24s ease-in-out infinite alternate}}@keyframes drift{{to{{transform:translate(-40px,12px)}}}}
text{{font-family:Inter,'Segoe UI',Helvetica,Arial,sans-serif}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs>
<radialGradient id="sky" cx=".62" cy=".45" r=".9"><stop stop-color="#0b2740"/><stop offset=".45" stop-color="#07131f"/><stop offset="1" stop-color="#04070d"/></radialGradient>
<radialGradient id="neb1"><stop stop-color="#5b2bb5" stop-opacity=".45"/><stop offset="1" stop-color="#5b2bb5" stop-opacity="0"/></radialGradient>
<radialGradient id="neb2"><stop stop-color="#0aa3c7" stop-opacity=".35"/><stop offset="1" stop-color="#0aa3c7" stop-opacity="0"/></radialGradient>
<linearGradient id="title" x1="0" x2="1"><stop stop-color="#e9fbff"/><stop offset=".55" stop-color="#7fe7ff"/><stop offset="1" stop-color="#b79bff"/></linearGradient>
<filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
{grad}
</defs>
<rect width="{W}" height="{H}" fill="url(#sky)"/>
<g class="drift"><ellipse cx="1010" cy="120" rx="330" ry="170" fill="url(#neb1)"/><ellipse cx="640" cy="330" rx="420" ry="160" fill="url(#neb2)"/></g>
<g class="st">{stars}</g>
<g stroke="#2a7fc0" stroke-opacity=".22">{grid}</g>
<g fill="none">{''.join(paths)}</g>
{''.join(flows)}
{''.join(dots)}
<text x="64" y="150" font-size="96" font-weight="800" letter-spacing="6" fill="url(#title)" filter="url(#glow)">RBCO</text>
<text x="68" y="196" font-size="23" fill="#d7e9ff" font-weight="600">Risk-Bounded Capability Reallocation</text>
<text x="68" y="228" font-size="17" fill="#8fb3d6">Certified worst-case compromise risk for</text>
<text x="68" y="252" font-size="17" fill="#8fb3d6">stateful LLM-agent networks</text>
<g font-size="12.5" font-weight="700" letter-spacing="1.2">
<rect x="64" y="282" width="126" height="26" rx="13" fill="#0f2a22" stroke="#2b7a60"/><text x="127" y="299.5" text-anchor="middle" fill="#4ae8b2">EXACT · Fraction</text>
<rect x="196" y="282" width="118" height="26" rx="13" fill="#0d2133" stroke="#2c5676"/><text x="255" y="299.5" text-anchor="middle" fill="#9fd6ff">4 AUDIT LAYERS</text>
<rect x="324" y="282" width="118" height="26" rx="13" fill="#1c1630" stroke="#4d3f7a"/><text x="383" y="299.5" text-anchor="middle" fill="#d1bfff">REPRODUCIBLE</text>
</g>
<text x="68" y="350" font-size="13" fill="#6f8fb0">WebGL2 simulation engine · mission control · AgentDojo-calibrated bounds</text>
</svg>
'''
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(svg, encoding='utf-8')
print(OUT, len(svg.encode()), 'bytes')
