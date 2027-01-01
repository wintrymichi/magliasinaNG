# otto.py <job>...: job = folder|tag|limit s|options. Stops at once, for good, when somebody touches the mouse or keyboard.
import subprocess,sys,os,re,time,ctypes
P=r"TD_ROOT\prova"; STOP=P+r"\out\STOP"
class L(ctypes.Structure): _fields_=[("s",ctypes.c_uint),("t",ctypes.c_uint)]
def last():
    l=L(8,0); ctypes.windll.user32.GetLastInputInfo(ctypes.byref(l)); return l.t
t0=0
def idle(): return ((ctypes.windll.kernel32.GetTickCount()-last())&0xffffffff)/1000
def game(): return re.search(r"(?i)ticinodrive|beamng|godot_v|blender",subprocess.run(["tasklist"],capture_output=True,text=True,errors="replace").stdout)
def quiet(sec):
    global t0
    t=time.time()
    while idle()<sec or game():
        if time.time()-t>2700: print("PC IN USE for 45 minutes, given up",time.ctime(),flush=True); sys.exit(3)
        time.sleep(3)
    t0=last(); print("quiet, going on",time.strftime("%H:%M:%S"),flush=True)
class Touched(Exception): pass
def back(run):
    if last()==t0: return
    for p in run: p.kill()
    print("TOUCHED",time.strftime("%H:%M:%S"),flush=True); raise Touched()
def others(): return len(re.findall(r"(?i)ticinodrive|godot_v",subprocess.run(["tasklist"],capture_output=True,text=True,errors="replace").stdout))
from ctypes import wintypes as W
k=ctypes.WinDLL("kernel32",use_last_error=True); d_=ctypes.WinDLL("dbghelp",use_last_error=True)
k.OpenProcess.restype=W.HANDLE; k.CreateFileW.restype=W.HANDLE
d_.MiniDumpWriteDump.argtypes=[W.HANDLE,W.DWORD,W.HANDLE,W.DWORD,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p]
def dump(pid,name,kind):
    h=k.OpenProcess(0x1FFFFF,False,pid); f=k.CreateFileW(name,0x40000000,0,None,2,0x80,None)
    ok=d_.MiniDumpWriteDump(h,pid,f,kind,None,None,None); k.CloseHandle(W.HANDLE(f)); k.CloseHandle(W.HANDLE(h)); return ok,os.path.getsize(name)
def hung(pid):
    print(time.ctime(),'small dump',dump(pid,P+r'\dump\h_%d.dmp'%pid,0x1041),subprocess.run('nvidia-smi --query-gpu=utilization.gpu,memory.used,temperature.gpu,clocks.gr,power.draw --format=csv,noheader',capture_output=True,text=True).stdout,flush=True)
    c="$a=(Get-Process -Id %d);$x=$a.TotalProcessorTime.TotalSeconds;Start-Sleep 3;$a.Refresh();'cpu in 3 s: '+($a.TotalProcessorTime.TotalSeconds-$x)+' responding '+$a.Responding+' mem '+[int]($a.WorkingSet64/1MB);$a.Threads|group ThreadState,WaitReason|%%{\"$($_.Count) $($_.Name)\"}"%pid
    print("HUNG",subprocess.run(["powershell","-NoProfile","-Command",c],capture_output=True,text=True).stdout,flush=True)
env=dict(os.environ,APPDATA=P+r"\user\Roaming",LOCALAPPDATA=P+r"\user\Local",TEMP=r"TD_ROOT\tmp",TMP=r"TD_ROOT\tmp")
jobs=[a.split("|") for a in sys.argv[2:]]; many=int(sys.argv[1]); run=[]
todo=jobs[:]; done=set(); quiet(75)
while True:
  jobs=[j for j in todo if j[1] not in done]; run=[]
  if not jobs: break
  try:
    while others(): back([]); time.sleep(3)
    while jobs or run:
        while jobs and len(run)<many:
            j=jobs.pop(0); d,tag,lim,o=j[:4]; e=dict(env)
            if len(j)>4 and j[4]: e["APPDATA"]=P+"\\"+j[4]+r"\Roaming"; e["LOCALAPPDATA"]=P+"\\"+j[4]+r"\Local"; os.makedirs(e["APPDATA"],exist_ok=True); os.makedirs(e["LOCALAPPDATA"],exist_ok=True)
            pre=[]
            for x in j[5:]:
                if x.startswith("PRE="): pre=x[4:].split()
                elif x: e[x.split("=")[0]]=x.split("=")[1]
            log=f"{P}/out/o_{tag}.log"; f=open(log,"wb")
            run.append((subprocess.Popen([f"{P}\\{d}\\TicinoDrive.exe",*pre,"--","--mute=1","--rumble=0","--packages=TD_GAME/zones","--tag="+tag,*o.split()],cwd=f"{P}\\{d}",env=e,stdout=f,stderr=f),tag,int(lim),time.time(),log))
        back([r[0] for r in run])
        for r in run[:]:
            c=r[0].poll()
            if c is None and time.time()-r[3]>r[2]: hung(r[0].pid); r[0].kill(); r[0].wait(); c="timeout"
            if c is None and os.environ.get("QUIET") and time.time()-max(os.path.getmtime(r[4]),r[3])>int(os.environ["QUIET"]): hung(r[0].pid); r[0].kill(); r[0].wait(); c="timeout, quiet"
            if c is not None:
                run.remove(r); done.add(r[1]); print("==",time.strftime("%H:%M:%S"),r[1],"exit",c if isinstance(c,str) else hex(c&0xffffffff),round(time.time()-r[3]),"s",flush=True)
                for l in open(r[4],encoding="utf8",errors="replace"):
                    if re.search("PROBE|SCRIPT|Parse|crash",l) and "log 1 x WARN" not in l: print(l.rstrip()[:420],flush=True)
        time.sleep(.2)
  except Touched: time.sleep(2); quiet(180)
