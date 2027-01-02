# dietro.py <folder|tag|limit s|options|user folder>...: one after the other, hidden beyond the screen's edge, never in front.
# Watches the foreground window, the mouse's cage and the cursor; ends its own copy at once if it takes any of them, or if a game is started.
import subprocess,sys,os,re,time,ctypes
from ctypes import wintypes as W
ctypes.windll.shcore.SetProcessDpiAwareness(2)
P=r"TD_ROOT\prova"; u=ctypes.windll.user32
class CI(ctypes.Structure): _fields_=[("cb",W.DWORD),("flags",W.DWORD),("h",W.HANDLE),("p",W.POINT)]
def front():
    p=W.DWORD(); u.GetWindowThreadProcessId(u.GetForegroundWindow(),ctypes.byref(p)); return p.value
def clip(): r=W.RECT(); u.GetClipCursor(ctypes.byref(r)); return (r.left,r.top,r.right,r.bottom)
def cursor(): c=CI(ctypes.sizeof(CI)); u.GetCursorInfo(ctypes.byref(c)); return c.flags
def wins(pid):
    out=[]
    F=ctypes.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def f(h,_):
        p=W.DWORD(); u.GetWindowThreadProcessId(h,ctypes.byref(p))
        if p.value==pid and u.IsWindowVisible(h):
            r=W.RECT(); u.GetWindowRect(h,ctypes.byref(r)); out.append((h,(r.left,r.top,r.right,r.bottom),hex(u.GetWindowLongW(h,-20)&0xffffffff)))
        return True
    u.EnumWindows(F(f),0); return out
def games(mine):
    o=subprocess.run(["tasklist","/fo","csv","/nh"],capture_output=True,text=True,errors="replace").stdout
    return [l for l in o.splitlines() if re.search(r"(?i)^\"(ticinodrive|beamng)",l) and '"%d"'%mine not in l]
# A desktop of its own (CreateDesktop): what runs there is never seen, and gets no mouse, no keyboard and no focus.
import msvcrt
u.CreateDesktopW.restype=W.HANDLE; u.CreateDesktopW.argtypes=[W.LPCWSTR,W.LPCWSTR,ctypes.c_void_p,W.DWORD,W.DWORD,ctypes.c_void_p]
DESK=u.CreateDesktopW("prova",None,None,0,0x10000000,None)
if not DESK: print("no second desktop"); sys.exit(5)
k=ctypes.WinDLL("kernel32",use_last_error=True)
class SI(ctypes.Structure): _fields_=[("cb",W.DWORD),("r1",W.LPWSTR),("desk",W.LPWSTR),("title",W.LPWSTR)]+[(n,W.DWORD) for n in ("x","y","xs","ys","xc","yc","fill","flags")]+[("show",W.WORD),("cr2",W.WORD),("r2",ctypes.c_void_p),("i",W.HANDLE),("o",W.HANDLE),("e",W.HANDLE)]
class PI(ctypes.Structure): _fields_=[("p",W.HANDLE),("t",W.HANDLE),("pid",W.DWORD),("tid",W.DWORD)]
k.CreateProcessW.argtypes=[W.LPCWSTR,W.LPWSTR,ctypes.c_void_p,ctypes.c_void_p,W.BOOL,W.DWORD,ctypes.c_void_p,W.LPCWSTR,ctypes.c_void_p,ctypes.c_void_p]
k.TerminateProcess.argtypes=[W.HANDLE,W.UINT]; k.WaitForSingleObject.argtypes=[W.HANDLE,W.DWORD]; k.GetExitCodeProcess.argtypes=[W.HANDLE,ctypes.c_void_p]
class start:
    def __init__(self,args,cwd,env,f):
        h=msvcrt.get_osfhandle(f.fileno()); os.set_handle_inheritable(h,True)
        si=SI(cb=ctypes.sizeof(SI),desk="winsta0\\prova",flags=0x100,o=h,e=h); pi=PI()
        block=ctypes.create_unicode_buffer("\0".join("%s=%s"%x for x in env.items())+"\0\0")
        if not k.CreateProcessW(None,ctypes.create_unicode_buffer(subprocess.list2cmdline(args)),None,None,True,0x420 if os.environ.get("PRIO")=="normal" else 0x4400,block,cwd,ctypes.byref(si),ctypes.byref(pi)): raise ctypes.WinError(ctypes.get_last_error())
        self.h=pi.p; self.pid=pi.pid; self.returncode=None
    def poll(self):
        if k.WaitForSingleObject(self.h,0)==0:
            c=W.DWORD(); k.GetExitCodeProcess(self.h,ctypes.byref(c)); self.returncode=c.value
        return self.returncode
    def kill(self): k.TerminateProcess(self.h,1)
    def wait(self): k.WaitForSingleObject(self.h,20000); return self.poll()
env=dict(os.environ,TEMP=r"TD_ROOT\tmp",TMP=r"TD_ROOT\tmp")
for a in sys.argv[1:]:
    d,tag,lim,o,usr=a.split("|")
    if games(0): print("a game is running, not started",games(0)); sys.exit(3)
    env["APPDATA"]=P+"\\"+usr+r"\Roaming"; env["LOCALAPPDATA"]=P+"\\"+usr+r"\Local"
    log=P+r"\out\o_%s.log"%tag; f=open(log,"wb"); c0=clip()
    r=start([(d if ":" in d else P+"\\"+d)+r"\TicinoDrive.exe",*os.environ.get("ENG","").split(),"--","--mute=1","--rumble=0","--packages="+os.environ.get("PACK","TD_GAME/zones"),"--tag="+tag,*o.split()],(d if ":" in d else P+"\\"+d),env,f)
    t=time.time(); chk=t; on=0; seen=None; bad=""; n=0
    while r.poll() is None and not bad:
        if front()==r.pid: bad="it came to the front"
        if clip()!=c0: bad="mouse cage %s"%(clip(),)
        if cursor()==0: n+=1
        w=wins(r.pid)
        if w!=seen: print("%.1f s windows"%(time.time()-t),w,flush=True); seen=w
        if w: bad="a window on michi's desktop %s"%w
        if time.time()-t>int(lim): bad="time limit"
        if time.time()-chk>1:
            chk=time.time()
            if games(r.pid): bad="a game was started"
        time.sleep(.05)
    if bad: r.kill(); r.wait()
    print("==",time.strftime("%H:%M:%S"),tag,"exit",hex(r.returncode&0xffffffff),round(time.time()-t),"s",bad or "never in front, mouse never held","| cursor hidden in",n,"looks",flush=True)
    for l in open(log,encoding="utf8",errors="replace"):
        if re.search("TOUR|^ok|FAIL|passed|ERROR|PROBE|SCRIPT|Parse|HANDS|Vulkan|D3D12",l): print(l.rstrip()[:420],flush=True)
    if bad: sys.exit(6 if bad=="a game was started" else 4)
