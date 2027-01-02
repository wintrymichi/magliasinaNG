# many.py <n> <name>: starts one of the commands below n times, three at once, and counts how it ends
import subprocess,sys,os,collections,time,glob
B=r"TD_ROOT"; P=B+r"\prova"
env=dict(os.environ,APPDATA=P+r"\user\Roaming",LOCALAPPDATA=P+r"\user\Local",TEMP=B+r"\tmp",TMP=B+r"\tmp")
G=[g for g in glob.glob(B+r"\**\Godot_v4.8-stable_win64.exe",recursive=True)][0]
game=["--","--mute=1","--rumble=0","--packages=TD_GAME/zones","--time=3","--shot="+P+r"\out\s.png"]
C={"new":([P+r"\nudo\TicinoDrive.exe"],P+r"\nudo"),"old":([P+r"\gioco1\TicinoDrive.exe"],P+r"\gioco1"),"repo":([G,"--path",B+r"\repo\godot\game"],B)}
T=[]; n=int(sys.argv[1]); t=time.time(); res=collections.Counter(); 
for name in sys.argv[2].split(","):
    left=n; run=[]
    while left or run:
        while left and len(run)<2:
            left-=1; f=open(f"{P}/out/many_{name}_{left}.log","wb")
            run.append((left,subprocess.Popen(C[name][0]+sys.argv[3:]+game,cwd=C[name][1],env=env,stdout=f,stderr=f),time.time()))
        for r in run[:]:
            c=r[1].poll()
            if c is None and time.time()-r[2]>300: r[1].kill(); c=-99
            if c is not None: res[name+" "+hex(c&0xffffffff)]+=1; T.append(round(time.time()-r[2])); run.remove(r)
        time.sleep(.3)
    print(dict(res),sorted(T),round(time.time()-t),"s",flush=True)
