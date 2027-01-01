# hops.py <n> <name=folder;args> ...: three at once, turn about; counts ends and how far each came
import subprocess,sys,os,collections,time,re
P=r"TD_ROOT\prova"
env=dict(os.environ,APPDATA=P+r"\user\Roaming",LOCALAPPDATA=P+r"\user\Local",TEMP=r"TD_ROOT\tmp",TMP=r"TD_ROOT\tmp")
C=[(a.split("=",1)[0],a.split("=",1)[1].split(";")) for a in sys.argv[2:]]
jobs=[(c,k) for k in range(int(sys.argv[1])) for c in C]; run=[]; res=collections.defaultdict(list); t=time.time()
while jobs or run:
    while jobs and len(run)<3:
        (name,v),k=jobs.pop(0); o=f"{P}/out/hop_{name}_{k}.log"; f=open(o,"wb")
        run.append((name,o,subprocess.Popen([P+"\\"+v[0]+r"\TicinoDrive.exe","--","--mute=1","--rumble=0","--packages=TD_GAME/zones","--plan=hop","--time=3"]+v[1:],cwd=P+"\\"+v[0],env=env,stdout=f,stderr=f),time.time()))
    for r in run[:]:
        c=r[2].poll()
        if c is None and time.time()-r[3]>130: r[2].kill(); c=-99
        if c is not None:
            s=open(r[1],errors="replace").read(); res[r[0]].append(f"{hex(c&0xffffffff)}@{len(re.findall('^hop',s,re.M))}{'+end' if '  end' in s else ''}"); run.remove(r)
    time.sleep(.3)
for k,v in res.items(): print(k,v)
print(round(time.time()-t),"s")
