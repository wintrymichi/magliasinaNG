import sys; sys.dont_write_bytecode=True
D=r"TD_ROOT\repo\godot\cars"; sys.path[:0]=[D+r"\traffic",D]
import light,carlib as c,numpy as np
from carlib import Mesh
from PIL import Image
m=Mesh(); light.person(m,(0,0,0),[np.array([-.17,.4,-.45]),np.array([.17,.4,-.45])]); print(m.count(),{n:len(x[2]) for n,x in m.by_material().items()})
W=500; out=Image.new("RGB",(W*4,W))
C={"driver":(205,150,120),"under":(60,45,35),"black":(70,80,110)}
for j,yaw in enumerate((0,35,-90,180)):
    a=np.radians(yaw); r=np.array([np.cos(a),0,np.sin(a)]); f=np.array([-np.sin(a),0,np.cos(a)])*-1  # view dir from front
    Z=np.full((W,W),1e9); I=np.full((W,W,3),40.)
    for n,(P,N,T,_) in m.by_material().items():
        u=(P@-r)*900+W/2; v_=W*.45-(P[:,1]-.68)*900; d=-(P@f)*-1
        d=P@np.array([-np.sin(a),0,np.cos(a)])
        for t in T:
            x,y=u[t],v_[t]; A=(x[1]-x[0])*(y[2]-y[0])-(x[2]-x[0])*(y[1]-y[0])
            if abs(A)<1e-6: continue
            g=np.cross(P[t[1]]-P[t[0]],P[t[2]]-P[t[0]])
            x0,x1=int(max(x.min(),0)),int(min(x.max()+1,W-1)); y0,y1=int(max(y.min(),0)),int(min(y.max()+1,W-1))
            if x1<=x0 or y1<=y0: continue
            X,Y=np.meshgrid(np.arange(x0,x1+1),np.arange(y0,y1+1))
            b1=((X-x[0])*(y[2]-y[0])-(x[2]-x[0])*(Y-y[0]))/A; b2=((x[1]-x[0])*(Y-y[0])-(X-x[0])*(y[1]-y[0]))/A; b0=1-b1-b2
            q=(b0>=0)&(b1>=0)&(b2>=0); z=b0*d[t[0]]+b1*d[t[1]]+b2*d[t[2]]; q&=z<Z[y0:y1+1,x0:x1+1]
            nn=b0[...,None]*N[t[0]]+b1[...,None]*N[t[1]]+b2[...,None]*N[t[2]]; nn/=np.linalg.norm(nn,axis=2,keepdims=True)+1e-9
            s=np.clip(nn@np.array([.4,.6,-.7]),0,1)*.75+.3
            Z[y0:y1+1,x0:x1+1][q]=z[q]; I[y0:y1+1,x0:x1+1][q]=(np.array(C[n])*s[...,None])[q]
    out.paste(Image.fromarray(np.clip(I,0,255).astype("uint8")),(j*W,0))
out.save(r"TD_ROOT\shots\head.png")
