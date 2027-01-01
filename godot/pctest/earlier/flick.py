# shimmer of the road: each picture laid over the one before by the way the camera moved over flat ground; what is left, against the contrast there
import sys,glob,os,numpy as np
from scipy.ndimage import map_coordinates
from PIL import Image
O='TD_ROOT/prova/out/'
def lum(p): return np.asarray(Image.open(p).convert('L'),np.float32)
H,W=1440,2560; fy=(H/2)/np.tan(np.radians(65)/2); pitch=np.radians(-6); h=1.2
def ground(y,x):       # pixel -> metres ahead, to the right
    u=(x-W/2+.5)/fy; v=-(y-H/2+.5)/fy
    dy=np.sin(pitch)+v*np.cos(pitch); dz=np.cos(pitch)-v*np.sin(pitch)
    t=h/np.maximum(-dy,1e-6); return dz*t,u*t
def pixel(z,x):
    f=z*np.cos(pitch)-h*np.sin(-0)*0; yc=-h
    fwd=z*np.cos(pitch)+yc*np.sin(pitch); up=-z*np.sin(pitch)+yc*np.cos(pitch)
    return H/2-.5-fy*up/fwd, W/2-.5+fy*x/fwd
rng={'3-6 m':(3,6),'6-12 m':(6,12),'12-25 m':(12,25),'25-50 m':(25,50)}
for f in sorted(glob.glob(O+(sys.argv[1] if len(sys.argv)>1 else 'F')+'*_00.png')):
    b=f[:-7]; parts=os.path.basename(b).split('_'); step=float(parts[-2]); a=[lum(b+f'_{k:02d}.png') for k in range(14)]
    out=[]
    for n,(z0,z1) in rng.items():
        y1=int(min(pixel(z0,0)[0],H-1)); y0=int(pixel(z1,0)[0])+1
        yy,xx=np.mgrid[y0:y1,int(W*.44):int(W*.60)].astype(np.float32)
        z,x=ground(yy,xx); res=[]; still=[]
        for k in range(1,14):
            py,px=pixel(z+step,x)          # where this point of the road was in the picture before
            w=map_coordinates(a[k-1],[py,px],order=1,mode='nearest'); c=a[k][y0:y1,int(W*.44):int(W*.60)]
            d=c-w; res.append(np.abs(d-np.median(d)).mean()); still.append(np.abs(c-a[k-1][y0:y1,int(W*.44):int(W*.60)]).mean())
        c=a[7][y0:y1,int(W*.44):int(W*.60)]
        loc=np.abs(np.diff(c,axis=1)).mean()
        out.append(f'{n}: left {np.mean(res):.2f} (not laid over {np.mean(still):.2f}, detail {loc:.2f})')
    print(os.path.basename(b),'|',' | '.join(out),flush=True)
