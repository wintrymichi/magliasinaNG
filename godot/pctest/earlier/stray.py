# pieces of 'gap' that touch nothing else of their own node: they float when the neighbour is gone
import json,struct,sys,numpy as np
from collections import defaultdict
for f in sys.argv[1:]:
    b=open(f,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); bi=b[28+n:]
    def acc(i):
        a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]; o=v.get('byteOffset',0)+a.get('byteOffset',0)
        t={5126:'<f4',5123:'<u2',5125:'<u4',5122:'<i2',5120:'i1',5121:'u1'}[a['componentType']]; w={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        st=v.get('byteStride',0); sz=np.dtype(t).itemsize*w
        if st and st!=sz: return np.stack([np.frombuffer(bi,t,w,o+k*st) for k in range(a['count'])])
        return np.frombuffer(bi,t,a['count']*w,o).reshape(-1,w)
    print(f,j.get('extensionsUsed'))
    for x in j['nodes']:
        if 'mesh' not in x or x['name'] in('wheel','interior','steering_wheel'): continue
        pr={j['materials'][p['material']]['name']:p for p in j['meshes'][x['mesh']]['primitives']}
        if 'gap' not in pr: continue
        P=acc(pr['gap']['attributes']['POSITION']).astype(float); I=acc(pr['gap']['indices']).ravel()
        k=np.unique(np.round(P,4),axis=0,return_inverse=True)[1].ravel(); par=list(range(k.max()+1))
        def fd(a):
            while par[a]!=a: par[a]=par[par[a]]; a=par[a]
            return a
        T=k[I].reshape(-1,3)
        for a,c,d in T: par[fd(a)]=fd(c); par[fd(c)]=fd(d)
        g=defaultdict(list)
        for q in range(len(T)): g[fd(T[q][0])].append(q)
        O=np.concatenate([acc(p['attributes']['POSITION']) for m,p in pr.items() if m!='gap']).astype(float)
        for r,ts in g.items():
            v=P[I.reshape(-1,3)[ts].ravel()]; u=np.unique(np.round(v,4),axis=0)
            d=np.array([np.sqrt(((O-q)**2).sum(1).min()) for q in u[::max(1,len(u)//60)]])
            if d.min()>0.0015: print('  %-13s %4d tris  box %s %s  nearest other %.1f..%.1f mm'%(x['name'],len(ts),v.min(0).round(2),v.max(0).round(2),d.min()*1000,d.max()*1000))
