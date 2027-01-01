# esci.py <n> [together]: the project itself, left with the menu's Esci, n times; counts how it ends
import subprocess,sys,os,collections,time,glob
B=r"TD_ROOT"; P=B+r"\prova"
env=dict(os.environ,APPDATA=P+r"\user\Roaming",LOCALAPPDATA=P+r"\user\Local",TEMP=B+r"\tmp",TMP=B+r"\tmp")
G=glob.glob(B+r"\tools\**\Godot_v4.8-stable_win64.exe",recursive=True)[0]
n=int(sys.argv[1]); at=int(sys.argv[2]) if len(sys.argv)>2 else 3; t=time.time(); res=collections.Counter(); run=[]
while n or run:
    while n and len(run)<at:
        n-=1; f=open(f"{P}/out/esci_{n}.log","wb")
        run.append((subprocess.Popen([G,"--path",B+r"\repo\godot\game","--","--mute=1","--rumble=0","--packages=TD_GAME/zones","--time=3",*sys.argv[3:]],cwd=B,env=env,stdout=f,stderr=f),time.time()))
    for r in run[:]:
        c=r[0].poll()
        if c is None and time.time()-r[1]>70: r[0].kill(); c=-99
        if c is not None: res[hex(c&0xffffffff)]+=1; run.remove(r)
    time.sleep(.3)
print(dict(res),round(time.time()-t),"s")
