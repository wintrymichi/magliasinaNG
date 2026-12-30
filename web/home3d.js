/* The 3D model of the home page. It opens on all of Ticino (its relief, its main roads, the races). Then the page scrolls into the
   Malcantone, which is taken apart and built again: the outline on the map, the ground, the roads, the houses, the trees, then the
   drive from Magliaso to Pura at night, and last a picture from the game. Plain WebGL 2, no library. The data are the levels' own,
   thinned out (model/*.bin, made by tools/make_canton.py and tools/make_model.py).

   Every <section class="stage" data-stage="..."> of .journey has a pose in POSES (where the camera looks and which layers are
   there); between two stages the poses blend. A script in the page's head sets the class is-3d on html when the browser can draw
   it; without that class (or when a file does not load: it is taken away) the page shows its pictures instead (style.css). */
(function () {
  'use strict';
  var root = document.documentElement, V = '2';
  var journey = document.querySelector('.journey'), canvas = document.getElementById('model');
  if (!journey || !canvas) return;
  var gl = window.DecompressionStream && canvas.getContext('webgl2', { antialias: true, alpha: true, powerPreference: 'high-performance' });
  if (!gl) { root.classList.remove('is-3d'); return; }

  var stages = [].slice.call(journey.querySelectorAll('.stage'));
  var labels = journey.querySelector('.labels'), hud = journey.querySelector('.hud'), photo = journey.querySelector('.photo');
  var says = stages.map(function (s) { return s.querySelector('.say'); });
  var still = matchMedia('(prefers-reduced-motion: reduce)');
  var small = Math.min(screen.width, screen.height) < 700 || matchMedia('(pointer: coarse)').matches;

  /* az: from where the camera looks, degrees (0 = from the south); tilt: 90 = straight down; far: metres across the shorter side of the
     window; at: the point looked at, metres from the middle of the Malcantone; up: 0 = flat, 1 = real heights; the layers 0..1. canton,
     towns and races belong to the model of all of Ticino, the other layers to the Malcantone (a pose without them has them at 0);
     name: the road the project is named after, in orange */
  var POSES = {
    top:     { az: -24, tilt: 40, far: 84000, at: 'canton', up: 1.5,  colour: 1, roads: 0, houses: 0, trees: 0, night: 0, line: 0, names: 0, photo: 0, canton: 1, towns: 1, races: 0 },
    canton:  { az: 14,  tilt: 58, far: 106000, at: 'canton', up: 1.5,  colour: 1, roads: 0, houses: 0, trees: 0, night: 0, line: 0, names: 0, photo: 0, canton: 1, towns: 1, races: 0 },
    races:   { az: 34,  tilt: 40, far: 90000, at: 'canton', up: 1.5,  colour: 1, roads: 0, houses: 0, trees: 0, night: 0, line: 0, names: 0, photo: 0, canton: 1, towns: 1, races: 1 },
    start:   { az: -18, tilt: 44, far: 40000, at: [2600, 1500], up: 1.3, colour: 1, roads: 0, houses: 0, trees: 0, night: 0, line: 1, names: 0, photo: 0, canton: 1, towns: 1, races: 0 },
    map:     { az: 0,   tilt: 89, far: 13200, at: [0, 0],        up: 0.02, colour: 0, roads: 0, houses: 0, trees: 0, night: 0, line: 1, names: 1, photo: 0 },
    ground:  { az: 24,  tilt: 30, far: 10800, at: [0, 0],     up: 1,    colour: 0, roads: 0, houses: 0, trees: 0, night: 0, line: 1, names: 0, photo: 0 },
    roads:   { az: 8,   tilt: 42, far: 10600, at: [0, 0],     up: 1,    colour: 0, roads: 1, houses: 0, trees: 0, night: 0, line: 1, names: 1, photo: 0 },
    houses:  { az: -30, tilt: 32, far: 2300,  at: 'magliaso',    up: 1,    colour: 0.35, roads: 1, houses: 1, trees: 0, night: 0, line: 0, names: 1, photo: 0 },
    trees:   { az: -52, tilt: 26, far: 2900,  at: 'half',        up: 1,    colour: 1, roads: 1, houses: 1, trees: 1, night: 0, line: 0, names: 1, photo: 0 },
    name:    { az: -50, tilt: 48, far: 3300,  at: 'half',        up: 1,    colour: 1, roads: 1, houses: 1, trees: 1, night: 0, line: 0, names: 1, photo: 0, name: 1 },
    drive:   { az: 0,   tilt: 24, far: 400,   at: 'car',         up: 1,    colour: 1, roads: 1, houses: 1, trees: 1, night: 1, line: 0, names: 0, photo: 0 },
    game:    { az: 0,   tilt: 16, far: 300,   at: 'car',         up: 1,    colour: 1, roads: 1, houses: 1, trees: 1, night: 1, line: 0, names: 0, photo: 1 }
  };
  for (var key in POSES) ['canton', 'towns', 'races', 'name'].forEach(function (k) { if (!(k in POSES[key])) POSES[key][k] = 0; });
  var PAPER = [243, 240, 232], NIGHT = [13, 19, 30];

  /* ---- small maths ---- */
  function clamp(x, a, b) { return x < a ? a : x > b ? b : x; }
  function mix(a, b, t) { return a + (b - a) * t; }
  function smooth(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
  function turn(a, b, t) { var d = ((b - a) % 360 + 540) % 360 - 180; return a + d * t; }
  function mul(a, b) {
    var o = new Float32Array(16), i, j;
    for (i = 0; i < 4; i++) for (j = 0; j < 4; j++)
      o[i * 4 + j] = a[j] * b[i * 4] + a[4 + j] * b[i * 4 + 1] + a[8 + j] * b[i * 4 + 2] + a[12 + j] * b[i * 4 + 3];
    return o;
  }

  /* ---- data ---- */
  var TYPES = { i1: Int8Array, u1: Uint8Array, i2: Int16Array, u2: Uint16Array, i4: Int32Array, f4: Float32Array };
  function load(name) {
    return fetch('model/' + name + '?v=' + V).then(function (r) {
      if (!r.ok) throw new Error(name + ' ' + r.status);
      return r.arrayBuffer();
    }).then(function (b) {
      var h = new Uint8Array(b, 0, 2);
      if (h[0] !== 0x1f || h[1] !== 0x8b) return b;                 // the server has unpacked it already
      return new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    }).then(function (b) {
      var n = new DataView(b).getUint32(0, true), d = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n)));
      for (var k in d.arrays) { var a = d.arrays[k]; d[k] = new TYPES[a[0]](b, 4 + n + a[2], a[1]); }
      return d;
    });
  }

  /* ---- shaders ---- */
  var COMMON = 'precision highp float;precision highp int;\n' +
    'uniform mat4 view;uniform vec2 res;uniform float up,night,colour,reveal,lake,dpr,fade;uniform vec2 from;uniform vec3 eye;uniform vec4 car;\n';
  var LIGHT = 'const vec3 SUN=normalize(vec3(-.55,.45,.62));\n' +
    /* the two headlights as one cone on what lies in front of the car (car: x, y, z, heading) */
    'float beam(vec3 p){vec3 d=p-car.xyz;float l=length(d.xy);vec2 f=vec2(cos(car.w),sin(car.w));' +
    'float c=dot(d.xy,f)/max(l,1.);return smoothstep(.86,.985,c)*exp(-l/60.)*1.25*smoothstep(3.,14.,l)*smoothstep(26.,5.,abs(d.z));}\n' +
    'vec3 dusk(vec3 c,vec3 p,float lit){vec3 n=c*vec3(.17,.23,.37)*(.4+.75*lit)+vec3(.008,.013,.026);' +
    'n+=c*vec3(1.5,1.32,.95)*beam(p);return mix(c*(.52+.56*lit),n,night);}\n';
  var S = {
    ground: ['in float z;in vec4 n;uniform vec2 grid,off;uniform float side;centroid out vec3 p;centroid out vec3 nn;centroid out float k;' +
      'void main(){int i=gl_VertexID;vec2 c=vec2(float(i%int(grid.x)),float(i/int(grid.x)))*side;' +
      'float h=z;p=vec3(c,h);nn=n.xyz;k=n.w*127.;gl_Position=view*vec4(c+off,(h-lake)*up,1.);}',
      'centroid in vec3 p;centroid in vec3 nn;centroid in float k;uniform sampler2D area;uniform vec2 size;uniform float marks;out vec4 o;\n' + LIGHT +
      'float lines(float h,float s,float w){float f=fwidth(h/s);float d=abs(fract(h/s-.5)-.5)/max(f,1e-5);return clamp(w+.5-d,0.,1.)*clamp(1.4-f*2.4,0.,1.);}\n' +
      'void main(){if(texture(area,p.xy/size).r<.5)discard;vec3 n=normalize(nn);n.xy*=up;n=normalize(n);' +
      'float water=smoothstep(3.45,3.55,k);float lit=mix(clamp(dot(n,SUN)*1.25,0.,1.2),.8,water);' +
      'float w=smoothstep(.5,1.,k)*(1.-smoothstep(1.,1.5,k)),b=smoothstep(1.5,2.,k)*(1.-smoothstep(2.,2.5,k)),r=smoothstep(2.5,3.,k)*(1.-water);' +
      'vec3 map=vec3(.925,.905,.85);vec3 real=vec3(.80,.815,.62);real=mix(real,vec3(.50,.57,.38),w);real=mix(real,vec3(.80,.775,.70),b);real=mix(real,vec3(.70,.66,.58),r);' +
      'vec3 c=mix(map,real,colour);c=mix(c,vec3(.56,.72,.78),water);' +
      'float m=max(lines(p.z,20.,.35)*.32,lines(p.z,100.,.7)*.62)*marks*(1.-water);' +
      'c=dusk(c,p,mix(.86,lit,smoothstep(0.,.35,up)));c=mix(c,mix(vec3(.48,.35,.17),vec3(.2,.26,.36),night),m);o=vec4(c,1.)*fade;}'],
    side: ['in vec3 a;out vec3 p;void main(){p=a;gl_Position=view*vec4(a.xy,(a.z-lake)*up,1.);}',
      'in vec3 p;out vec4 o;void main(){float f=fract(p.z/25.);float l=smoothstep(.0,.06,f)*smoothstep(1.,.94,f);' +
      'vec3 c=mix(vec3(.60,.55,.46),vec3(.74,.70,.61),l);c=mix(c,vec3(.07,.09,.14)*(.6+.4*l),night);o=vec4(c,1.)*fade;}'],
    road: ['in vec2 q;in vec4 a,b;uniform vec3 wide;uniform vec2 real;uniform float lift;out float d;out float k;out vec3 p;out float e;' +
      'void main(){vec3 A=vec3(a.xy,(a.z-lake)*up+lift),B=vec3(b.xy,(b.z-lake)*up+lift);vec4 s=view*vec4(A,1.),t=view*vec4(B,1.);' +
      'if(s.w<1.||t.w<1.){gl_Position=vec4(2.,2.,2.,1.);return;}' +
      'vec2 u=(t.xy/t.w-s.xy/s.w)*res;float l=length(u);u=l>1e-4?u/l:vec2(1.,0.);vec4 c=mix(s,t,q.x);' +
      'k=a.w;float px=(k>1.5?wide.z:k>.5?wide.y:wide.x)*dpr;float m=(k>2.5?real.y*1.6:k>1.5?real.y:k>.5?real.x:0.)*res.y*view[1][1]/c.w;' +
      'px=max(px,m);e=px;c.xy+=(vec2(-u.y,u.x)*q.y+u*(q.x*2.-1.)*.35)*px/res*c.w;c.z-=c.w*.00035;p=mix(vec3(a.xyz),b.xyz,q.x);d=b.w;gl_Position=c;}',
      'in float d,k,e;in vec3 p;uniform vec4 ink,ink2;uniform float draw,glow;out vec4 o;\n' + LIGHT +
      'void main(){if(d>draw&&k<2.5)discard;vec3 n=mix(vec3(.12,.13,.16),vec3(.30,.26,.20),k>1.5?1.:0.);if(k>2.5){o=vec4(mix(vec3(.44,.63,.71),vec3(.05,.08,.13),night)*clamp(e,0.,1.),clamp(e,0.,1.))*fade;return;}vec4 c=k>1.5?ink2:ink;' +
      'vec3 r=mix(c.rgb,vec3(.12,.14,.19)+n*.2,night)+vec3(1.,.88,.62)*beam(p)*night*.95;r=mix(r,c.rgb,glow);o=vec4(r,c.a*(k<.5?.62:1.)*clamp(e,0.,1.)*fade);o.rgb*=o.a;}'],
    house: ['in vec3 v;in vec4 a,b;in vec2 c;out vec3 p;out vec3 g;flat out float roof;flat out float id;' +
      'void main(){float t=clamp((reveal-distance(a.xy,from))/350.,0.,1.);t=1.-pow(1.-t,3.);float s=sin(b.x),k=cos(b.x);' +
      'vec2 q=vec2(v.x*a.z,v.y*a.w);g=vec3(q,0.);q=vec2(q.x*k-q.y*s,q.x*s+q.y*k)+a.xy;float h=v.z<.5?a.w*0.+b.w-1.5:v.z<1.5?b.y:b.z;' +
      'h=b.w+(h-b.w)*t;g.z=h-b.w;p=vec3(q,h);roof=v.z>1.4&&false?0.:c.x;id=fract(sin(dot(a.xy,vec2(12.98,78.23)))*4375.5);' +
      'gl_Position=t<=0.?vec4(2.,2.,2.,1.):view*vec4(q,(h-lake)*up,1.);}',
      'in vec3 p,g;flat in float roof,id;out vec4 o;\n' + LIGHT +
      'void main(){vec3 n=normalize(cross(dFdx(p),dFdy(p)));if(dot(n,eye-p)<0.)n=-n;bool top=n.z>.2;' +
      'vec3 c=vec3(.93,.90,.84);if(top){c=roof<1.5?vec3(.74,.40,.27):roof<2.5?vec3(.55,.53,.50):roof<3.5?vec3(.62,.62,.62):vec3(.76,.74,.70);c*=.92+.16*id;c=mix(mix(c,vec3(.80,.52,.40),.35),c,colour);}' +
      'float lit=clamp(dot(n,SUN)*1.1+.12,0.,1.1);vec3 r=dusk(c,p,lit);' +
      'if(!top&&night>0.){vec2 w=vec2(abs(n.x)>abs(n.y)?p.y:p.x,g.z);vec2 f=fract(w/vec2(3.1,2.9)),i=floor(w/vec2(3.1,2.9));' +
      'float on=step(.62,fract(sin(dot(i,vec2(41.3,17.7))+id*91.)*917.3));float s=step(.3,f.x)*step(f.x,.7)*step(.3,f.y)*step(f.y,.78);' +
      'float far=clamp(length(fwidth(w))*.9,0.,1.);r+=vec3(1.,.70,.34)*night*mix(on*s,.09+.1*id,far)*1.05;}o=vec4(r,1.);}'],
    tree: ['in vec3 a;in vec2 c;uniform float px;out float s;flat out vec2 k;out vec3 p;' +
      'void main(){float t=clamp((reveal-distance(a.xy,from))/600.,0.,1.);t=1.-pow(1.-t,3.);float h=(c.x*.02)*6.5*t;p=a+vec3(0.,0.,h*.62);' +
      'vec4 q=view*vec4(p.xy,(p.z-lake)*up,1.);s=t;k=vec2(c.y,fract(a.x*.37+a.y*.73));gl_Position=t<=0.?vec4(2.,2.,2.,1.):q;gl_PointSize=clamp(h*1.25*px/q.w,1.4*dpr,120.);}',
      'in float s;flat in vec2 k;in vec3 p;out vec4 o;\n' + LIGHT +
      'void main(){vec2 q=gl_PointCoord*2.-1.;q.y=-q.y;float r;if(k.x>.5){r=abs(q.x)/(.12+.62*(1.-q.y)*.5);r=max(r,abs(q.y));}else{float w=atan(q.y,q.x);r=length(q)/(.88+.07*sin(w*5.+k.y*30.)+.05*sin(w*9.+k.y*70.));}' +
      'if(r>1.)discard;vec3 c=k.x>.5?vec3(.20,.31,.22):mix(vec3(.36,.46,.24),vec3(.50,.53,.27),k.y*k.y);' +
      'float lit=clamp(.5-q.x*.32+q.y*.42,0.,1.1);o=vec4(dusk(c,p-vec3(0.,0.,6.),lit),1.);}'],
    lamp: ['in vec4 a;uniform float px;void main(){vec4 q=view*vec4(a.xy,(a.z+a.w-lake)*up,1.);gl_Position=q;gl_PointSize=clamp(34.*px/q.w,3.*dpr,90.*dpr);}',
      'out vec4 o;void main(){float r=length(gl_PointCoord*2.-1.);float g=pow(max(0.,1.-r),3.)*.55+smoothstep(.13,.05,r);o=vec4(vec3(1.,.76,.42)*g*night,0.);}']
  };

  function program(name) {
    var p = gl.createProgram(), src = S[name];
    [gl.VERTEX_SHADER, gl.FRAGMENT_SHADER].forEach(function (t, i) {
      var s = gl.createShader(t);
      gl.shaderSource(s, '#version 300 es\n' + COMMON + src[i]);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(name + ': ' + gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    });
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(name + ': ' + gl.getProgramInfoLog(p));
    var u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (var i = 0; i < n; i++) { var a = gl.getActiveUniform(p, i); u[a.name] = gl.getUniformLocation(p, a.name); }
    return { p: p, u: u };
  }
  /* a vertex array: {attribute: [data, numbers per vertex, normalised, one per instance]} */
  function mesh(prog, attrs, index) {
    var va = gl.createVertexArray();
    gl.bindVertexArray(va);
    for (var k in attrs) {
      var at = gl.getAttribLocation(prog.p, k), a = attrs[k];
      if (at < 0) continue;
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, a[0], gl.STATIC_DRAW);
      gl.enableVertexAttribArray(at);
      gl.vertexAttribPointer(at, a[1], a[0] instanceof Float32Array ? gl.FLOAT : a[0] instanceof Int8Array ? gl.BYTE : gl.UNSIGNED_BYTE, !!a[2], 0, 0);
      if (a[3]) gl.vertexAttribDivisor(at, 1);
    }
    if (index) { gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW); }
    gl.bindVertexArray(null);
    return va;
  }

  /* ---- the ground, the outline, the roads ---- */
  var P = {}, M = {}, G = null, Q = null, climb = [], profile = null, way = null;   // G: the ground of the Malcantone, Q: of all of Ticino
  function heightAt(G, x, y) {
    var u = clamp(x / G.step, 0, G.nx - 1.001), v = clamp(y / G.step, 0, G.ny - 1.001), i = u | 0, j = v | 0, z = G.z, k = j * G.nx + i;
    u -= i; v -= j;
    return (z[k] * (1 - u) + z[k + 1] * u) * (1 - v) + (z[k + G.nx] * (1 - u) + z[k + G.nx + 1] * u) * v;
  }
  function thin(d, q) {                                             // every q-th point of the grid, for phones
    var nx = Math.floor((d.nx - 1) / q) + 1, ny = Math.floor((d.ny - 1) / q) + 1, z = new Float32Array(nx * ny), c = new Uint8Array(nx * ny);
    for (var j = 0; j < ny; j++) for (var i = 0; i < nx; i++) { z[j * nx + i] = d.z[j * q * d.nx + i * q]; c[j * nx + i] = d.cls[j * q * d.nx + i * q]; }
    d.nx = nx; d.ny = ny; d.step *= q; d.z = z; d.cls = c;
  }
  /* the ground of a model with its cut edge; at: where its corner lies */
  function surface(d) {
    var n = d.nx * d.ny, z = new Float32Array(n), h = 0, i, j, k;
    for (i = 0; i < n; i++) { h += d.dz[i]; z[i] = d.unit ? h * d.unit : h / 10; }
    d.z = z;
    if (small) thin(d, 2);
    d.at = d.at || [0, 0]; n = d.nx * d.ny; z = d.z;
    var size = d.size = [d.nx * d.step, d.ny * d.step];
    // which cells touch the area: drawn on a small canvas, which is also the mask of the ground shader
    var c = document.createElement('canvas'), q = 2048 / Math.max(size[0], size[1]), r = d.ring;
    c.width = Math.ceil(size[0] * q); c.height = Math.ceil(size[1] * q);
    var g = c.getContext('2d', { willReadFrequently: true });
    g.fillStyle = '#000'; g.fillRect(0, 0, c.width, c.height);
    g.beginPath();
    for (i = 0; i < r.length; i += 2) g.lineTo(r[i] / size[0] * c.width, r[i + 1] / size[1] * c.height);
    g.fillStyle = g.strokeStyle = '#fff'; g.fill();
    var px = g.getImageData(0, 0, c.width, c.height).data, m = new Uint8Array(c.width * c.height);
    for (i = 0; i < m.length; i++) m[i] = px[i * 4];
    d.tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, d.tex);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, c.width, c.height, 0, gl.RED, gl.UNSIGNED_BYTE, m);
    [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]
      .forEach(function (t) { gl.texParameteri(gl.TEXTURE_2D, t[0], t[1]); });
    g.lineWidth = 3 * d.step * q; g.stroke();
    px = g.getImageData(0, 0, c.width, c.height).data;
    function inside(i, j) {
      var x = Math.min(c.width - 1, i * d.step * q | 0), y = Math.min(c.height - 1, j * d.step * q | 0);
      return px[(y * c.width + x) * 4] > 0;
    }
    var nn = new Int8Array(n * 4), idx = new Uint32Array(n * 6), t = 0;
    for (j = 0; j < d.ny; j++) for (i = 0; i < d.nx; i++) {
      k = j * d.nx + i;
      var dx = (z[j * d.nx + Math.min(i + 1, d.nx - 1)] - z[j * d.nx + Math.max(i - 1, 0)]) / (2 * d.step);
      var dy = (z[Math.min(j + 1, d.ny - 1) * d.nx + i] - z[Math.max(j - 1, 0) * d.nx + i]) / (2 * d.step);
      var l = 127 / Math.sqrt(dx * dx + dy * dy + 1);
      nn[k * 4] = -dx * l; nn[k * 4 + 1] = -dy * l; nn[k * 4 + 2] = l; nn[k * 4 + 3] = d.cls[k];
      if (i < d.nx - 1 && j < d.ny - 1 && inside(i, j)) {
        idx[t++] = k; idx[t++] = k + 1; idx[t++] = k + d.nx; idx[t++] = k + 1; idx[t++] = k + d.nx + 1; idx[t++] = k + d.nx;
      }
    }
    if (!P.ground) { P.ground = program('ground'); P.side = program('side'); P.road = program('road'); }
    d.ground = [mesh(P.ground, { z: [z, 1], n: [nn, 4, true] }, idx.subarray(0, t)), t];

    // the cut edge of the model, down to 60 m under the lake (of Ticino: to 900 m under it)
    var s = new Float32Array(r.length / 2 * 6), ringSeg = [], ax = d.at[0], ay = d.at[1], low = d.lake - (d.unit ? 900 : 60);
    for (i = 0; i < r.length / 2; i++) {
      h = heightAt(d, r[i * 2], r[i * 2 + 1]);
      s.set([r[i * 2] + ax, r[i * 2 + 1] + ay, h, r[i * 2] + ax, r[i * 2 + 1] + ay, low], i * 6);
      if (i) ringSeg.push([r[i * 2 - 2], r[i * 2 - 1], r[i * 2], r[i * 2 + 1], 2, i / (r.length / 2)]);
    }
    d.side = [mesh(P.side, { a: [s, 3] }), r.length];
    d.edge = [];                                                    // some points of that edge, top and bottom: how big the model looks
    for (i = 0; i < r.length / 2; i += Math.max(1, r.length / 240 | 0)) for (j = 0; j < 2; j++) d.edge.push(s.subarray(i * 6 + j * 3, i * 6 + j * 3 + 3));
    d.ringSeg = ringSeg;
  }
  function buildCanton(d) {
    surface(d); Q = d;
    var seg = [], at = 0, x = 0, y = 0, i, j, k = 0;
    for (i = 0; i < d.line_n.length; i++) for (j = 0; j < d.line_n[i]; j++, at++) {
      var ox = x, oy = y;
      x += d.line_x[at] * 4; y += d.line_y[at] * 4;
      if (j) pieces(seg, ox, oy, x, y, d.line_c[i], 0, 0, d.step * 2);
    }
    d.roads = ribbons(d, seg);
    // the races: class 1 a hill climb, 2 a rally stage; each line draws itself from its start
    seg = [];
    for (i = 0; i < d.race_n.length; i += 2) {
      var n = d.race_n[i];
      for (j = 1; j < n; j++) pieces(seg, d.race[k + j * 2 - 2] * 4, d.race[k + j * 2 - 1] * 4, d.race[k + j * 2] * 4, d.race[k + j * 2 + 1] * 4, 1 + d.race_n[i + 1], (j - 1) / n, j / n, d.step * 2);
      k += n * 2;
    }
    d.races = ribbons(d, seg);
    d.names = placeLabels(d, d.places.filter(function (v) { return v[3] || !small; }).map(function (v) { return [v[0], v[1], v[2], v[3]]; }));
  }
  function pieces(seg, ox, oy, x, y, c, d0, d1, L) {
    var w = Math.max(1, Math.ceil(Math.hypot(x - ox, y - oy) / L));
    for (var k = 0; k < w; k++) seg.push([mix(ox, x, k / w), mix(oy, y, k / w), mix(ox, x, (k + 1) / w), mix(oy, y, (k + 1) / w), c, mix(d0, d1, k / w)]);
  }
  function buildGround(d) {
    var i, j, k;
    surface(d); G = d;

    // roads: every line as straight pieces no longer than two cells, so that they lie on the ground
    var seg = [], at = 0, x = 0, y = 0, L = 2 * d.step, cx = 0, cy = 0;
    climb = [];
    for (i = 0; i < d.climb.length; i += 2) climb.push([d.climb[i], d.climb[i + 1]]);
    cx = climb[0][0]; cy = climb[0][1];
    for (i = 0; i < d.line_n.length; i++) for (j = 0; j < d.line_n[i]; j++, at++) {
      var ox = x, oy = y;
      x += d.line_x[at] / 2; y += d.line_y[at] / 2;
      if (!j) continue;
      var w = Math.max(1, Math.ceil(Math.hypot(x - ox, y - oy) / L));
      for (k = 0; k < w; k++) {
        var ax = mix(ox, x, k / w), ay = mix(oy, y, k / w), bx = mix(ox, x, (k + 1) / w), by = mix(oy, y, (k + 1) / w);
        seg.push([ax, ay, bx, by, d.line_c[i], Math.hypot(ax - cx, ay - cy)]);
      }
    }
    M.roads = ribbons(d, seg);
    M.ring = ribbons(d, d.ringSeg);
    // the drive
    var dist = 0;
    climb.forEach(function (p, i) {
      if (i) dist += Math.hypot(p[0] - climb[i - 1][0], p[1] - climb[i - 1][1]);
      p[2] = heightAt(d, p[0], p[1]); p[3] = dist;
    });
    M.climb = ribbons(d, climb.slice(1).map(function (p, i) { return [climb[i][0], climb[i][1], p[0], p[1], 2, i / climb.length]; }));
    drawProfile();
    way = Object.create(d);                                         // the names of the road and of its river, a layer of their own
    way.names = placeLabels(way, [['Magliasina', climb[225][0], climb[225][1], 1], ['Magliasina', 6572, 4384, 0]]);
    way.names[0].el.className = 'way'; way.names[1].el.className = 'river';
    d.names = placeLabels(d, d.villages.filter(function (v) { return !small || MAIN.test(v[0]); }).map(function (v) { return [v[0], v[1], v[2], MAIN.test(v[0])]; }));
  }
  function ribbons(d, seg) {
    var a = new Float32Array(seg.length * 4), b = new Float32Array(seg.length * 4);
    seg.forEach(function (s, i) {
      a.set([s[0] + d.at[0], s[1] + d.at[1], heightAt(d, s[0], s[1]), s[4]], i * 4);
      b.set([s[2] + d.at[0], s[3] + d.at[1], heightAt(d, s[2], s[3]), s[5]], i * 4);
    });
    return [mesh(P.road, { q: [new Float32Array([0, -1, 0, 1, 1, -1, 1, 1]), 2], a: [a, 4, false, true], b: [b, 4, false, true] }), seg.length];
  }

  /* ---- houses, trees, lamps ---- */
  var ready = 0;                                                    // when the objects came in: they grow from then on
  function buildObjects(d) {
    var n = d.bx.length, a = new Float32Array(n * 4), b = new Float32Array(n * 4), c = new Uint8Array(n * 2), i, j;
    for (i = 0; i < n; i++) {
      var x = d.bx[i] / 4, y = d.by[i] / 4, l = d.bl[i] / 8, w = d.bw[i] / 8, t = d.ba[i] / 65535 * Math.PI, base = 1e9;
      for (j = 0; j < 4; j++) {
        var u = (j & 1 ? l : -l), v = (j & 2 ? w : -w);
        base = Math.min(base, heightAt(G, x + u * Math.cos(t) - v * Math.sin(t), y + u * Math.sin(t) + v * Math.cos(t)));
      }
      var e = d.be[i] / 10, r = d.br[i] / 10;
      if (d.roof[i] === 4 || r - e < 0.8) e = r;
      a.set([x, y, l, w], i * 4); b.set([t, Math.max(e, base + 2.2), Math.max(r, base + 2.4), base], i * 4);
      c[i * 2] = d.roof[i];
    }
    P.house = program('house'); P.tree = program('tree'); P.lamp = program('lamp');
    // a box with a ridge along its long side: x, y in -1..1, z 0 ground, 1 eaves, 2 ridge
    var A = [-1, -1], B = [1, -1], C = [1, 1], D = [-1, 1], R = [-1, 0], T = [1, 0], v3 = [];
    function face(list) { for (var i = 2; i < list.length; i++) v3.push.apply(v3, list[0].concat(list[i - 1], list[i])); }
    function at(p, z) { return [p[0], p[1], z]; }
    face([at(A, 0), at(B, 0), at(B, 1), at(A, 1)]); face([at(C, 0), at(D, 0), at(D, 1), at(C, 1)]);
    face([at(B, 0), at(C, 0), at(C, 1), at(T, 2), at(B, 1)]); face([at(D, 0), at(A, 0), at(A, 1), at(R, 2), at(D, 1)]);
    face([at(A, 1), at(B, 1), at(T, 2), at(R, 2)]); face([at(C, 1), at(D, 1), at(R, 2), at(T, 2)]);
    M.house = [mesh(P.house, { v: [new Float32Array(v3), 3], a: [a, 4, false, true], b: [b, 4, false, true], c: [c, 2, false, true] }), n, v3.length / 3];

    n = small ? Math.round(d.tx.length / 3) : d.tx.length;          // a third of the list is an even sample
    a = new Float32Array(n * 3); c = new Uint8Array(n * 2);
    for (i = 0; i < n; i++) {
      a[i * 3] = d.tx[i] / 2; a[i * 3 + 1] = d.ty[i] / 2; a[i * 3 + 2] = heightAt(G, d.tx[i] / 2, d.ty[i] / 2);
      c[i * 2] = d.ts[i]; c[i * 2 + 1] = d.tc[i];
    }
    M.tree = [mesh(P.tree, { a: [a, 3], c: [c, 2] }), n];
    a = new Float32Array(d.lamps);
    for (i = 0; i < a.length; i += 4) a[i + 2] = heightAt(G, a[i], a[i + 1]);
    M.lamp = [mesh(P.lamp, { a: [a, 4] }), a.length / 4];
    ready = performance.now();
  }

  /* ---- village names, the height profile of the drive ---- */
  var MAIN = /^(Agno|Caslano|Ponte Tresa|Pura|Novaggio|Arosio|Breno|Sessa|Gravesano|Magliaso|Cademario|Astano)$/;
  /* the names of one model in a layer of their own; list: [name, x, y, in large letters] */
  function placeLabels(d, list) {
    var box = document.createElement('div');
    labels.appendChild(box);
    d.labels = box;
    return list.sort(function (a, b) { return b[3] - a[3]; }).map(function (v) {
      var s = document.createElement('span');
      s.textContent = v[0];
      if (v[3]) s.className = 'big';
      box.appendChild(s);
      return { el: s, p: [v[1] + d.at[0], v[2] + d.at[1], heightAt(d, v[1], v[2]) + 12], w: 0 };
    });
  }
  function drawProfile() {
    var svg = hud && hud.querySelector('svg');
    if (!svg) return;
    var end = climb[climb.length - 1][3], lo = 1e9, hi = 0, d = '';
    climb.forEach(function (p) { lo = Math.min(lo, p[2]); hi = Math.max(hi, p[2]); });
    climb.forEach(function (p, i) { d += (i ? 'L' : 'M') + (p[3] / end * 1000).toFixed(1) + ' ' + (92 - (p[2] - lo) / (hi - lo) * 80).toFixed(1); });
    svg.querySelector('.fill').setAttribute('d', d + 'L1000 100L0 100Z');
    svg.querySelector('.line').setAttribute('d', d);
    profile = { lo: lo, hi: hi, end: end, dot: hud.querySelector('.dot'), km: hud.querySelector('.km'), m: hud.querySelector('.m') };
  }
  function road(t) {                                                // the place and heading at t = 0..1 of the drive
    if (!climb.length) return { x: 0, y: 0, z: 0, d: 0, h: 0 };
    var f = clamp(t, 0, 1) * (climb.length - 1.001), i = f | 0, a = climb[i], b = climb[i + 1], u = f - i;
    return { x: mix(a[0], b[0], u), y: mix(a[1], b[1], u), z: mix(a[2], b[2], u), d: mix(a[3], b[3], u), h: Math.atan2(b[1] - a[1], b[0] - a[0]) };
  }

  /* ---- the scroll ---- */
  var tops = [], pos = -1, pose = null, W = 0, H = 0, dpr = 1, asleep = true, last = 0, headAz = null;
  function measure() {
    var b = document.querySelector('.bar');
    if (b) root.style.setProperty('--bar', b.offsetHeight + 'px');
    W = canvas.clientWidth; H = canvas.clientHeight;
    dpr = Math.min(window.devicePixelRatio || 1, small ? 1.75 : 2);
    if (W * H * dpr * dpr > 5.2e6) dpr = Math.sqrt(5.2e6 / (W * H));  // a 4K window is drawn a little coarser
    var w = Math.round(W * dpr), h = Math.round(H * dpr);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    tops = stages.map(function (s) { return [s.offsetTop, s.offsetHeight]; });
    room();
    if (way) way.names.forEach(function (n) { n.w = n.el.offsetWidth; });
    [Q, G].forEach(function (d) { if (d && d.names) d.names.forEach(function (n) { n.w = n.el.offsetWidth; }); });
  }
  /* where the page is: the number of the stage plus how far it has gone (0..1) */
  function where() {
    var y = -journey.getBoundingClientRect().top, i = 0;
    while (i < tops.length - 1 && y >= tops[i + 1][0]) i++;
    return i + clamp((y - tops[i][0]) / tops[i][1], 0, 1);
  }
  function point(at) {
    if (at === 'magliaso') { var m = road(0.1); return [m.x - 60, m.y, m.z]; }
    if (at === 'half') { var p = road(0.55); return [p.x, p.y, p.z]; }
    if (at === 'car') { var c = road(car); return [c.x, c.y, c.z]; }
    if (at === 'canton') return [Q.at[0] + Q.size[0] * 0.52, Q.at[1] + Q.size[1] * 0.48, Q.lake + 500];
    var s = G ? G.size : [9500, 8800];
    return [s[0] / 2 + at[0], s[1] / 2 + at[1], Q.lake + 150];
  }
  /* On a phone the text lies under the model, so the model takes the room left between the top bar and the text, whatever the
     window and the language: poses that show a whole model are fitted into that room, the others are centred in it. */
  var WHOLE = /^(top|canton|races|map|ground|roads)$/, LENS = 1 / Math.tan(14 * Math.PI / 180), rooms = [], fitted = {};
  function broad() { return Math.min(0.62, W / H); }
  function room() {
    var b = document.querySelector('.bar'), top = b ? b.offsetHeight : 0;
    fitted = {};
    var low = W > H * 1.3 && H < 500;                               // a phone held sideways: beside the text, not over it (style.css)
    rooms = says.map(function (s) {
      return low ? [top, H, s.offsetLeft + s.offsetWidth] : [top, Math.max(top + 120, H - s.offsetHeight - (parseFloat(getComputedStyle(s).bottom) || 0)), 0];
    });
  }
  function poseOf(i) {
    var s = stages[i], name = s.dataset.stage, a = POSES[name], o, k;
    if (W > 900 || name === 'drive' || name === 'game') return a;
    if (fitted[name]) return fitted[name];
    o = {}; for (k in a) o[k] = a[k];
    var r = rooms[i], d = a.canton ? Q : G;
    o.sx = r[2] / W; o.sy = 1 - (r[0] + r[1]) / H;
    if (!WHOLE.test(name)) return fitted[name] = o;
    if (!d) return o;
    var az = a.az * Math.PI / 180, t = a.tilt * Math.PI / 180, ca = Math.cos(az), sa = Math.sin(az), ct = Math.cos(t), st = Math.sin(t), c = point(a.at);
    var dist = a.far / 2 * LENS / broad(), n, x0, x1, y0, y1;
    for (n = 0; n < 5; n++) {
      x0 = y0 = 1e9; x1 = y1 = -1e9;
      d.edge.forEach(function (p) {
        var x = p[0] - c[0], y = p[1] - c[1], z = (p[2] - c[2]) * a.up, q = LENS / (dist - (sa * ct * x - ca * ct * y + st * z));
        var u = (ca * x + sa * y) * q * H / W, v = (-sa * st * x + ca * st * y + ct * z) * q;
        x0 = Math.min(x0, u); x1 = Math.max(x1, u); y0 = Math.min(y0, v); y1 = Math.max(y1, v);
      });
      dist *= Math.max((x1 - x0) / (2 - (2 * r[2] + 48) / W), (y1 - y0) / (2 * Math.max(110, r[1] - r[0] - 44) / H));
    }
    o.far = dist * 2 * broad() / LENS; o.sx -= (x0 + x1) / 2; o.sy -= (y0 + y1) / 2;
    return fitted[name] = o;
  }
  var car = 0;
  function blend(s) {
    var i = Math.min(s | 0, stages.length - 1), f = s - i, a = poseOf(i), b = poseOf(Math.min(i + 1, stages.length - 1));
    // a stage keeps its pose for a while and then passes into the next one
    var long = stages[i].dataset.stage === 'drive', hold = long ? 0.8 : 0.42;
    var t = smooth((f - hold) / (1 - hold)), o = {}, k;
    car = long ? clamp(f / 0.82, 0, 1) * 0.93 + 0.03 : i > driveAt ? 0.96 : 0.03;
    for (k in a) if (typeof a[k] === 'number') o[k] = mix(a[k], b[k], t);
    o.far = Math.exp(mix(Math.log(a.far), Math.log(b.far), t));
    var p = point(a.at), q = point(b.at), w = a.far > b.far * 2.5 ? (a.far - o.far) / (a.far - b.far) : t;   // on a long way in, first there, then down
    o.at = [mix(p[0], q[0], w), mix(p[1], q[1], w), mix(p[2], q[2], w)];
    // behind the car: the camera follows the mean heading of the road ahead, so hairpins do not spin it
    var r = road(car - 0.05), e = road(car + 0.09), az = Math.atan2(e.y - r.y, e.x - r.x) * 180 / Math.PI - 90;
    o.az = turn(a.at === 'car' ? az : a.az, b.at === 'car' ? az : b.az, t);
    o.sx = mix(a.sx || 0, b.sx || 0, t); o.sy = mix(a.sy === undefined ? 0.36 : a.sy, b.sy === undefined ? 0.36 : b.sy, t);
    // layers come in one after the other, not all at once
    o.stage = i; o.t = t;
    return o;
  }
  var driveAt = stages.findIndex(function (s) { return s.dataset.stage === 'drive'; });

  /* ---- drawing ---- */
  function use(p, m, o, c) {
    var u = p.u;
    gl.useProgram(p.p);
    gl.uniformMatrix4fv(u.view, false, m);
    if (u.res) gl.uniform2f(u.res, canvas.width, canvas.height);
    if (u.up) gl.uniform1f(u.up, o.up);
    if (u.lake) gl.uniform1f(u.lake, Q.lake);
    if (u.night) gl.uniform1f(u.night, o.night);
    if (u.colour) gl.uniform1f(u.colour, o.colour);
    if (u.dpr) gl.uniform1f(u.dpr, dpr);
    if (u.fade) gl.uniform1f(u.fade, o.fade);
    if (u.from) gl.uniform2f(u.from, climb[0][0], climb[0][1]);
    if (u.eye) gl.uniform3f(u.eye, o.eye[0], o.eye[1], o.eye[2]);
    if (u.car) gl.uniform4f(u.car, c.x, c.y, c.z + 1, c.h);
    if (u.px) gl.uniform1f(u.px, canvas.height * o.focal / 2);
    return u;
  }
  function lineSet(m, o, c, set, wide, ink, ink2, draw, lift, real, glow) {
    var u = use(P.road, m, o, c);
    gl.uniform1f(u.glow, glow || 0);
    gl.uniform3f(u.wide, wide[0], wide[1], wide[2]);
    gl.uniform2f(u.real, real ? 2.6 : 0, real ? 3.6 : 0);           // half the width of a real road, metres
    gl.uniform1f(u.lift, lift);
    gl.uniform4fv(u.ink, ink); gl.uniform4fv(u.ink2, ink2);
    gl.uniform1f(u.draw, draw);
    gl.bindVertexArray(set[0]);
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, set[1]);
  }
  /* the ground of a model with its cut edge. Half faded, its depth is drawn first, so that nothing behind a hill shows through it */
  function earth(d, m, o, c, marks) {
    function pass() {
      var u = use(P.ground, m, o, c);
      gl.uniform2f(u.grid, d.nx, d.ny); gl.uniform1f(u.side, d.step); gl.uniform2f(u.size, d.size[0], d.size[1]);
      gl.uniform2f(u.off, d.at[0], d.at[1]); gl.uniform1f(u.marks, marks);
      gl.bindTexture(gl.TEXTURE_2D, d.tex);
      gl.bindVertexArray(d.ground[0]); gl.drawElements(gl.TRIANGLES, d.ground[1], gl.UNSIGNED_INT, 0);
      use(P.side, m, o, c);
      gl.bindVertexArray(d.side[0]); gl.drawArrays(gl.TRIANGLE_STRIP, 0, d.side[1]);
    }
    if (o.fade > 0.998) { pass(); return; }
    gl.colorMask(false, false, false, false); pass(); gl.colorMask(true, true, true, true);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthFunc(gl.LEQUAL);
    pass();
    gl.disable(gl.BLEND); gl.depthFunc(gl.LESS);
  }
  function draw(o, now) {
    var az = o.az, tilt = o.tilt * Math.PI / 180, wideWin = W > 900;
    var idle = still.matches ? 0 : Math.sin(now / 9000) * 5 * (o.stage === 0 ? 1 - o.t : 0);
    az = (az + idle) * Math.PI / 180;
    var fov = 28 * Math.PI / 180, focal = 1 / Math.tan(fov / 2), aspect = W / H;
    // the model stands beside the text on a wide window, above it on a phone
    var sx = wideWin ? 0.36 * (1 - o.photo) : o.sx, sy = wideWin ? (o.stage + o.t < driveAt - 0.5 ? 0.04 : 0.12) : o.sy;
    var free = wideWin ? Math.min(1, aspect * 0.72) : broad();
    var dist = o.far / 2 * focal / free, ct = Math.cos(tilt), st = Math.sin(tilt);
    var dir = [Math.sin(az) * ct, -Math.cos(az) * ct, st], T = [o.at[0], o.at[1], (o.at[2] - Q.lake) * o.up];
    var E = [T[0] + dir[0] * dist, T[1] + dir[1] * dist, T[2] + dir[2] * dist];
    var right = [Math.cos(az), Math.sin(az), 0], upv = [-Math.sin(az) * st, Math.cos(az) * st, ct];
    var near = Math.max(4, dist * 0.04), far = dist * 3 + 14000;
    function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
    var view = new Float32Array([right[0], upv[0], dir[0], 0, right[1], upv[1], dir[1], 0, right[2], upv[2], dir[2], 0, -dot(right, E), -dot(upv, E), -dot(dir, E), 1]);
    var proj = new Float32Array([focal / aspect, 0, 0, 0, 0, focal, 0, 0, -sx, -sy, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0]);
    var m = mul(proj, view), c = road(car), u;
    o.eye = [E[0], E[1], E[2] / Math.max(o.up, 0.02) + Q.lake]; o.focal = focal;

    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0, 0, 0, 0);
    gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

    if (o.canton > 0.002) {
      o.fade = o.canton;
      earth(Q, m, o, c, 0);
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
      lineSet(m, o, c, Q.roads, [0, 0.55, 1.25], [0.32, 0.3, 0.26, 0.75], [0.17, 0.175, 0.16, 1], 2, 30, false);
      if (o.races > 0.002) lineSet(m, o, c, Q.races, [0, 2.1, 2.1], [0.76, 0.255, 0.047, 1], [0, 0.33, 0.61, 1], o.races * 1.02, 60, false);
      if (G && o.line > 0.01) lineSet(m, o, c, M.ring, [1.6, 1.6, 1.6], [0.76, 0.255, 0.047, o.line], [0.76, 0.255, 0.047, o.line], 2, 40, false);
      gl.depthMask(true); gl.disable(gl.BLEND);
      gl.clear(gl.DEPTH_BUFFER_BIT);
    }
    var show = smooth((1 - o.canton) * 2.2);
    towns(m, o);
    if (!G || show < 0.002) { gl.bindVertexArray(null); dress(o, c); return; }
    o.fade = show;
    earth(G, m, o, c, (1 - 0.75 * o.colour) * smooth((o.up - 0.1) / 0.6));

    var grown = ready ? smooth((now - ready) / 1600) : 0, reach = 13500;
    if (M.house && o.houses * grown > 0.002) {
      u = use(P.house, m, o, c);
      gl.uniform1f(u.reveal, Math.pow(o.houses * grown, 1.6) * reach);
      gl.bindVertexArray(M.house[0]); gl.drawArraysInstanced(gl.TRIANGLES, 0, M.house[2], M.house[1]);
    }
    if (M.tree && o.trees * grown > 0.002) {
      u = use(P.tree, m, o, c);
      gl.uniform1f(u.reveal, Math.pow(o.trees * grown, 1.6) * reach);
      gl.bindVertexArray(M.tree[0]); gl.drawArrays(gl.POINTS, 0, M.tree[1]);
    }
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
    {                                                               // the rivers of this set are always there
      var close = smooth((5200 - o.far) / 3500), dark = [0.17, 0.175, 0.16, 1], pale = [0.47, 0.47, 0.45, 1];
      var ink = dark.map(function (v, i) { return mix(v, pale[i], close); });
      lineSet(m, o, c, M.roads, [0.45, 0.6, 1.35], ink, ink, o.roads > 0.002 ? Math.pow(o.roads, 1.5) * reach : -1, mix(2.5, 0.6, close), true);
    }
    if (o.line > 0.01) lineSet(m, o, c, M.ring, [1.3, 1.3, 1.3], [0.76, 0.255, 0.047, o.line], [0.76, 0.255, 0.047, o.line], 2, 6, false);
    if (o.name > 0.01) {                                            // it draws itself from Magliaso up to Pura
      var mark = [0.86, 0.3, 0.05, 1];
      lineSet(m, o, c, M.climb, [2.6, 2.6, 2.6], mark, mark, o.name * 1.02, 9, true, 1);
    }
    if (M.lamp && o.night > 0.01) {
      // the road the drive has done glows a little; then the lamps
      var done = [1 * o.night, 0.74, 0.4, 0.55 * o.night];
      lineSet(m, o, c, M.climb, [1, 1, 1], done, done, car, 0.8, true, 1);
      use(P.lamp, m, o, c);
      gl.blendFunc(gl.ONE, gl.ONE);
      gl.bindVertexArray(M.lamp[0]); gl.drawArrays(gl.POINTS, 0, M.lamp[1]);
    }
    gl.bindVertexArray(null);
    names(m, o, G, o.names);
    names(m, o, way, smooth(o.name * 2 - 1));
    dress(o, c);
  }
  function towns(m, o) { names(m, o, Q, o.towns * smooth(o.canton * 2 - 1)); if (G && o.names <= 0.01) names(m, o, G, 0); }
  function names(m, o, d, much) {
    if (much <= 0.01 && d.labels.style.opacity === '0') return;
    d.labels.style.opacity = much > 0.01 ? much.toFixed(2) : '0';
    if (much <= 0.01) return;
    var boxes = [], textBox = W > 900 ? [0, H * 0.52, W * 0.46, H] : rooms[o.stage][2] ? [0, 0, rooms[o.stage][2], H] : [0, rooms[o.stage][1] - 6, W, H], top = W > 900 ? 80 : rooms[o.stage][0] + 12;
    d.names.forEach(function (n) {
      var p = n.p, z = (p[2] - Q.lake) * o.up, w = m[3] * p[0] + m[7] * p[1] + m[11] * z + m[15];
      var x = ((m[0] * p[0] + m[4] * p[1] + m[8] * z + m[12]) / w * 0.5 + 0.5) * W, y = (0.5 - (m[1] * p[0] + m[5] * p[1] + m[9] * z + m[13]) / w * 0.5) * H;
      var b = [x - 6, y - 12, x + n.w + 6, y + 12];
      var ok = w > 0 && b[0] > 0 && b[2] < W && y > top && y < H - 20 && !(b[0] < textBox[2] && b[2] > textBox[0] && b[3] > textBox[1]) &&
        boxes.every(function (q) { return b[0] > q[2] || b[2] < q[0] || b[1] > q[3] || b[3] < q[1]; });
      if (ok) { boxes.push(b); n.el.style.transform = 'translate(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px)'; }
      n.el.style.visibility = ok ? '' : 'hidden';
    });
  }
  /* the page around the model: its background, the photo, the numbers of the drive */
  var wasDark = null;
  function dress(o, c) {
    var bg = PAPER.map(function (v, i) { return Math.round(mix(v, NIGHT[i], o.night)); });
    journey.style.backgroundColor = 'rgb(' + bg + ')';
    if (photo) { photo.style.opacity = o.photo.toFixed(3); photo.style.visibility = o.photo > 0.002 ? 'visible' : 'hidden'; }
    var y = -journey.getBoundingClientRect().top, isDark = o.night > 0.5 && o.photo < 0.6 && y < journey.offsetHeight - 40;
    if (isDark !== wasDark) { root.classList.toggle('at-night', isDark); wasDark = isDark; }
    // a stage's text fades as it leaves at the top, before the next one is over it
    says.forEach(function (s, i) {
      var end = tops[i][0] + tops[i][1] - y;                          // where its end is, from the top of the window
      s.style.opacity = i === says.length - 1 ? 1 : smooth((end / H - 0.45) / 0.4).toFixed(2);
    });
    if (hud && profile) {
      var on = o.stage === driveAt && o.photo < 0.02 || (o.stage === driveAt - 1 && o.night > 0.9);
      hud.classList.toggle('on', on);
      if (on) {
        profile.dot.style.left = (c.d / profile.end * 100).toFixed(2) + '%';
        profile.dot.style.top = (92 - (c.z - profile.lo) / (profile.hi - profile.lo) * 80).toFixed(1) + '%';
        profile.km.textContent = (c.d / 1000).toFixed(1); profile.m.textContent = Math.round(c.z);
      }
    }
  }
  function frame(now) {
    if (asleep) return;
    var want = where(), dt = Math.min(0.1, (now - last) / 1000 || 0.016);
    last = now;
    pos = pos < 0 || still.matches ? want : Math.abs(want - pos) < 0.0004 ? want : mix(pos, want, 1 - Math.exp(-dt * 7));
    if (Q) {
      var moving = pos !== want || pos !== draw.at || (ready && now - ready < 1800) || (pos < 1 && !still.matches) || draw.dirty;
      if (moving) { draw(blend(pos), now); draw.at = pos; draw.dirty = false; }
    }
    requestAnimationFrame(frame);
  }
  function wake() { if (asleep) { asleep = false; last = 0; requestAnimationFrame(frame); } }

  function flat() { root.classList.remove('is-3d', 'at-night'); journey.style.backgroundColor = ''; }
  // the top bar is see-through over the model and gets its paper back under it
  function bar() { root.classList.toggle('past', journey.getBoundingClientRect().bottom < 70); }
  addEventListener('scroll', bar, { passive: true }); bar();
  // draw only while the journey is in the window
  new IntersectionObserver(function (l) { l.forEach(function (e) { if (e.isIntersecting) wake(); else asleep = true; }); }, { rootMargin: '10%' }).observe(journey);
  var sizes = new ResizeObserver(function () { measure(); draw.dirty = true; });
  sizes.observe(journey);
  says.forEach(function (s) { sizes.observe(s); });                 // a translation or a font that comes in late changes the room
  canvas.addEventListener('webglcontextlost', function (e) { e.preventDefault(); asleep = true; flat(); });

  load('canton.bin').then(function (d) {
    buildCanton(d); measure();
    draw.dirty = true; wake();
    canvas.classList.add('loaded');
    return load('terrain.bin');
  }).then(function (d) { buildGround(d); measure(); draw.dirty = true; return load('objects.bin'); })
    .then(function (d) { buildObjects(d); draw.dirty = true; }).catch(function (e) {
      if (window.console) console.warn('3D model:', e);
      if (!G) flat();                                               // without the ground there is no model; without the houses there is
    });
})();
