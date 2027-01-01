# Watches my own test copies: one older than 80 s gets its processor use, log growth and a dump noted. Ends when no run came for 60 s.
import ctypes,subprocess,time,os,json
from ctypes import wintypes as W
P=r"TD_ROOT\prova"; k=ctypes.WinDLL("kernel32",use_last_error=True); d=ctypes.WinDLL("dbghelp",use_last_error=True)
k.OpenProcess.restype=W.HANDLE; k.CreateFileW.restype=W.HANDLE
d.MiniDumpWriteDump.argtypes=[W.HANDLE,W.DWORD,W.HANDLE,W.DWORD,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p]
Q="Get-CimInstance Win32_Process -Filter \"Name='TicinoDrive.exe'\"|?{$_.ExecutablePath -like 'TD_ROOT\\prova\\*'}|%{\"$($_.ProcessId)|$([int]((Get-Date)-$_.CreationDate).TotalSeconds)|$(($_.KernelModeTime+$_.UserModeTime)/1e7)|$($_.CommandLine)\"}"
def ps(c): return subprocess.run(["powershell","-NoProfile","-Command",c],capture_output=True,text=True).stdout
def mine(): return [l.split("|",3) for l in ps(Q).splitlines() if l.count("|")>=3]
def dump(pid,name,kind):
    h=k.OpenProcess(0x1FFFFF,False,pid); f=k.CreateFileW(name,0x40000000,0,None,2,0x80,None)
    ok=d.MiniDumpWriteDump(h,pid,f,kind,None,None,None); k.CloseHandle(W.HANDLE(f)); k.CloseHandle(W.HANDLE(h)); return ok,os.path.getsize(name)
seen=set(); last=time.time()
while time.time()-last<60:
    for pid,age,cpu,cmd in mine():
        last=time.time()
        if int(age)>80 and pid not in seen:
            seen.add(pid); tag=cmd.split("--tag=")[1].split()[0]; log=f"{P}\\out\\o_{tag}.log"; a=os.path.getsize(log); t=time.time()
            print("STUCK?",tag,"age",age,flush=True); print(" stack dump",dump(int(pid),f"{P}\\dump\\{tag}_small.dmp",0x1041),flush=True)
            time.sleep(8); m=[x for x in mine() if x[0]==pid]
            if m: print(" cores used %.2f over %.0f s, log grew %d bytes"%((float(m[0][2])-float(cpu))/(time.time()-t),time.time()-t,os.path.getsize(log)-a),flush=True)
            print(" threads",ps(f"(Get-Process -Id {pid}).Threads|group ThreadState,WaitReason|%{{\"$($_.Count) $($_.Name);\"}}").replace("\n"," "),flush=True)
            print(" last lines",open(log,errors="replace").read()[-300:],flush=True)
    time.sleep(2)
