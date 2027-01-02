# builds luganoMixD: hard links (same disc D:) to packs equal to the installed ones, new Lugano in place of the old; G: is only read
import os, struct
G="TD_GAME/zones"; M="TD_DISK_alberi/mix/zones"; O="TD_ROOT/luganoMixD"; C="TD_ROOT/luganoD"
def same(a,b):
    n=os.path.getsize(a)
    if n!=os.path.getsize(b): return False
    with open(a,"rb") as f, open(b,"rb") as g:
        for p in [0]+[max(0,n*k//16-(1<<20)) for k in range(1,17)]:     # head, 15 places, the last MB
            f.seek(p); g.seek(p)
            if f.read(1<<20)!=g.read(1<<20): return False
    return True
bad=[]; n=0
for f in sorted(os.listdir(G)):
    if f.startswith("ti_1_0.") : print("left out",f); continue
    if not f.endswith(".pck"): print("not a pack",f); continue
    m=f"{M}/{f}"
    if not os.path.exists(m) or not same(m,f"{G}/{f}"): bad.append(f); continue
    if not os.path.exists(f"{O}/{f}"): os.link(m,f"{O}/{f}")
    n+=1
for a,b in [("ti_1_0.pck",)*2,("ti_1_0.part1.pck",)*2,("textures_0.pck","textures_16.pck")]:
    if not os.path.exists(f"{O}/{b}"): os.link(f"{C}/{a}",f"{O}/{b}")
print(n,"linked; not equal or missing:",bad); print(len(os.listdir(O)),"files")
