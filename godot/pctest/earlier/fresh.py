# fresh.py <tag> <limit s> <game options...>: a first start with an empty user folder
import subprocess,sys,os,shutil
P=r"TD_ROOT\prova"; tag=sys.argv[1]; U=P+"\\fresh_"+tag
assert not os.path.exists(U), "exists"
os.makedirs(U+r"\Roaming"); os.makedirs(U+r"\Local")
env=dict(os.environ,APPDATA=U+r"\Roaming",LOCALAPPDATA=U+r"\Local",TEMP=r"TD_ROOT\tmp",TMP=r"TD_ROOT\tmp")
with open(f"{P}/out/f_{tag}.log","wb") as f:
    p=subprocess.Popen([P+r"\urti\TicinoDrive.exe","--","--mute=1","--rumble=0","--packages=TD_GAME/zones","--tag="+tag,*sys.argv[3:]],cwd=P+r"\urti",env=env,stdout=f,stderr=f)
    try: print(tag,"exit",hex(p.wait(int(sys.argv[2]))&0xffffffff))
    except subprocess.TimeoutExpired: p.kill(); print(tag,"stopped")
for l in open(f"{P}/out/f_{tag}.log",encoding="utf8",errors="replace"):
    if "PROBE" in l or "SCRIPT" in l or "Parse" in l: print(l.rstrip()[:420],flush=True)
