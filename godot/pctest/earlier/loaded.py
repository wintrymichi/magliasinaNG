# notes once per copy of the game which hooks it has loaded
import subprocess,time,sys
seen=set(); last=time.time()
while time.time()-last<400:
    o=subprocess.run(["powershell","-NoProfile","-Command","Get-Process TicinoDrive -EA SilentlyContinue|?{$_.Path -like 'TD_ROOT\\*' -and ((Get-Date)-$_.StartTime).TotalSeconds -gt 14}|%{\"$($_.Id) \"+(($_.Modules|?{$_.ModuleName -match 'RTSS|graphics-hook|nvoglv|d3d12core|D3D12.dll|overlay'}|% ModuleName) -join ',')}"],capture_output=True,text=True).stdout
    for l in o.splitlines():
        last=time.time()
        if l.split()[0] not in seen: seen.add(l.split()[0]); print(time.strftime("%H:%M:%S"),l,flush=True)
    time.sleep(3)
