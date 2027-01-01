# waits until no other game or render runs, takes the FPS, and says whether it stayed free
import subprocess,time,threading,sys
def others():
    o=subprocess.run(["tasklist","/fo","csv","/nh"],capture_output=True,text=True,errors="replace").stdout.lower()
    return o.count('godot_v4.8-stable_win64.exe')
def util(): return int(subprocess.run(["nvidia-smi","-i","0","--query-gpu=utilization.gpu","--format=csv,noheader,nounits"],capture_output=True,text=True).stdout.split()[0])
t0=time.time(); good=0; tries=0
while time.time()-t0<2400 and tries<6:
    if others()==0 and util()<15:
        good+=1
        if good<3: time.sleep(1); continue
        tries+=1; seen=[]; stop=False
        def watch():
            while not stop: seen.append(others()); time.sleep(2)
        th=threading.Thread(target=watch); th.start()
        out=subprocess.run([sys.executable,r"TD_ROOT\work\prova.py","fps2","80","--","--time=3","--seconds=14"],capture_output=True,text=True,errors="replace").stdout
        stop=True; th.join(); print(f"try {tries}: others in {sum(1 for x in seen if x)} of {len(seen)} looks"); print(out,flush=True)
        if not any(seen): break
        good=0
    else: good=0; time.sleep(3)
print("done after",round(time.time()-t0),"s")
