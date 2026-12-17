// RBCO Studio · WebGL2 simulation engine. No dependencies, no build step.
// Renders exactly the state it is given; it computes no risk numbers.
import {icon} from './icons.js';
import {scene as scene2d} from './scene2d.js';

const TAU=Math.PI*2,clamp=(x,a,b)=>Math.min(b,Math.max(a,x)),FLOOR=-.62;
const HEX={cyan:[.09,.8,1],coral:[1,.33,.29],purple:[.67,.44,1],grey:[.45,.55,.68],white:[1,.95,.9]};

// ---------- minimal 4x4 matrix kit (column-major) ----------
const M={
  persp(f,a,n,far){const t=1/Math.tan(f/2),r=1/(n-far);return [t/a,0,0,0,0,t,0,0,0,0,(n+far)*r,-1,0,0,2*n*far*r,0]},
  look(e,c,u){let z=norm(sub(e,c)),x=norm(cross(u,z)),y=cross(z,x);
    return [x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,e),-dot(y,e),-dot(z,e),1]},
  mul(a,b){const o=new Array(16);for(let i=0;i<4;i++)for(let j=0;j<4;j++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+j]*b[i*4+k];o[i*4+j]=s}return o},
  inv(m){const o=new Array(16),[a00,a01,a02,a03,a10,a11,a12,a13,a20,a21,a22,a23,a30,a31,a32,a33]=m;
    const b00=a00*a11-a01*a10,b01=a00*a12-a02*a10,b02=a00*a13-a03*a10,b03=a01*a12-a02*a11,b04=a01*a13-a03*a11,b05=a02*a13-a03*a12,
      b06=a20*a31-a21*a30,b07=a20*a32-a22*a30,b08=a20*a33-a23*a30,b09=a21*a32-a22*a31,b10=a21*a33-a23*a31,b11=a22*a33-a23*a32;
    const d=1/(b00*b11-b01*b10+b02*b09+b03*b08-b04*b07+b05*b06);
    o[0]=(a11*b11-a12*b10+a13*b09)*d;o[1]=(a02*b10-a01*b11-a03*b09)*d;o[2]=(a31*b05-a32*b04+a33*b03)*d;o[3]=(a22*b04-a21*b05-a23*b03)*d;
    o[4]=(a12*b08-a10*b11-a13*b07)*d;o[5]=(a00*b11-a02*b08+a03*b07)*d;o[6]=(a32*b02-a30*b05-a33*b01)*d;o[7]=(a20*b05-a22*b02+a23*b01)*d;
    o[8]=(a10*b10-a11*b08+a13*b06)*d;o[9]=(a01*b08-a00*b10-a03*b06)*d;o[10]=(a30*b04-a31*b02+a33*b00)*d;o[11]=(a21*b02-a20*b04-a23*b00)*d;
    o[12]=(a11*b07-a10*b09-a12*b06)*d;o[13]=(a00*b09-a01*b07+a02*b06)*d;o[14]=(a31*b01-a30*b03-a32*b00)*d;o[15]=(a20*b03-a21*b01+a22*b00)*d;return o},
  apply(m,v){const [x,y,z]=v,w=m[3]*x+m[7]*y+m[11]*z+m[15];return [(m[0]*x+m[4]*y+m[8]*z+m[12])/w,(m[1]*x+m[5]*y+m[9]*z+m[13])/w,(m[2]*x+m[6]*y+m[10]*z+m[14])/w,w]}
};
function sub(a,b){return [a[0]-b[0],a[1]-b[1],a[2]-b[2]]}
function dot(a,b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]}
function cross(a,b){return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]}
function norm(a){const l=Math.hypot(...a)||1;return [a[0]/l,a[1]/l,a[2]/l]}

// ---------- shaders ----------
const HEAD='#version 300 es\nprecision highp float;\n';
const SKY=[`${HEAD}const vec2 q[3]=vec2[3](vec2(-1,-1),vec2(3,-1),vec2(-1,3));out vec2 v;void main(){v=q[gl_VertexID];gl_Position=vec4(v,0.999,1);}`,
`${HEAD}in vec2 v;out vec4 o;uniform float t;uniform vec2 res;uniform float yaw;
float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+1.),f.x),f.y);}
float fbm(vec2 p){float s=0.,a=.5;for(int k=0;k<5;k++){s+=a*n(p);p=p*2.03+vec2(1.7,9.2);a*=.5;}return s;}
void main(){vec2 p=v*vec2(res.x/res.y,1.);vec2 w=p*1.1+vec2(yaw*.35,0.);float f=fbm(w+vec2(t*.012,-t*.008));float g=fbm(w*2.2-f+t*.02);
vec3 deep=vec3(.012,.025,.05),teal=vec3(.02,.16,.24),vio=vec3(.16,.05,.28);
vec3 c=deep+teal*pow(f,2.2)*1.3+vio*pow(g,3.)*1.2;c+=vec3(.03,.11,.17)*exp(-dot(p-vec2(0.,-.15),p-vec2(0.,-.15))*1.6);
c*=1.-.45*dot(v*.7,v*.7);o=vec4(c,1);}`];
const STARS=[`${HEAD}in vec4 a;uniform mat4 vp;uniform float t,px;out float b;void main(){vec4 c=vp*vec4(a.xyz,1.);gl_Position=c;
float tw=.65+.35*sin(t*(1.+a.w*3.)+a.w*40.);b=tw*(.35+.65*a.w);gl_PointSize=px*(1.+2.2*a.w*a.w);}`,
`${HEAD}in float b;out vec4 o;void main(){vec2 d=gl_PointCoord-.5;float r=dot(d,d)*4.;float k=exp(-r*5.)*b;o=vec4(vec3(.7,.86,1.)*k,k);}`];
const GRID=[`${HEAD}in vec2 a;uniform mat4 vp;out vec3 w;void main(){w=vec3(a.x*6.,${FLOOR},a.y*6.);gl_Position=vp*vec4(w,1.);}`,
`${HEAD}in vec3 w;out vec4 o;uniform float t;uniform vec4 nodes[24];uniform vec3 tint[24];uniform int count;
float line(float x,float s){float d=abs(fract(x/s-.5)-.5)*s;return 1.-smoothstep(0.,fwidth(x)*1.2,d);}
void main(){vec2 p=w.xz;float r=length(p);float fade=exp(-r*r*.16);
float g=max(line(p.x,.25),line(p.y,.25))*.22+max(line(p.x,1.),line(p.y,1.))*.35;
vec3 c=vec3(.18,.55,.86)*g*fade;float ring=smoothstep(.015,0.,abs(fract(r*.5-t*.07)-.5)-.49)*fade*.12;c+=vec3(.1,.5,.8)*ring;
for(int i=0;i<24;i++){if(i>=count)break;vec2 d=p-nodes[i].xz;float s=dot(d,d);c+=tint[i]*(exp(-s*90.)*.9+exp(-s*14.)*.25)*nodes[i].w;
float rr=sqrt(s);c+=tint[i]*smoothstep(.012,0.,abs(rr-.11))*.5*nodes[i].w;}
o=vec4(c,clamp(max(max(c.r,c.g),c.b),0.,1.));}`];
const RIBBON=[`${HEAD}in vec3 a,b;in vec4 col,f;in float side;uniform mat4 vp;uniform vec2 res;uniform float px;out vec4 c,g;out float s;
void main(){vec4 p=vp*vec4(a,1.),q=vp*vec4(b,1.);vec2 sp=p.xy/p.w*res,sq=q.xy/q.w*res;vec2 d=normalize(sq-sp+1e-5);vec2 n=vec2(-d.y,d.x);
float width=px*(1.+2.6*f.z+1.2*f.y)*(f.x>.5?1.:.55);p.xy+=n*side*width/res*p.w*2.;gl_Position=p;c=col;g=f;s=side;}`,
`${HEAD}in vec4 c,g;in float s;out vec4 o;uniform float t;void main(){float core=exp(-s*s*6.);float halo=exp(-s*s*1.4)*.45;
float u=g.w;float dash=g.x>.5?1.:step(.5,fract(u*14.));float flow=g.x>.5?.55+.45*smoothstep(.0,.25,fract(u*5.-t*(g.y>.5?1.6:.45))):1.;
float k=(core+halo)*dash*flow*c.a;vec3 col=c.rgb+vec3(1.)*core*g.z*.6;o=vec4(col*k,k*.85);}`];
const NODE=[`${HEAD}const vec2 q[6]=vec2[6](vec2(-1,-1),vec2(1,-1),vec2(1,1),vec2(-1,-1),vec2(1,1),vec2(-1,1));
in vec4 at;in vec3 col;in vec4 st;uniform mat4 vp;uniform vec3 right,up;out vec2 uv;out vec3 c;out vec4 s;
void main(){vec2 k=q[gl_VertexID];float G=st.w;vec3 p=at.xyz+(right*k.x+up*k.y)*at.w*G;gl_Position=vp*vec4(p,1.);uv=k;c=col;s=st;}`,
`${HEAD}in vec2 uv;in vec3 c;in vec4 s;out vec4 o;uniform float t;
void main(){float G=s.w;vec2 p=uv*G;float r=length(p);vec3 col=vec3(0.);float a=0.;
if(s.z<-.5){float life=-s.z-1.;float ring=smoothstep(.12,0.,abs(r-1.-life*(G-1.2)))*(1.-life);o=vec4(c*ring*1.5,ring);return;}
float pulse=s.x>.5?.75+.25*sin(t*7.):1.;float glow=exp(-max(r-1.,0.)*2.4)*step(1.,r)*.6*pulse;col+=c*glow;a+=glow*.8;
if(s.y>.5||s.z>.5){float ang=atan(p.y,p.x)+t*(s.y>.5?.9:1.6);float ring=smoothstep(.07,0.,abs(r-1.42))*smoothstep(-.2,.6,sin(ang*3.));col+=c*ring*1.4;a+=ring;}
if(r<1.){vec3 n=vec3(p,sqrt(1.-r*r));vec3 L=normalize(vec3(-.45,.65,.62));float dif=max(dot(n,L),0.);float fr=pow(1.-n.z,2.4);
float sp=pow(max(dot(reflect(-L,n),vec3(0,0,1)),0.),28.);float bands=smoothstep(.85,1.,sin(n.y*16.+t*(s.x>.5?3.:.6)))*.35;
float lat=smoothstep(.9,1.,abs(sin(atan(n.x,n.z)*4.)))*.18;vec3 base=mix(vec3(.015,.04,.08),c*.55,.25+.5*dif)+c*(fr*1.7+bands+lat)+vec3(sp*.95);
float e=smoothstep(1.,.965,r);col=mix(col,base,e);a=mix(a,1.,e);}
o=vec4(col,a);}`];
const SPARK=[`${HEAD}in vec4 a;in vec3 col;uniform mat4 vp;uniform float px;out vec3 c;out float k;void main(){vec4 p=vp*vec4(a.xyz,1.);gl_Position=p;
gl_PointSize=px*a.w/p.w;c=col;k=a.w;}`,
`${HEAD}in vec3 c;in float k;out vec4 o;void main(){vec2 d=gl_PointCoord-.5;float r=dot(d,d)*4.;float v=exp(-r*4.)+exp(-r*40.);o=vec4((c+vec3(.5)*exp(-r*40.))*v,v);}`];

function compile(gl,[vs,fs]){
  const p=gl.createProgram();
  for(const [type,src] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
    const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);
    if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));gl.attachShader(p,s)}
  gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));
  const u={};for(let i=0;i<gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i++){const n=gl.getActiveUniform(p,i).name.replace('[0]','');u[n]=gl.getUniformLocation(p,n)}
  return {p,u}
}
function layout(gl,prog,buf,spec,divisor=0){
  const vao=gl.createVertexArray();gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buf);
  const stride=spec.reduce((s,[,n])=>s+n,0)*4;let off=0;
  for(const [name,n] of spec){const loc=gl.getAttribLocation(prog.p,name);
    if(loc>=0){gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,n,gl.FLOAT,false,stride,off);gl.vertexAttribDivisor(loc,divisor)}off+=n*4}
  gl.bindVertexArray(null);return vao
}

export function scene(canvas,inspect,moved){
  const gl=canvas.getContext('webgl2',{antialias:true,alpha:false,powerPreference:'high-performance',premultipliedAlpha:true});
  if(!gl){document.querySelector('#hud')?.remove();return Object.assign(scene2d(canvas,inspect,moved),{stats:()=>({renderer:'Canvas 2D fallback',fps:0,ms:0,dpr:1})})}
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  const tip=document.querySelector('#hover'),orbitBtn=document.querySelector('#orbit'),world=canvas.parentElement;
  const labels=document.createElement('div');labels.className='labels';world.append(labels);
  const hud=document.createElement('div');hud.id='hud';hud.setAttribute('aria-hidden','true');world.append(hud);
  const dbg=gl.getExtension('WEBGL_debug_renderer_info');
  const gpuParts=(dbg?gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER)).replace(/ANGLE \((.*)\)/,'$1').split(','),gpu=((gpuParts[1]||gpuParts[0]).replace(/\s*\(0x.*$/,'').trim()||'GPU').slice(0,40);
  const P={sky:compile(gl,SKY),stars:compile(gl,STARS),grid:compile(gl,GRID),ribbon:compile(gl,RIBBON),node:compile(gl,NODE),spark:compile(gl,SPARK)};
  // static geometry
  const starData=new Float32Array(4000*4);
  for(let i=0;i<4000;i++){const u=Math.random()*2-1,th=Math.random()*TAU,r=24+Math.random()*10,s=Math.sqrt(1-u*u);
    starData.set([r*s*Math.cos(th),r*u,r*s*Math.sin(th),Math.random()**3],i*4)}
  const starBuf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,starBuf);gl.bufferData(gl.ARRAY_BUFFER,starData,gl.STATIC_DRAW);
  const starVao=layout(gl,P.stars,starBuf,[['a',4]]);
  const gridBuf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,gridBuf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,1,1,-1,-1,1,1,-1,1]),gl.STATIC_DRAW);
  const gridVao=layout(gl,P.grid,gridBuf,[['a',2]]);
  const ribBuf=gl.createBuffer(),ribVao=layout(gl,P.ribbon,ribBuf,[['a',3],['b',3],['col',4],['f',4],['side',1]]);
  const nodeBuf=gl.createBuffer(),nodeVao=layout(gl,P.node,nodeBuf,[['at',4],['col',3],['st',4]],1);
  const sparkBuf=gl.createBuffer(),sparkVao=layout(gl,P.spark,sparkBuf,[['a',4],['col',3]]);
  const skyVao=gl.createVertexArray();

  let w=1,h=1,scale=Math.min(2,devicePixelRatio||1),maxScale=scale,data=null,flat=false,tour=false,drag=null,hover=-1;
  let cam={yaw:-.55,pitch:.5,dist:7.5,vy:0,vp:0},goal={yaw:-.55,pitch:.46,dist:2.45},ribCount=0,curves=[],shocks=[],lastComp=new Set();
  let view,proj,vpm,eye,frames=0,acc=0,fps=0,ms=0,slow=0,last=performance.now(),dirtyGeo=true;
  const labelEls=[];
  // A hidden view reports 0 px; keep the last real size so benchmarks measure it.
  new ResizeObserver(()=>{if(!canvas.clientWidth||!canvas.clientHeight)return;w=canvas.clientWidth;h=canvas.clientHeight;size()}).observe(canvas);
  function size(){canvas.width=Math.round(w*scale);canvas.height=Math.round(h*scale)}

  function pos(n){return [n.x,n.y*.9,n.z]}
  function color(i){const n=data.nodes[i];return data.frame.compromised.includes(i)?HEX.coral:n.type==='vault'?HEX.purple:HEX.cyan}
  function radius(n){return .058*(n.name==='Orchestrator'?1.3:n.type==='vault'?1.25:1)}
  function curve(a,b,i){
    const A=pos(data.nodes[a]),B=pos(data.nodes[b]),d=sub(B,A),len=Math.hypot(...d);
    const side=norm(cross(d,[0,1,0])),bend=a<b?.05:-.05;
    const C=[(A[0]+B[0])/2+side[0]*bend,(A[1]+B[1])/2+(flat?0:.1+len*.16),(A[2]+B[2])/2+side[2]*bend];
    return u=>{const v=1-u;return [v*v*A[0]+2*u*v*C[0]+u*u*B[0],v*v*A[1]+2*u*v*C[1]+u*u*B[1],v*v*A[2]+2*u*v*C[2]+u*u*B[2]]}
  }
  function buildRibbons(){
    const S=28,verts=[];curves=[];
    const push=(p,q,c,f,s)=>verts.push(...p,...q,...c,...f,s);
    data.edges.forEach(([a,b],i)=>{
      const fn=curve(a,b,i);curves[i]=fn;
      const granted=data.grants.includes(i),att=data.frame.attempts.includes(i),fired=data.frame.fired.includes(i);
      const base=!granted?HEX.grey:att?HEX.coral:data.nodes[b].type==='vault'?HEX.purple:HEX.cyan;
      const c=[...base,granted?(att?1:.8):.42],pts=[];for(let k=0;k<=S;k++)pts.push(fn(k/S));
      for(let k=0;k<S;k++){const p=pts[k],q=pts[k+1],r=pts[Math.min(S,k+2)],u0=k/S,u1=(k+1)/S;
        const f0=[+granted,+att,+fired,u0],f1=[+granted,+att,+fired,u1];
        push(p,q,c,f0,-1);push(p,q,c,f0,1);push(q,r,c,f1,1);push(p,q,c,f0,-1);push(q,r,c,f1,1);push(q,r,c,f1,-1)}
    });
    // light beams from each node to the floor
    if(!flat)data.nodes.forEach((n,i)=>{const p=pos(n),q=[p[0],FLOOR,p[2]],c=[...color(i),.22],f=[1,0,0,0];
      push(p,q,c,f,-1);push(p,q,c,f,1);push(q,q,c,f,1);push(p,q,c,f,-1);push(q,q,c,f,1);push(q,q,c,f,-1)});
    gl.bindBuffer(gl.ARRAY_BUFFER,ribBuf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(verts),gl.DYNAMIC_DRAW);ribCount=verts.length/15;
    dirtyGeo=false;
  }
  function matrices(){
    const cp=Math.cos(cam.pitch),e=[Math.sin(cam.yaw)*cp*cam.dist,Math.sin(cam.pitch)*cam.dist-.05,Math.cos(cam.yaw)*cp*cam.dist];
    eye=e;view=M.look(e,[0,-.05,0],[0,1,0]);proj=M.persp(flat?.62:.78,w/h,.05,100);vpm=M.mul(proj,view);
  }
  function project(p){const c=M.apply(vpm,p);return {x:(c[0]*.5+.5)*w,y:(.5-c[1]*.5)*h,z:c[2],w:c[3]}}
  function ray(x,y){const inv=M.inv(vpm),nx=x/w*2-1,ny=1-y/h*2,a=M.apply(inv,[nx,ny,-1]),b=M.apply(inv,[nx,ny,1]);return [a,norm(sub(b,a))]}
  function hit(x,y){
    let best=-1,bz=Infinity;
    data.nodes.forEach((n,i)=>{const p=project(pos(n));if(p.w<=0)return;const pr=radius(n)*h/(p.w*Math.tan((flat?.62:.78)/2)*2)*1.6;
      const d=Math.hypot(p.x-x,p.y-y);if(d<Math.max(pr,14)&&p.z<bz){bz=p.z;best=i}});
    return best
  }
  function labelsUpdate(){
    while(labelEls.length<data.nodes.length){const el=document.createElement('div');el.className='nlabel';labels.append(el);labelEls.push(el)}
    labelEls.forEach((el,i)=>{const n=data.nodes[i];if(!n){el.hidden=true;return}
      const p=project(pos(n));el.hidden=p.w<=0;if(el.hidden)return;
      const key=n.name+n.type+color(i)+(hover===i);if(el.dataset.k!==key){el.dataset.k=key;
        const esc=n.name.replace(/[&<>"']/g,ch=>'&#'+ch.charCodeAt(0)+';');
        el.innerHTML=icon(n.name==='Orchestrator'?'hub':n.type)+esc;
        el.className='nlabel '+(data.frame.compromised.includes(i)?'bad':n.type==='vault'?'vault':'')+(hover===i?' hot':'')}
      const off=radius(n)*h/(p.w*.82)+10;el.style.transform=`translate3d(${p.x.toFixed(1)}px,${(p.y+off).toFixed(1)}px,0) translate(-50%,0)`;
      el.style.opacity=clamp(1.25-p.w*.12,.35,1)})
    for(let i=data.nodes.length;i<labelEls.length;i++)labelEls[i].hidden=true;
  }
  function sparks(t){
    const out=[];if(!data)return out;
    data.frame.attempts.forEach(i=>{const fn=curves[i];if(!fn)return;const fired=data.frame.fired.includes(i),c=fired?HEX.white:HEX.coral;
      for(let k=0;k<7;k++){const u=((reduced?.37:t*.00042)+k/7+i*.13)%1;out.push(...fn(u),fired?11:7,...c)}});
    data.edges.forEach((_,i)=>{if(!data.grants.includes(i)||data.frame.attempts.includes(i)||!curves[i])return;
      const u=((reduced?.5:t*.00011)+i*.37)%1;out.push(...curves[i](u),4,...HEX.cyan)});
    return out
  }
  function draw(t){
    requestAnimationFrame(draw);
    const dt=Math.min(50,t-last);last=t;
    if(document.hidden||!canvas.clientWidth){fps=ms=frames=acc=0;return} // idle off screen; report no live rate
    render(t,dt,true);
  }
  function render(t,dt,live){
    if(live){frames++;acc+=dt}if(live&&acc>=500){fps=frames*1000/acc;ms=acc/frames;frames=0;acc=0;
      // adaptive resolution: trade pixels for frames, never the other way round silently
      if(ms>20&&scale>.6){if(++slow>2){scale=Math.max(.6,scale*.85);size();slow=0}}else if(ms<11&&scale<maxScale){scale=Math.min(maxScale,scale*1.1);size();slow=0}else slow=0;
      hud.textContent=`${Math.round(fps)} fps · ${ms.toFixed(1)} ms · ${(scale).toFixed(2)}× · WebGL2 · ${gpu}`}
    if(!data)return;
    // camera physics: critically damped approach plus inertial drag
    const k=1-Math.exp(-dt*.006);
    if(tour&&!drag)goal.yaw+=dt*.00018;
    if(!drag){goal.yaw+=cam.vy;goal.pitch=clamp(goal.pitch+cam.vp,flat?1.45:.08,flat?1.5:1.35);cam.vy*=.92;cam.vp*=.92}
    cam.yaw+=(goal.yaw-cam.yaw)*k*2.2;cam.pitch+=(goal.pitch-cam.pitch)*k*2.2;cam.dist+=(goal.dist-cam.dist)*k*1.3;
    if(dirtyGeo)buildRibbons();
    matrices();
    const time=t/1000;
    gl.viewport(0,0,canvas.width,canvas.height);gl.disable(gl.DEPTH_TEST);gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(P.sky.p);gl.uniform1f(P.sky.u.t,reduced?0:time);gl.uniform2f(P.sky.u.res,w,h);gl.uniform1f(P.sky.u.yaw,cam.yaw);
    gl.bindVertexArray(skyVao);gl.drawArrays(gl.TRIANGLES,0,3);
    gl.blendFunc(gl.ONE,gl.ONE);
    gl.useProgram(P.stars.p);gl.uniformMatrix4fv(P.stars.u.vp,false,vpm);gl.uniform1f(P.stars.u.t,reduced?0:time);gl.uniform1f(P.stars.u.px,1.6*scale);
    gl.bindVertexArray(starVao);gl.drawArrays(gl.POINTS,0,4000);
    gl.useProgram(P.grid.p);gl.uniformMatrix4fv(P.grid.u.vp,false,vpm);gl.uniform1f(P.grid.u.t,reduced?0:time);
    const nodePos=new Float32Array(96),tint=new Float32Array(72);
    data.nodes.slice(0,24).forEach((n,i)=>{nodePos.set([n.x,0,n.z,flat?.4:1],i*4);tint.set(color(i).map(v=>v*.6),i*3)});
    gl.uniform4fv(P.grid.u.nodes,nodePos);gl.uniform3fv(P.grid.u.tint,tint);gl.uniform1i(P.grid.u.count,Math.min(24,data.nodes.length));
    gl.bindVertexArray(gridVao);gl.drawArrays(gl.TRIANGLES,0,6);
    gl.useProgram(P.ribbon.p);gl.uniformMatrix4fv(P.ribbon.u.vp,false,vpm);gl.uniform2f(P.ribbon.u.res,canvas.width,canvas.height);
    gl.uniform1f(P.ribbon.u.px,1.5*scale);gl.uniform1f(P.ribbon.u.t,reduced?0:time);gl.bindVertexArray(ribVao);gl.drawArrays(gl.TRIANGLES,0,ribCount);
    const sp=sparks(reduced?0:t);if(sp.length){gl.bindBuffer(gl.ARRAY_BUFFER,sparkBuf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(sp),gl.STREAM_DRAW);
      gl.useProgram(P.spark.p);gl.uniformMatrix4fv(P.spark.u.vp,false,vpm);gl.uniform1f(P.spark.u.px,2.4*scale*h/(Math.tan(.39)*2)*.012);
      gl.bindVertexArray(sparkVao);gl.drawArrays(gl.POINTS,0,sp.length/7)}
    // nodes and shockwaves, back to front, premultiplied alpha
    gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
    const right=[view[0],view[4],view[8]],up=[view[1],view[5],view[9]];
    const inst=[];
    const order=data.nodes.map((n,i)=>[i,-Math.hypot(...sub(pos(n),eye))]).sort((a,b)=>a[1]-b[1]);
    shocks=shocks.filter(s=>t-s.t<1400);
    for(const s of shocks){const n=data.nodes[s.i];if(n)inst.push(...pos(n),radius(n),...HEX.coral,0,0,-1-(t-s.t)/1400,4)}
    for(const [i] of order){const n=data.nodes[i];
      inst.push(...pos(n),radius(n),...color(i),+data.frame.compromised.includes(i),+(n.type==='vault'),+(hover===i||i===data.selected||n.name==='Orchestrator'),3.4)}
    gl.bindBuffer(gl.ARRAY_BUFFER,nodeBuf);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(inst),gl.STREAM_DRAW);
    gl.useProgram(P.node.p);gl.uniformMatrix4fv(P.node.u.vp,false,vpm);gl.uniform3fv(P.node.u.right,right);gl.uniform3fv(P.node.u.up,up);
    gl.uniform1f(P.node.u.t,reduced?0:time);gl.bindVertexArray(nodeVao);gl.drawArraysInstanced(gl.TRIANGLES,0,6,inst.length/11);
    labelsUpdate();
  }
  requestAnimationFrame(draw);

  function coords(e){const r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]}
  function stop(){tour=false;orbitBtn.classList.remove('active')}
  function dimensions(isFlat){flat=isFlat;stop();goal={yaw:isFlat?0:-.55,pitch:isFlat?1.48:.46,dist:isFlat?2.55:2.45};cam.vy=cam.vp=0;dirtyGeo=true;
    document.querySelector('#dim2').classList.toggle('active',flat);document.querySelector('#dim3').classList.toggle('active',!flat)}
  canvas.onpointerdown=e=>{if(!data)return;stop();tip.hidden=true;const [x,y]=coords(e);
    drag={x,y,lx:x,ly:y,i:hit(x,y),moved:false};canvas.setPointerCapture(e.pointerId)};
  canvas.onpointermove=e=>{
    if(!data)return;const [x,y]=coords(e);
    if(drag){drag.moved||=Math.hypot(x-drag.x,y-drag.y)>4;
      if(data.edit&&drag.i>=0&&flat){if(!drag.moved)return;const n=data.nodes[drag.i],[o,d]=ray(x,y);
        if(Math.abs(d[1])>1e-4){const s=(n.y*.9-o[1])/d[1];n.x=clamp(o[0]+d[0]*s,-1.9,1.9);n.z=clamp(o[2]+d[2]*s,-1.9,1.9);dirtyGeo=true;moved()}}
      else if(!(data.edit&&drag.i>=0)){const dx=x-drag.lx,dy=y-drag.ly;cam.vy=-dx*.0016;cam.vp=dy*.0012;goal.yaw-=dx*.006;goal.pitch=clamp(goal.pitch+dy*.0045,flat?1.45:.08,flat?1.5:1.35);cam.vy*=.5;cam.vp*=.5}
      drag.lx=x;drag.ly=y;return}
    const next=hit(x,y);if(next!==hover)hover=next;
    canvas.style.cursor=hover>=0?'pointer':'grab';tip.hidden=hover<0;
    if(hover>=0){tip.textContent=data.nodes[hover].name+' · '+(data.edit?'Edit node':'Inspect');
      tip.style.left=Math.max(0,Math.min(w-175,x+15))+'px';tip.style.top=Math.max(5,y-55)+'px'}};
  canvas.onpointerup=()=>{if(!drag)return;if(drag.i>=0&&!drag.moved)inspect(drag.i);drag=null};
  canvas.onpointercancel=()=>{drag=null};
  canvas.onpointerleave=()=>{hover=-1;tip.hidden=true};
  function zoom(f){goal.dist=clamp(goal.dist/f,1.6,9)}
  canvas.onwheel=e=>{e.preventDefault();zoom(Math.exp(-.0012*e.deltaY))};
  document.querySelector('#plus').onclick=()=>zoom(1.15);
  document.querySelector('#minus').onclick=()=>zoom(.87);
  document.querySelector('#dim2').onclick=()=>dimensions(true);
  document.querySelector('#dim3').onclick=()=>dimensions(false);
  document.querySelector('#reset').onclick=()=>dimensions(flat);
  orbitBtn.onclick=()=>{if(flat)dimensions(false);tour=!tour;if(tour){goal.dist=Math.max(goal.dist,2.9);goal.pitch=.4}orbitBtn.classList.toggle('active',tour)};
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();hud.textContent='GPU context lost · reload the page'});
  return {
    show(d){
      const comp=new Set(d.frame.compromised),now=performance.now();
      if(data&&!d.edit)for(const i of comp)if(!lastComp.has(i))shocks.push({i,t:now});
      lastComp=comp;data=d;dirtyGeo=true},
    dimensions,
    stats:()=>({fps,ms,dpr:scale,renderer:'WebGL2 · '+gpu}),
    // Synchronous benchmark: n full frames at the current resolution, with a
    // readPixels fence per frame so GPU time is included, not just submission.
    bench(n=120){
      if(!data)return null;const px=new Uint8Array(4),t0=performance.now(),times=[];
      for(let i=0;i<n;i++){const a=performance.now();render(t0+i*16.7,16.7,false);gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);times.push(performance.now()-a)}
      times.sort((a,b)=>a-b);const mean=times.reduce((x,y)=>x+y,0)/n;
      return {frames:n,mean,p50:times[n>>1],p95:times[Math.floor(n*.95)],fps:1000/mean,pixels:canvas.width*canvas.height,renderer:'WebGL2 · '+gpu}
    }
  };
}
