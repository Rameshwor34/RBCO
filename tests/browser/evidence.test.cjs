const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');

const root = path.resolve(__dirname, '..', '..');
const load = p => import(pathToFileURL(path.join(root, p)).href);

(async () => {
  const ev = await load('src/rbco_studio/web/evidence.js');
  globalThis.Path2D = class { constructor() {} };
  globalThis.document = {querySelectorAll: () => []};
  const dash = await load('src/rbco_studio/web/dashboard.js');

  assert.deepEqual(Object.keys(ev.EVIDENCE).sort(), ['assumption','bound','certificate','estimate','observed']);
  for (const [cls, entry] of Object.entries(ev.EVIDENCE)) {
    assert.equal(entry.length, 2, cls);
    assert.ok(entry[0] && entry[1], cls);
  }

  const b = ev.badge('certificate');
  assert.match(b, /class="ev ev-certificate"/);
  assert.match(b, /data-evidence="certificate"/);
  assert.match(b, /tabindex="0"/);
  assert.match(b, /Exact rational result/);
  assert.throws(() => ev.badge('nope'), /Unknown evidence class/);

  const n = ev.num('12.5%','estimate','seed 7');
  assert.match(n, /class="numv" data-num="1"/);
  assert.match(n, /ev-estimate/);
  assert.ok(n.includes('12.5%'));

  const t = dash.tile('Risk','1%','estimate','src');
  assert.match(t, /data-num="1"/);
  assert.match(t, /ev-estimate/);

  assert.equal(dash.EVIDENCE, ev.EVIDENCE);
  assert.equal(dash.badge, ev.badge);
  assert.equal(dash.num, ev.num);
  assert.equal(dash.tile, ev.tile);
  assert.equal(dash.pct, ev.pct);
  assert.equal(dash.sci, ev.sci);
  assert.equal(dash.esc('<a&b>'), '&#60;a&#38;b&#62;');

  const c = ev.chart('Risk','bound','src','<svg></svg>','cap');
  assert.match(c, /data-evidence="bound"/);
  assert.match(c, /ev-bound/);
  assert.match(c, /cap/);

  console.log('evidence component: five classes, badge/num/tile/chart markup, dashboard re-exports OK');
})().catch(e => { console.error(e); process.exitCode = 1; });