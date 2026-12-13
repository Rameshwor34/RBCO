// Optional browser exports. SVG is the deterministic source; PDF metadata varies.
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright-core');
(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM});
  try {
    const dir = path.join(__dirname,'../reports/service/assets');
    const out = path.join(__dirname,'../reports/assets/service');
    fs.mkdirSync(out,{recursive:true});
    const page = await browser.newPage({deviceScaleFactor:2});
    for(const file of fs.readdirSync(dir).filter(f=>f.endsWith('.svg'))){
      const svg = fs.readFileSync(path.join(dir,file),'utf8');
      await page.setContent('<style>body{margin:0}svg{display:block}</style>'+svg);
      const {width,height} = await page.locator('svg').boundingBox();
      const base=path.join(out,path.basename(file,'.svg'));
      await page.locator('svg').screenshot({path:base+'.png'});
      await page.pdf({path:base+'.pdf',width:width+'px',height:height+'px',printBackground:true});
    }
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
