import sys; sys.dont_write_bytecode=True
D=r"TD_ROOT\repo\godot\cars"; sys.path[:0]=[D+r"\traffic",D]
import importlib,light,thin,carlib as c,numpy as np
from carlib import Mesh,unit
v=importlib.import_module(sys.argv[1]).make(); k=light.skin(v)
def flipped(m,what):
    for n,(P,N,T,_) in m.by_material().items():
        g=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); a=np.linalg.norm(g,axis=1); s=(g*N[T].sum(1)).sum(1)
        b=(s<0)&(a>1e-7)
        if b.any(): print("  flipped",what,n,b.sum(),"of",len(T),"area",round(a[b].sum()/2*1e4,1),"cm2")
m=Mesh(); v.inside(m,k); flipped(m,"inside")
for l in range(3):
    m=Mesh(); light.outside(m,v,k,l); flipped(m,"outside%d"%l)
f=thin.thin
rng=np.random.default_rng(1)

for w,want in ((1,1880),(1,2300),(1,2800),(4,1880),(12,1880),(12,2300)):
    def g(P,T,N,L,n_,shape=None,**q):
        return f(P,T,N,L,want,{i:s*(w if s==1.0 and i==PA else 1) for i,s in shape.items()},**q)
    for PA in (0,):
        import inspect
    names=None
    def g(P,T,N,L,n_,shape=None,w=w,want=want):
        big=np.bincount(L).argmax(); shape=dict(shape); shape[big]*=w
        return f(P,T,N,L,want,shape)
    thin.thin=g
    P,T=light.cut_skin(k,0)["paint"]
    N=unit(c.gradient(v,P)); a,b,d=(P[T[:,i]] for i in range(3)); ar=np.linalg.norm(np.cross(b-a,d-a),axis=1)
    i=rng.choice(len(T),20000,p=ar/ar.sum()); r=rng.dirichlet((1,1,1),20000)
    p=(P[T[i]]*r[:,:,None]).sum(1); n=unit((N[T[i]]*r[:,:,None]).sum(1)); q=c.project(v,p,3); t=unit(c.gradient(v,q))
    e=np.degrees(np.arccos(np.clip((n*t).sum(1),-1,1))); g=np.linalg.norm(p-q,axis=1)
    side=(np.abs(t[:,0])>.8)
    print(w,want,"paint",len(T),"normal error mean %.2f p90 %.2f p99 %.2f; sides %.2f %.2f %.2f; gap mean %.2f mm p99 %.2f"%(e.mean(),*np.percentile(e,(90,99)),e[side].mean(),*np.percentile(e[side],(90,99)),g.mean()*1e3,np.percentile(g,99)*1e3))
