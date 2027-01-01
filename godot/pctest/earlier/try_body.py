import sys, time, importlib
D=r"TD_ROOT\repo\godot\cars"
sys.dont_write_bytecode=True
if D not in sys.path: sys.path.insert(0,D)
CAR=globals().get("CAR","compatta")
for m in ("carlib","shape","materials","preview",CAR):
    if m in sys.modules: del sys.modules[m]
import carlib as c, preview as pv
b=importlib.import_module(CAR).Body()
t=time.time()
P,T=c.nets(b,b.lo,b.hi,.022,half=True)
print("nets",len(P),len(T),round(time.time()-t,1))
m=c.Mesh().add("paint",P,c.unit(c.gradient(b,P)),T).mirrored()
pv.clear(); pv.studio(24,(800,450))
c.to_object("body",m,pv.material)
O=r"TD_ROOT\shots"
fs=[]
for v in ("front","rear","side","nose","high","tail"):
    f=O+"\\t_"+v+".png"; pv.shoot(f,v); fs.append(f)
pv.sheet(fs,O+"\\"+CAR+"_body.png")
print("done",round(time.time()-t,1))
result={}
