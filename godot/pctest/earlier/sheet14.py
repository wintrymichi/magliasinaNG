import sys,glob,os,numpy as np
from PIL import Image,ImageDraw
O='TD_ROOT/prova/out/'
def sheet(tag,spots,out,vs=('ahead','left','right','low')):
    W=900;H=506
    im=Image.new('RGB',(W*2,H*len(spots)*len(vs)));d=ImageDraw.Draw(im);y=0
    for s in spots:
        for v in vs:
            for r in(0,1):
                p=O+f'{tag}_{s}_{v}_{r}.jpg'
                if os.path.exists(p): im.paste(Image.open(p).resize((W,H),Image.LANCZOS),(W*r,y))
                d.text((W*r+6,y+4),f'{s} {v} relief {r}',fill=(255,255,0))
            y+=H
    im.save(O+out,quality=88)
for t,ss in(('Lmag',(40,180,330,480,620)),('Llac',(30,120,220,330))):
    for s in ss: sheet(t,[s],f'sheet_{t}_{s}.jpg')
# flicker: second difference between frames one after the other, on the road ahead (bottom middle)
def lum(p): return np.asarray(Image.open(p).convert('L'),np.float32)
for f in sorted(glob.glob(O+'F*_00.png')):
    b=f[:-7]; a=[lum(b+f'_{k:02d}.png') for k in range(14)]
    h,w=a[0].shape
    reg={'near':(int(h*.80),h,int(w*.35),int(w*.65)),'mid':(int(h*.60),int(h*.72),int(w*.42),int(w*.58)),'far':(int(h*.52),int(h*.58),int(w*.46),int(w*.54))}
    o=[]
    for n,(y0,y1,x0,x1) in reg.items():
        c=[z[y0:y1,x0:x1] for z in a]
        dd=[np.abs(c[k-1]-2*c[k]+c[k+1])/2 for k in range(1,13)]
        o.append(f'{n} mean {np.mean(dd):.2f} p99 {np.percentile(np.stack(dd),99):.1f}')
    print(os.path.basename(b),' | '.join(o),flush=True)
