// Capture README media from a running studio: node scripts/capture_media.cjs [url] [outdir]
// Real browser captures of the live engine; nothing is mocked. JPEG keeps the repository small.
const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
(async () => {
  const url = process.argv[2] || 'http://127.0.0.1:8765';
  const out = process.argv[3] || 'docs/media';
  fs.mkdirSync(out, {recursive:true});
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM, args:['--use-angle=default','--ignore-gpu-blocklist']});
  const errors = [];
  try {
    const shot = async (page, name) => page.screenshot({path:path.join(out,name), type:'jpeg', quality:84});
    const page = await browser.newPage({viewport:{width:1600,height:960}, deviceScaleFactor:2});
    page.on('pageerror', e=>errors.push(String(e)));
    await page.goto(url, {waitUntil:'networkidle'});
    await page.waitForFunction(()=>document.getElementById('online').textContent.includes('online'));
    await page.click('#play');
    await page.waitForTimeout(3600);
    await page.click('#play');
    await page.waitForTimeout(400);
    await shot(page, 'studio-engine.jpg');
    await page.goto(url+'/#mission-certify', {waitUntil:'networkidle'});
    await page.waitForSelector('#certOut .audit.pass', {timeout:20000});
    await page.click('#benchBtn');
    await page.waitForTimeout(700);
    await shot(page, 'mission-control.jpg');
    await page.locator('#calPanel').scrollIntoViewIfNeeded();
    await page.locator('#studyPanel').screenshot({path:path.join(out,'study-browser.jpg'), type:'jpeg', quality:84});
    await page.locator('#calPanel').screenshot({path:path.join(out,'calibration.jpg'), type:'jpeg', quality:84});
    // 360 px layout: no horizontal scrolling on either page.
    const phone = await browser.newPage({viewport:{width:360,height:780}, deviceScaleFactor:2});
    await phone.goto(url, {waitUntil:'networkidle'});
    await phone.waitForFunction(()=>document.getElementById('online').textContent.includes('online'));
    for (const hash of ['', '#mission']) {
      await phone.goto(url+'/'+hash, {waitUntil:'networkidle'});
      await phone.waitForTimeout(600);
      const width = await phone.evaluate(()=>document.documentElement.scrollWidth);
      assert.ok(width<=360, `horizontal scroll at 360 px on "${hash||'/'}": ${width}px`);
    }
    await shot(phone, 'mobile-mission.jpg');
    assert.deepEqual(errors, []);
    console.log('Captured', fs.readdirSync(out).filter(f=>f.endsWith('.jpg')).join(', '));
  } finally { await browser.close(); }
})().catch(e=>{console.error(e); process.exitCode=1;});
