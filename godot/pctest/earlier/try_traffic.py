import sys,time,os
A=sys.argv[sys.argv.index("--")+1:]
D=r"TD_ROOT\repo\godot\cars"; sys.dont_write_bytecode=True
sys.path[:0]=[D+r"\traffic",D]
import build,bpy,preview as pv
t=time.time(); kind=A[0]; views=A[1].split(","); level=int(A[2]) if len(A)>2 else 0
import carlib
_o=carlib.Mesh.count
parts=build.one(kind,out=r"TD_ROOT\work\traffic" if len(A)>3 else None); print("s",round(time.time()-t,1))
for i in range(3): print(i,{n[:-2]:sum(1 for _ in range(m.count())) for n,(m,_) in parts.items() if n.endswith(str(i)) and ("body" in n or "fl" in n)})
b=parts["body_0"][0].by_material(); print({k:len(v[2]) for k,v in b.items()})
for o in bpy.data.objects:
    if o.type=="MESH" and not o.name.endswith("_%d"%level): o.hide_render=True
pv.studio(32,(960,540))
import numpy as np
L=parts and importlib_size if False else None
S={"tail":((0,1.0,8),(0,.68,0),20)}
fs=[]
pv.VIEWS["in"]=((-1.75,1.45,-1.6),(0,.95,.2),42); pv.VIEWS["in"]=((-1.75,1.45,-1.6),(0,.95,.2),42) if kind not in ("van","lorry","bus") else {"van":((-2.6,2.1,-3.4),(-.3,1.5,-1.0),42),"lorry":((-3.0,2.3,-5.6),(-.3,1.9,-3.2),42),"bus":((-3.6,2.3,-6.0),(-.2,1.6,-3.6),50)}[kind]
pv.VIEWS["glass"]=((-2.6,1.25,.1),(0,.95,.1),40); pv.VIEWS["far"]=((-9,2.0,-12),(0,.6,0),16)
import importlib
q=max(1,importlib.import_module(kind).make.size[2]/4.4)
for k_,(a_,b_,f_) in list(pv.VIEWS.items()):
    if k_ in ("front","rear","side","nose","tail","top","high","far"): pv.VIEWS[k_]=(tuple(i*q for i in a_),(b_[0],b_[1]*(1+(q-1)*.9),b_[2]),f_)
for x in views:
    l=level
    if x[-1].isdigit(): l=int(x[-1])
    for o in bpy.data.objects:
        if o.type=="MESH" and o.name[-2]=="_": o.hide_render=not o.name.endswith("_%d"%l)
    f=r"TD_ROOT\shots\t_%s_%s.png"%(kind,x); pv.shoot(f,x.rstrip("012")); fs.append(f)
pv.sheet(fs,r"TD_ROOT\shots\traffic_%s.png"%kind)
