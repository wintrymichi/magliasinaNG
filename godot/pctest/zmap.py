import json,glob,os,collections
Z={};S=[]
for p in glob.glob("TD_ROOT/prova/z16/man/ti_*.manifest.json"):
    m=json.load(open(p)); z=os.path.basename(p).split(".")[0]
    for k in m["tiles"]: Z.setdefault(tuple(map(int,k.split("_"))),[]).append(z)
    S+=[(s["name"],z) for s in m.get("spawns",[])]
print(len(Z),"tiles, in two zones:",sum(len(v)>1 for v in Z.values()),"parts",end=" ")
print(list(m)[:20])
for p in sorted(glob.glob("TD_ROOT/prova/roads/*.json")):
    r=json.load(open(p)); o=[]
    for a in r:
        z=Z.get((int(a[0]),int(a[1])),["-"])[0]
        if not o or o[-1][0]!=z: o.append([z,0])
        o[-1][1]+=.5
    print(os.path.basename(p),len(r)/2,o[:8])
c=collections.Counter(z for n,z in S); print(len(c),"zones with spawns;",[z for z in {v[0] for v in Z.values()} if z not in c])
print([s for s in S if any(w in s[0].lower() for w in ("lugano","agno","magliaso","tresa","mendris","bellinz","locarno","biasca","airolo"))]); print([s for s in S if s[1]=="ti_m1_8"])
