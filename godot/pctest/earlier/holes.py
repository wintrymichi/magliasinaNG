import sys,importlib
D=r"TD_ROOT\repo\godot\cars"
if D not in sys.path: sys.path.insert(0,D)
CAR=globals().get("CAR","sportiva")
for m in ("carlib","shape","bake","kit","materials",CAR):
    if m in sys.modules: del sys.modules[m]
import carlib as c, numpy as np, kit
got=[]
old=c.panel
def panel(mesh,mat,P,T,f,**k):
    b=c.border(T); n=len(P); r=np.arange(n)
    for _ in range(400):
        q=np.minimum(r[b[:,0]],r[b[:,1]]); s=r.copy(); np.minimum.at(s,b[:,0],q); np.minimum.at(s,b[:,1],q)
        if (s==r).all(): break
        r=s
    ids,cnt=np.unique(r[np.unique(b)],return_counts=True)
    got.append((mat,len(T),[(int(k2),[round(float(v),2) for v in P[i]]) for i,k2 in zip(ids,cnt) if k2<8]))
    return old(mesh,mat,P,T,f,**k)
c.panel=panel
mod=importlib.import_module(CAR); mod.build(.0185,None)
for g in got:
    if g[2]: print(g)
print("panels",len(got))
c.panel=old
result={}
