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
        if x.get('name') not in ('body','bumper_front','bumper_rear'): continue
        V=[];T=[];M=[];o=0
        for p in j['meshes'][x['mesh']]['primitives']:
            v=acc(p['attributes']['POSITION']).astype(float); i=acc(p['indices']).reshape(-1,3).astype(int)+o
            V.append(v);T.append(i);M+= [j['materials'][p['material']]['name']]*len(i);o+=len(v)
        V=np.concatenate(V);T=np.concatenate(T)
        k=np.unique(np.round(V,4),axis=0,return_inverse=True)[1].ravel(); par=list(range(k.max()+1))
        def fd(a):
            while par[a]!=a: par[a]=par[par[a]]; a=par[a]
            return a
        for t in k[T]:
            for a,c in ((t[0],t[1]),(t[1],t[2])): par[fd(a)]=fd(c)
        g=defaultdict(list)
        for q in range(len(T)): g[fd(k[T[q][0]])].append(q)
        for r,ts in sorted(g.items(),key=lambda e:-len(e[1])):
            v=V[T[ts].ravel()]; lo,hi=v.min(0),v.max(0)
            tr=V[T[ts]]; area=np.linalg.norm(np.cross(tr[:,1]-tr[:,0],tr[:,2]-tr[:,0]),axis=1).sum()/2
            L=np.linalg.norm(hi-lo)
            if L>.25 and area/L<0.045:
                print('  %-12s %4d tris %s  box %s %s width about %.0f mm'%(x['name'],len(ts),sorted({M[q] for q in ts}),lo.round(2),hi.round(2),area/L*1000))
