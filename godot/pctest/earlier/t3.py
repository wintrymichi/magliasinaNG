import sys, time, importlib
D=r"TD_ROOT\repo\godot\cars"
sys.dont_write_bytecode=True
if D not in sys.path: sys.path.insert(0,D)
CAR=globals().get("CAR","compatta"); V=globals().get("V",("front","rear","side","nose","tail","high")); H=globals().get("H",.0185)
SAMPLES=globals().get("SAMPLES",24)
for m in ("carlib","shape","bake","kit","materials","preview",CAR):
    if m in sys.modules: del sys.modules[m]
import carlib as c, preview as pv, numpy as np
mod=importlib.import_module(CAR)
t=time.time()
pv.clear()
import materials
materials.TABLE["paint"]=(*mod.PAINT,*materials.TABLE["paint"][3:])
OUT=r"TD_ROOT\work\maps"+"\\"
import os; os.makedirs(OUT,exist_ok=True)
p=mod.build(H,OUT)
materials.MAPS={"paint":OUT+CAR+"_paint_n.png","rim":OUT+CAR+"_rim_n.png"}
n={k:v[0].count() for k,v in p["parts"].items()}
print("build",round(time.time()-t,1),n,"wheel",p["wheel"].count(),"cal",p["calipers"].count(),"sw",p["steering"][0].count(),"TOTAL",sum(n.values())+4*p["wheel"].count()+4*p["calipers"].count()+p["steering"][0].count())
pv.studio(SAMPLES,(960,540))
def assemble(p):
    out=c.Mesh()
    hide=globals().get("HIDE",())
    for k,(m,o) in p["parts"].items():
        if k not in hide: out.merge(m)
    sw,at,tilt=p["steering"]
    out.merge(sw,c.rot(-tilt),at)
    for i in range(4):
        s=1 if i%2 else -1
        pos=(.77*s,.32,-1.3 if i<2 else 1.3)
        A=globals().get("STEER",0) if i<2 else 0
        out.merge(p["wheel"],c.rot(0,A)@np.diag([1.0*s,1,s]),pos)
        out.merge(p["calipers"],c.rot(0,A)@np.diag([float(s),1,1]),pos)
    return out
c.to_object("car",assemble(p),pv.material)
O=r"TD_ROOT\shots"
fs=[]
for v in V:
    f=O+"\\t_"+(v if isinstance(v,str) else "x")+".png"; pv.shoot(f,v); fs.append(f)
pv.sheet(fs,O+"\\"+CAR+"_"+globals().get("TAG","car")+".png")
print("done",round(time.time()-t,1))
result={}
for n in ("body","door_fr","interior"):
    print(n,[(i[0],len(i[3])) for i in p["parts"][n][0].items if len(i[3])>250])
print("wheel",[(i[0],len(i[3])) for i in p["wheel"].items if len(i[3])>100])
print("sw",[(i[0],len(i[3])) for i in p["steering"][0].items])
