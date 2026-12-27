import {icon} from './icons.js';
import {scene} from './scene.js';
import {mountDashboard,badge,num} from './dashboard.js';
const $=id=>document.getElementById(id), clone=structuredClone;
// Keep editable configuration separate from the last evaluated trajectory.
const pct=n=>(n*100).toFixed(1)+'%',pad=n=>String(n).padStart(2,'0');
const esc=s=>String(s).replace(/[&<>\x22\x27]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let presets,run,cfg,token,step=0,playing=false,timer,toastTimer,edit=false,selected=-1,filter=0,custom=null,busy=false;
const graph=scene($('scene'),inspect,()=> {
  if(edit) {
    $('guide').textContent='Draft · Run to evaluate';
    if(cfg.name!=='Custom network')markDirty()
  }
});

function toast(s) {
  clearTimeout(toastTimer);
  $('toast').textContent=s;
  $('toast').hidden=false;
  toastTimer=setTimeout(()=>$('toast').hidden=true,4000)
}

function showModal(name,content) {
  pause();
  $('modalTitle').textContent=name;
  $('body').innerHTML=content;
  $('modal').showModal()
}

function markTab(page) {
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.page===page))
}
$('close').onclick=()=>$('modal').close();
$('modal').onclose=()=>markTab($('dash').hidden?(edit?'editor':'sim'):'dash');
$('modal').onclick=e=> {
  if(e.target===$('modal'))$('modal').close()
};

async function request(path,data) {
  const res=await fetch(path,data?{method:'POST',headers:{'Content-Type':'application/json','X-Studio-Token':token},body:JSON.stringify(data)}:{});
  if(!res.headers.get('content-type')?.includes('json'))throw Error('Engine unavailable. Check the local server.');
  const reply=await res.json();
  if(!res.ok)throw Error(reply.error||'Request failed');
  return reply;
}

function download(data,name) {
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  a.download=name+'.json';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}

function budget() {
  const val=$('budget').value;
  $('budgetText').value=val+'%';
  $('budget').style.setProperty('--value',`${(val-1)/99*100}%`)
}
$('budget').oninput=budget;
$('random').onclick=()=> {
  $('seed').value=crypto.getRandomValues(new Uint32Array(1))[0]%1000000
};

function setup(c) {
  cfg=clone(c);
  for(const k of ['steps','seed','budget','policy'])$(k).value=c[k];
  budget();
  const index=presets.findIndex(x=>x.name===c.name&&JSON.stringify(x.nodes)===JSON.stringify(c.nodes)&&JSON.stringify(x.edges)===JSON.stringify(c.edges));
  if(index<0)custom=clone(c);
  $('preset').replaceChildren(...[...presets,...(custom?[custom]:[])].map((p,i)=>new Option(i===presets.length?'Custom · '+p.name:p.name,i)));
  $('preset').value=index<0?presets.length:index;
}

function settings() {
  return {...clone(cfg),steps:+$('steps').value,seed:+$('seed').value,budget:+$('budget').value,policy:$('policy').value}
}
$('preset').onchange=()=> {
  const p=presets[+$('preset').value]||custom;
  setup({...clone(p),...Object.fromEntries(['steps','seed','budget','policy'].map(k=>[k,settings()[k]]))});
  if(edit) {
    selected=-1;
    display()
  }
};
$('defaults').onclick=()=> {
  setup(presets[0]);
  selected=-1;
  if(edit)display();
  toast('Setup reset. Run to apply.')
};

function chart() {
  const {frames,trials,config:c}=run;
  const limit=Math.max(.05,frames.at(-1).hits/trials,c.budget/100)*1.16;
  const y=v=>93-85*v/limit,x=i=>i/c.steps*300;
  const points=frames.map(f=>`${x(f.step)},${y(f.hits/trials)}`).join(' ');
  const target=y(c.budget/100),last=y(frames.at(-1).hits/trials);
  $('plot').innerHTML=`<div class="chartHead"><strong>Vault risk estimate</strong>${badge('estimate',`${trials} Monte Carlo trajectories, ±${pct(run.half_width)} Hoeffding 95%`)}</div><div data-evidence="estimate"><svg viewBox="0 0 300 116" preserveAspectRatio="none" role="img" aria-label="Cumulative vault risk by step, dashed line at ${c.budget}%"><defs><linearGradient id="area" x1="0" x2="0" y1="0" y2="1"><stop stop-color="#24d8ff" stop-opacity=".32"/><stop offset="1" stop-color="#24d8ff" stop-opacity=".01"/></linearGradient></defs>
  ${[28,50,72,94].map(v=>`<path stroke="#203044" d="M0 ${v}h300"/>`).join('')}
  <path d="M0 94 L${points} L300 94Z" fill="url(#area)"/><polyline fill="none" stroke="#43e2fe" stroke-width="2.1" points="${points}"/><circle cx="300" cy="${last}" r="3" fill="#5feaff"/>
  <path d="M0 ${target}h300" stroke="#ffb563" stroke-width="1.15" stroke-dasharray="5 4"/><text x="0" y="${target-5}" font-size="11" fill="#f5b963">Budget ${c.budget}%</text>
  ${[0,.25,.5,.75,1].map((v,i)=>`<text x="${v*300}" text-anchor="${i===0?'start':i===4?'end':'middle'}" y="111" font-size="11" fill="#8b9eb8">${Math.round(c.steps*v)}</text>`).join('')}
  <path d="M${x(step)} 6V94" stroke="#7eacc877" stroke-dasharray="2 3"/><circle cx="${x(step)}" cy="${y(frames[step].hits/trials)}" r="4" stroke="#d4fdff" fill="#24b3ef"/></svg></div><figcaption class="muted">Monte Carlo estimate, not a certificate. Thresholds apply to point estimates only.</figcaption>`;
}

function renderLog() {
  $('logEvidence').innerHTML=badge('estimate','Monte Carlo trajectory, step risk');
  $('log').dataset.evidence='estimate';
  const events=[],{nodes,edges}=run.config;
  for(const f of run.frames.slice(0,step+1).reverse()) {
    const fresh=f.compromised.filter(i=>!run.frames[f.step-1]?.compromised.includes(i));
    for(const i of fresh)events.push([f.step,'alert',f.step?'Compromise':'Initial state',`${esc(nodes[i].name)} ${f.step?'became compromised':'set as initial foothold'}`]);
    if(f.step)events.push([f.step,'info','Propagation',`${f.attempts.length} active attempts · ${f.fired.length} successful · ${fresh.length} new compromises`]);
    if(f.step===0)events.push([0,'guard','Allocation',`${esc(run.config.policy)} · ${run.grants.length} of ${edges.length} links granted`]);
  }
  const f=run.frames[step],vault=f.compromised.some(i=>nodes[i].type==='vault');
  events.unshift([step,vault?'alert':'safe','Vault check',`${vault?'Protected event observed':'No protected event observed'} · step risk ${pct(f.hits/run.trials)}`]);
  $('log').innerHTML=events.filter(([,kind])=>!filter||(filter===1?kind==='alert':kind==='guard')).map(([t,k,title,msg])=>`<div class="event"><time>T+${pad(t)}</time><span class="tag ${k}">${title}</span><span>${msg}</span><button data-step="${t}" title="Jump to step ${t}">↗</button></div>`).join('');
}
$('log').onclick=e=> {
  const b=e.target.closest('[data-step]');
  if(b) {
    pause();
    seek(+b.dataset.step)
  }
};
$('filter').onclick=()=> {
  filter=(filter+1)%3;
  $('filter').lastElementChild.textContent=['All events','Compromise','Allocation'][filter];
  renderLog()
};
$('save').onclick=()=>download(run,'rbco-'+(run.id?.slice(0,8)||'demo'));

function display() {
  if(!run)return;
  const f=run.frames[step],control=run.controller&&!edit;
  const {nodes,edges,name}=edit?cfg:control?{...run.config,edges:f.edges}:run.config;
  const grants=control?f.grants:run.grants;
  $('filter').hidden=!!run.controller;
  $('save').title=run.controller?'Download spatial replay JSON':'Download run JSON';
  $('counts').innerHTML=num(`${nodes.length} nodes  ·  ${edges.length} links  ·  ${name}`,'observed','graph topology and active grants');
  $('graphTitle').textContent=edit?'Network editor':'Network topology';
  const frame=edit?{compromised:nodes.flatMap((n,i)=>n.initial?[i]:[]),attempts:[],fired:[]}:f;
  graph.show({nodes,edges,frame,playing,edit,selected,grants:edit?edges.map((_,i)=>i):grants});
  $('transport').hidden=edit;
  $('guide').hidden=!edit;
  $('time').value=step;
  $('time').style.setProperty('--value',step/run.config.steps*100+'%');
  $('at').textContent=pad(step);
  $('stepEvidence').innerHTML=badge('observed','simulation frame');
  $('play').innerHTML=icon(playing?'pause':'play');
  if(run.controller) {
    controllerDisplay();
    return
  }
  document.querySelector('.monitor .sub').textContent='Estimated vault risk · full horizon';
  const estimate=run.frames.at(-1).hits/run.trials,ok=estimate<=run.config.budget/100;
  $('estimate').textContent=pct(estimate);
  $('verdict').textContent=ok?'Within budget':'Over budget';
  $('verdict').className=ok?'':'bad';
  $('estBadge').innerHTML=badge('estimate',`${run.trials} Monte Carlo trials, ±${pct(run.half_width)} Hoeffding 95%`);
  $('metrics').innerHTML=[['alert','Compromised',`${f.compromised.length} / ${run.config.nodes.length}`,'bad','observed','this frame, compromised nodes'],['link','Active links',`${run.grants.length} / ${run.config.edges.length}`,'','observed','this frame, granted links'],['vault','Vault status',f.compromised.some(i=>run.config.nodes[i].type==='vault')?'Compromised':'Intact',f.compromised.some(i=>run.config.nodes[i].type==='vault')?'bad':'good','observed','this frame, vault membership']].map(([ic,label,value,color,cls,source])=>`<div class="line"><span>${icon(ic)}${label}</span><strong class="${color}" data-num="1">${esc(value)}</strong>${badge(cls,source)}</div>`).join('');
  chart();
  renderLog();
}

function seek(value) {
  if(!run||edit)return;
  step=Math.min(run.config.steps,Math.max(0,value));
  display()
}

function pause() {
  playing=false;
  clearTimeout(timer);
  if(run)display()
}

function play() {
  if(!run||edit)return;
  if(playing)return pause();
  if(step===run.config.steps)step=0;
  playing=true;
  display();
  function tick() {
    timer=setTimeout(()=> {
      if(step>=run.config.steps)return pause();
      seek(step+1);
      tick()
    },1200/parseFloat($('speed').value))
  }
  tick()
}
$('play').onclick=play;
$('back').onclick=()=> {
  pause();
  seek(step-1)
};
$('forward').onclick=()=> {
  pause();
  seek(step+1)
};
$('time').oninput=e=> {
  const t=+e.target.value;
  pause();
  seek(t)
};
$('expand').onclick=async()=> {
  const stage=$('stage');
  if(document.fullscreenElement)return document.exitFullscreen();
  if(!stage.classList.contains('full')) {
    try {
      await stage.requestFullscreen();
      return
    }
    catch {
    }
  }
  stage.classList.toggle('full')
};
window.onkeydown=e=> {
  if($('modal').open||/INPUT|SELECT|BUTTON/.test(e.target.tagName))return;
  const k=e.key.toLowerCase();
  if(k===' ') {
    e.preventDefault();
    play()
  }
  if(k==='arrowright')$('forward').click();
  if(k==='arrowleft')$('back').click();
  if(k==='c')$('orbit').click();
  if(k==='f')$('expand').click();
  if(k==='escape')$('stage').classList.remove('full')
};

function load(data,start=0) {
  pause();
  run=data;
  step=start;
  if(!run.controller)setup(data.config);
  selected=-1;
  editor(false);
  $('time').max=run.config.steps;
  $('end').textContent=pad(run.config.steps);
  $('ticks').innerHTML='<span></span>'.repeat(run.config.steps+1);
  display();
}
$('setup').onsubmit=async e=> {
  e.preventDefault();
  if(busy||!token)return;
  busy=true;
  pause();
  const btn=$('run');
  btn.disabled=true;
  btn.textContent='Simulating…';
  try {
    const data=await request('/studio/run',settings());
    load(data);
    play()
  }
  catch(e) {
    toast(e.message)
  }
  finally {
    busy=false;
    btn.disabled=false;
    btn.innerHTML=icon('play')+'Run simulation'
  }
};

async function details() {
  if(run.controller)return controllerDetails();
  let provenance='';
  if(run.id) {
    try {
      const p=await request('/studio/provenance/'+run.id);
      provenance=`<p>Revision ${num(p.revision,'observed','simulation revision')} · Run SHA-256 ${num(p.run_sha256,'observed','archive id')} · Config SHA-256 ${num(p.config_sha256,'observed','canonical config digest')}</p><p>Seeds ${num(p.seeds.join(', '),'assumption','scenario seeds')} · NumPy ${num(p.numpy,'observed','installed numerical library')} · Python ${num(p.python,'observed','interpreter')}</p><p>Reproduction: <code>${esc(p.reproduction.command)}</code></p>`;
    } catch(e) { provenance=`<p class="error" role="alert">${esc(e.message)}</p>`; }
  } else {
    provenance=`<p>This run is not stored yet. Save it to history to obtain a provenance bundle and reproduction command.</p>`;
  }
  const bundle=run.id?`<a class="button" id="bundle" href="/studio/export/${run.id}" download>Download provenance bundle</a> <button id="verifyBundle">Verify bundle</button><div id="verifyOut" role="status"></div>`:'';
  showModal('Risk evidence',`<h3>${esc(run.config.name)} · ${esc(run.config.policy)}</h3><p>Monte Carlo estimate, not a certificate. The graph shows cumulative vault compromise over ${num(String(run.trials),'estimate','independent evaluation trajectories')} trajectories. The red nodes belong to one separate seeded replay.</p><p>Full-horizon risk: ${num(`${run.frames.at(-1).hits} / ${run.trials} · ${pct(run.frames.at(-1).hits/run.trials)}`,'estimate','point estimate from the evaluation draws')}. Pointwise 95% Hoeffding half-width: ${num('±'+pct(run.half_width,2),'estimate','sampling error bound, not a guarantee')}. Thresholds apply to point estimates only.</p><p>Budget-aware removes the highest probability redundant links until the 128-draw pilot meets the budget or one incoming grant per served node remains. Minimum grants continues to this minimum. Open grants keeps every link.</p><p>Scenario inputs: seed ${num(String(run.config.seed),'assumption','user-selected scenario seed')} · ${num(String(run.config.steps),'assumption','scenario horizon')} steps · ${num(`${run.config.budget}%`,'assumption','user-selected risk budget')} budget · NumPy ${num(esc(run.numpy),'observed','installed numerical library')}</p>${provenance}<div class="actions"><button class="primary" id="json">Export evidence</button>${bundle}</div>`);
  $('json').onclick=()=>$('save').click()
  if(run.id) {
    $('verifyBundle').onclick=async()=> {
      try {
        const blob=await (await fetch('/studio/export/'+run.id)).blob();
        const reply=await fetch('/studio/export/'+run.id+'/verify',{method:'POST',headers:{'Content-Type':'application/zip','X-Studio-Token':token},body:blob});
        const out=await reply.json();
        $('verifyOut').textContent=out.ok?'Bundle verified':'Verification failed: '+(out.error||'unknown error');
      } catch(e) { $('verifyOut').textContent=e.message; }
    };
  } else {
    $('json').textContent='Save to history';
    $('json').onclick=async()=> {
      try {
        const saved=await request('/studio/run',run.config);
        run=saved;
        $('modal').close();
        details();
      } catch(e) { toast(e.message); }
    };
  }
}
$('details').onclick=details;
$('help').onclick=()=>showModal('Simulation guide',`<h3>Explore the network</h3><p>Drag to orbit, scroll to zoom and click a node to inspect it. The camera button starts cinematic orbit. Solid arrows are active grants, dashed links are withheld. Red routes are recorded attempts, not necessarily successful. Glowing pulses repeat those attempts during playback.</p><p>Space · play / pause &nbsp; ← → · step &nbsp; C · orbit &nbsp; F · fullscreen</p><h3>Build and compare</h3><p>Open Network editor to move nodes in 2D, change roles, set a foothold, or connect nodes. Run simulation to evaluate your draft. Experiments compares policies with the same seed streams.</p><p>This is an exploratory synthetic M1 simulator, separate from the frozen study. Use the risk information button for assumptions. Saved CLI controller runs are available in <a href="/classic" target="_blank">Classic replay ↗</a>.</p>`);

function editor(enable) {
  if(enable&&run.controller) {
    toast('Controller logs are read-only. Run a studio simulation first.');
    markTab('sim');
    return
  }
  pause();
  edit=enable;
  markTab(edit?'editor':'sim');
  selected=-1;
  graph.dimensions(edit);
  $('guide').textContent='Draft · Drag to move, click to edit';
  $('tools').hidden=!edit;
  $('setup').parentNode.querySelector('h2').innerHTML=icon('sliders')+(edit?'Draft setup':'Simulation setup');
  $('details').parentElement.querySelector('h2').innerHTML=icon('pulse')+(edit?'Previous run':'Risk monitor');
  display();
}
$('world').insertAdjacentHTML('afterend',`<div id="tools" hidden><button id="add">${icon('plus')}Add node</button><button id="connect">${icon('link')}Edit links</button><button id="nameGraph">${icon('network')}Save draft</button><button id="undoEdit">${icon('undo')}Revert</button></div>`);

function markDirty() {
  if(presets.some(p=>p.name===cfg.name))cfg.name='Custom network';
  custom=clone(settings());
  setup(custom);
  display()
}
$('undoEdit').onclick=()=> {
  setup(run.config);
  selected=-1;
  display()
};
$('nameGraph').onclick=()=> {
  showModal('Save network draft',`<label>Network name<input id="draftName" maxlength="32" value="${esc(cfg.name)}"></label><p>Stored in this browser. Restore from Run history.</p><button class="primary" id="keep">Save draft</button>`);
  $('keep').onclick=()=> {
    const text=$('draftName').value.trim();
    if(!text||!/^[\w .-]+$/.test(text))return $('draftName').focus();
    cfg.name=text;
    custom=settings();
    try {
      localStorage.setItem('rbco-draft',JSON.stringify(custom))
    }
    catch {
      return toast('Browser storage is unavailable')
    }
    setup(custom);
    $('modal').close();
    display();
    toast('Draft saved in this browser')
  }
};

function inspect(i) {
  if(edit)return editNode(i);
  if(run.controller)return controllerDetails();
  const c=run.config,n=c.nodes[i],f=run.frames[step],status=f.compromised.includes(i)?'Compromised':'Healthy';
  const links=c.edges.map(([a,b,p],j)=>[a,b,p,j]).filter(([a,b])=>a===i||b===i);
  showModal(`${n.name} · ${n.type}`,`<p>Step ${num(String(step),'observed','current frame')} · <strong class="${status==='Healthy'?'good':'bad'}" data-num="1">${status}</strong>${badge('observed','this frame, node status')}${n.initial?' · Initial foothold':''}</p>
    <table><tr><th>Link</th><th>Probability</th><th>Event</th></tr>${links.map(([a,b,p,j])=>`<tr><td>${esc(c.nodes[a].name)} → ${esc(c.nodes[b].name)}</td><td>${num(pct(p),'assumption','scenario link probability')}</td><td>${!run.grants.includes(j)?'Withheld':f.fired.includes(j)?'Success':f.attempts.includes(j)?'Failed':'Idle'}${badge('observed','this frame, link event')}</td></tr>`).join('')}</table><button id="goEdit" class="primary">Edit this network</button>`);
  $('goEdit').onclick=()=> {
    $('modal').close();
    setup(c);
    editor(true);
    editNode(i)
  };
}

function editNode(i) {
  const node=cfg.nodes[i],fresh=!node;
  if(fresh&&cfg.nodes.length===24)return toast('Maximum 24 nodes');
  selected=i;
  display();
  showModal(fresh?'Add node':'Edit node',`<form id="nodeForm"><label>Node name<input id="nodeName" pattern="[a-zA-Z0-9 ._\\x2D]+" required maxlength="32" value="${esc(node?.name||'Node '+(i+1))}"></label><label>Node type<select id="kind">${['agent','tool','gateway','database','vault'].map(t=>`<option ${node?.type===t?'selected':''}>${t}</option>`).join('')}</select></label><label class="check"><input type="checkbox" id="initial" ${node?.initial?'checked':''}> Initially compromised</label><div id="validation" class="bad"></div><div class="pair">${fresh?'':'<button class="secondary bad" type="button" id="remove">Remove node</button>'}<button class="primary">${fresh?'Add node':'Apply changes'}</button></div></form>`);
  $('nodeForm').onsubmit=e=> {
    e.preventDefault();
    const name=$('nodeName').value.trim();
    if(!name||cfg.nodes.some((v,k)=>k!==i&&v.name===name))return $('validation').textContent='Use a unique name.';
    cfg.nodes[i]={...(node||{x:0,y:0,z:0}),name,type:$('kind').value,initial:$('initial').checked};
    $('modal').close();
    markDirty()
  };
  if(node)$('remove').onclick=()=> {
    cfg.nodes.splice(i,1);
    cfg.edges=cfg.edges.filter(([a,b])=>a!==i&&b!==i).map(([a,b,p])=>[a-(a>i),b-(b>i),p]);
    selected=-1;
    $('modal').close();
    markDirty()
  };
}
$('add').onclick=()=>editNode(cfg.nodes.length);
$('connect').onclick=()=> {
  const options=cfg.nodes.map((n,i)=>`<option value="${i}">${esc(n.name)}</option>`).join('');
  showModal('Directed links',`<div class="listHead"><span>Directed links</span>${badge('assumption','scenario link probabilities')}</div><p>Choose a pair to add or update its probability per step.</p><form id="edgeForm"><div class="pair"><label>From<select id="from">${options}</select></label><label>To<select id="to">${options}</select></label></div><div class="pair"><label>Probability (%)<input type="number" id="prob" value="10" min="0" max="100" step="any" required></label><button class="primary">Apply link</button></div><div id="validation" class="bad"></div></form><div id="edges" data-evidence="assumption"></div>`);
  $('to').selectedIndex=1;
  function list() {
    $('edges').innerHTML=cfg.edges.map(([a,b,p],i)=>`<div class="line"><button data-idx="${i}">${esc(cfg.nodes[a].name)} → ${esc(cfg.nodes[b].name)} · ${pct(p)}</button><button data-del="${i}" title="Delete link">${icon('x')}</button></div>`).join('')
  }
  list();
  $('edges').onclick=e=> {
    const b=e.target.closest('button');
    if(!b)return;
    if(b.dataset.del!=null) {
      cfg.edges.splice(+b.dataset.del,1);
      markDirty();
      list()
    }
    else {
      const [a,t,p]=cfg.edges[+b.dataset.idx];
      $('from').value=a;
      $('to').value=t;
      $('prob').value=+(100*p).toFixed(6);
      $('prob').focus()
    }
  };
  $('edgeForm').onsubmit=e=> {
    e.preventDefault();
    const a=+$('from').value,b=+$('to').value,p=+$('prob').value/100;
    if(a===b||!cfg.nodes[a]||!cfg.nodes[b])return $('validation').textContent='Choose two different nodes.';
    const found=cfg.edges.find(l=>l[0]===a&&l[1]===b);
    if(found)found[2]=p;
    else if(cfg.edges.length<64)cfg.edges.push([a,b,p]);
    else return $('validation').textContent='Maximum 64 links.';
    $('validation').textContent='';
    markDirty();
    list()
  };
};

function historyPage() {
  showModal('Run history',`<div class="actions"><a href="/classic" target="_blank">Classic controller logs ↗</a><button id="restore" class="secondary">Restore draft</button></div><h3>Controller replay</h3><p>Launch a controller with the setup seed and budget, or select a saved CLI trajectory. ${badge('observed','event-log metadata')} ${badge('bound','decision-local risk bounds')}</p><div class="pair"><select id="family" aria-label="Controller family"><option>chain</option><option>mesh</option></select><button id="launch" class="secondary">Run controller</button></div><div id="controllers"></div><br><h3>Studio simulations</h3><p>Last 100 unique studio runs · select a row to replay ${badge('observed','stored run metadata')} ${badge('estimate','replay risk')}</p><div id="runs">Loading…</div>`);
  $('restore').onclick=()=> {
    const saved=localStorage.getItem('rbco-draft');
    if(!saved)return $('restore').textContent='No saved draft';
    $('modal').close();
    setup(JSON.parse(saved));
    editor(true)
  };
  controllerActions();
  const box=$('runs');
  request('/studio/history').then(rows=> {
    box.innerHTML=rows.map(r=>`<button class="hist" data-id="${r.id}"><span>${esc(r.name)} · ${esc(r.policy)}<br><small>Seed ${r.seed} · ${new Date(r.time*1000).toLocaleString()}</small></span><strong data-num="1">${pct(r.risk)}</strong>${badge('estimate','stored archive run, final frame')}</button>`).join('')||'Run a simulation to start your history.';
    box.onclick=async e=> {
      const key=e.target.closest('button')?.dataset.id;
      if(!key)return;
      try {
        const data=await request('/studio/runs/'+key);
        $('modal').close();
        load(data,data.config.steps)
      }
      catch(err) {
        box.textContent=err.message
      }
    };
  }).catch(err=>box.textContent=err.message);
}

function experiments() {
  const c=settings();
  showModal('Experiment studio',`<p>${esc(c.name)} · ${c.steps} steps · ${c.budget}% budget · first seed ${c.seed}</p><p>Compare all three policies using paired random streams. Each result uses 1,024 evaluation trials. Estimates are not certificates.</p><label>Number of consecutive seeds<select id="batch"><option>1</option><option>3</option><option>5</option><option>10</option></select></label><button class="primary" id="compare">Start comparison</button><button id="jobRun" class="secondary">Run server job (12 seeds)</button><button id="jobCancel" class="secondary" disabled>Cancel job</button><div id="progress" aria-live="polite"></div><div id="jobStatus" aria-live="polite"></div><div id="results"></div><div id="export"></div>`);
  let cancel=false;
  const button=$('compare'),box=$('results'),progress=$('progress'),out=$('export');
  const jobButton=$('jobRun'),jobCancel=$('jobCancel'),jobStatus=$('jobStatus');
  let jobId=null,jobTimer=null;
  $('modal').addEventListener('close',()=>{cancel=true;if(jobTimer)clearInterval(jobTimer);},{once:true});
  button.onclick=async()=> {
    if(busy) {
      cancel=true;
      return
    }
    if(c.seed+(+$('batch').value)>1000000) {
      progress.textContent='Choose a smaller starting seed.';
      return
    }
    busy=true;
    cancel=false;
    const rows=[],count=+$('batch').value;
    button.textContent='Stop after current run';
    $('batch').disabled=true;
    out.innerHTML='';
    try {
      for(let i=0;i<count&&!cancel;i++)for(const p of $('policy').options) {
        if(cancel)break;
        progress.innerHTML=`<p>Running ${esc(p.value)} · seed ${c.seed+i}</p><progress value="${rows.length}" max="${3*count}"></progress>`;
        const result=await request('/studio/run',{...c,seed:c.seed+i,policy:p.value});
        rows.push(result);
        box.innerHTML=`<table><tr><th>Policy</th><th>Runs</th><th>Mean risk</th><th>Mean grants</th></tr>${[...$('policy').options].map(o=>{const subset=rows.filter(r=>r.config.policy===o.value);if(!subset.length)return '';return `<tr><td>${esc(o.value)}</td><td>${num(String(subset.length),'observed','completed runs')}</td><td>${num(pct(subset.reduce((s,r)=>s+r.frames.at(-1).hits/r.trials,0)/subset.length,2),'estimate','mean final-frame risk across runs')}</td><td>${num((subset.reduce((s,r)=>s+r.grants.length,0)/subset.length).toFixed(1),'observed','mean granted links')}</td></tr>`}).join('')}</table>`;
        await new Promise(r=>setTimeout(r,60));
      }
      progress.textContent=`${cancel?'Stopped':'Complete'} · ${rows.length} runs saved to history`
    }
    catch(err) {
      progress.textContent=err.message
    }
    finally {
      busy=false;
      button.textContent='Start comparison';
      if($('batch'))$('batch').disabled=false;
      if(rows.length) {
        out.innerHTML='<button class="secondary">Export batch JSON</button>';
        out.firstChild.onclick=()=>download(rows,'rbco-experiments')
      }
    }
  };
  jobButton.onclick=async()=> {
    if(jobId)return;
    jobButton.disabled=true;
    jobCancel.disabled=false;
    jobStatus.textContent='Starting server job…';
    try {
      const job=await request('/studio/job',{config:c,count:12});
      jobId=job.id;
      const tick=async()=> {
        try {
          const current=await request('/studio/job/'+jobId);
          if(current.status==='finished') {
            jobStatus.innerHTML=`<p>Finished · ${num(current.run_ids.length,'observed','stored runs')}</p><div>${current.run_ids.map(id=>`<code>${esc(id.slice(0,16))}…</code> <a href="/studio/runs/${id}">Open</a>`).join(' ')}</div>`;
          } else if(current.status==='cancelled') {
            jobStatus.innerHTML=`<p>Cancelled after ${num(current.completed,'observed','completed runs')} of ${num(current.total,'observed','total runs')}</p>`;
          } else if(current.status==='failed') {
            jobStatus.innerHTML=`<p class="error" role="alert">${esc(current.error||'Job failed')}</p>`;
          } else {
            jobStatus.innerHTML=`<p>Running · ${num(current.completed,'observed','completed runs')} / ${num(current.total,'observed','total runs')} · ${num(Math.round(current.progress*100)+'%','observed','engine-reported progress')}</p><progress value="${current.completed}" max="${current.total}"></progress>`;
          }
          if(['finished','cancelled','failed'].includes(current.status)) {
            jobButton.disabled=false;
            jobCancel.disabled=true;
            clearInterval(jobTimer);
            jobTimer=null;
          } else jobTimer=setInterval(tick,250);
        }
        catch(e) {
          jobStatus.innerHTML=`<p class="error" role="alert">${esc(e.message)}</p>`;
          jobButton.disabled=false;
          jobCancel.disabled=true;
          clearInterval(jobTimer);
          jobTimer=null;
        }
      };
      tick();
    }
    catch(e) {
      jobStatus.innerHTML=`<p class="error" role="alert">${esc(e.message)}</p>`;
      jobButton.disabled=false;
    }
  };
  jobCancel.onclick=async()=> {
    if(!jobId)return;
    jobCancel.disabled=true;
    try {
      const current=await request('/studio/job/'+jobId+'/cancel',{});
      jobStatus.textContent=`Cancel requested · ${current.completed}/${current.total} runs`;
    }
    catch(e) { jobStatus.textContent=e.message; jobCancel.disabled=false; }
  };
}
const dash=mountDashboard({root:$('dash'),request,toast,stats:()=>graph.stats(),bench:n=>graph.bench?.(n),scenario:()=>({cfg:settings(),run}),presets});
function page(showDash) {
  $('dash').hidden=!showDash;
  document.querySelector('main').hidden=showDash;
  if(showDash) {
    pause();
    dash.show()
  }
  else dash.hide()
}
// Deep links for demos: #mission opens mission control, #mission-certify also runs a certificate.
function deepLink() {
  if(!run||!location.hash.startsWith('#mission'))return;
  markTab('dash');
  page(true);
  if(location.hash==='#mission-certify')$('dash').querySelector('#certRun').click()
}
$('certify').onclick=()=> {
  if(!$('setup').reportValidity()||!run)return;
  markTab('dash');
  page(true);
  $('dash').querySelector('#certRun').click()
};
$('nav').onclick=e=> {
  const tab=e.target.closest('button')?.dataset.page;
  if(!tab||!run||busy)return;
  markTab(tab);
  if(tab==='dash') {
    if($('setup').reportValidity())page(true);
    else markTab(edit?'editor':'sim');
    return
  }
  page(false);
  if(tab==='sim'||tab==='editor')editor(tab==='editor');
  else if(tab==='history')historyPage();
  else if($('setup').reportValidity())experiments();
  else markTab(edit?'editor':'sim')
};
window.addEventListener('keydown',e=> {
  if(e.key==='Escape'&&document.fullscreenElement)document.exitFullscreen()
});
request('/studio/bootstrap').then(data=> {
  presets=data.presets;
  dash.setPresets(presets);
  token=data.token;
  load(data.demo,5);
  $('online').textContent='Engine online';
  $('online').className='ok';
  deepLink();
  window.addEventListener('hashchange',deepLink)
}).catch(e=> {
  $('online').textContent='Engine offline';
  toast(e.message)
});
// Controller frames contain decision-local rational bounds, not empirical rates.

function controllerDisplay() {
  const f=run.frames[step],event=f.event,config=run.config;
  const rows=run.frames.slice(1,step+1).reverse().map(({event:e,step:t})=>
  `<div class="event"><time>T+${pad(t)}</time><span class="tag guard">${esc(e.controller_status)}</span><span>Granted ${esc(e.grants.map(g=>g.join(':')).join(', ')||'none')} · churn ${esc(e.reconfiguration_cost)} · utility ${esc(e.task_utility)}</span><button data-step="${t}">↗</button></div>`);
  $('counts').innerHTML=num(`${config.nodes.length} nodes  ·  ${f.edges.length} links  ·  ${config.name}`,'observed','controller topology and active grants');
  $('graphTitle').textContent='Controller replay';
  $('estimate').textContent=event?.risk_upper_bound??'—';
  $('verdict').textContent=event?.risk_evidence_class??'Initial state';
  $('verdict').className='';
  $('estBadge').innerHTML=event?badge('bound','controller log, decision-local look-ahead'):'';
  document.querySelector('.monitor .sub').textContent=event?`Upper bound · ${event.risk_bound_horizon} step look-ahead`:'Advance to see the first decision';
  $('plot').innerHTML=event?`<div class="chartHead"><strong>Decision-local bound</strong>${badge('bound','controller log, horizon-limited')}</div><p>Budget ${esc(event.risk_budget)} · lower bound ${esc(event.risk_lower_bound)}</p><p>${esc(event.certificate_status)}</p>`:'';
  $('metrics').innerHTML=`<div>Compromised: ${num(String(f.compromised.length)+' / '+config.nodes.length,'observed','this replay, compromised nodes')}</div><div>Active links: ${num(String(f.grants.length)+' / '+f.edges.length,'observed','this replay, granted links')}</div><div>Protected event: ${event?.protected_event_observed?'observed':'not observed'}</div>`;
  $('logEvidence').innerHTML=badge('bound','controller log, decision-local rational bounds');
  $('log').dataset.evidence='bound';
  $('log').innerHTML=rows.join('')+'<div class="event"><time>T+00</time>Initial state · validated controller log</div>';
}

function controllerDetails() {
  const event=run.frames[step].event;
  showModal('Controller evidence',`<p>Validated controller log · ${esc(run.id)}. ${badge('observed','event metadata')} ${badge('bound','decision-local risk bounds')} Each bound applies only to the indicated decision horizon. The trajectory is one simulation, not a guarantee.</p><p>Revision: <code>${esc(run.revision)}</code></p>Header SHA-256<br><code>${esc(run.header_sha256)}</code><pre>${esc(JSON.stringify(event||'Initial state',null,2))}</pre><a href="/classic" target="_blank">Open classic replay ↗</a>`);
}

function controllerActions() {
  const list=$('controllers');
  request('/api/event-logs').then(({event_logs})=> {
    for(const log of event_logs) {
      const item=document.createElement('button');
      item.className='hist';
      item.dataset.log=log.event_id;
      item.innerHTML=`${esc(log.event_id)} · seed ${num(String(log.seed),'observed','stored event metadata')} · ${num(String(log.steps),'observed','stored event metadata')} steps ${badge('bound','decision-local bounds, if replayed')}`;
      item.onclick=()=>open('/studio/control/'+encodeURIComponent(log.event_id));
      list.append(item);
    }
  }).catch(e=>list.textContent=e.message);
  async function open(url,data) {
    if(busy)return;
    busy=true;
    try {
      const replay=await request(url,data);
      if($('modal').open&&list.isConnected) {
        $('modal').close();
        load(replay,1)
      }
    }
    catch(e) {
      list.textContent=e.message
    }
    finally {
      busy=false
    }
  }
  $('launch').onclick=()=>open('/studio/control',{family:$('family').value,seed:+$('seed').value,budget:+$('budget').value});
}
