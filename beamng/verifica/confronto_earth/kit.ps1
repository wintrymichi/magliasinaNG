# MagliasinaNG vs BeamNG.Earth comparison kit (2026-12-22). Run on the main Windows PC, one step at a time:
#   .\kit.ps1 prep            check, back up mods/db.json, install mngcmp.lua + plan.json (game closed)
#   .\kit.ps1 ours            our map (magliaso_pura as installed): stills + video frames, the game quits by itself
#   .\kit.ps1 earth-install   download the BeamNG.Earth app (release $EarthVer) to D:\mngcmp_earth, preset its settings
#   .\kit.ps1 earth           BeamNG.Earth through its own app (it installs its mod and starts its server and the game)
#   .\kit.ps1 encode          frames -> one mp4 per shot (ffmpeg), stills + mp4 + logs -> $Results
#   .\kit.ps1 earth-remove    remove BeamNG.Earth: its mod, settings file, app data, D:\mngcmp_earth (cache included)
#   .\kit.ps1 clean           remove mngcmp.lua and <user>\mngcmp, put mods/db.json back
# -Only name1,name2 runs only those shots; -NoFrames takes the stills only (scouting).
param([Parameter(Mandatory = $true)][string]$Step, [string[]]$Only = @(), [switch]$NoFrames,
      [string]$Game = "G:\SteamLibrary\steamapps\common\BeamNG.drive",
      [string]$User = "$env:LOCALAPPDATA\BeamNG\BeamNG.drive\current",
      [string]$Results = "$env:USERPROFILE\Desktop\claude code\mngcmp_results",
      [string]$EarthVer = "1.11.6-beta", [int]$TimeoutMin = 150)
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$work = Join-Path $User "mngcmp"
$extDir = Join-Path $User "lua\ge\extensions"
$bak = "D:\mngcmp_backup"
$earthDir = "D:\mngcmp_earth"
$earthExe = Join-Path $earthDir "BeamNG.Earth-$EarthVer.exe"
$earthSettings = Join-Path $User "settings\beamngEarth.json"

function Assert-GameClosed {
    $p = Get-Process "BeamNG.drive.x64" -ErrorAction SilentlyContinue
    if ($p) { throw "BeamNG is running (michi may be playing): ask before closing it" }
}

function Write-Run([string]$map) {
    $run = @{ only = $Only; frames = (-not $NoFrames); quit = $true; startDelay = 20 }
    $run | ConvertTo-Json | Set-Content -Encoding UTF8 (Join-Path $work "run.json")
    $out = Join-Path $work "out\$map"
    if (Test-Path (Join-Path $out "done.txt")) { Remove-Item (Join-Path $out "done.txt") -Force }
    return $out
}

function Wait-Done([string]$out) {
    $t0 = Get-Date
    while (((Get-Date) - $t0).TotalMinutes -lt $TimeoutMin) {
        Start-Sleep -Seconds 15
        if (Test-Path (Join-Path $out "done.txt")) { break }
        $log = Join-Path $out "log.txt"
        if (Test-Path $log) { Get-Content $log -Tail 1 }
        if (-not (Get-Process "BeamNG.drive.x64" -ErrorAction SilentlyContinue) -and ((Get-Date) - $t0).TotalSeconds -gt 180) {
            Write-Host "the game is gone before done.txt"; break
        }
    }
    Start-Sleep -Seconds 10
    if (Test-Path (Join-Path $out "log.txt")) { Get-Content (Join-Path $out "log.txt") -Tail 15 }
}

switch ($Step) {
    "prep" {
        Assert-GameClosed
        New-Item -ItemType Directory -Force $bak, $work, $extDir | Out-Null
        Copy-Item (Join-Path $User "mods\db.json") (Join-Path $bak "db.json") -Force
        "earthSettingsExisted=$(Test-Path $earthSettings)" | Set-Content (Join-Path $bak "state.txt")
        Copy-Item (Join-Path $here "mngcmp.lua") (Join-Path $extDir "mngcmp.lua") -Force
        Copy-Item (Join-Path $here "plan.json") (Join-Path $work "plan.json") -Force
        $db = Get-Content (Join-Path $User "mods\db.json") -Raw | ConvertFrom-Json
        $db.mods.PSObject.Properties | Where-Object { $_.Name -like "*magliaso*" -or $_.Name -like "*earth*" } |
            ForEach-Object { "{0}: active={1} {2}" -f $_.Name, $_.Value.active, $_.Value.filename }
        Get-ChildItem (Join-Path $Game "integrity.json") -ErrorAction SilentlyContinue | Out-Null
        Select-String -Path (Join-Path $User "beamng.log") -Pattern "version" -ErrorAction SilentlyContinue | Select-Object -First 2
    }
    "ours" {
        Assert-GameClosed
        $out = Write-Run "malcantone"
        Start-Process -FilePath (Join-Path $Game "Bin64\BeamNG.drive.x64.exe") -WorkingDirectory $Game `
            -ArgumentList "-level magliaso_pura/main.level.json -onLevelLoad_ext mngcmp"
        Wait-Done $out
    }
    "earth-install" {
        New-Item -ItemType Directory -Force $earthDir | Out-Null
        if (-not (Test-Path $earthExe)) {
            & curl.exe -L --fail -o $earthExe "https://github.com/TecnaGamer/BeamNG.Earth/releases/download/v$EarthVer/BeamNG.Earth-$EarthVer.exe"
        }
        Get-Item $earthExe | Select-Object Name, Length
        # BeamNG.Earth configured well: its top preset (Extreme), the aerial photos (swisstopo's SWISSIMAGE in
        # Switzerland), no HUD or data credits on screen (the sources are credited in the post), sky and weather manual
        # (both maps get the same sun and a clear sky from mngcmp.lua)
        if (-not (Test-Path $earthSettings)) {
            $s = [ordered]@{ version = 5; quality = "extreme"; groundSource = "photos"; skyMode = "manual";
                             weatherMode = "manual"; statusBar = $false; creditsVisible = $false; hudVisible = $false }
            New-Item -ItemType Directory -Force (Split-Path $earthSettings) | Out-Null
            $s | ConvertTo-Json | Set-Content -Encoding UTF8 $earthSettings
        }
        Get-Content $earthSettings
    }
    "earth" {
        Assert-GameClosed
        $out = Write-Run "earth"
        # the season off = the summer look (our map is summer); the cache on D: so it is easy to remove
        $env:BNGE_GAME_ARGS = "-level beamng_earth/main.level.json -onLevelLoad_ext mngcmp"
        Start-Process -FilePath $earthExe -WorkingDirectory $earthDir -ArgumentList `
            "--launch direct --no-update-check --cache-dir `"$earthDir\cache`" -- --season off"
        Wait-Done $out
        Start-Sleep -Seconds 20
        Get-Process | Where-Object { $_.Path -like "$earthDir*" } | ForEach-Object { "Earth app still running: $($_.Id)" }
    }
    "encode" {
        New-Item -ItemType Directory -Force $Results | Out-Null
        $ff = (Get-Command ffmpeg.exe -ErrorAction SilentlyContinue).Source
        foreach ($map in "malcantone", "earth") {
            $root = Join-Path $work "out\$map"
            if (-not (Test-Path $root)) { continue }
            $dst = Join-Path $Results $map
            New-Item -ItemType Directory -Force $dst | Out-Null
            Copy-Item (Join-Path $root "log.txt") (Join-Path $dst "log.txt") -Force
            foreach ($d in Get-ChildItem $root -Directory) {
                if (Test-Path (Join-Path $d.FullName "still.png")) {
                    Copy-Item (Join-Path $d.FullName "still.png") (Join-Path $dst "$($d.Name).png") -Force
                }
                if ($ff -and (Test-Path (Join-Path $d.FullName "f0000.jpg"))) {
                    & $ff -y -loglevel error -framerate 30 -i (Join-Path $d.FullName "f%04d.jpg") -vf "scale=1920:-2" `
                        -c:v libx264 -crf 16 -preset slow -pix_fmt yuv420p (Join-Path $dst "$($d.Name).mp4")
                }
            }
        }
        if (-not $ff) { Write-Host "no ffmpeg: frames left in $work\out (zip them per shot)" }
        Get-ChildItem $Results -Recurse | Select-Object FullName, Length
    }
    "earth-remove" {
        Assert-GameClosed
        Get-Process | Where-Object { $_.Path -like "$earthDir*" } | Stop-Process -Force -ErrorAction SilentlyContinue
        $mod = Join-Path $User "mods\unpacked\beamng_earth"
        if (Test-Path $mod) { Remove-Item $mod -Recurse -Force }
        $existed = (Get-Content (Join-Path $bak "state.txt") -ErrorAction SilentlyContinue) -match "True"
        if (-not $existed -and (Test-Path $earthSettings)) { Remove-Item $earthSettings -Force }
        $appData = Join-Path $env:LOCALAPPDATA "beamng-earth"
        if (Test-Path $appData) { Remove-Item $appData -Recurse -Force }
        if (Test-Path $earthDir) { Remove-Item $earthDir -Recurse -Force }
        Get-ChildItem (Join-Path $User "mods") -Recurse -Filter "*earth*" -ErrorAction SilentlyContinue | Select-Object FullName
    }
    "clean" {
        Assert-GameClosed
        $f = Join-Path $extDir "mngcmp.lua"
        if (Test-Path $f) { Remove-Item $f -Force }
        if (Test-Path $work) { Remove-Item $work -Recurse -Force }
        if (Test-Path (Join-Path $bak "db.json")) { Copy-Item (Join-Path $bak "db.json") (Join-Path $User "mods\db.json") -Force }
        if (Test-Path $bak) { Remove-Item $bak -Recurse -Force }
        "clean: done"
    }
    default { throw "unknown step $Step" }
}
