// Run against rbco serve with chain and mesh fixture logs; no synthetic DOM data.
const {chromium} = require('playwright-core');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
(async () => {
  const url = process.argv[2] || 'http://127.0.0.1:8765';
  const out = process.argv[3] || 'tmp/browser';
  fs.mkdirSync(out, {recursive:true});
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    const page = await browser.newPage({viewport:{width:1520,height:1040}});
    const errors = [];
    page.on('pageerror', e=>errors.push(String(e)));
    page.on('console', m=>{if(m.type()==='error') errors.push(`${m.location().url}: ${m.text()}`);});
    page.on('response', r=>{if(!r.ok()) errors.push(`${r.status()} ${r.url()}`);});
    assert.equal((await (await page.request.get(url+'/api/health')).json()).status,'ok');
    await page.goto(url, {waitUntil:'networkidle'});
    const click = selector => page.click(selector,{timeout:5000});
    const waitText = (id,text) => page.waitForFunction(([id,text])=>
        document.getElementById(id)?.textContent.includes(text), [id,text], {timeout:10000});
    await waitText('online','Engine online');
    await waitText('at','05');
    await page.screenshot({path:path.join(out,'studio.png')});
    // WebGL canvases do not keep their drawing buffer, so compare real pixels.
    const pixels = () => page.locator('#scene').screenshot();
    const initial = await pixels();
    assert.ok(initial.length>10000);
    await click('#plus');
    let moved=false;
    for (let i=0;i<20&&!moved;i++){await page.waitForTimeout(100);moved=!(await pixels()).equals(initial);}
    assert.ok(moved,'camera zoom changed no pixels');
    await click('#forward');
    await waitText('at','06');
    await click('[data-page=editor]');
    await click('#add');
    await page.fill('#nodeName','Test agent');
    await click('#nodeForm .primary');
    await waitText('counts','12 nodes');
    await click('#connect');
    await page.selectOption('#to','11');
    await click('#edgeForm .primary');
    await waitText('counts','20 links');
    await click('#close');
    const response = page.waitForResponse(r=>r.url().endsWith('/studio/run'));
    await click('#run');
    const result = await (await response).json();
    assert.equal(result.config.nodes.at(-1).name,'Test agent');
    assert.equal(result.trials,1024);
    await waitText('at','01');
    await click('[data-page=experiments]');
    await click('#compare');
    await waitText('progress','Complete · 3');
    assert.equal(await page.locator('#results td:first-child').count(),3);
    await click('#close');
    await click('[data-page=history]');
    await click(`[data-id="${result.id}"]`);
    await waitText('at','12');
    await click('[data-page=history]');
    await click('[data-log=mesh]');
    await waitText('graphTitle','Controller replay');
    await waitText('verdict','analytical_bound');
    await click('#back');
    await waitText('at','00');
    await click('[data-page=history]');
    await click('#launch');
    await waitText('end','04');
    await waitText('at','01');
    await click('[data-page=sim]');
    await click('[data-page=dash]');
    await click('#certRun');
    await page.waitForSelector('#certOut .status',{timeout:20000});
    assert.equal(await page.locator('#certOut .audit.pass').count(),4);
    assert.ok((await page.locator('#certOut .status').textContent()).includes('Certificate'));
    await page.waitForFunction(()=>document.querySelectorAll('#studyOut .numv').length>20 && document.querySelectorAll('#calOut circle').length===28,null,{timeout:10000});
    // Every rendered number must carry an evidence badge.
    const unbadged = await page.evaluate(()=>[...document.querySelectorAll('#dash .numv, #dash .kpi strong')]
      .filter(el=>!(el.closest('.kpi')?.querySelector('.ev') || el.nextElementSibling?.classList.contains('ev'))).map(el=>el.textContent));
    assert.deepEqual(unbadged,[]);
    await page.screenshot({path:path.join(out,'mission.png')});
    console.log('Studio: camera, editor, launch, playback, comparison, history, controller and mission control passed');
    await page.goto(url+'/classic',{waitUntil:'networkidle'});
    const headings = await page.locator('.panel h2').allTextContents();
    assert.equal(headings.map(h=>h[0]).join(''),'ABCDEFGH');
    for (const id of ['chain','mesh']) {
      const data = await (await page.request.get(url+'/api/event-logs/'+id)).json();
      await page.selectOption('#event-log',id);
      await page.waitForFunction(id=>document.querySelector('#provenance').textContent.includes(`"event_log": "${id}"`),id);
      const slider=page.locator('#step');
      for (const i of [...data.events.keys(),0]) {
        const received = page.waitForResponse(r=>r.url().includes('/'+id+'/projection?step='+i+'&') && r.ok());
        await slider.evaluate((el,n)=>{el.value=n;el.dispatchEvent(new Event('input'));},i);
        await received;
        await page.waitForFunction(()=>[...document.querySelectorAll('canvas')].every(c=>
          c.getContext('2d').getImageData(0,0,c.width,c.height).data.some(v=>v!==0)));
        assert.equal(await page.locator('#step-label').textContent(),`step ${i+1} / ${data.events.length}`);
        assert.equal(await page.locator('#error').textContent(),'');
        const e = data.events[i];
        for (const [panel,value] of Object.entries({grants:'invoke',risk:e.risk_evidence_class,
             utility:'grant churn '+e.reconfiguration_cost,decision:e.controller_status,
             provenance:data.header.problem_sha256})) {
          assert.ok((await page.locator('#'+panel).textContent()).includes(value),panel);
        }
        if(i===data.events.length-1) await page.screenshot({path:path.join(out,id+'.png'),fullPage:true});
      }
    }
    assert.deepEqual(errors,[]);
    console.log(browser.version(), headings.length,'panels, two trajectories, forward and rewind; errors:', errors);
  } finally {await browser.close();}
})().catch(error=>{
  console.error(error);
  if(process.env.GITHUB_ACTIONS){
    const message = String(error).slice(0,1000).replaceAll('%','%25').replaceAll('\r','%0D').replaceAll('\n','%0A');
    console.log('::error title=Browser verification::'+message);
  }
  process.exitCode=1;
});
