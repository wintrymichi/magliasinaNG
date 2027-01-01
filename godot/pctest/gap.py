# waits for a gap: 10 s after another thread's run, a minute after michi's own game
import subprocess,time
need=2;n=0;t=time.time()
while time.time()-t<20000:
    o=subprocess.run(["powershell","-NoProfile","-Command","Get-Process | ? {$_.Name -match 'TicinoDrive|^godot|BeamNG'} | % {$_.Path}"],capture_output=True,text=True,errors="replace").stdout
    if o.strip():
        n=0; need=max(need if n else 0, 12 if "TicinoDrive_a" not in o else 8)
    else: n+=1
    if n>=need: print("gap",time.ctime(),flush=True); raise SystemExit(0)
    time.sleep(5)
raise SystemExit(3)
