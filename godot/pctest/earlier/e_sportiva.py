CAR="sportiva"
import sys,importlib,time
sys.dont_write_bytecode=True
D=r"TD_ROOT\repo\godot\cars"
if D not in sys.path: sys.path.insert(0,D)
CAR=globals().get("CAR","compatta")
for m in ("carlib","shape","bake","kit","materials","preview","export",CAR): sys.modules.pop(m,None)
import bpy
for l in list(bpy.data.libraries): bpy.data.libraries.remove(l)
import export; t=time.time()
export.one(CAR, blend=r"TD_ROOT\work"); export.table(); print(round(time.time()-t,1),"s")
result={}
