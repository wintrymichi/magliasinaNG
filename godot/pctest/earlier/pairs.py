from PIL import Image,ImageChops
import numpy as np,sys
P="TD_ROOT/prova/out/"
for t in sys.argv[1:]:
    for k in range(8):
        a,b=[Image.open(f"{P}{t}_{k}_{x}.jpg").convert("L").resize((640,360),Image.BOX) for x in "ab"]
        d=np.abs(np.asarray(a,int)-np.asarray(b,int)); m=d>25
        ys,xs=np.nonzero(m); print(t,k,"changed %.3f %%"%(100*m.mean()),"max",d.max(),"box",(xs.min()*4,ys.min()*4,xs.max()*4,ys.max()*4) if m.any() else "")
