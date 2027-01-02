# otto.py <job>...: job = folder|tag|limit s|options. Stops at once, for good, when somebody touches the mouse or keyboard.
import subprocess,sys,os,re,time,ctypes
P=r"TD_ROOT\prova"; STOP=P+r"\out\STOP"
class L(ctypes.Structure): _fields_=[("s",ctypes.c_uint),("t",ctypes.c_uint)]
def last():
    l=L(8,0); ctypes.windll.user32.GetLastInputInfo(ctypes.byref(l)); return l.t
t0=last(); idle=(ctypes.windll.kernel32.GetTickCount()-t0)&0xffffffff
if idle<900000 or os.path.exists(STOP): sys.exit("PC in use or stopped: idle %d s"%(idle/1000))
def back(run):
    if last()==t0: return
    for p in run: p.kill()
    open(STOP,"w").write(time.ctime()); print("SOMEBODY IS BACK, stopped",time.ctime(),flush=True); sys.exit(3)
def others(): return len(re.findall(r"(?i)ticinodrive|godot_v",subprocess.run(["tasklist"],capture_output=True,text=True,errors="replace").stdout))
def hung(pid):
    c="$a=(Get-Process -Id %d);$x=$a.TotalProcessorTime.TotalSeconds;Start-Sleep 3;$a.Refresh();'cpu in 3 s: '+($a.TotalProcessorTime.TotalSeconds-$x)+' responding '+$a.Responding+' mem '+[int]($a.WorkingSet64/1MB);$a.Threads|group ThreadState,WaitReason|%%{\"$($_.Count) $($_.Name)\"}"%pid
    print("HUNG",subprocess.run(["powershell","-NoProfile","-Command",c],capture_output=True,text=True).stdout,flush=True)
env=dict(os.environ,APPDATA=P+r"\user\Roaming",LOCALAPPDATA=P+r"\user\Local",TEMP=r"TD_ROOT\tmp",TMP=r"TD_ROOT\tmp")
jobs=[a.split("|") for a in sys.argv[2:]]; many=int(sys.argv[1]); run=[]
while others(): back([]); time.sleep(3)
while jobs or run:
    while jobs and len(run)<many:
        j=jobs.pop(0); d,tag,lim,o=j[:4]; e=dict(env)
        if len(j)>4 and j[4]: e["APPDATA"]=P+"\\"+j[4]+r"\Roaming"; e["LOCALAPPDATA"]=P+"\\"+j[4]+r"\Local"; os.makedirs(e["APPDATA"],exist_ok=True); os.makedirs(e["LOCALAPPDATA"],exist_ok=True)
        for x in j[5:]: e[x.split("=")[0]]=x.split("=")[1]
        log=f"{P}/out/o_{tag}.log"; f=open(log,"wb")
        run.append((subprocess.Popen([f"{P}\\{d}\\TicinoDrive.exe","--","--mute=1","--rumble=0","--packages=TD_GAME/zones","--tag="+tag,*o.split()],cwd=f"{P}\\{d}",env=e,stdout=f,stderr=f),tag,int(lim),time.time(),log))
    back([r[0] for r in run])
    for r in run[:]:
        c=r[0].poll()
        if c is None and time.time()-r[3]>r[2]: hung(r[0].pid); r[0].kill(); r[0].wait(); c="timeout"
        if c is not None:
            run.remove(r); print("==",r[1],"exit",c if isinstance(c,str) else hex(c&0xffffffff),round(time.time()-r[3]),"s",flush=True)
            for l in open(r[4],encoding="utf8",errors="replace"):
                if re.search("PROBE|SCRIPT|Parse|crash",l) and "log 1 x WARN" not in l: print(l.rstrip()[:420],flush=True)
    time.sleep(.2)
