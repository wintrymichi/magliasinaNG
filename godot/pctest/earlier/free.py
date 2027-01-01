# waits until no game, no Godot and no Blender runs; after one has been seen, until it has been closed for a minute
import subprocess,re,time
n=0; need=1; t=time.time()
while time.time()-t<20000:
    o=subprocess.run(["tasklist"],capture_output=True,text=True,errors="replace").stdout
    if re.search(r"(?i)ticinodrive|beamng|godot_v",o): n=0; need=13
    else: n+=1
    if n>=need: print("free",time.ctime(),flush=True); raise SystemExit(0)
    time.sleep(5)
raise SystemExit(3)
