import sys; sys.dont_write_bytecode=True
D=r"TD_ROOT\repo\godot\cars"; sys.path[:0]=[D+r"\traffic",D]
import importlib,light,carlib as c,numpy as np
from carlib import Mesh
v=importlib.import_module(sys.argv[1]).make(); k=light.skin(v)
from collections import Counter
for l in range(3):
    p=light.cut_skin(k,l); print(l,sum(len(t) for _,t in p.values())*2,{n:len(t)*2 for n,(_,t) in p.items()})
    m=Mesh(); light.outside(m,v,k,l); print("  outside",m.count())
m=Mesh(); light.inside(m,v,k); print("inside",m.count(), {n:len(x[2]) for n,x in m.by_material().items()})
m=Mesh(); light.mirrors(m,v,0); print("mirrors",m.count())
m=Mesh(); light.houses(m,v,0); print("houses",m.count()*2)
