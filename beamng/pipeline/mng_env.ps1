# Paths for the PowerShell tools of the pipeline, the same ones config.py uses: each MAGLIASO_* variable comes from
# the environment first, then from beamng/pipeline/.env (template .env.example). Dot-source it after param():
#   . (Join-Path $PSScriptRoot "mng_env.ps1")
# It sets $MngRoot (MAGLIASO_ROOT, required: it stops with a clear error when it is missing), $MngUser
# (MAGLIASO_BEAMNG_USER, default %LOCALAPPDATA%\BeamNG\BeamNG.drive\current), $MngGame (MAGLIASO_BEAMNG_GAME,
# default the Steam library on C:), $MngSteam (MAGLIASO_STEAM_EXE, default Steam on C:) and $MngPython
# (MAGLIASO_PYTHON, default $MngRoot\venv\Scripts\python.exe).
$envFile = if ($env:MAGLIASO_ENV_FILE) { $env:MAGLIASO_ENV_FILE } else { Join-Path $PSScriptRoot ".env" }
if (Test-Path -LiteralPath $envFile -PathType Leaf) {
    $no = 0
    foreach ($line in Get-Content -LiteralPath $envFile -Encoding UTF8) {
        $no++
        $l = $line.Trim()
        if (-not $l -or $l.StartsWith("#")) { continue }
        if ($l.StartsWith("export ")) { $l = $l.Substring(7).TrimStart() }
        $i = $l.IndexOf("=")
        if ($i -lt 1) { throw "${envFile}:${no}: expected KEY=VALUE, found '$l'" }
        $key = $l.Substring(0, $i).Trim()
        $val = $l.Substring($i + 1).Trim()
        if ($val.Length -ge 2 -and $val[0] -eq $val[-1] -and "'`"".Contains([string]$val[0])) { $val = $val.Substring(1, $val.Length - 2) }
        if ($val.StartsWith("~")) { $val = $HOME + $val.Substring(1) }
        if ($val -and -not [Environment]::GetEnvironmentVariable($key)) { [Environment]::SetEnvironmentVariable($key, $val) }
    }
}
function Get-MngVar([string]$Name, [string]$Default) {
    $v = [Environment]::GetEnvironmentVariable($Name)
    if ($v) { return $v }
    if ($Default) { return $Default }
    throw "$Name is not set: set it in the environment or in $envFile (copy .env.example there)"
}
$MngRoot = Get-MngVar "MAGLIASO_ROOT" ""
$MngUser = Get-MngVar "MAGLIASO_BEAMNG_USER" $(if ($env:LOCALAPPDATA) { "$env:LOCALAPPDATA\BeamNG\BeamNG.drive\current" } else { "" })
$MngGame = Get-MngVar "MAGLIASO_BEAMNG_GAME" "C:\Program Files (x86)\Steam\steamapps\common\BeamNG.drive"
$MngSteam = Get-MngVar "MAGLIASO_STEAM_EXE" "C:\Program Files (x86)\Steam\steam.exe"
$MngPython = Get-MngVar "MAGLIASO_PYTHON" (Join-Path $MngRoot "venv\Scripts\python.exe")
