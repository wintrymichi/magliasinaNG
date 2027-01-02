import time,subprocess
f=r"TD_ROOT\prova\out\b_a2.txt"
while "FDf1 exit" not in open(f,errors="replace").read(): time.sleep(.5)
print("FDf1 ended",time.ctime())
print(subprocess.run(["powershell","-NoProfile","-Command","Get-CimInstance Win32_Process|?{$_.Name -eq 'python.exe' -and $_.CommandLine -match 'otto5.py.*FDi2'}|%{Stop-Process -Id $_.ProcessId -Force;\"runner $($_.ProcessId)\"}; Get-CimInstance Win32_Process -Filter \"Name='TicinoDrive.exe'\"|?{$_.CommandLine -match 'tag=FDi2'}|%{Stop-Process -Id $_.ProcessId -Force;\"copy $($_.ProcessId)\"}"],capture_output=True,text=True).stdout)
