# Samples BeamNG's memory every 5 s while it runs: private bytes, working set (GB) and GPU memory used (MB, nvidia-smi).
# Usage: powershell -ExecutionPolicy Bypass -File mem_sampler.ps1 -Out C:\...\label_mem.csv   (stops when the game exits)
param([string]$Out)
"time,private_gb,ws_gb,gpu_mb" | Out-File -Encoding ascii $Out
$seen = $false
while ($true) {
  $p = Get-Process -Name "BeamNG.drive.x64" -ErrorAction SilentlyContinue | Sort-Object WorkingSet64 -Descending | Select-Object -First 1  # not a CEF child (r0)
  if (-not $p) { if ($seen) { break } ; Start-Sleep 5; continue }
  $seen = $true
  $gpu = -1
  try { $gpu = [int]((& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits) | Select-Object -First 1) } catch {}
  "{0},{1:N2},{2:N2},{3}" -f (Get-Date -Format HH:mm:ss), ($p.PrivateMemorySize64 / 1GB), ($p.WorkingSet64 / 1GB), $gpu |
    Out-File -Append -Encoding ascii $Out
  Start-Sleep 5
}
