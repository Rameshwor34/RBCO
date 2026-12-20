import {paths} from './icons.js';
const TAU=Math.PI*2,clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
const cyan='#18ccff',coral='#ff5349',purple='#aa70ff';

function radial(c,x,y,r,stops) {
  const g=c.createRadialGradient(x,y,0,x,y,r);
  for(const [k,v] of stops)g.addColorStop(k,v);
  return g
}

function circle(c,x,y,r) {
  c.beginPath();
  c.arc(x,y,r,0,TAU)
}

function halo(c,x,y,r,color) {
  c.fillStyle=radial(c,x,y,r,[[0,color+'85'],[.44,color+'23'],[1,color+'00']]);
  c.fillRect(x-r,y-r,2*r,2*r)
}

function line(c,x,y,u,v) {
  c.beginPath();
  c.moveTo(x,y);
  c.lineTo(u,v);
  c.stroke()
}
// Render glass beads and their latitude bands once at high resolution.

function sprite(color,kind) {
  const img=document.createElement('canvas');
  img.width=img.height=480;
  const c=img.getContext('2d');
  c.translate(240,240);
  c.scale(1.6,1.6);
  halo(c,0,0,150,color);
  c.strokeStyle=color+'73';
  c.lineWidth=1.1;
  circle(c,0,0,67);
  c.stroke();
  c.setLineDash([2,6]);
  circle(c,0,0,72);
  c.stroke();
  c.setLineDash([]);
  c.shadowColor=color;
  c.shadowBlur=24;
  c.fillStyle=color;
  c.globalAlpha=.8;
  circle(c,0,0,56);
  c.fill();
  c.globalAlpha=1;
  c.shadowBlur=0;
  c.fillStyle=radial(c,0,0,59,[[0,'#061526'],[.6,'#08192d'],[1,color]]);
  circle(c,0,0,58);
  c.fill();
  c.save();
  c.clip();
  c.fillStyle=radial(c,0,0,60,[[0,color+'38'],[.68,color+'55'],[.93,color+'9a'],[1,color+'f0']]);
  c.fillRect(-60,-60,120,120);
  c.strokeStyle=color+'59';
  c.lineWidth=.85;
  for(let j=-4;j<=4;j++) {
    c.beginPath();
    c.ellipse(0,0,Math.abs(j)*13,58,-.34,0,TAU);
    c.stroke();
    c.beginPath();
    c.ellipse(0,14*j,62,10,0,0,TAU);
    c.stroke();
  }
  c.fillStyle=radial(c,-18,-54,48,[[0,'#ffffffad'],[.63,color+'34'],[1,color+'00']]);
  c.fillRect(-60,-60,120,120);
  c.restore();
  c.lineWidth=2.7;
  c.strokeStyle='#defcff';
  circle(c,0,0,58);
  c.stroke();
  c.strokeStyle=color;
  c.lineWidth=2;
  circle(c,0,0,62);
  c.stroke();
  c.save();
  c.scale(2.38,2.38);
  c.translate(-12,-12);
  c.strokeStyle='#fff';
  c.shadowColor='#020b17';
  c.shadowBlur=9;
  c.lineWidth=1.7;
  c.lineJoin='round';
  c.lineCap='round';
  c.stroke(paths[kind]||paths.agent);
  c.restore();
  return img;
}
const beads=new Map();

function bead(color,kind) {
  const key=color+kind;
  if(!beads.has(key))beads.set(key,sprite(color,kind));
  return beads.get(key)
}
export function scene(canvas,inspect,moved) {
  const ctx=canvas.getContext('2d'),reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  let w,h,ratio,points=[],yaw=0,tilt=.46,zoom=1,flat=false,tour=false,drag=null,data,hover=-1,dirty=true,last=0;
  const tip=document.querySelector('#hover'),orbit=document.querySelector('#orbit');
  const stars=Array.from({length:630},(_,i)=>[Math.sin(i*142.17)*.5+.5,Math.cos(i*47.71)*.5+.5,.15+(i%11)*.08]);
  new ResizeObserver(()=> {
    w=canvas.clientWidth;
    h=canvas.clientHeight;
    ratio=Math.min(2,devicePixelRatio||1);
    canvas.width=w*ratio;
    canvas.height=h*ratio;
    dirty=true
  }).observe(canvas);
  function project(x,y,z) {
    const x0=x*Math.cos(yaw)+z*Math.sin(yaw),z0=z*Math.cos(yaw)-x*Math.sin(yaw);
    const depth=z0*Math.cos(tilt)+y*Math.sin(tilt);
    const k=flat?1:1/(1-depth*.125),small=w<600;
    const sx=w*(small?.483:.465),sy=h*(small?.335:.415);
    return {x:w*.478+x0*sx*k*zoom,y:h*(small?.475:.49)-(y*Math.cos(tilt)-z0*Math.sin(tilt))*sy*k*zoom,k,depth};
  }
  function floor() {
    ctx.save();
    ctx.lineWidth=.75;
    for(let i=-25;i<=25;i++) {
      for(let a=0;a<2;a++) {
        const near=project(...(a?[-3,-.56,i/9]:[i/9,-.56,-3])),far=project(...(a?[3,-.56,i/9]:[i/9,-.56,3]));
        ctx.strokeStyle=i%5===0?'#2e8bd137':'#4e99d51d';
        line(ctx,near.x,near.y,far.x,far.y);
      }
    }
    ctx.restore();
    for(const [x,y,s] of stars) {
      ctx.fillStyle=`rgba(112,195,255,${s*.53})`;
      ctx.fillRect(x*w,y*h,s*1.65,s*1.65)
    }
  }
  function drawNode(p,t) {
    const {x,y,r,n,i,color}=p;
    const base=project(n.x,-.56,n.z);
    if(!flat) {
      const beam=ctx.createLinearGradient(x,y,base.x,base.y);
      beam.addColorStop(0,color+'44');
      beam.addColorStop(1,color+'04');
      ctx.fillStyle=beam;
      ctx.beginPath();
      ctx.moveTo(x-r*.62,y);
      ctx.lineTo(base.x-r*.85,base.y);
      ctx.lineTo(base.x+r*.85,base.y);
      ctx.lineTo(x+r*.62,y);
      ctx.fill();
      ctx.save();
      ctx.translate(base.x,base.y);
      ctx.scale(1,.32);
      halo(ctx,0,0,1.6*r,color);
      ctx.strokeStyle=color+'9f';
      ctx.lineWidth=1.4;
      circle(ctx,0,0,r*.8);
      ctx.stroke();
      ctx.strokeStyle=color+'5f';
      circle(ctx,0,0,r*1.25);
      ctx.stroke();
      ctx.restore();
    }
    const size=r*5.15;
    ctx.drawImage(bead(color,n.name==='Orchestrator'?'hub':n.type),x-size/2,y-size/2,size,size);
    if(n.type==='vault'||n.name==='Orchestrator'||hover===i||i===data.selected) {
      ctx.save();
      ctx.translate(x,y);
      ctx.rotate(t*.00024);
      for(let j=0;j<3;j++) {
        ctx.rotate(TAU/3);
        ctx.strokeStyle=color;
        ctx.lineWidth=1.8;
        ctx.beginPath();
        ctx.arc(0,0,r*1.32,0,.94);
        ctx.stroke();
        ctx.fillStyle='#ffffff';
        circle(ctx,r*1.32,0,1.6);
        ctx.fill();
      }
      ctx.restore();
    }
    if(data.frame.compromised.includes(i)) {
      ctx.fillStyle='#ff5851';
      circle(ctx,x+r*.76,y-r*.78,r*.33);
      ctx.fill();
      ctx.fillStyle='#fff';
      ctx.font=`bold ${r*.53}px Arial`;
      ctx.textAlign='center';
      ctx.fillText('!',x+r*.76,y-r*.6);
    }
  }
  function label(p) {
    const {x,y,r,n,i}=p, name=n.name.length>17?n.name.slice(0,16)+'…':n.name;
    ctx.font=`600 ${w<560?9:clamp(w*.0125,11,14)}px Arial,sans-serif`;
    ctx.textAlign='center';
    const tw=ctx.measureText(name).width+14,ty=y+r*1.43+3;
    ctx.fillStyle='#071120e3';
    ctx.beginPath();
    ctx.roundRect(x-tw/2,ty,tw,20,5);
    ctx.fill();
    ctx.fillStyle=hover===i?'#fff':p.color===coral?'#ff968b':p.color===purple?'#d1bfff':'#dfecff';
    ctx.fillText(name,x,ty+14);
  }
  function drawLink(e,i,t) {
    const [a,b]=e, start=points[a],end=points[b];
    const dx=end.x-start.x,dy=end.y-start.y,len=Math.hypot(dx,dy)||1;
    const enabled=data.grants.includes(i), fired=data.frame.fired.includes(i), attempted=data.frame.attempts.includes(i);
    const color=!enabled?'#7890ab':attempted?coral:(end.n.type==='vault'?purple:cyan);
    const arc=flat?0:Math.min(len*.17,48);
    const cx=(start.x+end.x)/2+dy*.04,cy=(start.y+end.y)/2-arc;
    const xy=u=>[(1-u)**2*start.x+2*u*(1-u)*cx+u*u*end.x,(1-u)**2*start.y+2*u*(1-u)*cy+u*u*end.y];
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(start.x,start.y);
    ctx.quadraticCurveTo(cx,cy,end.x,end.y);
    if(!enabled)ctx.setLineDash([5,6]);
    ctx.lineWidth=enabled?4:1;
    ctx.strokeStyle=color+'29';
    ctx.stroke();
    ctx.lineWidth=fired?2.6:1.35;
    ctx.shadowBlur=enabled?8:0;
    ctx.shadowColor=color;
    ctx.strokeStyle=color+(attempted?'f3':enabled?'af':'ac');
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.shadowBlur=0;
    if(enabled) {
      const [x,y]=xy(.58),[u,v]=xy(.59);
      ctx.save();
      ctx.translate(x,y);
      ctx.rotate(Math.atan2(v-y,u-x));
      ctx.fillStyle=color;
      ctx.beginPath();
      ctx.moveTo(4,0);
      ctx.lineTo(-4,-3.2);
      ctx.lineTo(-4,3.2);
      ctx.fill();
      ctx.restore();
      if(attempted) {
        const pos=data.playing?(t*.00084+i*.719)%1:.37;
        const [px,py]=xy(pos);
        halo(ctx,px,py,11,color);
        ctx.fillStyle=fired?'white':'#ffc0a8';
        circle(ctx,px,py,fired?3:2);
        ctx.fill();
      }
    }
    ctx.restore();
  }
  function draw(t) {
    requestAnimationFrame(draw);
    if(!data||!w||!h||(!dirty&&!tour&&(!data.playing||reduced))||t-last<25)return;
    if(tour)yaw+=Math.min(50,t-last)*.00022;
    dirty=false;
    last=t;
    ctx.setTransform(ratio,0,0,ratio,0,0);
    ctx.clearRect(0,0,w,h);
    floor();
    points=data.nodes.map((n,i)=> {
      let p=project(n.x,n.y,n.z);
      if(flat) {
        p.x=w*.48+n.x*w*.46*zoom;
        p.y=h*.49+(n.z-n.y)*h*.285*zoom
      }
      const color=data.frame.compromised.includes(i)?coral:n.type==='vault'?purple:cyan;
      const r=clamp(Math.min(w*.029,h*.057),12,39)*p.k*Math.sqrt(zoom)*(n.name==='Orchestrator'?1.32:n.type==='vault'?1.23:1);
      return {...p,n,i,r,color};
    });
    data.edges.forEach((edge,i)=>drawLink(edge,i,t));
    const ordered=[...points].sort((a,b)=>a.depth-b.depth);
    for(const p of ordered)drawNode(p,t);
    for(const p of ordered)label(p);
    const shade=ctx.createLinearGradient(0,0,0,h);
    shade.addColorStop(0,'#080f1dd9');
    shade.addColorStop(.16,'#080f1d00');
    shade.addColorStop(.85,'#080f1d00');
    shade.addColorStop(1,'#080f1da6');
    ctx.fillStyle=shade;
    ctx.fillRect(0,0,w,h);
  }
  requestAnimationFrame(draw);
  function coords(e) {
    const rect=canvas.getBoundingClientRect();
    return [e.clientX-rect.left,e.clientY-rect.top]
  }
  function hit(x,y) {
    return [...points].sort((a,b)=>b.depth-a.depth).find(p=>Math.hypot(p.x-x,p.y-y)<p.r*1.42)?.i??-1
  }
  function stop() {
    tour=false;
    orbit.classList.remove('active')
  }
  function dimensions(isFlat) {
    flat=isFlat;
    stop();
    yaw=0;
    tilt=.46;
    zoom=1;
    dirty=true;
    document.querySelector('#dim2').classList.toggle('active',flat);
    document.querySelector('#dim3').classList.toggle('active',!flat)
  }
  canvas.onpointerdown=e=> {
    if(!data)return;
    stop();
    tip.hidden=true;
    const [x,y]=coords(e);
    drag={x,y,i:hit(x,y),yaw,tilt};
    canvas.setPointerCapture(e.pointerId)
  };
  canvas.onpointermove=e=> {
    if(!data)return;
    const [x,y]=coords(e);
    if(drag) {
      if(data.edit&&drag.i>=0) {
        if(!flat||Math.hypot(x-drag.x,y-drag.y)<5)return;
        const n=data.nodes[drag.i];
        n.x=clamp((x-w*.48)/(w*.46*zoom),-1,1);
        n.z=clamp((y-h*.49)/(h*.285*zoom)+n.y,-1.4,1.4);
        moved();
      }
      else if(!flat) {
        yaw=drag.yaw+(x-drag.x)*.007;
        tilt=clamp(drag.tilt+(y-drag.y)*.005,.12,1.28)
      }
      dirty=true;
      return;
    }
    const next=hit(x,y);
    if(next!==hover) {
      hover=next;
      dirty=true
    }
    canvas.style.cursor=hover>=0?'pointer':'grab';
    tip.hidden=hover<0;
    if(hover>=0) {
      tip.textContent=points[hover].n.name+' · '+(data.edit?'Edit node':'Inspect');
      tip.style.left=Math.max(0,Math.min(w-175,x+15))+'px';
      tip.style.top=Math.max(5,y-55)+'px'
    }
  };
  canvas.onpointerup=e=> {
    if(!drag)return;
    const [x,y]=coords(e);
    if(drag.i>=0&&Math.hypot(x-drag.x,y-drag.y)<5)inspect(drag.i);
    drag=null
  };
  canvas.onpointercancel=()=> {
    drag=null
  };
  canvas.onpointerleave=()=> {
    hover=-1;
    tip.hidden=true;
    dirty=true
  };
  function scale(n) {
    zoom=clamp(zoom*n,.45,2.3);
    dirty=true
  }
  canvas.onwheel=e=> {
    e.preventDefault();
    scale(Math.exp(-.001*e.deltaY))
  };
  document.querySelector('#plus').onclick=()=>scale(1.14);
  document.querySelector('#minus').onclick=()=>scale(.88);
  document.querySelector('#dim2').onclick=()=>dimensions(true);
  document.querySelector('#dim3').onclick=()=>dimensions(false);
  document.querySelector('#reset').onclick=()=>dimensions(flat);
  orbit.onclick=()=> {
    if(flat)dimensions(false);
    tour=!tour;
    if(tour) {
      zoom=Math.min(zoom,.82);
      tilt=.52;
    }
    orbit.classList.toggle('active',tour)
  };
  return {show(d) {
    data=d;
    dirty=true
  },dimensions};
}
