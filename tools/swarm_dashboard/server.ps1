# Swarm dashboard self-host (Windows PowerShell 5.1 or pwsh). No admin needed.
# Serves index.html and /api/state on every network card (LAN included), port 8787 by default.
# Reads swarm_status/state.json from the GitHub branch with gh (already logged in on this PC),
# at most once every 30 s, so it costs nearly nothing while a game test runs.
param(
  [int]$Port = 8787,
  [string]$Repo = 'wintrymichi/magliasinaNG',
  [string]$Branch = 'claude/project-thread-ujgm6c',
  [int]$RefreshSec = 30
)
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$gh = (Get-Command gh -ErrorAction SilentlyContinue).Source
if (-not $gh) {
  foreach ($c in @("$env:LOCALAPPDATA\Programs\GitHubCLI\gh.exe", "$env:LOCALAPPDATA\Programs\GitHubCLI\bin\gh.exe",
                   "$env:ProgramFiles\GitHub CLI\gh.exe")) { if (Test-Path $c) { $gh = $c; break } }
}
if (-not $gh) { Write-Host 'gh non trovato: installa GitHub CLI o metti gh.exe nel PATH'; exit 1 }

$utf8 = New-Object System.Text.UTF8Encoding($false)
$state = '{"error":"nessun dato ancora"}'
$lastFetch = [datetime]::MinValue

function Fetch-State {
  $url = "repos/$Repo/contents/swarm_status/state.json?ref=$([uri]::EscapeDataString($Branch))"
  $tmp = [IO.Path]::GetTempFileName()
  try {
    $p = Start-Process -FilePath $gh -ArgumentList @('api', '-H', '"Accept: application/vnd.github.raw"', $url) `
         -NoNewWindow -Wait -PassThru -RedirectStandardOutput $tmp -RedirectStandardError "$tmp.err"
    if ($p.ExitCode -eq 0) {
      $txt = [IO.File]::ReadAllText($tmp, $utf8)
      if ($txt.TrimStart().StartsWith('{')) { $script:state = $txt }
    } else { Write-Host ("gh errore: " + [IO.File]::ReadAllText("$tmp.err")) }
  } finally { Remove-Item $tmp, "$tmp.err" -ErrorAction SilentlyContinue }
}

function Send($stream, [int]$code, [string]$type, [byte[]]$body) {
  $reason = @{200 = 'OK'; 404 = 'Not Found'; 405 = 'Method Not Allowed'}[$code]
  $head = "HTTP/1.1 $code $reason`r`nContent-Type: $type`r`nContent-Length: $($body.Length)`r`nCache-Control: no-store`r`nConnection: close`r`n`r`n"
  $hb = [Text.Encoding]::ASCII.GetBytes($head)
  $stream.Write($hb, 0, $hb.Length); $stream.Write($body, 0, $body.Length); $stream.Flush()
}

$listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Any, $Port)
$listener.Start()
$ips = [System.Net.Dns]::GetHostAddresses([System.Net.Dns]::GetHostName()) | Where-Object { $_.AddressFamily -eq 'InterNetwork' }
Write-Host "Dashboard dello swarm: http://localhost:$Port"
foreach ($ip in $ips) { Write-Host "  dalla rete locale: http://$($ip.IPAddressToString):$Port" }
Write-Host 'Chiudi questa finestra per fermarla.'

while ($true) {
  if (((Get-Date) - $lastFetch).TotalSeconds -ge $RefreshSec) { $lastFetch = Get-Date; try { Fetch-State } catch { Write-Host $_ } }
  if (-not $listener.Pending()) { Start-Sleep -Milliseconds 200; continue }
  $client = $listener.AcceptTcpClient()
  try {
    $client.ReceiveTimeout = 3000
    $stream = $client.GetStream()
    $reader = New-Object IO.StreamReader($stream, [Text.Encoding]::ASCII, $false, 4096, $true)
    $line = $reader.ReadLine()
    while ($true) { $h = $reader.ReadLine(); if ($null -eq $h -or $h -eq '') { break } }
    $parts = "$line".Split(' ')
    $path = if ($parts.Length -ge 2) { $parts[1].Split('?')[0] } else { '/' }
    if ($parts[0] -ne 'GET') { Send $stream 405 'text/plain' ([Text.Encoding]::ASCII.GetBytes('GET only')) }
    elseif ($path -eq '/' -or $path -eq '/index.html') { Send $stream 200 'text/html; charset=utf-8' ([IO.File]::ReadAllBytes((Join-Path $here 'index.html'))) }
    elseif ($path -eq '/api/state') { Send $stream 200 'application/json; charset=utf-8' ($utf8.GetBytes($state)) }
    else { Send $stream 404 'text/plain' ([Text.Encoding]::ASCII.GetBytes('not found')) }
  } catch { } finally { $client.Close() }
}
