# ends when nobody has touched the PC for 15 minutes and no game runs
import ctypes,time,subprocess,re
class L(ctypes.Structure): _fields_=[("s",ctypes.c_uint),("t",ctypes.c_uint)]
while True:
    l=L(8,0); ctypes.windll.user32.GetLastInputInfo(ctypes.byref(l)); i=(ctypes.windll.kernel32.GetTickCount()-l.t)&0xffffffff
    if i>900000 and not re.search(r"(?i)ticinodrive|beamng|godot_v|blender",subprocess.run(["tasklist"],capture_output=True,text=True,errors="replace").stdout): break
    time.sleep(20)
print("free",time.ctime())
