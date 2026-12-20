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
    const badgedIn = async scope => {
      const bad = await page.evaluate(scope=>{
        const root = scope === 'document' ? document : document.querySelector(scope);
        if(!root) return [];
        const hasBadge = el => {
          if (el.closest('.kpi')?.querySelector('.ev')) return true;
          if (el.closest('[data-evidence]')) {
            const marked = el.closest('[data-evidence]');
            if (marked.querySelector('.ev')) return true;
            const card = marked.closest('section,article,main,dialog,.card');
            if (card?.querySelector('.ev')) return true;
          }
          if (el.nextElementSibling?.classList.contains('ev')) return true;
          if (el.querySelector('.ev') || el.closest('.ev')) return true;
          const row = el.closest('.line,.hist,tr,.chartHead,.reading,.timeLabel');
          if (row?.querySelector('.ev')) return true;
          return false;
        };
        return [...root.querySelectorAll('[data-num],.numv,.kpi strong,#metrics strong[data-num],.hist strong[data-num]')]
          .filter(el=>!hasBadge(el)).map(el=>el.textContent.trim());
      }, scope);
      assert.deepEqual(bad, [], `unbadged numbers in ${scope}: ${bad.join(' | ')}`);
      const unannotated = await page.evaluate(scope=>{
        const root = scope === 'document' ? document : document.querySelector(scope);
        if(!root) return [];
        return [...root.querySelectorAll('[data-evidence]')]
          .filter(el=>!el.querySelector('.ev') && !el.closest('.ev')
            && !(el.closest('section,article,main,dialog,.card')?.querySelector('.ev')))
          .map(el=>el.tagName+'.'+(el.className||''));
      }, scope);
      assert.deepEqual(unannotated, [], `unannotated evidence containers in ${scope}: ${unannotated.join(' | ')}`);
    };
    await waitText('online','Engine online');
    await waitText('at','05');
    await badgedIn('document');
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
    await badgedIn('document');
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
    await badgedIn('#results');
    await click('#close');
    await click('[data-page=history]');
    await page.waitForFunction(()=>document.querySelectorAll('#runs .hist').length>0 || document.getElementById('runs').textContent.includes('Run a simulation'),null,{timeout:10000});
    await badgedIn('#runs');
    await page.waitForFunction(()=>document.querySelectorAll('#controllers .hist').length>0,null,{timeout:10000});
    await badgedIn('#controllers');
    await click(`[data-id="${result.id}"]`);
    await waitText('at','12');
    await click('[data-page=history]');
    await click('#controllers .hist');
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
    await click('#panel8');
    await page.waitForFunction(()=>document.querySelector('#certOut .status')?.textContent.includes('Certificate'),null,{timeout:20000});
    assert.equal(await page.locator('#certOut .audit.pass').count(),4);
    assert.equal(await page.locator('#certOut .audit .ev').count(),4);
    const panel8 = await page.locator('#certOut').textContent();
    assert.ok(panel8.includes('panel · certificate') && panel8.includes('Coordinates 8 of'), panel8.slice(0,400));
    await click('[data-panel-probe="9"]');
    await page.waitForFunction(()=>document.querySelector('#certOut .status.refused')?.textContent.includes('Refused'),null,{timeout:20000});
    const panel9 = await page.locator('#certOut').textContent();
    assert.ok(panel9.includes('Refused · 9 relevant coordinates'), panel9.slice(0,400));
    assert.ok(panel9.includes('branch-and-bound') && panel9.includes('cap of 8'), panel9.slice(0,600));
    assert.equal(await page.locator('#certOut .ev-estimate').count(),0);
    await click('[data-panel-probe="24"]');
    await page.waitForFunction(()=>document.querySelector('#certOut .status.refused')?.textContent.includes('Refused'),null,{timeout:20000});
    const panel24 = await page.locator('#certOut').textContent();
    assert.ok(panel24.includes('Refused · 24 relevant coordinates'), panel24.slice(0,400));
    assert.ok(panel24.includes('exact-evaluator') && panel24.includes('cap of 16'), panel24.slice(0,600));
    assert.equal(await page.locator('#certOut .ev-estimate').count(),0);
    await click('#whatifRun');
    await page.waitForFunction(()=>document.querySelector('#whatifOut')?.textContent.includes('Chosen'),null,{timeout:20000});
    assert.equal(await page.locator('#whatifOut tbody tr').count(),16);
    const whatif = await page.locator('#whatifOut').textContent();
    assert.ok(whatif.includes('chosen') && whatif.includes('Binding constraint'), whatif.slice(0,400));
    assert.ok(whatif.includes('Download ranking CSV'), whatif.slice(0,400));
    await click('#browserRun');
    await page.waitForFunction(()=>document.querySelector('#browserOut')?.textContent.includes('Strata'),null,{timeout:20000});
    const browserStudy = await page.locator('#browserOut').textContent();
    assert.ok(browserStudy.includes('Cell rows') && browserStudy.includes('Paired differences') && browserStudy.includes('Figures and tables'), browserStudy.slice(0,400));
    assert.ok(browserStudy.includes('negative'), browserStudy.slice(0,400));
    assert.equal(await page.locator('#browserOut tbody').first().locator('tr').count(),16);
    // U5 provenance and U7 live job stream in the studio.
    await click('[data-page=sim]');
    await click('#run');
    await page.waitForFunction(()=>document.querySelector('#estimate')?.textContent!=='—',null,{timeout:20000});
    await click('#details');
    await page.waitForFunction(()=>document.querySelector('#modal')?.textContent.includes('Config SHA-256'),null,{timeout:20000});
    const provenance = await page.locator('#modal').textContent();
    assert.ok(provenance.includes('Download provenance bundle') && provenance.includes('Reproduction:') && provenance.includes('Seeds'), provenance.slice(0,500));
    await click('#close');
    await click('[data-page=experiments]');
    await page.waitForSelector('#jobRun',{timeout:20000});
    await click('#jobRun');
    await page.waitForFunction(()=>document.querySelector('#jobStatus')?.textContent.includes('Finished'),null,{timeout:30000});
    const job = await page.locator('#jobStatus').textContent();
    assert.ok(job.includes('Open') && (await page.locator('#jobStatus a[href^="/studio/runs/"]').count())>=1, job.slice(0,500));
    await click('#close');
    await page.waitForFunction(()=>document.querySelectorAll('#studyOut .numv').length>20 && document.querySelectorAll('#calOut circle').length===28,null,{timeout:10000});
    await badgedIn('document');
    // Every rendered number must carry an evidence badge.
    const unbadged = await page.evaluate(()=>[...document.querySelectorAll('#dash .numv, #dash .kpi strong')]
      .filter(el=>!(el.closest('.kpi')?.querySelector('.ev') || el.nextElementSibling?.classList.contains('ev'))).map(el=>el.textContent));
    assert.deepEqual(unbadged,[]);
    await page.screenshot({path:path.join(out,'mission.png')});
    console.log('Studio: camera, editor, launch, playback, comparison, history, controller and mission control passed');
    await page.goto(url+'/classic',{waitUntil:'networkidle'});
    const headings = await page.locator('.panel h2').allTextContents();
    assert.equal(headings.map(h=>h[0]).join(''),'ABCDEFGH');
    const logs = (await (await page.request.get(url+'/api/event-logs')).json()).event_logs;
    assert.ok(logs.length >= 2, 'at least two controller logs for replay');
    for (const {event_id:id} of logs.slice(0,2)) {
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
    const small=await browser.newPage({viewport:{width:360,height:900}});
    const smallErrors=[];
    small.on('pageerror',e=>smallErrors.push(e.message));
    small.on('console',m=>{if(m.type()==='error')smallErrors.push(m.text())});
    await small.goto(url,{waitUntil:'networkidle'});
    await small.waitForFunction(()=>document.getElementById('online')?.textContent.includes('Engine online'),null,{timeout:20000});
    await small.click('[data-page=dash]');
    await small.waitForFunction(()=>document.querySelector('#limitsOut')?.textContent.includes('Status use and substitution'),null,{timeout:20000});
    assert.ok(await small.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),'360px horizontal overflow');
    assert.ok((await small.locator('#limitsOut').textContent()).includes('infeasible'));
    assert.ok((await small.locator('#limitsOut').textContent()).includes('resource_limit'));
    assert.ok((await small.locator('#limitsOut').textContent()).includes('unknown'));
    await small.evaluate(()=>document.activeElement?.blur());
    await small.keyboard.press('Tab');
    const first=await small.evaluate(()=>({tag:document.activeElement.tagName,outline:getComputedStyle(document.activeElement).outlineStyle,id:document.activeElement.id,text:(document.activeElement.textContent||'').slice(0,40)}));
    assert.ok(['BUTTON','A','INPUT','SELECT'].includes(first.tag));
    assert.notEqual(first.outline,'none');
    await small.keyboard.press('Tab');
    const second=await small.evaluate(()=>({tag:document.activeElement.tagName,id:document.activeElement.id,text:(document.activeElement.textContent||'').slice(0,40)}));
    assert.notEqual(`${second.tag}:${second.text}`, `${first.tag}:${first.text}`);
    await small.click('#whatifRun');
    await small.waitForFunction(()=>document.querySelector('#whatifOut')?.textContent.includes('Chosen'),null,{timeout:20000});
    assert.ok(await small.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),'360px overflow after what-if');
    await small.click('#browserRun');
    await small.waitForFunction(()=>document.querySelector('#browserOut')?.textContent.includes('Strata'),null,{timeout:20000});
    assert.ok(await small.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),'360px overflow after browser');
    assert.deepEqual(smallErrors,[]);
    console.log('360px layout, focus ring, status labels and mobile panels passed');
    await small.close();
  } finally {await browser.close();}
})().catch(error=>{
  console.error(error);
  if(process.env.GITHUB_ACTIONS){
    const message = String(error).slice(0,1000).replaceAll('%','%25').replaceAll('\r','%0D').replaceAll('\n','%0A');
    console.log('::error title=Browser verification::'+message);
  }
  process.exitCode=1;
});
