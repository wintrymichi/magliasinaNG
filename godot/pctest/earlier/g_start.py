import subprocess,os
P=r"TD_ROOT\prova"; env=dict(os.environ,APPDATA=P+r"\user\Roaming",LOCALAPPDATA=P+r"\user\Local")
p=subprocess.run([r"TD_GAME\TicinoDrive.exe","--","--mute=1","--rumble=0","--shot="+P+r"\out\g.png"],cwd=r"TD_GAME",env=env,capture_output=True,timeout=300)
print(hex(p.returncode&0xffffffff)); print(p.stdout.decode(errors="replace")[:600])
