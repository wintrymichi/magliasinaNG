import sys,importlib,time
sys.dont_write_bytecode=True
D=r"TD_ROOT\repo\godot\cars"
if D not in sys.path: sys.path.insert(0,D)
for m in ("carlib","shape","bake","kit","compatta"): sys.modules.pop(m,None)
import carlib as c,numpy as np,compatta,kit
b=compatta.Body(); k=kit.Skin(b,.0185); k.arches()
df=kit.view("side",[(-.80,.275),(.345,.275),(.345,.9),(-.8,.9)],.02,out=.4)
k.cut("d",df)
P,T=k.s.part("d")
def info(P,T,s):
    e=c.border(T); L=np.linalg.norm(P[e[:,0]]-P[e[:,1]],axis=1); print(s,len(T),"border",len(e),"len",round(L.sum(),2),"mean",round(L.mean(),4),"dups",len(e)-len(np.unique(e[:,0])))
info(P,T,"start")
for r in (20,60,110,250):
    t=time.time(); Q,S=c.reduce(P,T,b,13,.078,rounds=r); info(Q,S,"r%d %.1fs"%(r,time.time()-t))
result={}
