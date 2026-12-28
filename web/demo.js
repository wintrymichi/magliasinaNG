/* The browser demo: a drive on the Via Cantonale of Magliaso, by the McDonald's, the Denner and the Coop of the map.
   Plain WebGL 2, no library. The scene (demo/scene.bin, demo/tex/*.webp) is the level's own, thinned out by tools/make_demo.py;
   what the level takes from the game (asphalt, grass, trees, cars) is drawn here. Nothing is loaded before the visitor presses
   the button. Places are metres from the south-west corner of the scene (x east, y north, z up), heights from H.low. */
(function () {
  'use strict';
  const V = '1', $ = id => document.getElementById(id);
  const stage = $('stage'), canvas = $('view'), startButton = $('start');
  if (!stage) return;
  const text = k => { const e = document.querySelector('#words [data-i18n="demo.' + k + '"]'); return e ? e.textContent : k; };
  const query = new URLSearchParams(location.search);
  const touch = matchMedia('(pointer: coarse)').matches, small = touch || Math.min(screen.width, screen.height) < 700;
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let gl = null, H = null;
  if (!window.WebGL2RenderingContext || !window.DecompressionStream) { stage.classList.add('cannot'); return; }

  /* ---- small maths ---- */
  const clamp = (x, a, b) => x < a ? a : x > b ? b : x, mix = (a, b, t) => a + (b - a) * t;
  const smooth = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const unit = a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const near = (a, b, rate, dt) => mix(b, a, Math.exp(-rate * dt));
  function mul(a, b) {
    const o = new Float32Array(16);
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++)
      o[i * 4 + j] = a[j] * b[i * 4] + a[4 + j] * b[i * 4 + 1] + a[8 + j] * b[i * 4 + 2] + a[12 + j] * b[i * 4 + 3];
    return o;
  }
  function look(eye, at, up) {                                      // the axes and the matrix of a camera
    const b = unit(sub(eye, at)), r = unit(cross(up, b)), u = cross(b, r);
    return new Float32Array([r[0], u[0], b[0], 0, r[1], u[1], b[1], 0, r[2], u[2], b[2], 0, -dot(r, eye), -dot(u, eye), -dot(b, eye), 1]);
  }
  function lens(fov, aspect, n, f) {
    const k = 1 / Math.tan(fov / 2);
    return new Float32Array([k / aspect, 0, 0, 0, 0, k, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0]);
  }
  const flat = (w, h, n, f) => new Float32Array([1 / w, 0, 0, 0, 0, 1 / h, 0, 0, 0, 0, -2 / (f - n), 0, 0, 0, -(f + n) / (f - n), 1]);
  function random(seed) { return () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

  /* ---- files ---- */
  const TYPES = { i1: Int8Array, u1: Uint8Array, i2: Int16Array, u2: Uint16Array, i4: Int32Array, f4: Float32Array };
  let got = 0;
  async function fetchBytes(url, size) {                            // counts what comes in for the loading bar
    const r = await fetch(url);
    if (!r.ok) throw new Error(url + ' ' + r.status);
    if (!r.body) { const b = await r.arrayBuffer(); got += size; return b; }
    const rd = r.body.getReader(), parts = [];
    let n = 0;
    for (;;) {
      const p = await rd.read();
      if (p.done) break;
      parts.push(p.value); n += p.value.length; got += p.value.length; bar();
    }
    const o = new Uint8Array(n);
    let at = 0;
    for (const p of parts) { o.set(p, at); at += p.length; }
    return o.buffer;
  }
  const TOTAL = 6.6e6;
  function bar(t) { const w = t == null ? Math.min(0.92, got / TOTAL * 0.92) : t; $('bar').style.width = (w * 100).toFixed(1) + '%'; }
  async function scene() {
    let b = await fetchBytes('demo/scene.bin?v=' + V, 4.4e6);
    const h = new Uint8Array(b, 0, 2);
    if (h[0] === 0x1f && h[1] === 0x8b) b = await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    const n = new DataView(b).getUint32(0, true), d = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n)));
    for (const k in d.arrays) { const a = d.arrays[k]; d[k] = new TYPES[a[0]](b, 4 + n + a[2], a[1]); }
    return d;
  }
  function sum(a, T) { const o = new T(a.length); let v = 0; for (let i = 0; i < a.length; i++) { v += a[i]; o[i] = v; } return o; }

  /* ---- shaders ---- */
  const SUN = unit([0.42, -0.66, 0.60]);
  const HEAD = `#version 300 es
precision highp float;precision highp int;precision highp sampler2DShadow;
const vec3 SUN=vec3(${SUN.map(v => v.toFixed(5)).join()});
uniform mat4 view;uniform vec3 eye;uniform float time;
`;
  const SKY = `
uniform sampler2D noise;
vec3 sky(vec3 d){float h=max(d.z,0.);vec3 c=mix(vec3(.66,.77,.89),vec3(.16,.33,.66),pow(h,.55));
 float s=max(dot(d,SUN),0.);c+=vec3(1.,.78,.5)*(pow(s,7.)*.16+pow(s,220.)*.6);return c;}
vec3 clouds(vec3 d){vec3 c=sky(d);if(d.z>.015){vec2 p=d.xy/(d.z+.16);
 float n=texture(noise,p*.045+time*.00012).r*.62+texture(noise,p*.13-time*.0002).g*.27+texture(noise,p*.5).b*.11;
 float k=smoothstep(.53,.74,n)*smoothstep(.015,.2,d.z);c=mix(c,mix(vec3(.80,.85,.92),vec3(1.18,1.14,1.08),smoothstep(.76,.56,n)),k*.75);}
 return c+vec3(9.,7.6,5.6)*smoothstep(.99985,.99993,dot(d,SUN));}
`;
  const LIGHT = SKY + `
uniform sampler2DShadow shNear,shFar,shCar;uniform mat4 mNear,mFar,mCar;
float tap(sampler2DShadow s,vec3 p,float e){return texture(s,p+vec3(-e,-e*.4,0.))*.25+texture(s,p+vec3(e*.4,-e,0.))*.25+texture(s,p+vec3(e,e*.4,0.))*.25+texture(s,p+vec3(-e*.4,e,0.))*.25;}
bool own=false;
float shade(vec3 P,vec3 N){float l=1.;vec3 q=P+N*.07;vec3 a=(mNear*vec4(q,1.)).xyz*.5+.5;vec2 f=abs(a.xy-.5);float m=max(f.x,f.y);
 float far=1.;if(m>.44){vec3 b=(mFar*vec4(P+N*.6,1.)).xyz*.5+.5;if(all(lessThan(abs(b-.5),vec3(.499))))far=tap(shFar,b,.0005);}
 if(m<.495)l=mix(tap(shNear,a,.00022),far,smoothstep(.44,.49,m));else l=far;
 vec3 c=(mCar*vec4(q,1.)).xyz*.5+.5;c.z-=.0025;if(!own&&all(lessThan(abs(c-.5),vec3(.499))))l=min(l,tap(shCar,c,.0016));return l;}
vec3 lit(vec3 c,vec3 N,float sh){float d=max(dot(N,SUN),0.);
 vec3 amb=mix(vec3(.21,.20,.17),vec3(.40,.49,.63),N.z*.5+.5);return c*(vec3(2.55,2.28,1.9)*d*sh+amb);}
vec3 finish(vec3 c,vec3 P){vec3 d=P-eye;float l=length(d);d/=max(l,.001);float f=1.-exp(-pow(l/5200.,1.15));
 vec3 h=sky(vec3(d.xy,max(d.z,.02)));c=mix(c,h*.93,clamp(f,0.,1.));c=mix(vec3(dot(c,vec3(.3,.59,.11))),c,.88)*.9;
 c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);return pow(clamp(c,0.,1.),vec3(1./2.2));}
vec3 lin(vec3 c){return pow(c,vec3(2.2));}
`;
  const S = {
    /* the triangles of the level: a texture or a plain colour; ink: 0 texture, 1 plain, 2 glass, 3 paint on the road, 4 windows */
    solid: [`in vec3 a;in vec2 t;in vec3 c;uniform float uvs,q;out vec3 P;out vec2 uv;out vec3 col;void main(){P=a/q;uv=t*uvs;col=c;gl_Position=view*vec4(P,1.);}`,
      LIGHT + `in vec3 P;in vec2 uv;in vec3 col;uniform sampler2D tex;uniform int ink;uniform bool cut;out vec4 o;
void main(){vec4 t=ink==1||ink==2||ink==3?vec4(1.):texture(tex,uv);if(cut){if(t.a<.42)discard;}
 vec3 N=normalize(cross(dFdx(P-eye),dFdy(P-eye)));vec3 d=normalize(P-eye);if(dot(N,d)>0.)N=-N;
 vec3 c=t.rgb*lin(col);if(ink==2)c=vec3(.03,.04,.05);
 if(ink==3){N=vec3(0.,0.,1.);float w=texture(noise,P.xy*.9).b*.6+texture(noise,P.xy*.11).r*.4;c*=mix(.62,.95,smoothstep(.3,.5,w));}
 float sh=dot(N,SUN)>0.?shade(P,N):0.;vec3 r=lit(c,N,sh);
 float low=dot(t.rgb,vec3(.4));float g=ink==2?1.:ink==4?smoothstep(.055,.02,low):0.;
 if(g>0.){vec3 v=reflect(d,N);float f=.10+.75*pow(1.-max(dot(-d,N),0.),4.);r+=g*f*sky(vec3(v.xy,abs(v.z)));r+=g*vec3(3.)*pow(max(dot(v,SUN),0.),300.)*sh;}
 o=vec4(finish(r,P),1.);}`],
    /* roads, yards, pavements. a.w: how far from the middle of the Via Cantonale (for the tracks of the wheels) */
    paved: [`in vec3 a;in vec4 n;in vec3 c;uniform float q;out vec3 P;out vec3 nn;out float side;void main(){P=a/q;nn=n.xyz;side=n.w*6.35;gl_Position=view*vec4(P,1.);}`,
      LIGHT + `in vec3 P;in vec3 nn;in float side;uniform int kind;out vec4 o;
void main(){vec3 N=normalize(nn);vec2 p=P.xy;float l=distance(P,eye);
 float a=texture(noise,p*1.9).b,b=texture(noise,p*.043).r,m=texture(noise,p*.21).g,e=texture(noise,p*7.).a;float near=smoothstep(45.,4.,l);
 vec3 c;float gloss=0.;
 if(kind<2){c=mix(vec3(.060,.061,.064),vec3(.105,.104,.101),b*.7+m*.5-.1);c*=1.+(a-.5)*.7*near;c+=near*vec3(.10,.098,.09)*smoothstep(.66,.8,e);
  if(kind==1)c*=1.18;
  float s=abs(side);if(kind==0&&s<6.2){float w=min(abs(s-1.0),abs(s-2.45));c*=1.-.26*smoothstep(.42,.05,w)*(.6+.8*m);c*=1.+.16*smoothstep(.35,.0,abs(s-1.72));c*=1.+.35*smoothstep(3.3,3.9,s)*m;gloss=smoothstep(.45,.1,w)*.5;}
  vec2 k=texture(noise,p*.06).gb;float crack=smoothstep(.012,.0,abs(texture(noise,p*.09+k*.07).r-.5))*smoothstep(.52,.62,b);c*=1.-.45*crack*near;}
 else if(kind==2)c=mix(vec3(.118,.117,.113),vec3(.168,.165,.158),m)*(1.+(a-.5)*.45*near);
 else if(kind==3)c=mix(vec3(.17,.155,.13),vec3(.27,.255,.22),a*.7+m*.3);
 else {c=vec3(.33,.325,.31)*(.8+.4*m);}
 vec3 f=normalize(cross(dFdx(P-eye),dFdy(P-eye)));if(dot(f,P-eye)>0.)f=-f;if(kind==4)N=f;
 N=normalize(N+vec3(a-.5,e-.5,0.)*.22*near);vec3 d=normalize(P-eye);
 float sh=shade(P,vec3(0.,0.,1.));vec3 r=lit(c,N,sh);vec3 v=reflect(d,N);float fr=pow(1.-max(dot(-d,N),0.),5.);
 r+=(fr*.16*(1.+gloss))*sky(vec3(v.xy,abs(v.z)))+vec3(1.2,1.05,.85)*pow(max(dot(v,SUN),0.),14.)*.16*sh;
 o=vec4(finish(r,P),1.);}`],
    /* the ground: a grid (x, y from the number of the vertex), its height, its normal; what grows there is in a texture */
    ground: [`in float z;in vec3 n;uniform vec4 grid;uniform int nx;uniform float drop;out vec3 P;out vec3 nn;void main(){vec2 c=grid.xy+vec2(float(gl_VertexID%nx),float(gl_VertexID/nx))*grid.z;P=vec3(c,z-drop);nn=n;gl_Position=view*vec4(P,1.);}`,
      LIGHT + `in vec3 P;in vec3 nn;uniform sampler2D what;uniform vec4 grid;uniform vec2 whatSize;uniform vec4 hole;uniform float lake;out vec4 o;
void main(){if(P.x>hole.x&&P.x<hole.z&&P.y>hole.y&&P.y<hole.w)discard;vec3 N=normalize(nn);vec2 p=P.xy;float l=distance(P,eye),near=smoothstep(70.,6.,l);
 vec4 q=texture(noise,p*.35),g=texture(noise,p*.023),e=texture(noise,p*2.7);
 vec2 wob=(texture(noise,p*.05).gb-.5)*min(grid.z,24.)*1.1;vec4 w=texture(what,((p+wob-grid.xy)/grid.z+.5)/whatSize);   /* wood, paved, rock, gravel */
 w=smoothstep(.25,.75,w+(q.g-.5)*.35);
 vec3 d=normalize(P-eye);
 vec3 c=mix(vec3(.052,.094,.022),vec3(.098,.128,.036),g.r*.8+q.g*.45-.15);c=mix(c,vec3(.155,.145,.062),smoothstep(.55,.8,g.g)*.5);c*=.72+.56*mix(.5,e.b,near)*1.;
 vec3 wood=mix(vec3(.075,.058,.032),vec3(.13,.095,.05),q.b);wood=mix(wood,vec3(.055,.085,.022),smoothstep(.45,.62,g.b));
 wood=mix(wood,vec3(.040,.066,.018)*(.75+.5*q.g),smoothstep(260.,700.,l));
 vec3 rock=mix(vec3(.17,.16,.14),vec3(.33,.31,.27),q.r*.7+e.g*.4)*(.7+.5*texture(noise,vec2(p.x+p.y,P.z*2.2)*.06).r);rock=mix(rock,c*.8,smoothstep(.8,.93,N.z)*.7);
 c=mix(c,wood,w.r);c=mix(c,vec3(.115,.113,.11)*(.8+.4*q.g),w.g);c=mix(c,rock,max(w.b,smoothstep(.72,.58,N.z)*.8));c=mix(c,vec3(.24,.22,.18)*(.7+.6*e.b),w.a);
 N=normalize(N+vec3(e.b-.5,e.g-.5,0.)*.5*near);
 float sh=shade(P,normalize(nn));vec3 r=lit(c,N,sh);o=vec4(finish(r,P),1.);}`],
    lake: [`in vec2 a;uniform float level;out vec3 P;void main(){P=vec3(a,level);gl_Position=view*vec4(P,1.);}`,
      LIGHT + `in vec3 P;out vec4 o;void main(){vec3 d=normalize(P-eye);float l=distance(P,eye);
 vec2 n=(texture(noise,P.xy*.021+time*.004).gb+texture(noise,P.xy*.07-time*.006).bg-1.)*.16*smoothstep(4000.,100.,l);vec3 N=normalize(vec3(n,1.));
 vec3 v=reflect(d,N);float f=.03+.97*pow(1.-max(dot(-d,N),0.),5.);vec3 c=mix(vec3(.02,.075,.10),sky(vec3(v.xy,abs(v.z))),f);c+=vec3(2.,1.8,1.4)*pow(max(dot(v,SUN),0.),180.);o=vec4(finish(c,P),1.);}`],
    /* trees close by: cards of leaves round a trunk. i: foot and turn, k: height, width, shade */
    tree: [`in vec3 a;in vec3 n;in vec2 t;in float leaf;in vec4 i;in vec3 k;out vec3 P;out vec3 nn;out vec2 uv;out float lf;out float tint;out float deep;
void main(){float s=sin(i.w),c=cos(i.w);vec3 v=vec3(a.xy*k.y,a.z*k.x);v.xy=mat2(c,s,-s,c)*v.xy;float sway=leaf*sin(time*1.3+i.x+a.z*5.)*.02*k.x*a.z;v.x+=sway;
 P=i.xyz+v;nn=vec3(mat2(c,s,-s,c)*n.xy,n.z);uv=t;lf=leaf;tint=k.z;deep=clamp(length(a.xy)*1.1+a.z*.45,0.,1.);gl_Position=view*vec4(P,1.);}`,
      LIGHT + `in vec3 P;in vec3 nn;in vec2 uv;in float lf,tint,deep;uniform sampler2D tex;uniform vec3 leafA,leafB;out vec4 o;
void main(){vec3 c;vec3 N=normalize(nn);if(lf>.5){vec4 t=texture(tex,uv);if(t.a<.4)discard;c=mix(leafA,leafB,tint)*(t.g*1.5+.12);}else c=vec3(.13,.105,.08)*(.6+.8*texture(noise,vec2(uv.x*2.,P.z*.3)).g);
 float sh=shade(P,N*4.);float back=lf*pow(max(dot(normalize(P-eye),SUN),0.),3.)*.7;vec3 r=lit(c,N,sh*mix(.55,1.,deep))*mix(.55,1.08,deep*lf+1.-lf)+c*vec3(1.6,1.7,.7)*back*sh;o=vec4(finish(r,P),1.);}`],
    /* trees further off: one picture of the same tree that turns to the camera */
    card: [`in vec2 a;in vec4 i;in vec3 k;uniform vec2 cells;out vec3 P;out vec2 uv;out vec2 at;out float tint;out vec3 R;
void main(){vec2 d=i.xy-eye.xy;float l=length(d);d/=max(l,.01);vec3 r=vec3(d.y,-d.x,0.);P=i.xyz+r*a.x*k.y*.62+vec3(0.,0.,a.y*k.x*1.04-.2);at=vec2(a.x,a.y*2.-1.);uv=vec2((i.w+a.x*.49+.5)/cells.x,a.y*.98+.01);tint=k.z;R=r;gl_Position=view*vec4(P,1.);if(l<cells.y)gl_Position=vec4(2.,2.,2.,1.);}`,
      LIGHT + `in vec3 P,R;in vec2 uv,at;in float tint;uniform sampler2D tex;uniform vec3 leaves[12];out vec4 o;
void main(){vec4 t=texture(tex,uv);if(t.a<.35)discard;int s=int(uv.x*6.);vec3 c=mix(leaves[s*2],leaves[s*2+1],tint)*(t.g/max(t.a,.3)*1.5+.12);
 vec3 f=vec3(R.y,-R.x,0.);vec3 N=normalize(R*at.x*.9+vec3(0.,0.,at.y*.6+.35)+f*-.55);float l=distance(P,eye);
 vec3 b=(mFar*vec4(P+SUN*2.5,1.)).xyz*.5+.5;float sh=.86;if(l<900.&&all(lessThan(abs(b-.5),vec3(.499))))sh=mix(.35,1.,tap(shFar,b,.0008));
 vec3 r=lit(c,N,sh)*mix(.62,1.05,clamp(at.y*.5+.6,0.,1.));o=vec4(finish(r,P),1.);}`],
    /* the picture of a tree for the cards */
    shot: [`in vec3 a;in vec2 t;in float leaf;uniform vec2 cell;out vec2 uv;out float lf;out float dp;void main(){uv=t;lf=leaf;dp=clamp(length(a.xy)*1.1+a.z*.45,0.,1.);vec2 p=vec2(a.x/.62*.98,a.z/1.04*1.96-.98);gl_Position=vec4((p.x+cell.x*2.+1.)/cell.y-1.,p.y,a.y*.5,1.);}`,
      `in vec2 uv;in float lf,dp;uniform sampler2D tex;out vec4 o;void main(){float g=.18;if(lf>.5){vec4 t=texture(tex,uv);if(t.a<.4)discard;g=t.g*mix(.5,1.,dp);}o=vec4(g,g,g,1.);}`],
    grass: [`in vec3 a;in vec2 t;in vec4 i;uniform vec2 reach;out vec3 P;out vec2 uv;out float k;void main(){float l=distance(i.xy,eye.xy);float s=(.55+.7*i.w)*(1.-smoothstep(reach.x,reach.y,l));float r=i.w*41.;
 vec2 p=mat2(cos(r),sin(r),-sin(r),cos(r))*a.xy;P=i.xyz+vec3(p,a.z)*s;P.x+=a.z*sin(time*1.7+i.x*.6+i.y*.4)*.05*s;uv=t;k=fract(i.w*7.);gl_Position=s<.03?vec4(2.,2.,2.,1.):view*vec4(P,1.);}`,
      LIGHT + `in vec3 P;in vec2 uv;in float k;uniform sampler2D tex;out vec4 o;void main(){vec4 t=texture(tex,uv);if(t.a<.4)discard;vec3 c=mix(vec3(.064,.112,.024),vec3(.125,.150,.045),k)*(.55+.95*t.g)*mix(.62,1.2,1.-uv.y);if(t.r>t.g+.05||t.b>t.g)c=t.rgb;
 float sh=shade(P,vec3(0.,0.,1.));o=vec4(finish(lit(c,vec3(0.,0.,1.),sh)*.92,P),1.);}`],
    /* the houses beyond the scene: boxes with a ridge. v.z: 0 floor, 1 eaves, 2 ridge */
    house: [`in vec3 v;in vec4 a,b;in float roof;out vec3 P;out vec3 g;flat out float rf;flat out float id;void main(){float s=sin(b.x),c=cos(b.x);vec2 q=vec2(v.x*a.z,v.y*a.w);g=vec3(q,0.);
 q=mat2(c,s,-s,c)*q+a.xy;float h=v.z<.5?b.w-2.:v.z<1.5?b.y:b.z;g.z=h-b.w;P=vec3(q,h);rf=roof;id=fract(sin(dot(a.xy,vec2(12.98,78.23)))*437.5);gl_Position=view*vec4(P,1.);}`,
      LIGHT + `in vec3 P,g;flat in float rf,id;out vec4 o;void main(){vec3 N=normalize(cross(dFdx(P-eye),dFdy(P-eye)));vec3 d=normalize(P-eye);if(dot(N,d)>0.)N=-N;vec3 c;
 if(N.z>.2){c=rf<1.5?mix(vec3(.30,.17,.115),vec3(.36,.27,.21),id):rf<2.5?vec3(.25,.24,.22):rf<3.5?vec3(.33):vec3(.36,.35,.33);c*=.85+.3*texture(noise,P.xy*.2).g;}
 else{c=mix(vec3(.72,.66,.55),vec3(.78,.62,.40),step(.7,id));c=mix(c,vec3(.75,.74,.72),step(.35,fract(id*7.)));vec2 w=vec2(abs(N.x)>abs(N.y)?P.y:P.x,g.z);vec2 f=fract(w/vec2(3.1,2.9));float s=step(.32,f.x)*step(f.x,.66)*step(.32,f.y)*step(f.y,.8);c=mix(c,vec3(.05,.06,.07),s*(1.-clamp(length(fwidth(w))*.5,0.,1.))+.16*clamp(length(fwidth(w))*.5,0.,1.));}
 float l=distance(P,eye);float sh=dot(N,SUN)>0.?shade(P,N):0.;o=vec4(finish(lit(c,N,sh),P),1.);}`],
    /* a car: everything but its shape is painted here by place. part: 0 body, 1 wheel */
    car: [`in vec3 a;in vec3 n;uniform mat4 at;out vec3 P,p,m,nn;void main(){vec4 w=at*vec4(a,1.);P=w.xyz;p=a;m=n;nn=mat3(at)*n;gl_Position=view*w;}`,
      LIGHT + `in vec3 P,p,m,nn;uniform int part;uniform vec3 paint;uniform float brake,glow;uniform sampler2D plate;out vec4 o;
float box(vec2 q,vec2 c,vec2 h,float r){vec2 d=abs(q-c)-h+r;return length(max(d,0.))+min(max(d.x,d.y),0.)-r;}
float in_(float d){float w=max(fwidth(d),1e-4);return clamp(.5-d/w,0.,1.);}
void main(){vec3 N=normalize(nn),d=normalize(P-eye);if(dot(N,d)>0.)N=normalize(N-d*dot(N,d)*1.02);vec3 c=paint;float shine=1.,rough=0.;vec3 add=vec3(0.);
 if(part==1){float r=length(p.xz);shine=.12;c=vec3(.018);if(r<.236&&p.y>.0){float a=atan(p.z,p.x);float s=abs(fract(a/6.2832*5.)-.5)*2.;float sp=smoothstep(.52,.62,s+.18*(1.-r/.236));sp=max(sp,max(step(.205,r),step(r,.062)));c=mix(vec3(.012),vec3(.50,.51,.53),sp);shine=.5*sp;}}
 else{float y=abs(p.y);vec3 g=abs(m);vec2 s=p.xz;
  float roofline=1.;
  /* side windows: the glass house between the shoulder and the roof, with its pillars */
  if(y>.42&&g.y>.45&&p.z>.93){float zt=1.37-max(0.,-p.x-1.25)*.45;float zb=.965+max(0.,-p.x-.4)*.035;
   float a=p.x-(.98-(p.z-.95)*1.36),b=-1.52+(p.z-.95)*.36-p.x;float w=max(max(a,b),max(p.z-zt,zb-p.z))+.02;float pil=.035-abs(p.x+.20+(p.z-1.)*.05);w=max(w,pil);float pc=.028-abs(p.x+1.12-(p.z-1.)*.25);w=max(w,pc);
   float k=in_(w);c=mix(c,vec3(.012,.015,.018),k);shine=mix(shine,1.4,k);float tr=in_(w-.022)-k;c=mix(c,vec3(.02),max(tr,0.));}
  /* windscreen and rear window */
  if(p.z>.95&&g.y<.62){float f=max(max(p.x-(1.02-(y*y)*.05),.33-p.x+y*y*.06),y-(.75-(p.z-.95)*.33));float k=in_(f);float b=max(max(-1.90-p.x,p.x+1.56+0.*y),max(y-.56,max(1.02-p.z,p.z-1.36)));k=max(k,in_(b));c=mix(c,vec3(.012,.015,.018),k);shine=mix(shine,1.4,k);}
  /* doors, bonnet */
  if(g.y>.4&&p.z<1.4){float l=min(abs(p.x+.20),min(abs(p.x-.78+max(0.,p.z-.6)*.15),abs(p.x+1.12-max(0.,.62-p.z)*.9)));l=max(l,max(.30-p.z,p.z-.965));c*=1.-.75*in_(l-.004);
   float h=min(box(s,vec2(-.02-.02,.80),vec2(.085,.016),.014),box(s,vec2(-.96,.815),vec2(.085,.016),.014));c=mix(c,c*.35,in_(h));}
  /* black sills and lips of the bumpers */
  float sill=p.z-(g.y>.5&&abs(p.x)<1.6?.30:.36);c=mix(c,vec3(.02),in_(sill));shine=mix(shine,.15,in_(sill));if(m.z<-.5)c=vec3(.01);
  vec2 q=vec2(y,p.z);
  if(p.x>1.45){float gr=box(q,vec2(0.,.42),vec2(.50,.085),.05);float k=in_(gr);c=mix(c,vec3(.015)+.03*step(.5,fract(p.z*34.)),k);shine=mix(shine,.2,k);
   float gr2=box(q,vec2(0.,.632),vec2(.40,.022),.02);k=in_(gr2);c=mix(c,vec3(.015),k);
   float hl=max(max(.50-y,(1.60+(.79-y)*1.0)-p.x),max(.585+ (y-.5)*.12-p.z,p.z-.715-(y-.5)*.10));k=in_(hl);c=mix(c,vec3(.55,.58,.60)*(.35+.65*smoothstep(.09,.02,abs(length(vec2((y-.66)*1.,(p.z-.665)*1.7))-.035))),k);shine=mix(shine,1.1,k);add+=k*vec3(1.6,1.5,1.3)*smoothstep(.075,.01,length(vec2(y-.66,(p.z-.662)*1.6)))*(.5+glow);
   if(p.x>1.9&&y<.26&&p.z>.435&&p.z<.545){c=texture(plate,vec2(p.y/.52+.5,.5-(p.z-.435)/.22)).rgb;shine=.1;}}
  if(p.x<-1.55){float tl=max(max(.52-y,p.x+1.74+(y-.6)*-.5),max(.80-p.z,p.z-.965));float k=in_(tl);c=mix(c,vec3(.30,.012,.012),k);add+=k*vec3(1.3,.03,.02)*(.10+brake)*(.6+.4*step(.35,fract(p.z*28.)));
   float bl=max(y-.30,abs(p.z-1.375)-.012);if(p.x>-1.8)add+=in_(bl)*vec3(1.4,.02,.02)*brake;
   float bt=min(abs(p.z-.62)-.004,max(abs(y-.70)-.004,.62-p.z));if(p.z<.95)c*=1.-.7*in_(max(bt,y-.72));
   if(p.x<-1.9&&y<.27&&p.z>.655&&p.z<.775){c=texture(plate,vec2(.5-p.y/.54,.5-(p.z-.655)/.24+.5)).rgb;shine=.1;}
   float rl=box(q,vec2(0.,.33),vec2(.5,.055),.03);k=in_(rl);c=mix(c,vec3(.02),k);shine=mix(shine,.15,k);}}
 /* its own shadow map only draws stripes on a body this round */
 own=true;float sh=shade(P,N);float under=mix(.5,1.,smoothstep(.1,.6,p.z+float(part)*.5));vec3 r=lit(c,N,sh)*under;vec3 v=reflect(d,N);float f=.045+.8*pow(1.-max(dot(-d,N),0.),4.5);
 vec3 en=v.z>0.?sky(v):mix(vec3(.10,.11,.09),sky(vec3(v.xy,.02))*.6,smoothstep(-.25,0.,v.z));en*=mix(.45,1.,smoothstep(-.02,.2,v.z));r+=en*f*shine*under+vec3(5.,4.5,3.6)*pow(max(dot(v,SUN),0.),420.)*shine*sh+vec3(.5,.45,.36)*pow(max(dot(v,SUN),0.),24.)*.35*shine*sh;
 o=vec4(finish(r+add,P),1.);}`],
    /* the soft dark under the other cars */
    dark: [`in vec2 a;uniform mat4 at;out vec2 q;void main(){q=a;gl_Position=view*at*vec4(a.x*2.35,a.y*1.15,.03,1.);}`,
      `in vec2 q;out vec4 o;void main(){vec2 d=max(abs(q)-vec2(.72,.55),0.)/vec2(.28,.45);o=vec4(0.,0.,0.,.62*smoothstep(1.,0.,length(d)));}`],
    sky: [`in vec2 a;uniform mat4 back;out vec3 d;void main(){vec4 p=back*vec4(a,1.,1.);d=p.xyz/p.w-eye;gl_Position=vec4(a,.99999,1.);}`,
      SKY + `in vec3 d;out vec4 o;void main(){vec3 c=clouds(normalize(d))*.86;c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);o=vec4(pow(clamp(c,0.,1.),vec3(1./2.2)),1.);}`],
    /* what throws shadows */
    cast: [`in vec3 a;in vec2 t;uniform float uvs,q;uniform mat4 at;out vec2 uv;void main(){uv=t*uvs;gl_Position=view*at*vec4(a/q,1.);}`,
      `in vec2 uv;uniform sampler2D tex;uniform bool cut;void main(){if(cut&&texture(tex,uv).a<.42)discard;}`],
    castTree: [`in vec3 a;in vec2 t;in float leaf;in vec4 i;in vec3 k;out vec2 uv;out float lf;void main(){float s=sin(i.w),c=cos(i.w);vec3 v=vec3(a.xy*k.y,a.z*k.x);v.xy=mat2(c,s,-s,c)*v.xy;uv=t;lf=leaf;gl_Position=view*vec4(i.xyz+v,1.);}`,
      `in vec2 uv;in float lf;uniform sampler2D tex;void main(){if(lf>.5&&texture(tex,uv).a<.4)discard;}`]
  };
  const PROG = {};
  function program(name) {
    const p = gl.createProgram(), sh = [gl.VERTEX_SHADER, gl.FRAGMENT_SHADER].map((t, i) => {
      const s = gl.createShader(t);
      gl.shaderSource(s, HEAD + S[name][i]); gl.compileShader(s); gl.attachShader(p, s);
      return s;
    });
    NAMES.forEach((n, i) => gl.bindAttribLocation(p, i, n));         // the same places in every program: they share vertex arrays
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(name + ': ' + sh.map(s => gl.getShaderInfoLog(s)).join(' ') + gl.getProgramInfoLog(p));
    const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS), UNIT = { tex: 0, what: 0, plate: 0, noise: 1, shNear: 2, shFar: 3, shCar: 4 };
    gl.useProgram(p);
    for (let i = 0; i < n; i++) {
      const a = gl.getActiveUniform(p, i), k = a.name.replace('[0]', '');
      u[k] = gl.getUniformLocation(p, a.name);
      if (k in UNIT) gl.uniform1i(u[k], UNIT[k]);
    }
    return { p, u };
  }
  /* a vertex array: {attribute: [buffer or data, numbers, type, normalised, stride, offset, per instance]} */
  const vbo = (d, target) => { const b = gl.createBuffer(); gl.bindBuffer(target || gl.ARRAY_BUFFER, b); gl.bufferData(target || gl.ARRAY_BUFFER, d, gl.STATIC_DRAW); return b; };
  const NAMES = ['a', 't', 'c', 'n', 'z', 'i', 'k', 'v', 'b', 'leaf', 'roof'];
  function vao(attrs, index) {
    const va = gl.createVertexArray();
    let ib = null;
    if (index) { gl.bindVertexArray(null); ib = index instanceof WebGLBuffer ? index : vbo(index, gl.ELEMENT_ARRAY_BUFFER); }
    gl.bindVertexArray(va);
    for (const k in attrs) {
      const [d, n, type, norm, stride, off, inst] = attrs[k], at = NAMES.indexOf(k);
      if (d instanceof WebGLBuffer) gl.bindBuffer(gl.ARRAY_BUFFER, d); else vbo(d);
      gl.enableVertexAttribArray(at);
      gl.vertexAttribPointer(at, n, type || gl.FLOAT, !!norm, stride || 0, off || 0);
      if (inst) gl.vertexAttribDivisor(at, 1);
    }
    if (ib) gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    gl.bindVertexArray(null);
    return va;
  }

  /* ---- textures ---- */
  let aniso = null;
  function picture(src, opt) {
    const t = gl.createTexture(), o = opt || {};
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    const f = o.linear ? gl.RGBA8 : gl.SRGB8_ALPHA8;
    if (o.w) gl.texImage2D(gl.TEXTURE_2D, 0, f, o.w, o.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, src);
    else gl.texImage2D(gl.TEXTURE_2D, 0, f, gl.RGBA, gl.UNSIGNED_BYTE, src);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    if (o.clamp) for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE);
    if (aniso && !o.plain) gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, small ? 4 : 8);
    return t;
  }
  /* four independent noises that tile, r: soft clouds, g: middle, b: fine, a: grains */
  function noise() {
    const n = 512, o = new Uint8Array(n * n * 4), rnd = random(7);
    [[4, 6], [16, 5], [64, 3], [256, 1]].forEach(([first, octaves], ch) => {
      const s = new Float32Array(n * n);
      for (let q = 0, f = first, amp = 1; q < octaves && f <= n; q++, f *= 2, amp *= 0.55) {
        const g = new Float32Array(f * f).map(() => rnd());
        for (let y = 0; y < n; y++) {
          const v = y * f / n, j = v | 0, b = v - j, tb = b * b * (3 - 2 * b), r0 = j * f, r1 = (j + 1) % f * f;
          for (let x = 0; x < n; x++) {
            const u = x * f / n, i = u | 0, a = u - i, ta = a * a * (3 - 2 * a), i1 = (i + 1) % f;
            s[y * n + x] += amp * ((g[r0 + i] * (1 - ta) + g[r0 + i1] * ta) * (1 - tb) + (g[r1 + i] * (1 - ta) + g[r1 + i1] * ta) * tb);
          }
        }
      }
      let m = 0, d = 0;
      for (const v of s) m += v / s.length;
      for (const v of s) d += (v - m) * (v - m) / s.length;
      d = Math.sqrt(d);
      for (let i = 0; i < s.length; i++) o[i * 4 + ch] = clamp(127.5 + (s[i] - m) / d * 42, 0, 255);
    });
    return picture(o, { w: n, h: n, linear: true, plain: true });
  }
  function paint(w, h, draw) { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d', { willReadFrequently: true }), w, h); return c; }
  /* the pixels of a canvas with the colour spread under the cut-out, so that small mipmaps get no dark rim */
  function cutout(c, fill) {
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height), p = d.data;
    for (let i = 0; i < p.length; i += 4) if (p[i + 3] < 8) { p[i] = fill[0]; p[i + 1] = fill[1]; p[i + 2] = fill[2]; }
    return picture(new Uint8Array(p.buffer), { w: c.width, h: c.height, linear: true, clamp: true });
  }
  /* leaves: four cells side by side: broad leaves, needles, a palm frond, a dense small leaf */
  function leaves() {
    const rnd = random(11), n = 256;
    return cutout(paint(n * 4, n, g => {
      const grey = v => { v = clamp(v, 20, 255) | 0; return 'rgb(' + v + ',' + v + ',' + v + ')'; };
      const blade = (x, y, a, l, w, v) => { g.save(); g.translate(x, y); g.rotate(a); g.fillStyle = grey(v); g.beginPath(); g.moveTo(0, 0); g.quadraticCurveTo(l * .45, -w, l, 0); g.quadraticCurveTo(l * .45, w, 0, 0); g.fill(); g.restore(); };
      for (const [cell, count, l, w] of [[0, 210, 34, 11], [3, 420, 19, 7]])
        for (let i = 0; i < count; i++) {
          const a = rnd() * 6.283, r = Math.sqrt(rnd()) * 100 * (.8 + .2 * Math.sin(a * 5 + cell)), v = 60 + 130 * i / count + rnd() * 55;
          blade(cell * n + 128 + Math.cos(a) * r, 128 + Math.sin(a) * r, rnd() * 6.283, l * (.6 + rnd() * .6), w, v);
        }
      for (let b = 0; b < 15; b++) {                                 // a branch of a fir: twigs hanging from a middle line
        const x = n + 10 + b * 16.5, hang = 1 - Math.abs(b / 14 - .12) * .55;
        for (const s of [-1, 1]) for (let q = 0; q < 26; q++) {
          const t = q / 26;
          blade(x + t * 26, 128 + s * t * 105 * hang, s * (1.1 + rnd() * .7), 21, 2.6, 62 + 120 * t + rnd() * 50);
        }
      }
      for (let q = 0; q < 44; q++) {                                 // a fan leaf
        const a = -2.75 + q / 43 * 5.5;
        blade(2 * n + 105 + Math.cos(a) * 12, 128 + Math.sin(a) * 12, a, 112 * (.82 + rnd() * .2), 4.5, 100 + rnd() * 110);
      }
      g.fillStyle = grey(90); g.fillRect(2 * n, 125, 108, 6);
    }), [105, 105, 105]);
  }
  function blades() {
    const rnd = random(5);
    return cutout(paint(256, 128, g => {
      for (let i = 0; i < 130; i++) {
        const x = 12 + rnd() * 232, h = 45 + rnd() * 78, b = (rnd() - .5) * 46, v = 70 + rnd() * 150 | 0;
        g.fillStyle = 'rgb(' + v + ',' + v + ',' + v + ')'; g.beginPath(); g.moveTo(x - 2.4, 128); g.quadraticCurveTo(x - 1, 128 - h * .6, x + b, 128 - h); g.quadraticCurveTo(x + 2.4, 128 - h * .5, x + 2.6, 128); g.fill();
      }
      const F = ['#fff', '#f3d33c', '#f3d33c', '#a56ac9'];
      for (let i = 0; i < 9; i++) { g.fillStyle = F[i % 4]; g.beginPath(); g.arc(14 + rnd() * 228, 14 + rnd() * 50, 3.4, 0, 7); g.fill(); }
    }), [110, 110, 110]);
  }
  /* the number plates: the front one (long, one line) and below it the rear one (Swiss, two lines would be 30 x 16 cm) */
  const plates = () => picture(paint(512, 256, g => {
    const plate = (y, h) => {
      g.fillStyle = '#f4f4f0'; g.fillRect(0, y, 512, h); g.strokeStyle = '#222'; g.lineWidth = 6; g.strokeRect(3, y + 3, 506, h - 6);
      g.fillStyle = '#d8232a'; g.fillRect(22, y + 34, 50, 60); g.fillStyle = '#fff'; g.fillRect(42, y + 44, 10, 40); g.fillRect(27, y + 59, 40, 10);
      g.fillStyle = '#111'; g.font = '700 92px Archivo, Arial, sans-serif'; g.textBaseline = 'middle'; g.textAlign = 'center'; g.fillText('TI DEMO', 285, y + h / 2 + 5, 390);
    };
    plate(0, 128); plate(128, 128);
  }), { clamp: true });

  /* ---- trees ---- */
  // the colours of the leaves (linear), dark and light, by sort: broad, tall, fir, cypress, palm, bush
  const LEAF = [[.036, .070, .016], [.078, .112, .026], [.044, .080, .018], [.092, .122, .030], [.014, .036, .016], [.028, .055, .022],
    [.018, .042, .017], [.028, .054, .021], [.045, .080, .022], [.080, .115, .035], [.032, .066, .015], [.072, .108, .026]];
  function treeShape(sort) {                                        // height 1, width 1 (radius .5)
    const rnd = random(31 + sort), a = [], n = [], t = [], lf = [];
    const quad = (p, u, v, cell, nn) => {
      const c = [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]];
      for (const [x, y] of c) {
        a.push(p[0] + u[0] * x + v[0] * y, p[1] + u[1] * x + v[1] * y, p[2] + u[2] * x + v[2] * y); n.push(nn[0], nn[1], nn[2]);
        t.push((cell + .5 + x * .49) / 4, .5 - y * .49); lf.push(1);
      }
    };
    const trunk = (h, r0, r1) => {
      for (let i = 0; i < 6; i++) {
        const q = [i, i + 1].map(k => [Math.cos(k / 6 * 6.2832), Math.sin(k / 6 * 6.2832)]);
        for (const [k, z] of [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]) {
          const r = z ? r1 : r0;
          a.push(q[k][0] * r, q[k][1] * r, z ? h : -.03); n.push(q[k][0], q[k][1], 0); t.push((i + k) / 6, z); lf.push(0);
        }
      }
    };
    /* cards in a round crown; size in shares of the height, asp: height to width of the tree */
    const crown = (count, mid, rh, rw, size, cell, asp, lumps) => {
      const L = [];
      for (let i = 0; i < lumps; i++) { const w = i * 2.4 + rnd(), z = lumps < 2 ? 0 : (i + .5) / lumps * 2 - 1, r = Math.sqrt(1 - z * z * .8); L.push([Math.cos(w) * r * .55, Math.sin(w) * r * .55, z * .62]); }
      for (let i = 0; i < count; i++) {
        const l = L[i % lumps], z = rnd() * 2 - 1, w = rnd() * 6.2832, r = Math.sqrt(1 - z * z), k = lumps < 2 ? 1 : .55, s = Math.pow(rnd(), .4);
        const d = [l[0] + Math.cos(w) * r * k * s, l[1] + Math.sin(w) * r * k * s, l[2] + z * k * s * .8], p = [d[0] * rw, d[1] * rw, mid + d[2] * rh];
        const nn = unit([d[0], d[1], d[2] * .8 + .25]), f = unit([d[0] + rnd() - .5, d[1] + rnd() - .5, d[2] * .6 + rnd() - .35]);
        const e = rnd() * 6.28, u0 = unit(cross(f, [.01, .02, 1])), v0 = cross(f, u0), q = size * (.75 + rnd() * .5);
        const u = u0.map((x, j) => x * Math.cos(e) + v0[j] * Math.sin(e)), v = v0.map((x, j) => x * Math.cos(e) - u0[j] * Math.sin(e));
        quad(p, [u[0] * q * asp, u[1] * q * asp, u[2] * q], [v[0] * q * asp, v[1] * q * asp, v[2] * q], cell, nn);
      }
    };
    if (sort === 0) { trunk(.42, .032, .016); crown(small ? 74 : 110, .62, .40, .47, .135, 0, 1.45, 9); }
    if (sort === 1) { trunk(.4, .028, .014); crown(small ? 56 : 84, .59, .43, .44, .105, 3, 1.9, 7); }
    if (sort === 5) crown(26, .46, .52, .45, .30, 3, .8, 3);
    if (sort === 3) { trunk(.1, .05, .05); for (let i = 0; i < 60; i++) { const z = rnd(), w = i * 2.4, r = .40 * Math.sin(Math.pow(z, .7) * 3.0 + .12), d = [Math.cos(w), Math.sin(w), .25]; quad([d[0] * r, d[1] * r, .04 + z * .92], [-d[1] * .26, d[0] * .26, 0], [d[0] * .06, d[1] * .06, .075], 3, unit(d)); } }
    if (sort === 2) {
      trunk(.95, .022, .003);
      for (let l = 0; l < 13; l++) {
        const z = .13 + l / 13 * .82, r = .5 * Math.pow(1 - l / 13.4, .85), c = l > 9 ? 4 : 6;
        for (let i = 0; i < c; i++) {
          const w = i / c * 6.2832 + l * .9 + rnd() * .3, d = [Math.cos(w), Math.sin(w)], h = r * .5;
          quad([d[0] * h, d[1] * h, z - h * .22], [d[0] * h, d[1] * h, -h * .28], [-d[1] * h * .85, d[0] * h * .85, 0], 1, unit([d[0], d[1], .7]));
        }
      }
      quad([0, 0, .95], [0, 0, .05], [.05, 0, 0], 1, [0, 0, 1]); quad([0, 0, .95], [0, 0, .05], [0, .05, 0], 1, [0, 0, 1]);
    }
    if (sort === 4) {
      trunk(.80, .03, .022);
      for (let i = 0; i < 26; i++) { const w = i * 2.4, el = 1.1 - i / 26 * 1.9, d = [Math.cos(w) * Math.cos(el), Math.sin(w) * Math.cos(el), Math.sin(el)], l = .25; quad([d[0] * l, d[1] * l, .82 + d[2] * l * .55], [d[0] * l, d[1] * l, d[2] * l * .55 - .015], [-Math.sin(w) * l, Math.cos(w) * l, 0], 2, unit([d[0], d[1], Math.abs(d[2]) + .5])); }
    }
    const b = { a: [new Float32Array(a), 3], n: [new Float32Array(n), 3], t: [new Float32Array(t), 2], leaf: [new Float32Array(lf), 1] };
    for (const k in b) b[k][0] = vbo(b[k][0]);
    return { b, count: a.length / 3 };
  }

  /* ---- the ground under the wheels, and what stands in the way ---- */
  const CELL = 0.5, BLOCK = 0.4;
  let G = {}, floor, fw, fh, wall, ww, wh, hidden, route = [], total = 0;
  function gridHeight(g, x, y) {
    const u = clamp((x - g.x) / g.step, 0, g.nx - 1.001), v = clamp((y - g.y) / g.step, 0, g.ny - 1.001), i = u | 0, j = v | 0, k = j * g.nx + i, a = u - i, b = v - j, z = g.z;
    return (z[k] * (1 - a) + z[k + 1] * a) * (1 - b) + (z[k + g.nx] * (1 - a) + z[k + g.nx + 1] * a) * b;
  }
  function floorAt(x, y) {
    const u = clamp(x / CELL - .5, 0, fw - 1.001), v = clamp(y / CELL - .5, 0, fh - 1.001), i = u | 0, j = v | 0, k = j * fw + i, a = u - i, b = v - j;
    return (floor[k] * (1 - a) + floor[k + 1] * a) * (1 - b) + (floor[k + fw] * (1 - a) + floor[k + fw + 1] * a) * b;
  }
  function makeFloor() {
    fw = Math.round(H.box[0] / CELL); fh = Math.round(H.box[1] / CELL);
    floor = new Float32Array(fw * fh); hidden = new Uint8Array(fw * fh);
    for (let j = 0; j < fh; j++) for (let i = 0; i < fw; i++) floor[j * fw + i] = gridHeight(G.near, (i + .5) * CELL, (j + .5) * CELL);
    for (const b of H.batches) if (b.kind === 'ground') {
      const { P, I } = b;
      for (let t = 0; t < I.length; t += 3) {
        const a = I[t] * 3, c = I[t + 1] * 3, d = I[t + 2] * 3, x0 = P[a] / H.q, y0 = P[a + 1] / H.q, z0 = P[a + 2] / H.q;
        const ex = P[c] / H.q - x0, ey = P[c + 1] / H.q - y0, ez = P[c + 2] / H.q - z0, fx = P[d] / H.q - x0, fy = P[d + 1] / H.q - y0, fz = P[d + 2] / H.q - z0, det = ex * fy - ey * fx;
        if (Math.abs(det) < 1e-5) continue;
        const i0 = Math.max(0, (Math.min(x0, x0 + ex, x0 + fx) / CELL - .5) | 0), i1 = Math.min(fw - 1, Math.ceil(Math.max(x0, x0 + ex, x0 + fx) / CELL - .5));
        const j0 = Math.max(0, (Math.min(y0, y0 + ey, y0 + fy) / CELL - .5) | 0), j1 = Math.min(fh - 1, Math.ceil(Math.max(y0, y0 + ey, y0 + fy) / CELL - .5));
        for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
          const x = (i + .5) * CELL - x0, y = (j + .5) * CELL - y0, u = (x * fy - y * fx) / det, v = (ex * y - ey * x) / det;
          if (u < -.01 || v < -.01 || u + v > 1.01) continue;
          const z = z0 + u * ez + v * fz, k = j * fw + i;
          hidden[k] = 1;
          if (z > floor[k] && z < floor[k] + 1.2) floor[k] = z;
        }
      }
    }
  }
  function makeWalls() {                                            // every face that crosses the height of a bumper marks its cells
    ww = Math.round(H.box[0] / BLOCK); wh = Math.round(H.box[1] / BLOCK); wall = new Uint8Array(ww * wh);
    const mark = (x, y) => { const i = x / BLOCK | 0, j = y / BLOCK | 0; if (i >= 0 && j >= 0 && i < ww && j < wh) wall[j * ww + i] = 1; };
    for (const b of H.batches) if (b.kind !== 'ground' && b.kind !== 'paint') {
      const { P, I } = b, p = new Float64Array(9);
      for (let t = 0; t < I.length; t += 3) {
        for (let k = 0; k < 3; k++) for (let c = 0; c < 3; c++) p[k * 3 + c] = P[I[t + k] * 3 + c] / H.q;
        const g = floorAt((p[0] + p[3] + p[6]) / 3, (p[1] + p[4] + p[7]) / 3), lo = g + .38, hi = g + 1.35;
        if (Math.max(p[2], p[5], p[8]) < lo || Math.min(p[2], p[5], p[8]) > hi) continue;
        const l = Math.max(Math.hypot(p[3] - p[0], p[4] - p[1], p[5] - p[2]), Math.hypot(p[6] - p[0], p[7] - p[1], p[8] - p[2]), Math.hypot(p[6] - p[3], p[7] - p[4], p[8] - p[5]));
        const n = Math.min(200, Math.ceil(l / .3) + 1);
        for (let i = 0; i <= n; i++) for (let j = 0; j <= n - i; j++) {
          const u = i / n, v = j / n, w = 1 - u - v, z = p[2] * w + p[5] * u + p[8] * v;
          if (z > lo && z < hi) mark(p[0] * w + p[3] * u + p[6] * v, p[1] * w + p[4] * u + p[7] * v);
        }
      }
    }
    for (const t of trees) if (t.s < 5) { mark(t.x, t.y); }
  }
  function onRoute(x, y) {                                          // {s: metres along the road, d: metres to its left, h: its heading}
    let best = 1e9, r = null;
    for (let i = 0; i + 1 < route.length; i++) {
      const a = route[i], b = route[i + 1], ex = b[0] - a[0], ey = b[1] - a[1], l2 = ex * ex + ey * ey, t = clamp(((x - a[0]) * ex + (y - a[1]) * ey) / l2, 0, 1);
      const dx = x - a[0] - ex * t, dy = y - a[1] - ey * t, q = dx * dx + dy * dy;
      if (q < best) { best = q; r = { s: a[2] + Math.sqrt(l2) * t, d: Math.sqrt(q) * Math.sign(ex * dy - ey * dx), h: Math.atan2(ey, ex) }; }
    }
    return r;
  }
  function along(s, off) {                                          // the place s metres along the road, off metres to the left
    s = clamp(s, 0, total - .01);
    let i = Math.min(route.length - 2, s / H.every | 0);
    while (i > 0 && route[i][2] > s) i--;
    while (i < route.length - 2 && route[i + 1][2] <= s) i++;
    const a = route[i], b = route[i + 1], c = route[Math.min(i + 2, route.length - 1)], t = (s - a[2]) / (b[2] - a[2]);
    const h0 = Math.atan2(b[1] - a[1], b[0] - a[0]), h1 = c === b ? h0 : Math.atan2(c[1] - b[1], c[0] - b[0]), h = h0 + (h1 - h0) * t;
    return { x: mix(a[0], b[0], t) - Math.sin(h) * off, y: mix(a[1], b[1], t) + Math.cos(h) * off, h };
  }

  /* ---- building the scene ---- */
  const M = {}, TILE = 104;
  let trees = [], treeNear = [], cards = null, grassTiles = [], leafTex, bladeTex, noiseTex, cardTex, plateTex, tilesX;
  function tiled(I, place) {                                        // sorts triangles into squares of the map: [index, [start, count] by tile]
    const n = I.length / 3, key = new Uint16Array(n), count = new Uint32Array(tilesX * tilesX + 1);
    for (let t = 0; t < n; t++) { const p = place(I[t * 3]), k = clamp(p[1] / TILE | 0, 0, tilesX - 1) * tilesX + clamp(p[0] / TILE | 0, 0, tilesX - 1); key[t] = k; count[k + 1]++; }
    for (let k = 0; k < count.length - 1; k++) count[k + 1] += count[k];
    const at = count.slice(), o = new Uint32Array(I.length);
    for (let t = 0; t < n; t++) { const w = at[key[t]]++ * 3; o[w] = I[t * 3]; o[w + 1] = I[t * 3 + 1]; o[w + 2] = I[t * 3 + 2]; }
    return [o, count];
  }
  function decode(b) {
    const n = b.n, x = sum(H['x' + n], Uint16Array), y = sum(H['y' + n], Uint16Array), z = sum(H['z' + n], Uint16Array), c = x.length;
    b.I = sum(H['i' + n], Uint32Array); b.P = new Uint16Array(c * 3);
    for (let i = 0; i < c; i++) { b.P[i * 3] = x[i]; b.P[i * 3 + 1] = y[i]; b.P[i * 3 + 2] = z[i]; }
  }
  function build(b) {
    const n = b.P.length / 3, st = b.kind === 'ground' ? 16 : 16, buf = new ArrayBuffer(n * st), u2 = new Uint16Array(buf), u1 = new Uint8Array(buf), i1 = new Int8Array(buf), P = b.P;
    const u = H['u' + b.n] && sum(H['u' + b.n], Uint16Array), v = u && sum(H['v' + b.n], Uint16Array);
    const c = ['r', 'g', 'b'].map(k => H[k + b.n] && sum(H[k + b.n], Uint8Array));
    let N = null;
    if (b.kind === 'ground') {                                      // smooth normals, from the faces round a place
      N = new Float32Array(n * 3);
      const same = new Map(), id = new Uint32Array(n);
      for (let i = 0; i < n; i++) { const k = P[i * 3] * 4294967296 + P[i * 3 + 1] * 65536 + P[i * 3 + 2], q = same.get(k); if (q === undefined) { same.set(k, i); id[i] = i; } else id[i] = q; }
      for (let t = 0; t < b.I.length; t += 3) {
        const [p, q, r] = [b.I[t], b.I[t + 1], b.I[t + 2]], d = k => P[q * 3 + k] - P[p * 3 + k], e = k => P[r * 3 + k] - P[p * 3 + k];
        const f = [d(1) * e(2) - d(2) * e(1), d(2) * e(0) - d(0) * e(2), d(0) * e(1) - d(1) * e(0)], s = f[2] < 0 ? -1 : 1;
        const up = f[2] * s > .5 * Math.hypot(...f) ? s : s * 1e-6;   // the upright edges of a slab take no part where it has a top
        for (const w of [p, q, r]) for (let k = 0; k < 3; k++) N[id[w] * 3 + k] += f[k] * up;
      }
      for (let i = 0; i < n; i++) {
        const w = id[i] * 3, l = Math.hypot(N[w], N[w + 1], N[w + 2]) || 1;
        for (let k = 0; k < 3; k++) i1[i * st + 8 + k] = N[w + k] / l * 127;
        let d = 6.35;
        if (b.g === 0) { const r = onRoute(P[i * 3] / H.q, P[i * 3 + 1] / H.q); d = clamp(r.d, -6.35, 6.35); }
        i1[i * st + 11] = d * 20;
      }
    }
    for (let i = 0; i < n; i++) {
      u2[i * 8] = P[i * 3]; u2[i * 8 + 1] = P[i * 3 + 1]; u2[i * 8 + 2] = P[i * 3 + 2];
      if (u) { u2[i * 8 + 4] = u[i]; u2[i * 8 + 5] = v[i]; }
      for (let k = 0; k < 3; k++) u1[i * st + 12 + k] = c[k] ? c[k][i] : b.c[k];
    }
    const [I, tiles] = tiled(b.I, i => [P[i * 3] / H.q, P[i * 3 + 1] / H.q]), B = vbo(buf), at = { a: [B, 3, gl.UNSIGNED_SHORT, false, st, 0], c: [B, 3, gl.UNSIGNED_BYTE, true, st, 12] };
    if (N) at.n = [B, 4, gl.BYTE, true, st, 8]; else at.t = [B, 2, gl.UNSIGNED_SHORT, false, st, 8];
    b.va = vao(at, I); b.tiles = tiles;
    b.window = /openings/.test(b.tex || '');
  }
  function ground(name) {
    const g = G[name], n = g.nx * g.ny, z = g.z, N = new Int8Array(n * 4), W = new Uint8Array(n * 4), k = H['gk_' + name];
    for (let j = 0; j < g.ny; j++) for (let i = 0; i < g.nx; i++) {
      const q = j * g.nx + i, a = Math.max(i - 1, 0), b = Math.min(i + 1, g.nx - 1), c = Math.max(j - 1, 0), d = Math.min(j + 1, g.ny - 1);
      const m = unit([(z[j * g.nx + a] - z[j * g.nx + b]) / ((b - a) * g.step), (z[c * g.nx + i] - z[d * g.nx + i]) / ((d - c) * g.step), 1]);
      N[q * 4] = m[0] * 127; N[q * 4 + 1] = m[1] * 127; N[q * 4 + 2] = m[2] * 127;
      if (k[q] > 0 && k[q] < 5) W[q * 4 + k[q] - 1] = 255;
    }
    const I = [], put = (a, b, c, d) => I.push(a, b, d, a, d, c);
    if (name === 'near') {
      const bw = (g.nx - 1) >> 1, bh = (g.ny - 1) >> 1, m = H.coarse;
      for (let j = 0; j < bh; j++) for (let i = 0; i < bw; i++) {
        const o = j * bw + i, q = j * 2 * g.nx + i * 2, s = g.nx;
        if (m[o >> 3] >> (7 - (o & 7)) & 1) put(q, q + 2, q + 2 * s, q + 2 * s + 2);
        else for (const e of [q, q + 1, q + s, q + s + 1]) put(e, e + 1, e + s, e + s + 1);
      }
    } else for (let j = 0; j < g.ny - 1; j++) for (let i = 0; i < g.nx - 1; i++) { const q = j * g.nx + i; put(q, q + 1, q + g.nx, q + g.nx + 1); }
    let idx = new Uint32Array(I), tiles = null;
    if (name === 'near') [idx, tiles] = tiled(idx, i => [g.x + i % g.nx * g.step, g.y + (i / g.nx | 0) * g.step]);
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, g.nx, g.ny, 0, gl.RGBA, gl.UNSIGNED_BYTE, W);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    for (const w of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, w, gl.CLAMP_TO_EDGE);
    M[name] = { va: vao({ z: [z, 1], n: [N, 3, gl.BYTE, true, 4] }, idx), n: idx.length, tiles, tex: t, g };
  }
  const rest = () => new Promise(r => setTimeout(r));               // lets the page draw the loading bar
  async function prepare() {
    tilesX = Math.ceil(Math.max(H.box[0], H.box[1]) / TILE);
    for (const k in H.grids) {
      const g = G[k] = H.grids[k], d = H['gz_' + k], z = g.z = new Float32Array(d.length), row = new Int32Array(g.nx);
      for (let j = 0; j < g.ny; j++) { let v = 0; for (let i = 0; i < g.nx; i++) { v += d[j * g.nx + i]; row[i] += v; z[j * g.nx + i] = row[i] / g.unit + 180 - H.low; } }
    }
    for (let i = 0; i < H.route.length; i += 2) {
      const p = [H.route[i], H.route[i + 1], 0], q = route[route.length - 1];
      if (q) p[2] = q[2] + Math.hypot(p[0] - q[0], p[1] - q[1]);
      route.push(p);
    }
    total = route[route.length - 1][2];
    H.batches.forEach(decode); await rest();
    makeFloor(); await rest();
    const x = sum(H.tx, Uint16Array), y = sum(H.ty, Uint16Array), z = sum(H.tz, Uint16Array), rnd = random(3);
    for (let i = 0; i < x.length; i++) trees.push({ x: x[i] / 10 + H.trees[0], y: y[i] / 10 + H.trees[1], z: z[i] / 20 + 200 - H.low, h: H.th[i] / 8, w: H.tw[i] / 8, s: H.ts[i], r: rnd(), t: rnd() });
    const mid = [H.box[0] / 2, H.box[1] / 2];
    if (small) trees = trees.filter((t, i) => i % 2 || Math.hypot(t.x - mid[0], t.y - mid[1]) < 600);
    treeNear = trees.filter(t => t.x > -60 && t.y > -60 && t.x < H.box[0] + 60 && t.y < H.box[1] + 60);
    makeWalls(); bar(.95); await rest();
    H.batches.forEach(build); bar(.97); await rest();
    for (const k in H.grids) ground(k);
    M.lake = vao({ a: [new Float32Array([-6000, -6000, 6000, -6000, 6000, 6000, -6000, -6000, 6000, 6000, -6000, 6000]), 2] });
    // trees
    leafTex = leaves(); bladeTex = blades(); plateTex = plates(); noiseTex = noise();
    M.shape = H.sorts.map((_, s) => treeShape(s));
    M.shape.forEach(s => { s.inst = gl.createBuffer(); s.va = instanced(s, s.inst); s.n = 0; });
    M.all = M.shape.map((s, k) => { const L = treeNear.filter(t => t.s === k), b = vbo(rows(L)); return { va: instanced(s, b), n: L.length, count: s.count }; });
    cards = { va: vao({ a: [new Float32Array([-1, 0, 1, 0, 1, 1, -1, 0, 1, 1, -1, 1]), 2], ...inst(vbo(rows(trees, true))) }), n: trees.length };
    shootTrees(); bar(.985); await rest();
    houses(); grass();
    for (const k of ['car', 'wheel']) M[k] = { va: vao({ a: [H[k + '_p'], 3], n: [H[k + '_n'], 3, gl.BYTE, true] }, new Uint32Array(H[k + '_i'])), n: H[k + '_i'].length };
    M.square = vao({ a: [new Float32Array([-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1]), 2] });
    for (const b of H.batches) { b.P = b.I = null; }
    for (const k in H.arrays) delete H[k];
  }
  const inst = b => ({ i: [b, 4, gl.FLOAT, false, 28, 0, 1], k: [b, 3, gl.FLOAT, false, 28, 16, 1] });
  const instanced = (s, b) => vao({ ...s.b, ...inst(b) });
  function rows(L, card) { const o = new Float32Array(L.length * 7); L.forEach((t, i) => o.set([t.x, t.y, t.z, card ? t.s : t.r * 6.283, t.h, t.w * (card ? 1 : 1), t.t], i * 7)); return o; }
  function shootTrees() {                                           // draws each tree once from the side into a row of pictures
    const n = 256, c = H.sorts.length, t = gl.createTexture(), f = gl.createFramebuffer(), r = gl.createRenderbuffer(), p = PROG.shot;
    gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 6, gl.RGBA8, n * c, n * 2);
    gl.bindRenderbuffer(gl.RENDERBUFFER, r); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, n * c, n * 2);
    gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, r);
    gl.viewport(0, 0, n * c, n * 2); gl.clearColor(.4, .4, .4, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE);
    gl.useProgram(p.p); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, leafTex);
    M.shape.forEach((s, k) => { gl.uniform2f(p.u.cell, k, c); gl.bindVertexArray(vao(s.b)); gl.drawArrays(gl.TRIANGLES, 0, s.count); });
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.bindTexture(gl.TEXTURE_2D, t); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    for (const w of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, w, gl.CLAMP_TO_EDGE);
    cardTex = t;
  }
  function houses() {
    const B = H.boxes, n = B.length / 8, a = new Float32Array(n * 4), b = new Float32Array(n * 4), r = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const [x, y, l, w, t, e, d, k] = B.subarray(i * 8, i * 8 + 8), g = x > 0 && y > 0 && x < H.box[0] && y < H.box[1] ? G.near : G.mid, base = gridHeight(g, x, y);
      const eave = Math.max((k === 4 || d - e < .8 ? d : e) - H.low, base + 2.2);
      a.set([x, y, l, w], i * 4); b.set([t, eave, Math.max(d - H.low, eave + .1), base], i * 4); r[i] = k;
    }
    const A = [-1, -1], C = [1, 1], D = [-1, 1], E = [1, -1], R = [-1, 0], T = [1, 0], v = [], at = (p, z) => [p[0], p[1], z], face = L => { for (let i = 2; i < L.length; i++) v.push(...L[0], ...L[i - 1], ...L[i]); };
    face([at(A, 0), at(E, 0), at(E, 1), at(A, 1)]); face([at(C, 0), at(D, 0), at(D, 1), at(C, 1)]); face([at(E, 0), at(C, 0), at(C, 1), at(T, 2), at(E, 1)]);
    face([at(D, 0), at(A, 0), at(A, 1), at(R, 2), at(D, 1)]); face([at(A, 1), at(E, 1), at(T, 2), at(R, 2)]); face([at(C, 1), at(D, 1), at(R, 2), at(T, 2)]);
    M.house = { va: vao({ v: [new Float32Array(v), 3], a: [a, 4, 0, 0, 0, 0, 1], b: [b, 4, 0, 0, 0, 0, 1], roof: [r, 1, 0, 0, 0, 0, 1] }), count: v.length / 3, n };
  }
  function grass() {                                                // tufts on the meadows by the road, in squares of 26 m
    const g = G.near, k = H.gk_near, rnd = random(9), T = new Map(), each = small ? 1 : 3;
    for (let j = 0; j < g.ny - 1; j++) for (let i = 0; i < g.nx - 1; i++) {
      if (k[j * g.nx + i] !== 0) continue;
      const x = i * g.step, y = j * g.step, d = Math.abs(onRoute(x, y).d);
      if (d > 48) continue;
      for (let q = 0; q < each; q++) {
        const px = x + rnd() * 1.5, py = y + rnd() * 1.5, c = (py / CELL | 0) * fw + (px / CELL | 0);
        if (hidden[c] || hidden[c + 1] || hidden[c - 1] || hidden[c + fw] || hidden[c - fw] || wall[(py / BLOCK | 0) * ww + (px / BLOCK | 0)]) continue;
        const key = (py / 26 | 0) * 100 + (px / 26 | 0);
        if (!T.has(key)) T.set(key, []);
        T.get(key).push(px, py, gridHeight(g, px, py) - .03, rnd());
      }
    }
    const a = [], t = [];
    for (let s = 0; s < 3; s++) {
      const c = Math.cos(s * 2.094) * .52, d = Math.sin(s * 2.094) * .52;
      for (const [u, z] of [[-1, 0], [1, 0], [1, 1], [-1, 0], [1, 1], [-1, 1]]) { a.push(c * u, d * u, z * .46); t.push((u + 1) / 2, 1 - z); }
    }
    const A = vbo(new Float32Array(a)), B = vbo(new Float32Array(t));
    for (const [key, L] of T) grassTiles.push({ x: key % 100 * 26 + 13, y: (key / 100 | 0) * 26 + 13, n: L.length / 4, va: vao({ a: [A, 3], t: [B, 2], i: [vbo(new Float32Array(L)), 4, 0, 0, 0, 0, 1] }) });
  }

  /* ---- shadows ---- */
  const SH = {};
  function shadowMap(name, size) {
    const t = gl.createTexture(), f = gl.createFramebuffer();
    gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, size, size);
    for (const [k, v] of [[gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, t, 0);
    gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    SH[name] = { t, f, size, m: new Float32Array(16), at: null };
  }
  const ONE = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  function sunView(name, at, half, deep) {
    const s = SH[name], step = 2 * half / s.size, L = look(SUN.map(v => v * deep), [0, 0, 0], [0, 0, 1]);
    const u = [L[0], L[4], L[8]], v = [L[1], L[5], L[9]], a = Math.round(dot(at, u) / step) * step, b = Math.round(dot(at, v) / step) * step, c = dot(at, SUN);   // whole texels: no shimmer
    const p = [0, 1, 2].map(i => u[i] * a + v[i] * b + SUN[i] * c);
    s.m = mul(flat(half, half, 1, 2 * deep), look(p.map((q, i) => q + SUN[i] * deep), p, [0, 0, 1]));
    gl.bindFramebuffer(gl.FRAMEBUFFER, s.f); gl.viewport(0, 0, s.size, s.size); gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.6, 3);
    return s;
  }
  function castStatic(s, at, reach) {
    const p = PROG.cast, seen = tilesNear(at, reach);
    gl.useProgram(p.p); gl.uniformMatrix4fv(p.u.view, false, s.m); gl.uniformMatrix4fv(p.u.at, false, ONE); gl.uniform1f(p.u.q, H.q); gl.disable(gl.CULL_FACE);
    for (const b of H.batches) {
      if (b.kind === 'ground' || b.kind === 'paint' || b.window) continue;
      gl.uniform1i(p.u.cut, b.cut ? 1 : 0); gl.uniform1f(p.u.uvs, 1 / b.uv);
      if (b.cut) bind(0, b.pic);
      strips(b, seen);
    }
    const t = PROG.castTree;
    gl.useProgram(t.p); gl.uniformMatrix4fv(t.u.view, false, s.m); bind(0, leafTex);
    for (const k of M.all) if (k.n) { gl.bindVertexArray(k.va); gl.drawArraysInstanced(gl.TRIANGLES, 0, k.count, k.n); }
    gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }

  /* ---- drawing ---- */
  const bind = (u, t) => { gl.activeTexture(gl.TEXTURE0 + u); gl.bindTexture(gl.TEXTURE_2D, t); };
  let planes = [];
  function tilesNear(at, reach) { const o = new Uint8Array(tilesX * tilesX); for (let j = 0; j < tilesX; j++) for (let i = 0; i < tilesX; i++) o[j * tilesX + i] = Math.hypot(Math.max(0, Math.abs((i + .5) * TILE - at[0]) - TILE / 2), Math.max(0, Math.abs((j + .5) * TILE - at[1]) - TILE / 2)) < reach ? 1 : 0; return o; }
  function inView(x, y, z, r) { for (const p of planes) if (p[0] * x + p[1] * y + p[2] * z + p[3] < -r) return false; return true; }
  function tilesSeen() { const o = new Uint8Array(tilesX * tilesX); for (let j = 0; j < tilesX; j++) for (let i = 0; i < tilesX; i++) o[j * tilesX + i] = inView((i + .5) * TILE, (j + .5) * TILE, 25, 100) ? 1 : 0; return o; }
  function strips(b, seen) {                                        // the squares of a mesh that are in sight, neighbours in one call
    gl.bindVertexArray(b.va);
    const t = b.tiles;
    for (let k = 0; k < seen.length;) {
      if (!seen[k] || t[k + 1] === t[k]) { k++; continue; }
      let e = k + 1;
      while (e < seen.length && (seen[e] || t[e + 1] === t[e])) e++;
      gl.drawElements(gl.TRIANGLES, (t[e] - t[k]) * 3, gl.UNSIGNED_INT, t[k] * 12);
      k = e;
    }
  }
  let W = 0, HH = 0, scale = 1, now = 0;
  function use(name, vp, eye) {
    const { p, u } = PROG[name];
    gl.useProgram(p); gl.uniformMatrix4fv(u.view, false, vp);
    if (u.eye) gl.uniform3fv(u.eye, eye);
    if (u.time) gl.uniform1f(u.time, now);
    if (u.mNear) gl.uniformMatrix4fv(u.mNear, false, SH.near.m);
    if (u.mFar) gl.uniformMatrix4fv(u.mFar, false, SH.far.m);
    if (u.mCar) gl.uniformMatrix4fv(u.mCar, false, SH.car.m);
    return u;
  }
  let treesAt = null;
  const REACH = small ? 75 : 130;
  function pickTrees(eye) {                                         // which trees are drawn whole
    if (treesAt && Math.hypot(eye[0] - treesAt[0], eye[1] - treesAt[1]) < 9) return;
    treesAt = eye.slice();
    const L = H.sorts.map(() => []);
    for (const t of treeNear) if (Math.hypot(t.x - eye[0], t.y - eye[1]) < REACH + 12) L[t.s].push(t);
    L.forEach((l, k) => { const s = M.shape[k]; s.n = l.length; gl.bindBuffer(gl.ARRAY_BUFFER, s.inst); gl.bufferData(gl.ARRAY_BUFFER, rows(l), gl.DYNAMIC_DRAW); });
  }
  function render(cam, cars) {
    const eye = cam.eye, me = cars[0], vp = mul(lens(cam.fov, W / HH, .35, 30000), look(eye, cam.at, [0, 0, 1])), P = (r, s) => [vp[3] + s * vp[r], vp[7] + s * vp[4 + r], vp[11] + s * vp[8 + r], vp[15] + s * vp[12 + r]];
    planes = [P(0, 1), P(0, -1), P(1, 1), P(1, -1), P(2, 1)].map(p => { const l = Math.hypot(p[0], p[1], p[2]); return p.map(v => v / l); });
    const f = me.at, half = small ? 60 : 85;
    if (!SH.far.at) { const c = [H.box[0] / 2, H.box[1] / 2, 20]; castStatic(sunView('far', c, 560, 900), c, 2000); SH.far.at = c; }
    if (!SH.near.at || Math.hypot(SH.near.at[0] - me.x, SH.near.at[1] - me.y) > half * .35) { const c = [me.x, me.y, me.z]; castStatic(sunView('near', c, half, 300), c, half * 1.5 + 60); SH.near.at = c; }
    let s = sunView('car', [me.x, me.y, me.z + .6], 3.4, 12);
    const cu = PROG.cast.u;
    gl.useProgram(PROG.cast.p); gl.uniformMatrix4fv(cu.view, false, s.m); gl.uniform1f(cu.q, 1); gl.uniform1i(cu.cut, 0); gl.disable(gl.CULL_FACE);
    gl.uniformMatrix4fv(cu.at, false, f); gl.bindVertexArray(M.car.va); gl.drawElements(gl.TRIANGLES, M.car.n, gl.UNSIGNED_INT, 0);
    gl.bindVertexArray(M.wheel.va);
    for (const w of me.wheels) { gl.uniformMatrix4fv(cu.at, false, w); gl.drawElements(gl.TRIANGLES, M.wheel.n, gl.UNSIGNED_INT, 0); }
    gl.disable(gl.POLYGON_OFFSET_FILL); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    pickTrees(eye);

    gl.viewport(0, 0, canvas.width, canvas.height); gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.CULL_FACE); gl.depthFunc(gl.LEQUAL);
    bind(1, noiseTex); bind(2, SH.near.t); bind(3, SH.far.t); bind(4, SH.car.t);
    const seen = tilesSeen();
    // the cars and the shops first: what they hide need not be painted
    drawCars(vp, eye, cars, cam.inside);
    let u = use('solid', vp, eye);
    gl.uniform1f(u.q, H.q);
    for (const b of H.batches) {
      if (b.kind === 'ground') continue;
      gl.uniform1i(u.ink, b.kind === 'tex' ? (b.window ? 4 : 0) : { plain: 1, glass: 2, paint: 3 }[b.kind]); gl.uniform1i(u.cut, b.cut ? 1 : 0); gl.uniform1f(u.uvs, 1 / b.uv);
      if (b.pic) bind(0, b.pic);
      if (b.two) gl.disable(gl.CULL_FACE); else gl.enable(gl.CULL_FACE);
      const lift = b.kind === 'paint' || b.window;
      if (lift) { gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(-3, -12); }
      strips(b, seen);
      if (lift) gl.disable(gl.POLYGON_OFFSET_FILL);
    }
    gl.enable(gl.CULL_FACE);
    u = use('paved', vp, eye); gl.uniform1f(u.q, H.q); gl.enable(gl.POLYGON_OFFSET_FILL);
    for (const b of H.batches) if (b.kind === 'ground') { gl.uniform1i(u.kind, b.g); const o = [-2, -.6, -1.2, 0, -3][b.g]; gl.polygonOffset(o, o * 4); strips(b, seen); }
    gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.disable(gl.CULL_FACE);
    u = use('house', vp, eye); gl.bindVertexArray(M.house.va); gl.drawArraysInstanced(gl.TRIANGLES, 0, M.house.count, M.house.n);
    u = use('tree', vp, eye); bind(0, leafTex);
    M.shape.forEach((t, k) => { if (!t.n) return; gl.uniform3fv(u.leafA, LEAF[k * 2]); gl.uniform3fv(u.leafB, LEAF[k * 2 + 1]); gl.bindVertexArray(t.va); gl.drawArraysInstanced(gl.TRIANGLES, 0, t.count, t.n); });
    u = use('ground', vp, eye);
    for (const k of ['near', 'mid', 'far']) {
      const m = M[k], g = m.g, i = k === 'mid' ? G.near : k === 'far' ? G.mid : null, e = k === 'far' ? 60 : 0;
      gl.uniform4f(u.grid, g.x, g.y, g.step, 0); gl.uniform1i(u.nx, g.nx); gl.uniform1f(u.drop, k === 'far' ? 6 : k === 'mid' ? .1 : 0); gl.uniform2f(u.whatSize, g.nx, g.ny);
      if (i) gl.uniform4f(u.hole, i.x + e, i.y + e, i.x + (i.nx - 1) * i.step - e, i.y + (i.ny - 1) * i.step - e); else gl.uniform4f(u.hole, 0, 0, -1, -1);
      bind(0, m.tex);
      if (m.tiles) strips(m, seen); else { gl.bindVertexArray(m.va); gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0); }
    }
    u = use('lake', vp, eye); gl.uniform1f(u.level, H.lake - H.low); gl.bindVertexArray(M.lake); gl.drawArrays(gl.TRIANGLES, 0, 6);
    u = use('card', vp, eye); bind(0, cardTex); gl.uniform2f(u.cells, H.sorts.length, REACH); gl.uniform3fv(u.leaves, LEAF.flat()); gl.bindVertexArray(cards.va); gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, cards.n);
    u = use('grass', vp, eye); bind(0, bladeTex);
    const far = small ? 34 : 62;
    gl.uniform2f(u.reach, far * .55, far);
    for (const t of grassTiles) if (Math.hypot(t.x - eye[0], t.y - eye[1]) < far + 19 && inView(t.x, t.y, me.z, 24)) { gl.bindVertexArray(t.va); gl.drawArraysInstanced(gl.TRIANGLES, 0, 18, t.n); }
    u = use('sky', vp, eye); gl.uniformMatrix4fv(u.back, false, invert(vp)); gl.bindVertexArray(M.square); gl.drawArrays(gl.TRIANGLES, 0, 6);
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
    u = use('dark', vp, eye); gl.bindVertexArray(M.square);
    for (const c of cars) if (inView(c.x, c.y, c.z, 4)) { gl.uniformMatrix4fv(u.at, false, c.at); gl.drawArrays(gl.TRIANGLES, 0, 6); }
    gl.depthMask(true); gl.disable(gl.BLEND);
    gl.bindVertexArray(null);
  }
  function drawCars(vp, eye, cars, inside) {
    const u = use('car', vp, eye);
    bind(0, plateTex); gl.disable(gl.CULL_FACE);
    for (const c of cars) {
      if (inside && c === cars[0] || !inView(c.x, c.y, c.z, 4)) continue;
      gl.uniform3fv(u.paint, c.paint); gl.uniform1f(u.brake, c.braking ? 1 : 0); gl.uniform1f(u.glow, c.flash || 0);
      gl.uniform1i(u.part, 0); gl.uniformMatrix4fv(u.at, false, c.at); gl.bindVertexArray(M.car.va); gl.drawElements(gl.TRIANGLES, M.car.n, gl.UNSIGNED_INT, 0);
      gl.uniform1i(u.part, 1); gl.bindVertexArray(M.wheel.va);
      for (const w of c.wheels) { gl.uniformMatrix4fv(u.at, false, w); gl.drawElements(gl.TRIANGLES, M.wheel.n, gl.UNSIGNED_INT, 0); }
    }
    gl.enable(gl.CULL_FACE);
  }
  function invert(m) {
    const o = new Float32Array(16), b = [];
    for (let i = 0; i < 4; i++) b.push([m[i], m[4 + i], m[8 + i], m[12 + i], ...[0, 1, 2, 3].map(j => +(i === j))]);
    for (let c = 0; c < 4; c++) {
      let p = c;
      for (let r = c + 1; r < 4; r++) if (Math.abs(b[r][c]) > Math.abs(b[p][c])) p = r;
      [b[c], b[p]] = [b[p], b[c]];
      const d = b[c][c];
      for (let k = 0; k < 8; k++) b[c][k] /= d;
      for (let r = 0; r < 4; r++) if (r !== c) { const f = b[r][c]; for (let k = 0; k < 8; k++) b[r][k] -= f * b[c][k]; }
    }
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) o[j * 4 + i] = b[i][4 + j];
    return o;
  }

  /* ---- the cars ---- */
  const BASE = 1.27, HALF = .775, WHEEL = .315;
  function newCar(paint) { return { x: 0, y: 0, z: 0, h: 0, v: 0, side: 0, steer: 0, turn: 0, pitch: 0, roll: 0, lean: 0, dive: 0, up: 0, paint, at: ONE, wheels: [], braking: false }; }
  /* the car on the ground at its place: its matrix and those of its wheels */
  function settle(c, dt, first) {
    const f = [Math.cos(c.h), Math.sin(c.h)], z = [], feet = [[BASE, HALF], [BASE, -HALF], [-BASE, HALF], [-BASE, -HALF]];
    for (const [a, b] of feet) z.push(floorAt(c.x + f[0] * a - f[1] * b, c.y + f[1] * a + f[0] * b));
    const mid = (z[0] + z[1] + z[2] + z[3]) / 4, pitch = Math.atan2((z[0] + z[1] - z[2] - z[3]) / 2, 2 * BASE), roll = Math.atan2((z[0] + z[2] - z[1] - z[3]) / 2, 2 * HALF), k = first ? 1e3 : 14;
    c.z = near(c.z, mid, k * 1.3, dt); c.pitch = near(c.pitch, pitch, k, dt); c.roll = near(c.roll, roll, k, dt);
    const make = (pp, rr, lift) => {
      const cp = Math.cos(pp), sp = Math.sin(pp), X = [f[0] * cp, f[1] * cp, sp], Y0 = [-f[1], f[0], 0], Z0 = cross(X, Y0), cr = Math.cos(rr), sr = Math.sin(rr);
      const Y = Y0.map((v, i) => v * cr + Z0[i] * sr), Z = Z0.map((v, i) => v * cr - Y0[i] * sr);
      return [X, Y, Z, [c.x + Z[0] * lift, c.y + Z[1] * lift, c.z + Z[2] * lift]];
    };
    const m = make(c.pitch + c.dive, c.roll + c.lean, 0), g = make(c.pitch, c.roll, 0);
    c.at = new Float32Array([...m[0], 0, ...m[1], 0, ...m[2], 0, ...m[3], 1]); c.axes = m;
    c.up += c.v * dt / WHEEL;
    c.wheels = feet.map(([a, b], i) => {
      const s = b > 0 ? 1 : -1, t = i < 2 ? c.steer : 0, ct = Math.cos(t), st = Math.sin(t), X = g[0].map((v, q) => v * ct + g[1][q] * st), Y = g[1].map((v, q) => v * ct - g[0][q] * st), Z = g[2];
      const e = clamp(z[i] + WHEEL - (c.z + WHEEL) - Math.sin(c.pitch) * a - Math.sin(c.roll) * b, -.07, .07), cu = Math.cos(c.up), su = Math.sin(c.up);
      const A = X.map((v, q) => v * cu - Z[q] * su), C = X.map((v, q) => v * su + Z[q] * cu), O = g[3].map((v, q) => v + g[0][q] * a + g[1][q] * (b - s * .02) + Z[q] * (WHEEL + e));
      return new Float32Array([...A.map(v => v * s), 0, ...Y.map(v => v * s), 0, ...C, 0, ...O, 1]);
    });
  }
  const hits = (x, y) => { const i = x / BLOCK | 0, j = y / BLOCK | 0; return i < 0 || j < 0 || i >= ww || j >= wh || wall[j * ww + i]; };
  /* walls, posts and trees push the car out; returns how hard it was hit */
  function bump(c) {
    let hard = 0;
    for (const a of [1.25, 0, -1.25]) {
      const px = c.x + Math.cos(c.h) * a, py = c.y + Math.sin(c.h) * a, R = .92;
      let nx = 0, ny = 0, deep = 0;
      for (let j = -3; j <= 3; j++) for (let i = -3; i <= 3; i++) {
        const cx = (Math.floor(px / BLOCK) + i + .5) * BLOCK, cy = (Math.floor(py / BLOCK) + j + .5) * BLOCK;
        if (!hits(cx, cy)) continue;
        const d = Math.hypot(px - cx, py - cy);
        if (d < R) { const w = R - d; nx += (px - cx) / (d || 1) * w; ny += (py - cy) / (d || 1) * w; deep = Math.max(deep, w); }
      }
      if (!deep) continue;
      const l = Math.hypot(nx, ny);
      if (l < 1e-4) { c.x = c.ox; c.y = c.oy; c.v *= -.2; return Math.abs(c.v); }
      hard = Math.max(hard, push(c, nx / l, ny / l, deep, a));
    }
    return hard;
  }
  function push(c, nx, ny, deep, a) {
    c.x += nx * deep; c.y += ny * deep;
    const f = [Math.cos(c.h), Math.sin(c.h)], vx = f[0] * c.v - f[1] * c.side, vy = f[1] * c.v + f[0] * c.side, into = vx * nx + vy * ny;
    if (into >= 0) return 0;
    const bx = vx - nx * into * 1.25, by = vy - ny * into * 1.25, rub = 1 - Math.min(.35, -into * .03);
    c.v = (bx * f[0] + by * f[1]) * rub; c.side = (by * f[0] - bx * f[1]) * rub;
    c.turn += clamp((f[0] * ny - f[1] * nx) * a * -into * .12, -1.2, 1.2);
    return -into;
  }
  const key = {}, pedal = { gas: 0, brake: 0, steer: 0 };
  function drive(c, dt) {
    const pad = navigator.getGamepads && [...navigator.getGamepads()].find(p => p && p.connected), ax = pad ? pad.axes[0] : 0;
    let gas = Math.max(key.up ? 1 : 0, pedal.gas, pad ? pad.buttons[7].value : 0), brake = Math.max(key.down ? 1 : 0, pedal.brake, pad ? pad.buttons[6].value : 0);
    const hand = key.hand || pad && pad.buttons[0].pressed, want = clamp((key.left ? 1 : 0) - (key.right ? 1 : 0) + pedal.steer - (Math.abs(ax) > .12 ? ax : 0), -1, 1);
    const v = Math.abs(c.v), lock = .56 / (1 + v * v * .0085);
    c.steer = near(c.steer, want * lock, want ? 5.5 : 9, dt);
    let a = 0;
    c.braking = false;
    if (brake && c.v > .4) { a -= brake * 9.2; c.braking = true; } else if (brake) a -= brake * 3.2 * smooth(-9, -5, c.v);     // backwards
    if (gas && c.v < -.4) { a += gas * 9; c.braking = true; } else if (gas) a += gas * Math.min(4.6, 62 / Math.max(4, v)) * smooth(52, 44, v);
    a -= Math.sign(c.v) * (.18 + .00042 * v * v * 3 + (gas || brake ? 0 : .55));
    if (hand) { a -= Math.sign(c.v) * 5.5; c.braking = true; }
    a -= 9.81 * Math.sin(c.pitch) * (v < .3 && !gas && !brake ? 0 : 1);
    const i = clamp(c.y / CELL | 0, 0, fh - 1) * fw + clamp(c.x / CELL | 0, 0, fw - 1), soft = !hidden[i];
    if (soft) a -= Math.sign(c.v) * Math.min(2.2, v * .35);
    const before = c.v;
    c.v += a * dt;
    if (!gas && !brake && before * c.v < 0 || !gas && !brake && Math.abs(c.v) < .06) c.v = 0;
    const grip = hand ? 3.4 : soft ? 5.6 : 9.4, full = c.v / (2 * BASE) * Math.tan(c.steer), most = grip * 1.12 / Math.max(3, v), turn = clamp(full, -most, most);
    c.turn = near(c.turn, turn * (hand ? 1.35 : 1), hand ? 3.5 : 10, dt);
    const slip = (Math.abs(full) - Math.abs(turn)) * Math.sign(full) * -.5 * v * (hand ? .55 : .12);
    c.side = near(c.side, clamp(slip, -6, 6), hand ? 2 : 6, dt);
    c.h += c.turn * dt; c.ox = c.x; c.oy = c.y;
    c.x += (Math.cos(c.h) * c.v - Math.sin(c.h) * c.side) * dt; c.y += (Math.sin(c.h) * c.v + Math.cos(c.h) * c.side) * dt;
    if (floorAt(c.x + Math.cos(c.h) * 2 * Math.sign(c.v), c.y + Math.sin(c.h) * 2 * Math.sign(c.v)) - floorAt(c.x, c.y) > 1.9) { c.x = c.ox; c.y = c.oy; c.v *= -.15; }   // a bank no car climbs
    let hard = bump(c);
    for (const o of others) {                                       // the other cars, as two circles each
      for (const p of [.95, -.95]) for (const q of [.95, -.95]) {
        const dx = c.x + Math.cos(c.h) * p - o.x - Math.cos(o.h) * q, dy = c.y + Math.sin(c.h) * p - o.y - Math.sin(o.h) * q, d = Math.hypot(dx, dy);
        if (d < 1.9 && d > .01) { hard = Math.max(hard, push(c, dx / d, dy / d, 1.9 - d, p)); o.wait = 2.5; }
      }
    }
    c.lean = near(c.lean, clamp(c.turn * c.v * .0052, -.05, .05), 6, dt); c.dive = near(c.dive, clamp((c.v - before) / dt * .0042, -.035, .03), 6, dt);
    c.gas = gas;
    if (hard > 1.2) sound.thud(hard);
    settle(c, dt);
  }

  /* the traffic: cars that keep to their lane and stop behind what is in front */
  const others = [], LANE = 1.72;
  function traffic(dt, me) {
    const r = me.road;
    for (const o of others) {
      let gap = 60;
      const ahead = s => (s - o.s) * o.dir;
      for (const q of others) if (q !== o && q.dir === o.dir) { const g = ahead(q.s); if (g > 0) gap = Math.min(gap, g - 5); }
      if (Math.abs(r.d + LANE * o.dir) < 1.9) { const g = ahead(r.s); if (g > 0) gap = Math.min(gap, g - 5.4); }
      o.wait = Math.max(0, (o.wait || 0) - dt);
      const want = o.wait ? 0 : Math.min(o.top, Math.max(0, gap - 2) * .55), dv = clamp(want - o.v, -7 * dt, 1.8 * dt);
      o.braking = dv < -1.2 * dt || o.v < .2; o.v = Math.max(0, o.v + dv); o.s += o.v * dt * o.dir;
      if (o.dir > 0 ? o.s > total - 4 : o.s < 4) { o.s = o.dir > 0 ? 4 : total - 4; }
      const p = along(o.s, -LANE * o.dir), h = p.h + (o.dir > 0 ? 0 : Math.PI);
      o.steer = clamp(Math.atan(Math.atan2(Math.sin(h - o.h), Math.cos(h - o.h)) / Math.max(.2, o.v * dt) * 2.54), -.4, .4) * (o.v > 1 ? 1 : 0);
      o.x = p.x; o.y = p.y; o.h = h;
      settle(o, dt, o.fresh); o.fresh = false;
    }
  }

  /* ---- the camera ---- */
  const cam = { mode: 0, az: 0, el: 0, eye: [0, 0, 0], at: [0, 0, 0], fov: 1, h: 0, inside: false };
  function camera(c, dt, first) {
    cam.h += Math.atan2(Math.sin(c.h - cam.h), Math.cos(c.h - cam.h)) * (first ? 1 : 1 - Math.exp(-dt * 4.2));
    if (!cam.held) { const k = Math.abs(c.v) > 2 ? 1.6 : 0; cam.az = near(cam.az, 0, k, dt); cam.el = near(cam.el, 0, k, dt); }
    const portrait = W < HH, fov = (portrait ? 72 : 56) + Math.min(9, Math.abs(c.v) * .28);
    cam.inside = cam.mode === 1; cam.fov = fov * Math.PI / 180;
    if (cam.mode === 1) {
      const [X, , Z, O] = c.axes, e = O.map((v, i) => v + X[i] * .42 + Z[i] * 1.28), a = c.h + cam.az, p = Math.asin(clamp(X[2], -1, 1)) - .035 + cam.el;
      cam.eye = e; cam.at = [e[0] + Math.cos(a) * Math.cos(p), e[1] + Math.sin(a) * Math.cos(p), e[2] + Math.sin(p)];
      return;
    }
    const back = (cam.mode === 2 ? 15 : portrait ? 7.4 : 6.0) + Math.min(1.2, Math.abs(c.v) * .04), el = (cam.mode === 2 ? .5 : .17) - cam.el, a = cam.h + cam.az;
    const at = [c.x + Math.cos(a) * .6, c.y + Math.sin(a) * .6, c.z + 1.12], e = [at[0] - Math.cos(a) * Math.cos(el) * back, at[1] - Math.sin(a) * Math.cos(el) * back, at[2] + Math.sin(el) * back + .25];
    e[2] = Math.max(e[2], floorAt(e[0], e[1]) + .55);
    cam.lift = first ? e[2] : near(cam.lift, e[2], 7, dt); e[2] = Math.max(cam.lift, floorAt(e[0], e[1]) + .5);
    cam.eye = e; cam.at = at;
  }

  /* ---- sound: an engine made of two saws and some wind; off until asked for ---- */
  const sound = {
    on: false, ctx: null,
    toggle() {
      this.on = !this.on;
      if (this.on && !this.ctx) {
        const c = this.ctx = new (window.AudioContext || window.webkitAudioContext)(), out = this.out = c.createGain(), low = this.low = c.createBiquadFilter();
        out.gain.value = 0; out.connect(c.destination); low.type = 'lowpass'; low.frequency.value = 500; low.connect(out);
        this.osc = [['sawtooth', 1, .22], ['square', .5, .16], ['sawtooth', 2.01, .07]].map(([t, k, g]) => { const o = c.createOscillator(), a = c.createGain(); o.type = t; a.gain.value = g; o.connect(a).connect(low); o.start(); return [o, k]; });
        const b = c.createBuffer(1, c.sampleRate * 2, c.sampleRate), d = b.getChannelData(0); let q = 0;
        for (let i = 0; i < d.length; i++) { q = q * .96 + (Math.random() * 2 - 1) * .04; d[i] = q * 5; }
        this.noise = b; const n = c.createBufferSource(); n.buffer = b; n.loop = true; this.wind = c.createGain(); this.wind.gain.value = 0; n.connect(this.wind).connect(out); n.start();
      }
      if (this.ctx) { if (this.on) this.ctx.resume(); this.out.gain.setTargetAtTime(this.on ? .5 : 0, this.ctx.currentTime, .08); }
      $('sound').setAttribute('aria-pressed', this.on);
    },
    engine(c, dt) {
      if (!this.on) return;
      const v = Math.abs(c.v), tops = [0, 8, 14, 21, 29, 60], g = tops.findIndex((t, i) => i && v < t), lo = tops[g - 1] * .55, r = clamp((v - lo) / (tops[g] - lo), 0, 1), rpm = 850 + (g === 1 ? v / 8 : r) * 4100 + (c.gas || 0) * 350;
      this.rpm = near(this.rpm || 850, rpm, 9, dt);
      const t = this.ctx.currentTime;
      for (const [o, k] of this.osc) o.frequency.setTargetAtTime(this.rpm / 30 * k, t, .02);
      this.low.frequency.setTargetAtTime(260 + this.rpm * .12 + (c.gas || 0) * 700, t, .05); this.wind.gain.setTargetAtTime(Math.min(.5, v * v * .0009), t, .1);
    },
    thud(k) {
      if (!this.on || this.ctx.currentTime - (this.last || 0) < .18) return;
      const c = this.ctx, n = c.createBufferSource(), g = c.createGain(), t = this.last = c.currentTime;
      n.buffer = this.noise; g.gain.setValueAtTime(Math.min(1.6, k * .16), t); g.gain.exponentialRampToValueAtTime(.001, t + .28); n.connect(g).connect(this.out); n.start(t, Math.random()); n.stop(t + .3);
    }
  };

  /* ---- messages, the radar, the ends of the stretch ---- */
  let sayTimer = 0;
  function say(html, time) { const e = $('say'); e.innerHTML = html; e.classList.add('on'); clearTimeout(sayTimer); sayTimer = setTimeout(() => e.classList.remove('on'), time * 1000); }
  // Swiss fines inside a village for speeding by so many km/h, after 5 km/h of tolerance (beamng/dati/radar_law.json); above: charged
  const FINES = [[5, 40], [10, 120], [15, 250]];
  function radar(c, dt) {
    const r = H.radarAt, s = c.road.s, was = c.lastS;
    c.lastS = s; c.calm = Math.max(0, (c.calm || 0) - dt);
    if (was === undefined || Math.abs(s - was) > 20 || (was - r) * (s - r) > 0 || Math.abs(c.road.d) > 7 || c.calm) return;
    const kmh = Math.round(Math.abs(c.v) * 3.6), over = kmh - 5 - 50;
    if (over <= 0) return;
    c.calm = 5;
    const f = FINES.find(q => over <= q[0]), e = $('flash');
    if (!still) { e.classList.remove('on'); void e.offsetWidth; e.classList.add('on'); }
    say('<b>' + text('radar') + ' ' + kmh + ' km/h</b> ' + (f ? text('fine') + ' CHF ' + f[1] : text('charged')), 6);
  }
  function place(c, s, dir) {
    const p = along(s, -LANE * dir);
    Object.assign(c, { x: p.x, y: p.y, h: p.h + (dir > 0 ? 0 : Math.PI), v: 0, side: 0, steer: 0, turn: 0, lean: 0, dive: 0, lastS: undefined });
    settle(c, .016, true); c.road = onRoute(c.x, c.y); SH.near.at = null; camera(c, .016, true); cam.az = cam.el = 0;
  }
  function limits(c) {
    const s = c.road.s, over = s < H.ends[0] ? -1 : s > H.ends[1] ? 1 : 0;
    if (over) { place(c, over > 0 ? H.ends[1] - 12 : H.ends[0] + 12, -over); say('<b>' + text('end') + '</b> ' + text('more') + ' <a href="download.html">' + text('download') + '</a>', 9); }
    else if (Math.abs(c.road.d) > 92) { place(c, clamp(s, H.ends[0] + 12, H.ends[1] - 12), 1); say(text('back'), 4); }
  }

  /* ---- the loop ---- */
  let me, running = false, last = 0, slow = 0, count = 0;
  function measure() {
    W = canvas.clientWidth || 1; HH = canvas.clientHeight || 1;
    let d = Math.min(window.devicePixelRatio || 1, small ? 1.6 : 1.75) * scale;
    if (W * HH * d * d > 3.7e6) d = Math.sqrt(3.7e6 / (W * HH)) * Math.min(1, scale * 1.0);
    const w = Math.round(W * d), h = Math.round(HH * d);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  }
  function step(dt) {
    for (let left = dt; left > 1e-4;) { const q = Math.min(left, 1 / 60); drive(me, q); left -= q; }
    me.road = onRoute(me.x, me.y); radar(me, dt); limits(me); traffic(dt, me); camera(me, dt); sound.engine(me, dt);
    $('kmh').textContent = Math.round(Math.abs(me.v) * 3.6);
  }
  function frame(t) {
    if (!running) return;
    const dt = Math.min(.1, (t - last) / 1000 || .016);
    last = t; now += dt;
    step(dt); render(cam, [me, ...others]);
    // a slow graphics card gets a coarser picture, not fewer frames
    slow += dt; count++;
    if (slow > 1.5 && !query.has('fixed')) { const f = slow / count; if (f > .026 && scale > .5) { scale = Math.max(.5, scale * .84); measure(); } else if (f < .0175 && scale < 1) { scale = Math.min(1, scale * 1.06); measure(); } slow = count = 0; }
    requestAnimationFrame(frame);
  }
  function go() { if (!running && me) { running = true; last = 0; slow = count = 0; requestAnimationFrame(frame); } }
  function pause() { running = false; for (const k in key) key[k] = false; pedal.gas = pedal.brake = pedal.steer = 0; }

  function controls() {
    const K = { ArrowUp: 'up', KeyW: 'up', ArrowDown: 'down', KeyS: 'down', ArrowLeft: 'left', KeyA: 'left', ArrowRight: 'right', KeyD: 'right', Space: 'hand' };
    const once = { KeyC: view, KeyR: reset, KeyM: () => sound.toggle(), KeyF: full };
    addEventListener('keydown', e => {
      if (e.ctrlKey || e.metaKey || e.altKey || /SELECT|INPUT/.test(e.target.tagName) || !visible) return;
      if (e.code === 'Space' && e.target.closest('button, a')) e.target.blur();
      if (K[e.code]) { key[K[e.code]] = true; e.preventDefault(); $('hint').classList.add('gone'); } else if (e.code === 'Escape') stage.classList.remove('filled'); else if (once[e.code] && !e.repeat) once[e.code]();
    });
    addEventListener('keyup', e => { if (K[e.code]) key[K[e.code]] = false; });
    addEventListener('blur', () => { for (const k in key) key[k] = false; });
    $('camera').onclick = view; $('reset').onclick = reset; $('sound').onclick = () => sound.toggle(); $('full').onclick = full;
    canvas.addEventListener('pointerdown', e => { cam.held = [e.pointerId, e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointermove', e => { if (cam.held && cam.held[0] === e.pointerId) { cam.az -= (e.clientX - cam.held[1]) * .006; cam.el = clamp(cam.el - (e.clientY - cam.held[2]) * .004, -1.1, .3); cam.held = [e.pointerId, e.clientX, e.clientY]; } });
    for (const n of ['pointerup', 'pointercancel']) canvas.addEventListener(n, () => { cam.held = null; });
    // on a touch screen: a pad on the left steers, two pedals on the right
    const wheel = $('steer'), knob = wheel.firstElementChild;
    const turn = e => { const b = wheel.getBoundingClientRect(), x = clamp((e.clientX - b.left - b.width / 2) / (b.width * .36), -1, 1); pedal.steer = -Math.sign(x) * Math.pow(Math.abs(x), 1.3); knob.style.transform = 'translateX(' + (x * b.width * .36).toFixed(0) + 'px)'; };
    wheel.addEventListener('pointerdown', e => { wheel.setPointerCapture(e.pointerId); turn(e); });
    wheel.addEventListener('pointermove', e => { if (wheel.hasPointerCapture(e.pointerId)) turn(e); });
    for (const n of ['pointerup', 'pointercancel']) wheel.addEventListener(n, () => { pedal.steer = 0; knob.style.transform = ''; });
    for (const k of ['gas', 'brake']) { const b = $(k); b.addEventListener('pointerdown', e => { b.setPointerCapture(e.pointerId); pedal[k] = 1; }); for (const n of ['pointerup', 'pointercancel']) b.addEventListener(n, () => { pedal[k] = 0; }); }
    stage.addEventListener('contextmenu', e => e.preventDefault());
  }
  const view = () => { cam.mode = (cam.mode + 1) % 3; cam.az = cam.el = 0; camera(me, .016, true); };
  const reset = () => { const r = me.road; place(me, clamp(r.s, H.ends[0] + 12, H.ends[1] - 12), Math.cos(me.h - r.h) >= 0 ? 1 : -1); };
  // iPhones have no full screen for a page element: there the window fills the page instead
  function full() { if (!document.fullscreenEnabled) stage.classList.toggle('filled'); else if (document.fullscreenElement) document.exitFullscreen(); else stage.requestFullscreen().then(() => { if (touch && screen.orientation && screen.orientation.lock) screen.orientation.lock('landscape').catch(() => {}); }).catch(() => {}); }

  let visible = true;
  async function begin() {
    startButton.disabled = true; stage.classList.add('loading');
    try {
      gl = canvas.getContext('webgl2', { antialias: !small, alpha: false, powerPreference: 'high-performance', preserveDrawingBuffer: query.has('fixed') });
      if (!gl) { stage.classList.remove('loading'); stage.classList.add('cannot'); return; }
      aniso = gl.getExtension('EXT_texture_filter_anisotropic');
      H = await scene();
      const names = [...new Set(H.batches.filter(b => b.tex).map(b => b.tex))], pics = {};
      await Promise.all(names.map(async n => {
        const b = await fetchBytes('demo/tex/' + n + '.webp?v=' + V, 3e4);
        pics[n] = await createImageBitmap(new Blob([b], { type: 'image/webp' }), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
      }));
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      for (const n of names) { const p = picture(pics[n]); H.batches.forEach(b => { if (b.tex === n) b.pic = p; }); pics[n].close(); }
      for (const k in S) PROG[k] = program(k);
      bar(.93); await rest();
      shadowMap('far', small ? 2048 : 4096); shadowMap('near', small ? 2048 : 4096); shadowMap('car', 512);
      await prepare();
      H.radarAt = onRoute(...H.radar).s;
      me = newCar([.012, .085, .32]);
      others.length = 0;
      const C = [[.42, .42, .43], [.55, .54, .50], [.30, .012, .012], [.02, .022, .026], [.16, .19, .20], [.62, .36, .02]];
      if (!query.has('alone')) (small ? C.slice(0, 4) : C).forEach((c, i) => others.push(Object.assign(newCar(c), { dir: i % 2 ? 1 : -1, s: total * ((i * .37 + .08) % 1), top: 12.6 + i % 3 * .5, fresh: true })));
      measure(); place(me, H.ends[0] + 262, 1); step(.016);
      if (query.has('fixed')) window.demo = { me, cam, others, step, place, H, render: () => { render(cam, [me, ...others]); gl.finish(); }, key, measure, along, floorAt, setTime: t => { now = t; } };
      else render(cam, [me, ...others]);
      bar(1); stage.classList.remove('loading'); stage.classList.add('playing'); stage.setAttribute('tabindex', '-1'); stage.focus({ preventScroll: true });
      controls();
      const box = stage.getBoundingClientRect();
      if (box.bottom > innerHeight || box.top < 0) stage.scrollIntoView({ block: 'end', behavior: 'smooth' });
      setTimeout(() => $('hint').classList.add('gone'), 14000);
      new ResizeObserver(() => { measure(); if (!running) render(cam, [me, ...others]); }).observe(canvas);
      new IntersectionObserver(l => { visible = l[l.length - 1].isIntersecting; if (visible && !document.hidden && !query.has('fixed')) go(); else pause(); }, { threshold: .15 }).observe(stage);
      document.addEventListener('visibilitychange', () => { if (document.hidden) { pause(); if (sound.on) sound.toggle(); } else if (visible && !query.has('fixed')) go(); });
      canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); pause(); stage.classList.remove('playing'); stage.classList.add('failed'); });
      if (!query.has('fixed')) go();
    } catch (e) {
      if (window.console) console.error('demo:', e);
      stage.classList.remove('loading'); stage.classList.add('failed'); startButton.disabled = false;
    }
  }
  startButton.addEventListener('click', begin);
})();
