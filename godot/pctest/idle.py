import ctypes
class L(ctypes.Structure): _fields_=[("s",ctypes.c_uint),("t",ctypes.c_uint)]
l=L(8,0); ctypes.windll.user32.GetLastInputInfo(ctypes.byref(l)); print(((ctypes.windll.kernel32.GetTickCount()-l.t)&0xffffffff)//1000)
