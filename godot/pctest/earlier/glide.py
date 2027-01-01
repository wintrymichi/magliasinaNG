# glide.py <tag>...: for each metre the share of pixels that change by more than 25; a changeover that jumps stands out of its neighbours
import sys,glob,numpy as np
from PIL import Image
D="TD_ROOT/prova/out/seq/"
for k in ("36_16_30","36_16_1","40_20_30","40_20_1"):
    for t in sys.argv[1:]:
        p=sorted(glob.glob(f"{D}{t}_glide_{k}_???.png")); q=None; v=[]
        for x in p:
            a=np.asarray(Image.open(x).convert("L"),np.int16)[:600]
            if q is not None: v.append(100*(np.abs(a-q)>25).mean())
            q=a
        if not v: print(k,t,"none"); continue
        v=np.array(v); m=np.array([np.median(v[max(0,i-4):i+5]) for i in range(len(v))]); e=v-m
        top=np.argsort(-e)[:4]
        print(f"{k:9} {t:9} mean change {v.mean():5.2f} %, largest jumps over neighbours: "+", ".join(f"{e[i]:.2f} % at {i+1} m" for i in top))
