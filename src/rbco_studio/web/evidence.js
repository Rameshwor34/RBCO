// Single evidence vocabulary and badge renderer for the simulation studio.
// Every numeric tile, table cell and chart is rendered through num()/tile()/chart()
// so the browser scan can require a badge beside it.
export const EVIDENCE = Object.freeze({
  certificate: ['Certificate', 'Exact rational result from the research engine; the certificate passed the independent audits shown beside it.'],
  bound: ['Bound', 'Sound analytical interval. Valid, but not certified optimal (for example a resource limit stopped the search).'],
  estimate: ['Estimate', 'Monte Carlo simulation estimate with sampling error. Never a guarantee.'],
  observed: ['Observed', 'Measured on this machine or copied from a published table. Not a model output.'],
  assumption: ['Assumption', 'A modelling input chosen by the user or the scenario, not derived from data.'],
});

export function esc(value) {
  return String(value).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
}

export function badge(cls, source = '') {
  const entry = EVIDENCE[cls];
  if (!entry) throw new Error('Unknown evidence class ' + cls);
  const title = entry[1] + (source ? ' Source: ' + source : '');
  return `<abbr class="ev ev-${cls}" data-evidence="${cls}" tabindex="0" title="${esc(title)}">${entry[0]}</abbr>`;
}

export function num(value, cls, source) {
  return `<span class="numv" data-num="1">${esc(value)}</span>${badge(cls, source)}`;
}

export function tile(label, value, cls, source, sub = '') {
  return `<div class="kpi"><span class="kl">${esc(label)}</span><strong data-num="1">${esc(value)}</strong>${badge(cls, source)}${sub ? `<small>${sub}</small>` : ''}</div>`;
}

export function chart(title, cls, source, svg, caption = '') {
  return `<figure class="chart" data-evidence="${cls}"><div class="chartHead"><strong>${esc(title)}</strong>${badge(cls, source)}</div><div class="chartBody">${svg}</div>${caption ? `<figcaption class="muted">${esc(caption)}</figcaption>` : ''}</figure>`;
}

export function pct(x, d = 2) {
  return x == null ? 'NA' : (100 * x).toFixed(d) + '%';
}

export function sci(x) {
  return x == null ? 'NA' : x === 0 ? '0' : x < 1e-3 ? x.toExponential(2) : x.toFixed(5);
}