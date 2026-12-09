"""The static command-centre page, served by the same local API.

Two files, both served from memory: an HTML shell and one script. The page
draws a scenario as columns of transitions, lets a reader step through the
horizon with a seeded Bernoulli replay, colours each attempt by its stored
probability, and shows the per-method summary of the first stored run. It
uses only the browser's canvas and fetch, with no external asset, so it
works offline against the loopback server.

There is no build step and no framework. Nothing here computes a risk
number: every number shown comes from the API.
"""

from __future__ import annotations

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>RBCO command centre</title>
<style>
 body { font-family: system-ui, sans-serif; margin: 1.5rem; color: #111; }
 h1 { font-size: 1.25rem; }
 .row { display: flex; gap: 1.5rem; flex-wrap: wrap; }
 .panel { border: 1px solid #999; padding: 0.75rem; min-width: 18rem; }
 canvas { border: 1px solid #ccc; display: block; }
 .controls { margin: 0.75rem 0; display: flex; gap: 0.5rem; align-items: center; }
 label { font-size: 0.85rem; }
 .error { color: #a00; font-size: 0.85rem; }
 table { border-collapse: collapse; font-size: 0.85rem; }
 th, td { border: 1px solid #bbb; padding: 0.2rem 0.45rem; text-align: right; }
 th:first-child, td:first-child { text-align: left; }
</style>
</head>
<body>
<h1>RBCO command centre</h1>
<p class="error" id="error"></p>
<div class="controls">
 <label>Family <select id="family"></select></label>
 <label>Seed <input id="seed" type="number" value="0" min="0" step="1"></label>
 <label>Step <input id="step" type="range" min="0" max="0" value="0"></label>
 <span id="step-label">0</span>
</div>
<div class="row">
 <div class="panel">
  <h2>Propagation</h2>
  <canvas id="graph" width="520" height="320" aria-label="network graph"></canvas>
 </div>
 <div class="panel">
  <h2>Attempt probabilities</h2>
  <canvas id="heatmap" width="260" height="320" aria-label="risk heatmap"></canvas>
 </div>
</div>
<div class="panel">
 <h2>Baseline comparison</h2>
 <table id="comparison"><thead><tr><th>method</th><th>mean</th><th>lower</th><th>upper</th><th>cells</th></tr></thead><tbody></tbody></table>
</div>
<script src="/app.js"></script>
</body>
</html>
"""

APP_JS = """'use strict';

const state = { scenario: null, step: 0, uniformCache: new Map() };

function showError(message) {
  document.getElementById('error').textContent = message || '';
}

function seededRandom(seed) {
  let value = (seed >>> 0) || 1;
  return function next() {
    value ^= value << 13; value >>>= 0;
    value ^= value >>> 17;
    value ^= value << 5; value >>>= 0;
    return value / 4294967296;
  };
}

function drawGraph(scenario, compromised) {
  const canvas = document.getElementById('graph');
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const nodes = scenario.nodes;
  const columns = new Map();
  for (const node of nodes) {
    const key = node.node_id;
    if (!columns.has(key)) { columns.set(key, columns.size); }
  }

  const transitions = scenario.transitions;
  const width = canvas.width / (transitions.length + 1);
  const rowHeight = canvas.height / Math.max(1, nodes.length);
  const position = new Map();
  nodes.forEach((node, index) => {
    const x = 20 + width * (node.node_id === 'vault' ? transitions.length : 0);
    const y = 20 + rowHeight * index;
    position.set(node.node_id, { x, y });
  });

  ctx.font = '11px system-ui';
  for (const node of nodes) {
    const point = position.get(node.node_id);
    const hit = compromised.has(node.node_id);
    ctx.beginPath();
    ctx.arc(point.x, point.y, 8, 0, Math.PI * 2);
    ctx.fillStyle = hit ? '#111' : '#fff';
    ctx.strokeStyle = '#111';
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = '#111';
    ctx.fillText(node.node_id, point.x + 12, point.y + 4);
  }

  for (const transition of transitions) {
    for (const edge of transition.edges) {
      const from = position.get(edge.source_id);
      const to = position.get(edge.target_id);
      if (!from || !to) { continue; }
      ctx.beginPath();
      ctx.strokeStyle = transition.time_index <= state.step ? '#333' : '#ccc';
      ctx.moveTo(from.x + 8, from.y);
      ctx.lineTo(to.x - 8, to.y);
      ctx.stroke();
    }
  }
}

function drawHeatmap(scenario) {
  const canvas = document.getElementById('heatmap');
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  const edges = scenario.transitions.flatMap((transition) =>
    transition.edges.map((edge) => ({ ...edge, time: transition.time_index })));
  const rowHeight = Math.max(12, canvas.height / Math.max(1, edges.length));

  edges.forEach((edge, index) => {
    const shade = Math.round(255 - 200 * edge.probability);
    ctx.fillStyle = `rgb(${shade},${shade},${shade})`;
    ctx.fillRect(0, index * rowHeight, 40, rowHeight - 2);
    ctx.fillStyle = '#111';
    ctx.font = '10px system-ui';
    ctx.fillText(`${edge.time} ${edge.edge_id} p=${edge.probability.toFixed(2)}`,
      46, index * rowHeight + rowHeight - 4);
  });
}

function compromisedAt(scenario, step) {
  const compromised = new Set(scenario.initial_compromised_node_ids);
  const random = seededRandom(scenario.seed * 7919 + 13);

  scenario.transitions.forEach((transition) => {
    const grants = new Set(transition.grants.map((pair) => pair.join('|')));
    const begun = new Set(compromised);
    const newly = new Set();
    for (const edge of transition.edges) {
      if (!begun.has(edge.source_id)) { continue; }
      if (!grants.has(`${edge.capability_owner_id}|${edge.capability_id}`)) { continue; }
      if (random() < edge.probability) { newly.add(edge.target_id); }
    }
    if (transition.time_index <= step) {
      for (const node of newly) { compromised.add(node); }
    }
  });

  if (step === 0) {
    return new Set(scenario.initial_compromised_node_ids);
  }
  return compromised;
}

function render() {
  if (!state.scenario) { return; }
  drawGraph(state.scenario, compromisedAt(state.scenario, state.step));
  drawHeatmap(state.scenario);
  document.getElementById('step-label').textContent = String(state.step);
}

async function loadScenario() {
  const family = document.getElementById('family').value;
  const seed = Number(document.getElementById('seed').value || 0);
  const response = await fetch(`/api/scenarios/${family}?seed=${seed}`);
  if (!response.ok) {
    const body = await response.json();
    showError(body.error || 'request failed');
    return;
  }
  showError('');
  state.scenario = await response.json();
  state.step = 0;
  const slider = document.getElementById('step');
  slider.max = String(Math.max(0, state.scenario.horizon - 1));
  slider.value = '0';
  render();
}

async function loadComparison() {
  const rows = document.querySelector('#comparison tbody');
  const list = await fetch('/api/runs').then((response) => response.json());
  if (!list.runs || list.runs.length === 0) { return; }
  const run = list.runs[0];
  const summary = await fetch(`/api/runs/${run.run_id}/summary`).then((r) => r.json());
  rows.innerHTML = '';
  for (const entry of summary.methods) {
    const row = document.createElement('tr');
    for (const value of [entry.method, entry.mean.toFixed(4),
      entry.lower.toFixed(4), entry.upper.toFixed(4), entry.cells]) {
      const cell = document.createElement('td');
      cell.textContent = String(value);
      row.appendChild(cell);
    }
    rows.appendChild(row);
  }
}

async function loadFamilies() {
  const payload = await fetch('/api/scenarios').then((response) => response.json());
  const select = document.getElementById('family');
  select.innerHTML = '';
  for (const entry of payload.families) {
    const option = document.createElement('option');
    option.value = entry.family;
    option.textContent = entry.family;
    select.appendChild(option);
  }
}

document.addEventListener('DOMContentLoaded', async () => {
  document.getElementById('step').addEventListener('input', (event) => {
    state.step = Number(event.target.value);
    render();
  });
  document.getElementById('family').addEventListener('change', loadScenario);
  document.getElementById('seed').addEventListener('change', loadScenario);
  try {
    await loadFamilies();
    await loadScenario();
    await loadComparison();
  } catch (error) {
    showError(String(error));
  }
});
"""

ASSETS = {
    "/": ("text/html; charset=utf-8", INDEX_HTML),
    "/app.js": ("text/javascript; charset=utf-8", APP_JS),
}
