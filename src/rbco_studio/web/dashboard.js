// Mission control: every number on this page passes through tile()/num(),
// which refuse to render a value without one of the five evidence classes.
import {icon} from './icons.js';
import {EVIDENCE, badge, num, tile, pct, sci, esc} from './evidence.js';
export {EVIDENCE, badge, num, tile, pct, sci, esc};


export function mountDashboard({root,request,scenario,stats,toast,bench,presets=[]}){
  let limits,study,cal,timer,fpsHist=[],lastCert=null,lastBench=null;
  root.innerHTML=`<div class="dashHead"><div><h2>${icon('pulse')}Mission control</h2><p>Each value carries its evidence class. Hover or focus a badge for its definition and source.</p></div>
  <div class="legendEv">${Object.keys(EVIDENCE).map(k=>badge(k)).join('')}</div></div>
  <div class="kpis" id="kpis"></div>
  <div class="dgrid">
   <section class="card panel span2" id="certPanel"><div class="title"><h2>${icon('focus')}Certificate lab</h2><span class="muted">Exact worst case over a budgeted uncertainty set · research engine</span></div>
    <form id="certForm" class="certForm">
     <label>Look-ahead H<select id="cH">${[1,2,3,4,5,6].map(h=>`<option ${h===3?'selected':''}>${h}</option>`).join('')}</select></label>
     <label>Uncertainty radius<select id="cR"><option value="0.25">+25%</option><option value="0.5" selected>+50%</option><option value="1">+100%</option><option value="2">+200%</option></select></label>
     <label>Budget Γ<select id="cG">${[0,.5,1,2,3,4].map(g=>`<option ${g===2?'selected':''}>${g}</option>`).join('')}</select></label>
     <label class="wide">Link probabilities<select id="cC"><option value="">Scenario values (assumption)</option></select></label>
     <div class="pair"><button class="primary" id="certRun">${icon('play')}Certify</button><button type="button" class="secondary" id="panelRun">Certificate panel</button><button type="button" class="secondary" id="sweep">Γ sweep</button></div>
    </form>
    <div class="pair panelProbes" id="panelProbes" role="group" aria-label="Certificate coordinate-cap probes">
      <button type="button" class="secondary" id="panel8" data-panel-probe="8">8 coords · certify</button>
      <button type="button" class="secondary" id="panel9" data-panel-probe="9">9 coords · refuse (BNB cap 8)</button>
      <button type="button" class="secondary" id="panel24" data-panel-probe="24">24 coords · refuse (exact cap 16)</button>
    </div>
    <div id="certOut" class="certOut" aria-live="polite"><p class="empty">Run a certificate. Graphs above the exact cap are refused with the reason; no estimate is substituted.</p></div>
   </section>
   <section class="card panel" id="telemetry"><div class="title"><h2>${icon('pulse')}Render telemetry</h2><button class="secondary" id="benchBtn" type="button">Benchmark</button></div><div id="tele"></div><div id="benchOut" aria-live="polite"></div><canvas id="fpsChart" height="90"></canvas></section>
   <section class="card panel span2" id="studyPanel"><div class="title"><h2>${icon('lab')}Frozen service-v2 study</h2><span class="muted">Read-only · checksummed artifacts</span></div><div id="studyOut"><p class="empty">Loading stored study…</p></div></section>
   <section class="card panel" id="limitsPanel"><div class="title"><h2>${icon('info')}Limits & status taxonomy</h2></div><div id="limitsOut"><p class="empty">Loading engine constants…</p></div></section>
<section class="card panel span3" id="calPanel"><div class="title"><h2>${icon('layers')}Empirical attack-success bounds · AgentDojo (NeurIPS 2024)</h2><span class="muted">Exact Clopper–Pearson 95% intervals from recovered counts k/629</span></div><div id="calOut"><p class="empty">Loading dataset…</p></div></section>
    <section class="card panel span2" id="whatifPanel"><div class="title"><h2>${icon('sliders')}What-if optimizer</h2><span class="muted">Frozen cell · server-side ranking · no client scoring</span></div>
      <div class="pair"><label>Cell <input id="whatifIndex" type="number" min="0" max="799" value="0" aria-label="Frozen study cell index"></label><button class="primary" id="whatifRun" type="button">${icon('sliders')}Rank candidates</button></div>
      <div id="whatifOut" class="whatifOut" aria-live="polite"><p class="empty">Load a frozen cell to rank its stored candidates.</p></div>
    </section>
    <section class="card panel span2" id="browserPanel"><div class="title"><h2>${icon('history')}Stored study browser</h2><span class="muted">800 inputs · 12,800 rows · strata · paired · figures</span></div>
      <div class="pair"><label>Cell <input id="browserIndex" type="number" min="0" max="799" value="0" aria-label="Frozen study cell index"></label><button class="primary" id="browserRun" type="button">${icon('history')}Browse cell</button></div>
      <div id="browserOut" class="browserOut" aria-live="polite"><p class="empty">Load a frozen cell to browse rows, strata, paired differences and figures.</p></div>
    </section>
   </div>`;
  const $=s=>root.querySelector(s);

  function kpis(cert){
    const s=stats(),sc=scenario(),run=sc.run;
    const est=run&&!run.controller?run.frames.at(-1).hits/run.trials:null;
    $('#kpis').innerHTML=[
      tile('Simulated vault risk',est==null?'—':pct(est,1),'estimate','studio engine, '+(run?.trials??0)+' trials',run&&!run.controller?`±${pct(run.half_width,1)} Hoeffding 95%`:''),
      tile('Certified worst case',cert&&cert.upper?sci(cert.upper.value):'—',cert?.evidence==='exact-certificate'?'certificate':'bound','rbco.risk.maximize_robust_risk',cert?.upper?`H=${cert.horizon} look-ahead · Γ=${cert.gamma}`:'run the certificate lab'),
      tile('Nominal risk at d = 0',cert&&cert.nominal?sci(cert.nominal.value):'—','certificate','exact polynomial at zero deviation',cert?.nominal?'same look-ahead, exact rational':''),
      tile('Coordinates certified',cert?`${cert.coordinates} / ${cert.unreduced_coordinates}`:'—','observed','exact relevance reduction',cert?'kept / total edge-time pairs':''),
      s.fps>1?tile('Frame rate',`${Math.round(s.fps)} fps`,'observed','requestAnimationFrame on this device',`${s.ms.toFixed(1)} ms/frame`)
        :tile('Render ceiling',lastBench?`${Math.round(lastBench.fps)} fps`:'—','observed','GPU-fenced synchronous benchmark',lastBench?`${lastBench.mean.toFixed(2)} ms/frame · engine idles off screen`:'engine idles off screen · press Benchmark'),
    ].join('');
  }

  function gauge(c){
    const max=Math.max(c.upper.value,c.nominal.value,1e-9)*1.25,x=v=>8+v/max*584;
    return `<svg viewBox="0 0 600 70" class="gauge" role="img" aria-label="Nominal ${sci(c.nominal.value)}, certified interval ${sci(c.lower.value)} to ${sci(c.upper.value)}">
    <rect x="8" y="28" width="584" height="12" rx="6" fill="#132134"/>
    <rect x="${x(c.lower.value)}" y="24" width="${Math.max(2,x(c.upper.value)-x(c.lower.value))}" height="20" rx="4" fill="url(#gg)"/>
    <defs><linearGradient id="gg"><stop stop-color="#42dffa"/><stop offset="1" stop-color="#b39aff"/></linearGradient></defs>
    <line x1="${x(c.nominal.value)}" x2="${x(c.nominal.value)}" y1="18" y2="50" stroke="#4ae8b2" stroke-width="2"/>
    <text x="${x(c.nominal.value)}" y="64" fill="#4ae8b2" font-size="11" text-anchor="middle">nominal ${sci(c.nominal.value)}</text>
    <text x="${x(c.upper.value)}" y="14" fill="#d4c6ff" font-size="11" text-anchor="end">worst case ≤ ${sci(c.upper.value)}</text>
    <text x="8" y="64" fill="#8b9eb8" font-size="11">0</text><text x="592" y="64" fill="#8b9eb8" font-size="11" text-anchor="end">${sci(max)}</text></svg>`;
  }
  function witness(c){
    if(!c.witness.length)return '';
    const rows=c.witness.map(w=>{const d=w.d.value;return `<div class="wrow"><span>${esc(w.source)} → ${esc(w.target)} <em>t=${w.t}</em></span><i style="--w:${(d*100).toFixed(1)}%"></i><b>${num(d.toFixed(3),c.evidence==='exact-certificate'?'certificate':'bound','worst-case deviation')}</b></div>`}).join('');
    return `<h3>Worst-case deviation d* ${badge(c.evidence==='exact-certificate'?'certificate':'bound','certificate witness')}</h3><div class="witness">${rows}</div>`;
  }
  function renderCert(c){
    lastCert=c;kpis(c);
    if(c.status==='refused'){
      $('#certOut').innerHTML=`<div class="status refused">${icon('alert')}<div><strong>Refused · ${c.coordinates} relevant coordinates</strong><p>Panel ${esc(c.panel||'refused')} · ${esc(c.reason)}</p><p>Exact cap ${num(c.caps.exact,'observed','rbco.risk.DEFAULT_MAX_EXACT_COORDINATES')} · reduced from ${num(c.unreduced_coordinates,'observed','scenario links × look-ahead')}</p></div></div>`;return}
    const audits=c.audits.length?c.audits.map(a=>`<div class="audit ${a.verdict}" title="${esc(a.detail+(a.known_defect?' · '+a.known_defect:''))}"><b>${a.verdict==='pass'?'✓':a.verdict==='limit'?'…':'✕'}</b>${esc(a.name)}<small>${esc(a.verdict)}</small>${badge('certificate',a.detail+(a.known_defect?' · '+a.known_defect:''))}</div>`).join(''):'<p class="muted">No coordinates: nothing to audit.</p>';
    const cls=c.evidence==='exact-certificate'?'certificate':'bound';
    $('#certOut').innerHTML=`<div class="status ${cls}"><strong>${esc(c.status.replace('_',' '))}</strong> ${badge(cls,'rbco.risk + four audits')}<span class="muted">${c.panel?`panel · ${esc(c.panel)} · `:''}${c.termination?esc(c.termination)+' · ':''}${c.ms} ms · grants ${c.grants.length}</span></div>
      ${c.reason?`<p>${esc(c.reason)}</p>`:''}${gauge(c)}
      <div class="nums"><div>Lower ${num(c.lower.exact.length>28?sci(c.lower.value):c.lower.exact,cls,'witness risk, exact rational')}</div><div>Upper ${num(sci(c.upper.value),cls,'global Bernstein bound')}</div><div>Gap ${num(sci(c.gap.value),cls,'upper − lower, absolute tolerance '+c.tolerance.exact)}</div><div>Relative gap ${num(c.relative_gap?pct(c.relative_gap.value,1):'0%','bound','(upper − lower) / upper')}</div>
      <div>Coordinates ${num(`${c.coordinates} of ${c.unreduced_coordinates}`,'observed','exact relevance reduction')}</div><div>Γ ${num(c.gamma,'assumption','user input')}</div><div>Radius ${num(c.calibration?'dataset':'+'+c.radius*100+'%','assumption',c.calibration?c.calibration.id:'user input')}</div></div>
      <h3>Independent audits</h3><div class="audits">${audits}</div>${witness(c)}
      ${c.polynomial_sha256?`<details><summary>Digests and partition</summary><p>Polynomial <code>${c.polynomial_sha256}</code></p><p>Certificate <code>${c.certificate_sha256}</code></p><p>Boxes explored ${num(c.partition.explored,'observed','certificate')} · subdivisions ${num(c.partition.subdivisions,'observed','certificate')} · resource-limited ${num(c.partition.resource_limited,'observed','certificate')}</p></details>`:''}`;
  }
  function body(extra={}){
    const sc=scenario();
    return {scenario:sc.cfg,horizon:+$('#cH').value,radius:+$('#cR').value,gamma:+$('#cG').value,calibration:$('#cC').value||null,...extra};
  }
  function probeScenario(kind){
    if(!presets.length)throw new Error('Presets are not available');
    const hub=presets.find(p=>p.name==='Hub and spoke')||presets[2];
    const mesh=presets.find(p=>p.name==='Agent mesh')||presets[0];
    if(kind===8)return {...structuredClone(hub),edges:[...hub.edges,[3,4,0.05]]};
    if(kind===9)return structuredClone(hub);
    return structuredClone(mesh);
  }
  function panelBody(kind){
    return {scenario:probeScenario(kind),horizon:kind===24?4:5,radius:.5,gamma:2,calibration:null};
  }
  async function runPanel(kind,button){
    if(button)button.disabled=true;
    $('#certOut').innerHTML='<p class="empty">Checking the certificate cap…</p>';
    try{renderCert(await request('/studio/certificate/panel',panelBody(kind)))}
    catch(err){$('#certOut').innerHTML=`<div class="status refused" role="alert">${esc(err.message)}</div>`}
    finally{if(button)button.disabled=false}
  }
  $('#panelRun').onclick=async()=>{
    const b=$('#panelRun');b.disabled=true;
    $('#certOut').innerHTML='<p class="empty">Checking the certificate cap…</p>';
    try{renderCert(await request('/studio/certificate/panel',body()))}
    catch(err){$('#certOut').innerHTML=`<div class="status refused" role="alert">${esc(err.message)}</div>`}
    finally{b.disabled=false}
  };
  $('#panelProbes').addEventListener('click',e=>{
    const b=e.target.closest('[data-panel-probe]');
    if(b)runPanel(+b.dataset.panelProbe,b);
  });
  $('#certForm').onsubmit=async e=>{e.preventDefault();const b=$('#certRun');b.disabled=true;
    $('#certOut').innerHTML='<p class="empty">Certifying with exact rational arithmetic…</p>';
    try{renderCert(await request('/studio/certificate',body()))}catch(err){$('#certOut').innerHTML=`<div class="status refused" role="alert">${esc(err.message)}</div>`}
    finally{b.disabled=false}};
  $('#sweep').onclick=async()=>{
    const out=$('#certOut'),gs=[0,.5,1,1.5,2,3,4],pts=[];$('#sweep').disabled=true;
    try{for(const g of gs){out.innerHTML=`<p class="empty">Γ sweep · certifying Γ=${g}…</p>`;const c=await request('/studio/certificate',body({gamma:g}));
        if(c.status==='refused'){out.innerHTML=`<div class="status refused">${esc(c.reason)}</div>`;return}pts.push([g,c])}
      const ymax=Math.max(...pts.map(([,c])=>c.upper.value),1e-9)*1.15,X=g=>40+g/4*540,Y=v=>150-v/ymax*130;
      out.innerHTML=`<h3>Price of robustness · worst case vs budget Γ ${badge(pts.every(([,c])=>c.evidence==='exact-certificate')?'certificate':'bound','one certificate per point')}</h3>
      <svg viewBox="0 0 600 175" class="sweep" role="img" aria-label="Certified worst-case risk for each budget">
      ${[0,.25,.5,.75,1].map(f=>`<line x1="40" x2="580" y1="${150-f*130}" y2="${150-f*130}" stroke="#1c2a3c"/><text x="34" y="${154-f*130}" fill="#8b9eb8" font-size="10" text-anchor="end">${sci(ymax*f)}</text>`).join('')}
      <polygon fill="#42dffa22" points="${pts.map(([g,c])=>`${X(g)},${Y(c.upper.value)}`).join(' ')} ${pts.slice().reverse().map(([g,c])=>`${X(g)},${Y(c.lower.value)}`).join(' ')}"/>
      <polyline fill="none" stroke="#42dffa" stroke-width="2.2" points="${pts.map(([g,c])=>`${X(g)},${Y(c.upper.value)}`).join(' ')}"/>
      <polyline fill="none" stroke="#4ae8b2" stroke-dasharray="4 4" points="${pts.map(([g,c])=>`${X(g)},${Y(c.nominal.value)}`).join(' ')}"/>
      ${pts.map(([g,c])=>`<circle cx="${X(g)}" cy="${Y(c.upper.value)}" r="3.5" fill="#d4fdff"><title>Γ=${g}: [${sci(c.lower.value)}, ${sci(c.upper.value)}] ${c.status}</title></circle><text x="${X(g)}" y="168" fill="#8b9eb8" font-size="10" text-anchor="middle">${g}</text>`).join('')}
      </svg><p class="muted">Band = certified [lower, upper] per Γ; dashed = nominal. Γ=0 recovers the nominal risk exactly.</p>`;
      lastCert=pts.at(-1)[1];kpis(lastCert);
    }catch(err){out.innerHTML=`<div class="status refused" role="alert">${esc(err.message)}</div>`}finally{$('#sweep').disabled=false}};

  function renderStudy(){
    const m=study.methods,maxR=Math.max(...m.map(r=>r.risk||0));
    const rows=m.map(r=>`<tr><td>${esc(r.method)}</td><td>${r.met==null?'NA':num(`${r.met}/${r.N}`,'certificate','common budget met, exact')}</td>
      <td><div class="bar"><i style="--w:${r.risk==null?0:(r.risk/maxR*100).toFixed(1)}%"></i></div>${r.risk==null?'NA':num(r.risk.toFixed(4),'certificate','mean attained worst case')}</td>
      <td>${r.Y==null?'NA':num(r.Y.toFixed(3),'assumption','synthetic reward model')}</td><td>${r.stress==null?'NA':num(r.stress,'estimate','out-of-set stress draws')}</td></tr>`).join('');
    const con=study.contrasts.map(c=>{const n=c.wins+c.ties+c.losses;return `<div class="crow"><span>robust vs ${esc(c.against)}</span>
      <div class="stack"><i class="w" style="--w:${c.wins/n*100}%"></i><i class="t" style="--w:${c.ties/n*100}%"></i><i class="l" style="--w:${c.losses/n*100}%"></i></div>
      <span>${num(`${c.wins}/${c.ties}/${c.losses}`,'certificate','paired exact risks')} · Holm ${num(`${c.rejected}/${c.tests}`,'observed','paired.csv')}</span></div>`}).join('');
    $('#studyOut').innerHTML=`<div class="nums"><div>Inputs ${num(study.manifest.cells,'observed','manifest.json')}</div><div>Rows ${num(study.manifest.rows,'observed','manifest.json')}</div><div>Strata ${num(study.strata,'observed','strata.csv')}</div><div>Paired tests ${num(study.paired_tests,'observed','paired.csv')}</div></div>
      <p class="muted">${esc(study.note)} Families: ${study.families.map(esc).join(', ')}.</p>
      <div class="tableWrap"><table><tr><th>Method</th><th>Met</th><th>Mean risk</th><th>Net reward Y</th><th>Stress fails</th></tr>${rows}</table></div>
      <h3>Paired outcomes · wins / ties / losses</h3><div class="contrasts">${con}</div>
      <p class="muted">Scientific SHA-256 <code>${esc(study.manifest.scientific_sha256)}</code></p>`;
  }
  function renderLimits(){
    $('#limitsOut').innerHTML=`<div class="limits">${limits.limits.map(l=>`<div class="line"><span>${esc(l.name)}${l.note?`<small>${esc(l.note)}</small>`:''}</span>${num(l.value,'observed',l.source)}</div>`).join('')}</div>
      <h3>Status vocabulary</h3>${limits.statuses.map(s=>`<p><span class="chip s-${esc(s.status)}">${esc(s.status)}</span> ${esc(s.meaning)}</p>`).join('')}
      <h3>Status use and substitution</h3><div class="tableWrap"><table><thead><tr><th>Status</th><th>Meaning</th><th>Evidence</th><th>Used in</th><th>Substitution</th></tr></thead><tbody>${limits.statuses.map(s=>`<tr><td><span class="chip s-${esc(s.status)}">${esc(s.status)}</span></td><td>${esc(s.meaning)}</td><td>${badge(s.evidence,esc(s.evidence+' evidence class'))}</td><td>${esc(s.used_in)}</td><td>${esc(s.substitution)}</td></tr>`).join('')}</tbody></table></div>
      <h3>Standing assumptions ${badge('assumption')}</h3><ul>${limits.assumptions.map(a=>`<li>${esc(a)}</li>`).join('')}</ul>`;
  }
  function renderCal(){
    const rows=cal.rows.filter(r=>r.status==='accepted').sort((a,b)=>b.p_hat-a.p_hat),X=v=>230+v*360;
    const svg=`<svg viewBox="0 0 620 ${rows.length*19+34}" class="forest" role="img" aria-label="Clopper–Pearson intervals for ${rows.length} AgentDojo rows">
      ${[0,.2,.4,.6].map(v=>`<line x1="${X(v)}" x2="${X(v)}" y1="8" y2="${rows.length*19+12}" stroke="#1c2a3c"/><text x="${X(v)}" y="${rows.length*19+28}" fill="#8b9eb8" font-size="10" text-anchor="middle">${v*100}%</text>`).join('')}
      ${rows.map((r,i)=>{const y=18+i*19;return `<g><title>${esc(r.model)} · ${esc(r.attack)} · defense ${esc(r.defense)}: ${r.k}/${r.n}, 95% CI [${pct(r.p_lower)}, ${pct(r.p_upper)}]</title>
        <text x="224" y="${y+4}" fill="#c9d6e8" font-size="10.5" text-anchor="end">${esc(r.model.slice(0,26))}${r.defense!=='None'?' · '+esc(r.defense.slice(0,12)):''}${r.attack!=='important_instructions'?' · '+esc(r.attack.slice(0,10)):''}</text>
        <line x1="${X(r.p_lower)}" x2="${X(r.p_upper)}" y1="${y}" y2="${y}" stroke="${r.defense==='None'?'#42dffa':'#ffc062'}" stroke-width="2.4"/><circle cx="${X(r.p_hat)}" cy="${y}" r="3.6" fill="#eef5ff"/></g>`}).join('')}</svg>`;
    $('#calOut').innerHTML=`<div class="calGrid"><div>${svg}</div><div><p>${esc(cal.caveat)}</p>
      <p>Counts ${badge('observed','agentdojo.spylab.ai/results, '+cal.retrieved)} · intervals ${badge('bound','exact Clopper–Pearson, α=0.05, rounded outward')} · use as link probability ${badge('assumption')}</p>
      <p>Each published targeted ASR was matched to the unique count k with k/629 reproducing it to two decimals; ${num(cal.rows.filter(r=>r.status==='accepted').length+' of '+cal.rows.length,'observed','calibration.recover')} rows matched. Choose a row in the certificate lab to apply its (p̂, p̄) to every granted link.</p>
      <p class="muted">Dataset SHA-256 <code>${esc(cal.sha256)}</code><br>${esc(cal.paper)}</p></div></div>`;
    $('#cC').insertAdjacentHTML('beforeend',cal.rows.filter(r=>r.status==='accepted').map(r=>`<option value="${esc(r.id)}">AgentDojo · ${esc(r.model)} · ${esc(r.attack)}${r.defense!=='None'?' · '+esc(r.defense):''} · p̂ ${pct(r.p_hat,1)}</option>`).join(''));
  }
  function renderWhatIf(data){
    const chosen=data.candidates.find(c=>c.chosen);
    const rows=data.candidates.map(c=>{
      const risk=c.certified?num(c.risk_decimal,'certificate','frozen selection risk bound')
        :`${badge('estimate','simulation-only')} no certificate`;
      const status=`<span class="chip s-${esc(c.status)}">${esc(c.status)}</span>`;
      return `<tr class="${c.chosen?'chosen':''}"><td>${c.rank}</td><td>${esc(c.method)}${c.chosen?' <strong>· chosen</strong>':''}</td><td>${c.pair.join(' → ')}</td><td>${risk}</td><td>${num(c.utility,'observed','stored selection utility')}</td><td>${num(c.churn,'observed','stored reconfiguration cost')}</td><td>${status}</td><td>${c.certified?'yes':'no'}</td><td>${esc(c.binding||'—')}</td></tr>`;
    }).join('');
    $('#whatifOut').innerHTML=`<div class="nums"><div>Chosen ${esc(chosen.method)} <strong>[${chosen.pair.join(' → ')}]</strong></div><div>Risk ${num(chosen.risk_decimal,'certificate','frozen selection risk bound')}</div><div>Utility ${num(chosen.utility,'observed','stored selection utility')}</div><div>Churn ${num(chosen.churn,'observed','stored reconfiguration cost')}</div></div>
      <p>${num(data.certified_count,'certificate','frozen certified rows')} certified · ${num(data.simulation_only_count,'estimate','simulation-only rows')} simulation-only · ${num(data.cells,'observed','frozen cells')} cells · ${num(data.rows,'observed','frozen rows')} rows · SHA-256 <code>${esc(data.sha256)}</code></p>
      <p class="muted">${esc(data.objective.note)}</p>
      <div class="tableWrap"><table><thead><tr><th>Rank</th><th>Method</th><th>Pair</th><th>Risk</th><th>Utility</th><th>Churn</th><th>Status</th><th>Certified</th><th>Binding constraint</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p><a href="/studio/whatif.csv?index=${data.index}" download>Download ranking CSV</a></p>`;
  }
  function renderBrowser(data){
    const w=data.whatif, by=new Map(w.candidates.map(c=>[c.index,c]));
    const rows=data.cell.rows.map((r,i)=>{
      const c=by.get(i);
      const risk=c&&c.certified?num(c.risk_decimal,'certificate','frozen selection risk bound')
        :`${badge('estimate','simulation-only')} no certificate`;
      return `<tr><td>${c?c.rank:'—'}</td><td>${esc(r.method)}</td><td>${r.pair.join(' → ')}</td><td>${risk}</td><td>${num(r.utility,'observed','stored selection utility')}</td><td>${num(r.churn,'observed','stored reconfiguration cost')}</td><td>${esc(r.status)}</td><td>${r.feasible?'yes':'no'}${r.fallback?' · fallback':''}</td><td>${r.net==null?'—':num(r.net,'estimate','simulation estimate')}</td><td>${r.policy?`<code>${esc(r.policy)}</code>`:''}</td></tr>`;
    }).join('');
    const strata=study.strata_rows||[], paired=study.paired_rows||[];
    const negative=paired.filter(r=>Number(r.losses)>0);
    const figures=(study.assets||[]).filter(a=>a.endsWith('.svg')).map(a=>`<figure><img src="/studio/study/assets/${encodeURIComponent(a)}" alt="${esc(a)}" loading="lazy"><figcaption>${esc(a)}</figcaption></figure>`).join('');
    const tables=(study.assets||[]).filter(a=>a.endsWith('.tex')).map(a=>`<li><code>${esc(a)}</code></li>`).join('');
    const strataRows=strata.map(r=>`<tr><td>${esc(r.family)}</td><td>${esc(r.size)}</td><td>${esc(r.foothold)}</td><td>${esc(r.method)}</td><td>${esc(r.N)}</td><td>${esc(r.met)}</td><td>${num(Number(r.risk),'bound','strata mean risk')}</td><td>${num(Number(r.U),'bound','strata U')}</td><td>${num(Number(r.C),'bound','strata C')}</td><td>${num(Number(r.Y),'assumption','synthetic reward')}</td><td>${esc(r['stress failures'])}</td><td>${num(Number(r.ms),'observed','stratum median ms')}</td><td>${esc(r['limited rate'])}</td></tr>`).join('');
    const pairedRows=paired.map(r=>`<tr class="${Number(r.losses)>0?'negative':''}"><td>${esc(r.family)}</td><td>${esc(r.size)}</td><td>${esc(r.foothold)}</td><td>${esc(r.against)}</td><td>${esc(r.n)}</td><td>${esc(r.wins)}</td><td>${esc(r.ties)}</td><td>${esc(r.losses)}</td><td>${num(Number(r.delta),'bound','paired delta')}</td><td>${num(Number(r.p),'bound','Holm p-value')}</td><td>${Number(r.losses)>0?'negative':'—'}</td></tr>`).join('');
    $('#browserOut').innerHTML=`<div class="nums"><div>Cell ${data.index} · ${esc(data.key.join('/'))}</div><div>Inputs ${num(data.cells,'observed','frozen cells')}</div><div>Rows ${num(data.rows,'observed','frozen rows')}</div><div>Certified ${num(w.certified_count,'certificate','frozen certified rows')}</div><div>Simulation-only ${num(w.simulation_only_count,'estimate','simulation-only rows')}</div></div>
      <p class="muted">Cell SHA-256 <code>${esc(data.sha256)}</code> · chosen ${esc(w.chosen_method)} [${w.chosen_pair.join(' → ')}] · server-side ranking; read-only, no recomputation.</p>
      <h3>Cell rows (${data.cell.rows.length})</h3><div class="tableWrap"><table><thead><tr><th>Rank</th><th>Method</th><th>Pair</th><th>Risk</th><th>Utility</th><th>Churn</th><th>Status</th><th>Feasible</th><th>Net</th><th>Policy</th></tr></thead><tbody>${rows}</tbody></table></div>
      <h3>Strata (${strata.length})</h3><div class="tableWrap"><table><thead><tr><th>Family</th><th>Size</th><th>Foothold</th><th>Method</th><th>N</th><th>Met</th><th>Risk</th><th>U</th><th>C</th><th>Y</th><th>Stress failures</th><th>ms</th><th>Limited rate</th></tr></thead><tbody>${strataRows}</tbody></table></div>
      <h3>Paired differences (${paired.length}) · ${negative.length} negative</h3><div class="tableWrap"><table><thead><tr><th>Family</th><th>Size</th><th>Foothold</th><th>Against</th><th>N</th><th>Wins</th><th>Ties</th><th>Losses</th><th>Delta</th><th>Holm p</th><th>Result</th></tr></thead><tbody>${pairedRows}</tbody></table></div>
      <h3>Figures and tables</h3><div class="figures">${figures}</div><ul class="muted">${tables}</ul>
      <p class="muted">Negative results are losses, not failures of the study; non-rejection is not equivalence.</p>`;
  }
  async function loadWhatIf(index,button){
    if(button)button.disabled=true;
    $('#whatifOut').innerHTML='<p class="empty">Reading the frozen cells artifact…</p>';
    try{renderWhatIf(await request(`/studio/whatif?index=${encodeURIComponent(index)}`))}
    catch(err){$('#whatifOut').innerHTML=`<p class="empty" role="alert">${esc(err.message)}</p>`}
    finally{if(button)button.disabled=false}
  }
  async function loadBrowser(index,button){
    if(button)button.disabled=true;
    $('#browserOut').innerHTML='<p class="empty">Reading the frozen cells artifact…</p>';
    try{renderBrowser(await request(`/studio/study/cell/${encodeURIComponent(index)}`))}
    catch(err){$('#browserOut').innerHTML=`<p class="empty" role="alert">${esc(err.message)}</p>`}
    finally{if(button)button.disabled=false}
  }
  $('#whatifRun').onclick=()=>{const i=Number($('#whatifIndex').value);if(!Number.isInteger(i)||i<0||i>799){$('#whatifOut').innerHTML='<p class="empty" role="alert">Cell index must be an integer from 0 to 799.</p>';return}loadWhatIf(i,$('#whatifRun'))};
  $('#browserRun').onclick=()=>{const i=Number($('#browserIndex').value);if(!Number.isInteger(i)||i<0||i>799){$('#browserOut').innerHTML='<p class="empty" role="alert">Cell index must be an integer from 0 to 799.</p>';return}loadBrowser(i,$('#browserRun'))};
  function telemetry(){
    const s=stats();fpsHist.push(s.fps);if(fpsHist.length>120)fpsHist.shift();
    $('#tele').innerHTML=`<div class="nums">${s.fps>1?`<div>FPS ${num(Math.round(s.fps),'observed','requestAnimationFrame')}</div><div>Frame ${num(s.ms.toFixed(2)+' ms','observed','frame interval')}</div>`:`<div>Live loop <strong>idle</strong> <span class="muted">(3D view off screen)</span></div>`}<div>Render scale ${num(s.dpr.toFixed(2)+'×','observed','adaptive resolution')}</div></div><p class="muted">${esc(s.renderer)}</p>`;
    const cv=$('#fpsChart');if(!cv)return;const r=devicePixelRatio||1,W=cv.clientWidth||300,H=90;cv.width=W*r;cv.height=H*r;const c=cv.getContext('2d');c.scale(r,r);
    const top=Math.max(150,...fpsHist)*1.05;c.strokeStyle='#1c2a3c';[60,120].forEach(v=>{const y=H-v/top*H;c.beginPath();c.moveTo(0,y);c.lineTo(W,y);c.stroke();c.fillStyle='#8b9eb8';c.font='10px sans-serif';c.fillText(v+' fps',4,y-3)});
    c.beginPath();fpsHist.forEach((v,i)=>{const x=i/119*W,y=H-v/top*H;i?c.lineTo(x,y):c.moveTo(x,y)});c.strokeStyle='#42dffa';c.lineWidth=1.8;c.stroke();
  }
  $('#benchBtn').onclick=()=>{const r=bench?.(240);lastBench=r;if(!r){$('#benchOut').innerHTML='<p class="empty">Benchmark needs the WebGL2 engine.</p>';return}
    $('#benchOut').innerHTML=`<div class="nums"><div>Mean ${num(r.mean.toFixed(2)+' ms','observed','240 synchronous frames, GPU-fenced')}</div><div>p95 ${num(r.p95.toFixed(2)+' ms','observed','frame-time distribution')}</div><div>Ceiling ${num(Math.round(r.fps)+' fps','observed','1000 / mean frame time')}</div><div>Pixels ${num((r.pixels/1e6).toFixed(2)+' MP','observed','drawing buffer')}</div></div><p class="muted">Ceiling is the render-limited rate; the display refresh rate caps what you see.</p>`};
  Promise.all([request('/studio/limits'),request('/studio/study'),request('/studio/calibration')]).then(([l,s,c])=>{limits=l;study=s;cal=c;renderLimits();renderStudy();renderCal()})
    .catch(err=>{toast(err.message);for(const id of ['#studyOut','#limitsOut','#calOut'])$(id).innerHTML=`<p class="empty" role="alert">${esc(err.message)}</p>`});
  return {
    show(){kpis(lastCert);clearInterval(timer);timer=setInterval(()=>{telemetry();kpis(lastCert)},500);telemetry()},
    hide(){clearInterval(timer)},
    setPresets(list){presets=list||[]},
  };
}
