import re,sys,collections
K=["steps","physics","scripts","sync","draw","rest"]
def rd(t):
    s=[];on=None;L=[]
    marks=[]
    for l in open(f"out/o_{t}.log",encoding="utf8",errors="replace"):
        m=re.match(r"PROBE\s+([\d.]+) s\s+SPOT (drive \w+)",l)
        if m: marks.append((float(m[1]),m[2]))
        m=re.match(r"slow: ([\d.]+) s, frame of (\d+) ms: (.*?); world",l)
        if m:
            p=dict((a,float(b)) for a,b in re.findall(r"(\w+) ([\d.]+)",m[3])); L.append((float(m[1]),int(m[2]),p,l.strip()))
    return marks,L
for t in sys.argv[1:]:
    marks,L=rd(t)
    prev=0
    for i,(e,n) in enumerate(marks):
        a=max(prev,e-54.6); prev=e
        F=[x for x in L if a<=x[0]<=e]
        big=[x for x in F if x[1]>=50]
        d=collections.Counter(max(K,key=lambda k:x[2].get(k,0)) for x in F)
        print(f"{t} {n:12s} over 25 ms: {len(F):3d}, over 50: {len(big):2d}, longest {max([x[1] for x in F] or [0])}; mean of these: "+", ".join(f"{k} {sum(x[2].get(k,0) for x in F)/max(1,len(F)):.1f}" for k in K)+f"; largest part {dict(d)}")
