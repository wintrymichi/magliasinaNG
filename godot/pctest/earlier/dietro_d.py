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
        if not k.CreateProcessW(None,ctypes.create_unicode_buffer(subprocess.list2cmdline(args)),None,None,True,(0x420 if os.environ.get("PRIO")=="normal" else 0x4400)|2,block,cwd,ctypes.byref(si),ctypes.byref(pi)): raise ctypes.WinError(ctypes.get_last_error())
        self.h=pi.p; self.pid=pi.pid; self.returncode=None
    def poll(self):
        if k.WaitForSingleObject(self.h,0)==0:
            c=W.DWORD(); k.GetExitCodeProcess(self.h,ctypes.byref(c)); self.returncode=c.value
        return self.returncode
    def kill(self): k.TerminateProcess(self.h,1)
    def wait(self): k.WaitForSingleObject(self.h,20000); return self.poll()

# My own copy runs as a debuggee of this script: where it breaks, module and offset are written down. Nothing is changed in it.
import struct
psapi=ctypes.WinDLL("psapi",use_last_error=True)
k.OpenThread.restype=W.HANDLE; k.GetThreadContext.argtypes=[W.HANDLE,ctypes.c_void_p]; k.CloseHandle.argtypes=[W.HANDLE]
k.ReadProcessMemory.argtypes=[W.HANDLE,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p]
psapi.EnumProcessModulesEx.argtypes=[W.HANDLE,ctypes.c_void_p,W.DWORD,ctypes.c_void_p,W.DWORD]
psapi.GetModuleBaseNameW.argtypes=[W.HANDLE,ctypes.c_void_p,W.LPWSTR,W.DWORD]
psapi.GetModuleInformation.argtypes=[W.HANDLE,ctypes.c_void_p,ctypes.c_void_p,W.DWORD]
def modules(h):
    a=(ctypes.c_void_p*1024)(); n=W.DWORD(); psapi.EnumProcessModulesEx(h,a,ctypes.sizeof(a),ctypes.byref(n),3); out=[]
    for m in a[:n.value//8]:
        b=ctypes.create_unicode_buffer(260); psapi.GetModuleBaseNameW(h,m,b,260)
        i=(ctypes.c_byte*24)(); psapi.GetModuleInformation(h,m,i,24); base,size=struct.unpack("<QI",bytes(i)[:12]); out.append((base,size,b.value))
    return out
def where(ms,a):
    for b,s,n in ms:
        if b<=a<b+s: return "%s+0x%x"%(n,a-b)
def crash(r,tid,code,addr,info):
    ms=modules(r.h); print("CRASH code %x at %s, thread %d, what %s"%(code,where(ms,addr) or hex(addr),tid,[hex(x) for x in info]),flush=True)
    t=k.OpenThread(0x1FFFFF,False,tid); raw=ctypes.create_string_buffer(1232+16); off=(-ctypes.addressof(raw))%16
    struct.pack_into("<I",raw,off+0x30,0x10000F); k.GetThreadContext(t,ctypes.addressof(raw)+off)
    names="rax rcx rdx rbx rsp rbp rsi rdi r8 r9 r10 r11 r12 r13 r14 r15 rip".split(); regs=struct.unpack_from("<17Q",raw,off+0x78)
    print("CRASH registers"," ".join("%s=%x"%x for x in zip(names,regs)),flush=True)
    buf=ctypes.create_string_buffer(0x3000); got=ctypes.c_size_t(); k.ReadProcessMemory(r.h,regs[4],buf,0x3000,ctypes.byref(got)); n=0
    for i in range(0,got.value,8):
        w=where(ms,struct.unpack_from("<Q",buf,i)[0])
        if w: print("CRASH stack +%x %s"%(i,w)); n+=1
        if n>90: break
    k.CloseHandle(t)
def pump(r):
    end=time.time()+.05; ev=ctypes.create_string_buffer(176)
    while time.time()<end:
        if not k.WaitForDebugEvent(ev,20): continue
        code,pid,tid=struct.unpack_from("<III",ev,0); go=0x10002
        if code==1:
            ex,fl,_,ad,n=struct.unpack_from("<IIQQI",ev,16); first=struct.unpack_from("<I",ev,16+152)[0]
            info=struct.unpack_from("<%dQ"%min(n,15),ev,16+32)
            if ex not in (0x80000003,0x4000001f): go=0x80010001
            if ex==0xc0000005: print("AV first chance" if first else "AV last chance",flush=True); crash(r,tid,ex,ad,info) if first and not getattr(r,"seen",0) else None; r.seen=1
        if code==3 or code==6:
            f=struct.unpack_from("<Q",ev,16)[0]
            if f: k.CloseHandle(f)
        k.ContinueDebugEvent(pid,tid,go)
env=dict(os.environ,_NO_DEBUG_HEAP="1",TEMP=r"TD_ROOT\tmp",TMP=r"TD_ROOT\tmp")
for a in sys.argv[1:]:
    d,tag,lim,o,usr=a.split("|")
    if games(0): print("a game is running, not started",games(0)); sys.exit(3)
    env["APPDATA"]=P+"\\"+usr+r"\Roaming"; env["LOCALAPPDATA"]=P+"\\"+usr+r"\Local"
    log=P+r"\out\o_%s.log"%tag; f=open(log,"wb"); c0=clip()
    r=start([P+"\\"+d+r"\TicinoDrive.exe","--","--mute=1","--rumble=0","--packages="+os.environ.get("PACK","TD_GAME/zones"),"--tag="+tag,*o.split()],P+"\\"+d,env,f)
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
        pump(r)
    if bad: r.kill(); r.wait()
    print("==",time.strftime("%H:%M:%S"),tag,"exit",hex(r.returncode&0xffffffff),round(time.time()-t),"s",bad or "never in front, mouse never held","| cursor hidden in",n,"looks",flush=True)
    for l in open(log,encoding="utf8",errors="replace"):
        if re.search("TOUR|^ok|FAIL|passed|ERROR|PROBE|SCRIPT|Parse|HANDS|Vulkan|D3D12",l): print(l.rstrip()[:420],flush=True)
    if bad: sys.exit(6 if bad=="a game was started" else 4)
