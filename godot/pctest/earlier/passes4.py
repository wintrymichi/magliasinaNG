# passes.py <tag>...: mean card ms of every pass between MARK begin and MARK end; last column: last tag minus first
import re,sys
W=sys.argv[1]; T=sys.argv[2:]; r={}; n={}; tot={t:0 for t in T}
for t in T:
    s=open(f"out/o_{t}.log",encoding="utf8",errors="replace").read()
    s=s[s.index("MARK begin "+W):s.index("MARK end "+W)]; n[t]=s.count("GPU PROFILE")
    for a,b in re.findall(r"^\s*-(.+?): ([\d.]+)ms",s,re.M): r.setdefault(a,{}).setdefault(t,[]).append(float(b))
print("readings",n); print(" "*45+" ".join(f"{t:>7}" for t in T))
for a,v in sorted(r.items(),key=lambda x:-max(map(sum,x[1].values()))):
    m=[sum(v.get(t,[]))/n[t] for t in T]
    for t,x in zip(T,m): tot[t]+=x
    if max(m)>.05: print(f"{a:45}"+" ".join(f"{x:7.3f}" for x in m))
print("sum".ljust(45)+" ".join(f"{tot[t]:7.3f}" for t in T))
