"""Offline, event-backed A–H Command Center canvas assets."""

from __future__ import annotations

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RBCO Command Center</title>
<style>
:root { color-scheme: dark; font: 14px system-ui, sans-serif; background:#0b1017; color:#e6edf5; }
body { margin:0; padding:20px; }
h1 { margin:0 0 4px; font-size:22px; }
p { color:#9eacbc; margin:4px 0 16px; }
.controls { display:flex; flex-wrap:wrap; gap:12px; align-items:center; padding:12px; border:1px solid #293543; border-radius:8px; background:#121a23; }
select,input { background:#0b1017; color:#e6edf5; border:1px solid #465668; border-radius:4px; padding:6px; }
input[type=range] { width:min(520px, 45vw); padding:0; }
#error { min-height:1.2em; color:#ff7777; }
.views { display:grid; grid-template-columns:repeat(4,minmax(240px,1fr)); gap:12px; margin-top:12px; }
.panel { min-width:0; border:1px solid #293543; border-radius:8px; padding:12px; background:#121a23; }
.panel h2 { margin:0 0 8px; font-size:14px; color:#b9c9db; }
.panel canvas { display:block; width:100%; height:220px; background:#090e14; border-radius:4px; }
.wide { grid-column:span 2; }
.value { font-size:19px; font-weight:650; }
.muted { color:#96a6b7; }
.good { color:#54d38a; } .bad { color:#ff7777; } .warn { color:#f2b85b; }
pre { white-space:pre-wrap; overflow-wrap:anywhere; color:#a9c9ff; margin:0; font-size:12px; }
table { width:100%; border-collapse:collapse; font-size:12px; }
td,th { border-bottom:1px solid #293543; text-align:left; padding:5px; }
.tag { display:inline-block; padding:2px 6px; border:1px solid #465668; border-radius:10px; margin:2px; }
@media(max-width:1000px){.views{grid-template-columns:repeat(2,minmax(220px,1fr));}}
@media(max-width:560px){body{padding:10px}.views{grid-template-columns:1fr}.wide{grid-column:span 1}}
</style>
</head>
<body>
<h1>RBCO Command Center</h1>
<p>Read-only replay of checksummed backend events. No transition is generated in the browser.</p>
<div id="error" role="status"></div>
<div class="controls">
 <label>Stored event log <select id="event-log"></select></label>
 <label>Step <input id="step" type="range" min="0" max="0" value="0"></label>
 <span id="step-label">no step selected</span>
 <span id="run-label" class="muted"></span>
</div>
<main class="views">
 <section class="panel wide"><h2>A · 3D network and observed compromise state</h2><canvas id="network" aria-label="perspective 3D network projection"></canvas></section>
 <section class="panel wide"><h2>B · Stored protected-risk bounds over time</h2><canvas id="timeline" aria-label="stored risk bound timeline"></canvas></section>
 <section class="panel"><h2>C · Transition probabilities and sampled outcomes</h2><canvas id="probabilities" aria-label="edge probability view"></canvas></section>
 <section class="panel"><h2>D · Applied capabilities and reallocation</h2><div id="grants"></div></section>
 <section class="panel"><h2>E · Risk budget and evidence</h2><div id="risk"></div></section>
 <section class="panel"><h2>F · Task utility and churn</h2><div id="utility"></div></section>
 <section class="panel"><h2>G · Controller decision and fallback</h2><div id="decision"></div></section>
 <section class="panel wide"><h2>H · Provenance and model scope</h2><pre id="provenance"></pre></section>
</main>
<script src="/app.js"></script>
</body>
</html>
"""

APP_JS = r"""'use strict';

const state = { eventLogs: [], eventLog: null, step: 0, projectionRequest: 0 };
const byId = (id) => document.getElementById(id);
const asFraction = (pair) => pair ? pair[0] + '/' + pair[1] : 'unavailable';
const fractionNumber = (pair) => pair ? pair[0] / pair[1] : null;

function showError(message) { byId('error').textContent = message || ''; }
function addText(parent, tag, text, className = '') {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) { element.className = className; }
  parent.appendChild(element);
  return element;
}
function clear(id) { byId(id).replaceChildren(); }
async function getJson(path) {
  const response = await fetch(path);
  const payload = await response.json();
  if (!response.ok) { throw new Error(payload.error || ('HTTP ' + response.status)); }
  return payload;
}
function canvasContext(id) {
  const canvas = byId(id);
  const rect = canvas.getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.max(1, Math.floor(rect.width * ratio));
  canvas.height = Math.max(1, Math.floor(rect.height * ratio));
  const ctx = canvas.getContext('2d');
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  return { canvas, ctx, width: rect.width, height: rect.height };
}
function activeGrantSet(event) { return new Set(event.grants.map((pair) => pair.join('|'))); }
function colorForProbability(p) {
  const value = Math.max(0, Math.min(1, Number(p) || 0));
  const red = Math.round(50 + 205 * value);
  const green = Math.round(185 - 120 * value);
  return 'rgb(' + red + ',' + green + ',75)';
}

async function drawNetwork() {
  const { ctx, width, height } = canvasContext('network');
  ctx.clearRect(0, 0, width, height);
  if (!state.eventLog) { return; }
  const request = ++state.projectionRequest;
  const id = state.eventLog.event_id;
  const step = state.step;
  const projectionWidth = Math.max(1, Math.floor(width));
  const projectionHeight = Math.max(1, Math.floor(height));
  const projection = await getJson('/api/event-logs/' + encodeURIComponent(id) +
    '/projection?step=' + step + '&width=' + projectionWidth + '&height=' + projectionHeight);
  if (request !== state.projectionRequest || state.eventLog.event_id !== id || state.step !== step) { return; }
  const header = state.eventLog.header;
  const snapshot = header.graph[state.step];
  const event = state.eventLog.events[state.step];
  const points = new Map(projection.points.map((point) => [point.node_id, point]));
  const allIds = [...points.keys()];
  const before = new Set(event.compromised_before);
  const after = new Set(event.compromised_after);
  const grants = activeGrantSet(event);
  const outcomes = event.edge_outcomes;
  const edgeRows = snapshot.edges.filter((edge) => edge.kind === 'propagation');
  for (const edge of edgeRows) {
    const from = points.get(edge.source_id), to = points.get(edge.target_id);
    if (!from || !to) { continue; }
    const active = grants.has(edge.capability_owner_id + '|' + edge.capability_id);
    const attempted = before.has(edge.source_id) && active;
    const succeeded = attempted && outcomes[edge.edge_id] === true;
    ctx.beginPath(); ctx.moveTo(from.x, from.y); ctx.lineTo(to.x, to.y);
    ctx.strokeStyle = succeeded ? '#ff655e' : attempted ? '#e6a54d' : '#354253';
    ctx.lineWidth = succeeded ? 2.7 : attempted ? 1.8 : 1;
    ctx.stroke();
  }
  const nodeById = new Map(snapshot.nodes.map((node) => [node.node_id, node]));
  for (const id of allIds) {
    const point = points.get(id), node = nodeById.get(id);
    if (!node) { continue; }
    const radius = 5 + Math.max(-1, point.z) * 2;
    ctx.beginPath(); ctx.arc(point.x, point.y, radius, 0, Math.PI * 2);
    ctx.fillStyle = after.has(id) ? '#ff775f' : '#56c984'; ctx.fill();
    ctx.strokeStyle = node.node_type === 'protected_resource' ? '#ffd36c' : '#c4d2df';
    ctx.lineWidth = node.node_type === 'protected_resource' ? 2 : 1; ctx.stroke();
    ctx.fillStyle = '#dce7f1'; ctx.font = '10px system-ui'; ctx.fillText(id, point.x + 8, point.y - 4);
  }
  ctx.fillStyle = '#9eacbc'; ctx.font = '11px system-ui';
  ctx.fillText('stored snapshot ' + state.step + ' · ' + snapshot.nodes.length + ' nodes · ' + edgeRows.length + ' propagation edges', 8, 16);
}

function drawTimeline() {
  const { ctx, width, height } = canvasContext('timeline');
  ctx.clearRect(0, 0, width, height);
  if (!state.eventLog) { return; }
  const events = state.eventLog.events;
  const budget = fractionNumber(state.eventLog.header.risk_budget);
  const values = events.map((event) => fractionNumber(event.risk_upper_bound)).filter((value) => value !== null);
  const ceiling = Math.max(1, budget || 0, ...values);
  const pad = 26, xStep = events.length > 1 ? (width - 2 * pad) / (events.length - 1) : 0;
  const yFor = (value) => height - pad - (Math.max(0, Math.min(ceiling, value)) / ceiling) * (height - 2 * pad);
  ctx.strokeStyle = '#536275'; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad, pad); ctx.lineTo(pad, height - pad); ctx.lineTo(width - pad, height - pad); ctx.stroke();
  if (budget !== null) {
    ctx.setLineDash([5, 4]); ctx.strokeStyle = '#ff625f';
    ctx.beginPath(); ctx.moveTo(pad, yFor(budget)); ctx.lineTo(width - pad, yFor(budget)); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = '#ff8580'; ctx.fillText('budget ' + asFraction(state.eventLog.header.risk_budget), pad + 4, yFor(budget) - 5);
  }
  ctx.strokeStyle = '#f1a54e'; ctx.lineWidth = 2; ctx.beginPath();
  events.forEach((event, index) => {
    const risk = fractionNumber(event.risk_upper_bound);
    if (risk === null) { return; }
    const x = pad + index * xStep, y = yFor(risk);
    if (index === 0) { ctx.moveTo(x, y); } else { ctx.lineTo(x, y); }
  });
  ctx.stroke();
  events.forEach((event, index) => {
    if (index !== state.step) { return; }
    const risk = fractionNumber(event.risk_upper_bound);
    if (risk === null) { return; }
    ctx.beginPath(); ctx.arc(pad + index * xStep, yFor(risk), 5, 0, Math.PI * 2);
    ctx.fillStyle = '#ffe08a'; ctx.fill();
  });
  ctx.fillStyle = '#a9b7c6';
  ctx.fillText('Stored upper bounds · plotted numerically, labels retain exact fractions', pad, height - 6);
}

function drawProbabilities() {
  const { ctx, width, height } = canvasContext('probabilities');
  ctx.clearRect(0, 0, width, height);
  if (!state.eventLog) { return; }
  const rows = state.eventLog.header.graph[state.step].edges.filter((edge) => edge.kind === 'propagation');
  const rowHeight = Math.max(14, Math.min(24, (height - 8) / Math.max(1, rows.length)));
  ctx.font = '10px system-ui';
  rows.forEach((edge, index) => {
    const y = 6 + index * rowHeight;
    ctx.fillStyle = colorForProbability(edge.probability); ctx.fillRect(4, y, 34, rowHeight - 3);
    ctx.fillStyle = '#dae4ee';
    const outcome = state.eventLog.events[state.step].edge_outcomes[edge.edge_id] ? 'success' : 'no success';
    ctx.fillText(edge.edge_id + ' p=' + Number(edge.probability).toFixed(3) + ' ' + outcome, 44, y + 11);
  });
}

function renderGrants(event) {
  clear('grants');
  const table = document.createElement('table'), header = document.createElement('tr');
  for (const value of ['action', 'owner', 'capability']) {
    const cell = document.createElement('th'); cell.textContent = value; header.appendChild(cell);
  }
  table.appendChild(header);
  const rows = [
    ...event.grants.map((pair) => ['applied', ...pair]),
    ...event.grants_added.map((pair) => ['added', ...pair]),
    ...event.grants_revoked.map((pair) => ['revoked', ...pair]),
  ];
  rows.forEach((values) => {
    const row = document.createElement('tr');
    values.forEach((value) => { const cell = document.createElement('td'); cell.textContent = value; row.appendChild(cell); });
    table.appendChild(row);
  });
  if (!rows.length) { addText(byId('grants'), 'p', 'No capability grants.'); }
  else { byId('grants').appendChild(table); }
  if (event.planned_grants === null) { addText(byId('grants'), 'p', 'No feasible plan; previous allocation was applied for continuity.', 'warn'); }
}

function renderRisk(event) {
  clear('risk');
  addText(byId('risk'), 'div', asFraction(event.risk_upper_bound), 'value');
  addText(byId('risk'), 'div', 'interval ' + asFraction(event.risk_lower_bound) + ' … ' + asFraction(event.risk_upper_bound));
  addText(byId('risk'), 'div', 'budget ' + asFraction(event.risk_budget) + ' · certified horizon ' + event.risk_bound_horizon);
  const flag = event.risk_budget_violated === null ? 'full-horizon budget unverified' : event.risk_budget_violated ? 'risk budget violated' : 'risk budget met';
  const klass = event.risk_budget_violated === false ? 'good' : event.risk_budget_violated ? 'bad' : 'warn';
  addText(byId('risk'), 'div', flag, klass);
  addText(byId('risk'), 'div', 'evidence: ' + event.risk_evidence_class, 'muted');
  addText(byId('risk'), 'div', 'certificate status: ' + (event.certificate_status || 'unavailable'), 'muted');
}

function renderOtherViews(event) {
  renderGrants(event); renderRisk(event);
  clear('utility');
  addText(byId('utility'), 'div', 'task utility ' + asFraction(event.task_utility));
  addText(byId('utility'), 'div', 'grant churn ' + (event.reconfiguration_cost ?? 'unavailable'));
  clear('decision');
  addText(byId('decision'), 'div', event.controller_status, event.controller_status === 'accepted' ? 'good' : 'warn');
  addText(byId('decision'), 'div', 'selection proven: ' + event.selection_proven);
  addText(byId('decision'), 'div', 'protected event observed: ' + (event.protected_event_observed ? 'yes' : 'no'));
  if (event.fallback_reason) { addText(byId('decision'), 'p', event.fallback_reason, 'warn'); }
  if (event.critical_task_fallback) {
    addText(byId('decision'), 'p',
      'critical-task fallback: preserved ' +
      (event.critical_task || []).map(pair => pair.join(':')).join(', '),
      'warn');
  }
  const header = state.eventLog.header, run = header.run_metadata;
  byId('provenance').textContent = JSON.stringify({
    event_log: state.eventLog.event_id,
    schema: header.schema_version,
    controller: header.controller_version,
    family: run.family,
    scenario_seed: run.seed,
    simulation_seed: header.seed,
    attacker: run.attacker,
    task_model: run.task_model,
    source_commit: run.source_commit,
    config_sha256: run.config_sha256,
    problem_sha256: header.problem_sha256,
    graph_sha256: header.graph_sha256,
    trajectory_evidence_class: header.trajectory_evidence_class,
    risk_evidence_class: header.risk_evidence_class,
  }, null, 2);
}

function render() {
  if (!state.eventLog) { return; }
  const event = state.eventLog.events[state.step];
  byId('step-label').textContent = 'step ' + (state.step + 1) + ' / ' + state.eventLog.events.length;
  drawNetwork().catch((error) => showError(String(error)));
  drawTimeline(); drawProbabilities(); renderOtherViews(event);
}

async function loadEventLog() {
  const id = byId('event-log').value;
  if (!id) { return; }
  state.eventLog = await getJson('/api/event-logs/' + encodeURIComponent(id));
  state.step = 0;
  const slider = byId('step');
  slider.max = String(Math.max(0, state.eventLog.events.length - 1));
  slider.value = '0';
  const metadata = state.eventLog.header.run_metadata;
  byId('run-label').textContent = (metadata.family || id) + ' · ' + (metadata.source_commit || 'unknown commit');
  render();
}

async function loadEventLogs() {
  const payload = await getJson('/api/event-logs');
  const select = byId('event-log');
  select.replaceChildren();
  state.eventLogs = payload.event_logs || [];
  state.eventLogs.forEach((entry) => {
    const option = document.createElement('option');
    option.value = entry.event_id;
    option.textContent = entry.event_id + ' · ' + entry.family + ' · seed ' + entry.seed;
    select.appendChild(option);
  });
  if (!state.eventLogs.length) {
    showError('No verified event logs under this results root. Run rbco control to create one.');
    return;
  }
  await loadEventLog();
}

document.addEventListener('DOMContentLoaded', async () => {
  byId('step').addEventListener('input', (event) => {
    state.step = Number(event.target.value); render();
  });
  byId('event-log').addEventListener('change', () => {
    loadEventLog().catch((error) => showError(String(error)));
  });
  window.addEventListener('resize', render);
  try { await loadEventLogs(); } catch (error) { showError(String(error)); }
});
"""

ASSETS = {
    "/": ("text/html; charset=utf-8", INDEX_HTML),
    "/app.js": ("text/javascript; charset=utf-8", APP_JS),
}
