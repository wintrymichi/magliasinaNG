import subprocess,sys,os,collections,time
P=r"TD_ROOT\prova"
env=dict(os.environ,APPDATA=P+r"\user\Roaming",LOCALAPPDATA=P+r"\user\Local",TEMP=r"TD_ROOT\tmp",TMP=r"TD_ROOT\tmp")
n=int(sys.argv[1]); W=[int(x) for x in sys.argv[2].split(',')]; extra=sys.argv[3:]; t=time.time(); res=collections.Counter(); jobs=[(w,k) for k in range(n) for w in W]; run=[]
while jobs or run:
    while jobs and len(run)<3:
        w,k=jobs.pop(0); f=open(f"{P}/out/leave{w}_{k}.log","wb")
        run.append((w,k,subprocess.Popen([P+r"\gioco1\TicinoDrive.exe",*extra,"--","--mute=1","--rumble=0","--packages=TD_GAME/zones","--plan=leave","--time=3",f"--when={w}"],cwd=P+r"\gioco1",env=env,stdout=f,stderr=f),time.time()))
    for r in run[:]:
        c=r[2].poll()
        if c is None and time.time()-r[3]>80: r[2].kill(); c=-99
        if c is not None: res[(r[0],hex(c&0xffffffff))]+=1; run.remove(r); print("when",r[0],"run",r[1],hex(c&0xffffffff),round(time.time()-r[3]),"s",flush=True)
    time.sleep(.3)
print(dict(res),round(time.time()-t),"s")
