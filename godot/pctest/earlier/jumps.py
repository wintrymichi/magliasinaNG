import subprocess,sys,os,time,glob
B=r"TD_ROOT"; P=B+r"\prova"; tag=sys.argv[1]; n=int(sys.argv[2])
env=dict(os.environ,APPDATA=P+r"\user\Roaming",LOCALAPPDATA=P+r"\user\Local",TEMP=B+r"\tmp",TMP=B+r"\tmp")
G=B+r"\tools\godot\Godot_v4.8-stable_win64.exe"; ps=[]
for i in range(n):
    f=open(f"{P}/out/jump_{tag}_{i}.log","wb")
    ps.append(subprocess.Popen([G,"--path",B+r"\repo\godot\game","res://tests/jump_test.tscn","--","--mute=1","--rumble=0","--packages=TD_GAME/zones","--time=3"]+sys.argv[3:],cwd=B,env=env,stdout=f,stderr=f))
end=time.time()+75
while time.time()<end and any(p.poll() is None for p in ps): time.sleep(.3)
for i,p in enumerate(ps):
    c=p.poll()
    if c is None: p.kill()
    L=[l for l in open(f"{P}/out/jump_{tag}_{i}.log",errors="replace") if l.startswith(("jump","all","   "))and "at:" not in l]
    print(tag,i,"FROZEN" if c is None else hex(c&0xffffffff),"|",sum(l.startswith("jump") for l in L),"jumps |",L[-1].strip()[:170])
