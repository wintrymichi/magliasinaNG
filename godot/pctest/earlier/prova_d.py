import subprocess,sys,os,re
P=r"TD_ROOT\prova"
plan,sec=sys.argv[1],int(sys.argv[2]); i=sys.argv.index("--")
env=dict(os.environ,APPDATA=P+r"\user\Roaming",LOCALAPPDATA=P+r"\user\Local",TEMP=r"TD_ROOT\tmp",TMP=r"TD_ROOT\tmp")
with open(f"{P}/out/{plan}.log","wb") as f:
    p=subprocess.Popen([P+"/"+os.environ["DIR"]+r"\TicinoDrive.exe",*sys.argv[3:i],"--","--mute=1","--rumble=0","--packages=TD_GAME/zones","--plan="+plan,*sys.argv[i+1:]],cwd=P+"/"+os.environ["DIR"]+r"",env=env,stdout=f,stderr=f)
    try: c=p.wait(sec); print("exit",hex(c&0xffffffff))
    except subprocess.TimeoutExpired: p.kill(); print("timeout, stopped")
for l in open(f"{P}/out/{plan}.log",encoding="utf8",errors="replace"):
    if re.search("PROBE|SCRIPT|Parse|crash",l): print(l.rstrip()[:900])
