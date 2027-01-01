import struct,gzip,numpy as np,json
b=open('../repo/godot/game/traffic/ticino.net','rb').read(); b=gzip.decompress(b[4:]); at=12; a={}
for i in range(struct.unpack_from('<i',b,8)[0]):
    n=b[at:at+16].split(b'\0')[0].decode(); k=chr(b[at+16]); c=struct.unpack_from('<i',b,at+20)[0]; at+=24
    a[n]=np.frombuffer(b,{'f':'<f4','i':'<i4','h':'<i2','b':'u1'}[k],c,at); at+=c*{'f':4,'i':4,'h':2,'b':1}[k]
fl=a['flags']; fp=a['first_pt']; pt=a['pt'].reshape(-1,3)/100.; s=a['pt_s']; fn=a['first_next']; nx=a['next']; lim=a['limit']
N=len(fl); fast=(fl&2)>0; L=lambda l:float(s[fp[l+1]-1])
print('links',N,'fast',fast.sum(),'limits',np.unique(lim[fast],return_counts=True))
pred=np.zeros(N,bool)
for l in np.where(fast)[0]:
    for q in nx[fn[l]:fn[l+1]]:
        if fast[q]: pred[q]=True
best=[]
import sys; sys.setrecursionlimit(100000)
def walk(l):
    seen=set(); out=[]; 
    while l>=0 and l not in seen:
        seen.add(l); out.append(l); c=[q for q in nx[fn[l]:fn[l+1]] if fast[q]]
        d=lambda q:0 if len(c)<2 else -L(q)
        l=max(c,key=lambda q:(max([lim[r] for r in nx[fn[q]:fn[q+1]] if fast[r]] or [0]),L(q))) if c else -1
    return out
ch=[walk(l) for l in np.where(fast&~pred)[0]]
ch.sort(key=lambda c:-sum(map(L,c)))
for c in ch[:12]:
    p=pt[fp[c[0]]]; q=pt[fp[c[-1]+1]-1]; print(round(sum(map(L,c))/1000,1),'km from tile',int(p[0]//384),int(-p[2]//384),'to',int(q[0]//384),int(-q[2]//384),'limit',lim[c[0]],'tunnel km',round(sum(L(x) for x in c if fl[x]&4)/1000,1))
def save(c,name,lo=0,hi=1e9):
    P=np.concatenate([pt[fp[l]:fp[l+1]] for l in c]); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]
    k=np.r_[True,np.diff(d)>1e-4]; P,d=P[k],d[k]; print(name,'biggest gap',np.diff(d).max(),'length',d[-1])
    t=np.arange(lo,min(hi,d[-1]),.5); X=np.c_[[np.interp(t,d,P[:,i]) for i in range(3)]].T; r=[]
    for x,y,z in X.tolist():
        tx=int(x//384); ty=int(-z//384); r.append([tx,ty,round(x-tx*384,3),round(y,3),round(z+ty*384,3)])
    json.dump(r,open(f'../prova/roads/{name}.json','w'))
if len(sys.argv)>1:
    save(ch[int(sys.argv[1])],sys.argv[2],float(sys.argv[3]),float(sys.argv[4]))
