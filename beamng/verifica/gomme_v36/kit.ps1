# In-game test of the tyres (2026-12-24), made from scarpate_v36/kit.ps1. Run on the main Windows PC, one step at a
# time, with the game closed (every step stops if it runs: michi may be playing):
#   .\kit.ps1 prep                 save mods\db.json and the settings, install the test script and its plan, show the mods
#   .\kit.ps1 get                  checks the test zip of the slopes thread (D:\scarpate_test), which stays as it is
#   .\kit.ps1 use new              what the game loads: that zip (copied into mods, the others off) and ramps.zip in the user folder
#   .\kit.ps1 run <label>    one start of the game; it quits by itself (about 30 min)
#   .\kit.ps1 results              pictures, numbers and logs -> $Results
#   .\kit.ps1 clean                everything as it was before prep
param([Parameter(Mandatory = $true)][string]$Step, [string]$What = "",
      [string]$Game = "G:\SteamLibrary\steamapps\common\BeamNG.drive",
      [string]$User = "$env:LOCALAPPDATA\BeamNG\BeamNG.drive\current",
      [string]$Work = "D:\gomme_test",
      [string]$Results = "$env:USERPROFILE\Desktop\claude code\gomme_v36_prova",
      [string]$Zip = "D:\scarpate_test\magliaso_pura_v3.6_nightly.zip",
      [string]$ZipSha = "bedb6c6b6e4e15f728c261da700b324e223ece5497ac66a5214a572b49882bfe", [int]$TimeoutMin = 120,
      [ValidateSet("edges", "where", "steps", "again", "layers", "noburst")][string]$Test = "noburst",
      [switch]$LauncherIdle)   # the launcher is open and nobody uses it: it installs only when it opens or on a click
# (the public nightly of today has the same name as the test zip and can be installed: in mods the test has a name of its own)
$InMods = "gomme_test_magliaso.zip"                     # (the launcher deletes magliaso_pura_* zips it does not know)
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
# the three tests: with and without ramps (edges), where a tyre goes flat (where), which step it stands (steps, make_steps.py), the new ramps (again)
$lua, $planFile, $rampsZip = switch ($Test) {
    "edges" { "mnggomme.lua", "plan.json", "ramps.zip" }
    "where" { "mnggomme2.lua", "plan2.json", "ramps.zip" }
    "steps" { "mnggomme3.lua", "steps\plan.json", "steps\ramps.zip" }
    "layers" { "mnggomme3.lua", "layers\plan.json", "layers\ramps.zip" }  # one step built in several ways, make_layers.py
    "noburst" { "mnggomme4.lua", "noburst\plan.json", "" }   # tyres that do not burst (mod/lua/.../magliaso/gomme.lua); use installed
    "again" { "mnggomme2.lua", "again\plan.json", "again\ramps.zip" }      # the ramps of 12 degrees, make_plan4.py
}
$data = Join-Path $User "mnggomme"
$ext = Join-Path $User "lua\ge\extensions\mnggomme.lua"
$mods = Join-Path $User "mods"
$bak = Join-Path $Work "backup"
$over = Join-Path $User "levels\magliaso_pura"

function Assert-GameClosed {
    if (Get-Process "BeamNG.drive.x64" -ErrorAction SilentlyContinue) { throw "BeamNG is running (michi may be playing): ask before closing it" }
    # (the launcher installs updates when it opens and writes mods\db.json: 2026-12-24, in the middle of a prep)
    if (-not $LauncherIdle -and (Get-Process "MagliasinaNG" -ErrorAction SilentlyContinue)) { throw "the launcher is open (michi is about to play): wait" }
}

function Show-Mods {
    $db = Get-Content (Join-Path $mods "db.json") -Raw | ConvertFrom-Json
    $db.mods.PSObject.Properties | Where-Object { $_.Name -like "*magliaso*" -or $_.Name -like "*ticino*" } |
        ForEach-Object { "{0}: active={1} {2}" -f $_.Name, $_.Value.active, $_.Value.fullpath }
}

# only the word after "active" changes, the rest of the file stays as the game wrote it
function Set-Active([string]$like, [bool]$on) {
    $f = Join-Path $mods "db.json"
    $s = [System.IO.File]::ReadAllText($f)
    $names = ($s | ConvertFrom-Json).mods.PSObject.Properties.Name | Where-Object { $_ -like $like }
    foreach ($n in $names) {
        $rx = '("' + [regex]::Escape($n) + '"\s*:\s*\{[^{}]*?"active"\s*:\s*)(true|false)'
        if ($s -notmatch $rx) { throw "no 'active' found for $n in db.json" }
        $s = [regex]::Replace($s, $rx, ('${1}' + $(if ($on) { "true" } else { "false" })))
    }
    $null = $s | ConvertFrom-Json
    [System.IO.File]::WriteAllText($f, $s, (New-Object System.Text.UTF8Encoding $false))
}

function Get-Gh {
    $gh = (Get-Command gh.exe -ErrorAction SilentlyContinue).Source
    if (-not $gh) { $gh = Join-Path $env:LOCALAPPDATA "Programs\GitHubCLI\bin\gh.exe" }
    if (-not (Test-Path $gh)) { $gh = (Get-ChildItem (Join-Path $env:LOCALAPPDATA "Programs\GitHubCLI") -Recurse -Filter gh.exe | Select-Object -First 1).FullName }
    return $gh
}

function Get-VramMB {
    $smi = (Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue).Source
    if (-not $smi) { return -1 }
    return [int]((& $smi --query-gpu=memory.used --format=csv,noheader,nounits | Select-Object -First 1).Trim())
}

# the game's cache of the level is of another version: a copy in the backup, back with clean
$cache = Join-Path $User "temp\levels\magliaso_pura"
$cacheBak = Join-Path $bak "temp_magliaso_pura"
function Use-NewCache {
    if (Test-Path (Join-Path $Work "our_cache.txt")) { return }            # (a second use new must not save the test's own cache)
    if (-not (Test-Path $cacheBak) -and (Test-Path $cache)) {
        if (Test-Path "$cacheBak.tmp") { Remove-Item "$cacheBak.tmp" -Recurse -Force }
        Copy-Item $cache "$cacheBak.tmp" -Recurse; Rename-Item "$cacheBak.tmp" (Split-Path $cacheBak -Leaf)
    }
    if ((Test-Path $cacheBak) -and (Test-Path $cache)) { Remove-Item $cache -Recurse -Force }
    "the cache is the test's own from here on" | Set-Content (Join-Path $Work "our_cache.txt")
}
function Restore-Cache {
    if (-not (Test-Path (Join-Path $Work "our_cache.txt"))) { return }     # (use new was never run)
    if (Test-Path $cache) { Remove-Item $cache -Recurse -Force }           # (made by the test, also when there was none before)
    if (Test-Path $cacheBak) { Copy-Item $cacheBak $cache -Recurse }
    Remove-Item (Join-Path $Work "our_cache.txt")
}

Assert-GameClosed
switch ($Step) {
    "prep" {
        $over = Get-ChildItem (Join-Path $User "levels") -Filter "magliaso*" -ErrorAction SilentlyContinue
        if ($over) { "LOOK: files of the level in the user folder, they win over every zip: " + ($over.FullName -join ", ") }
        New-Item -ItemType Directory -Force $Work, $data, (Split-Path $ext) | Out-Null
        if (-not (Test-Path $bak)) {                      # (a second prep must not save the test's own state)
            $tmp = "$bak.tmp"                             # (whole or not at all)
            if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
            New-Item -ItemType Directory -Force $tmp | Out-Null
            Copy-Item (Join-Path $mods "db.json") (Join-Path $tmp "db.json")
            Copy-Item (Join-Path $User "settings") (Join-Path $tmp "settings") -Recurse
            Get-ChildItem $mods | Select-Object Name, Length, LastWriteTime | Out-File (Join-Path $tmp "mods.txt")
            Rename-Item $tmp (Split-Path $bak -Leaf)
        }
        Copy-Item (Join-Path $here $lua) $ext -Force
        Copy-Item (Join-Path $here $planFile) (Join-Path $data "plan.json") -Force
        Show-Mods
        Select-String -Path (Join-Path $User "settings\settings.json") -Pattern "vibrat|rumble|AudioMasterVol|fpsLimit|GraphicOverall|resolution" |
            ForEach-Object { $_.Line.Trim() }
        Get-PSDrive C, D | Select-Object Name, @{n = "FreeGB"; e = { [math]::Round($_.Free / 1GB) } }
    }
    "get" {                                               # the test zip of the slopes thread, read only
        $have = (Get-FileHash $Zip -Algorithm SHA256).Hash.ToLower()
        if ($have -ne $ZipSha) { throw "another zip than the one the ramps were made for: $have" }
        "{0}: {1:N0} bytes, sha256 ok" -f $Zip, (Get-Item $Zip).Length
    }
    "use" {
        $t = Join-Path $mods $InMods; $key = [System.IO.Path]::GetFileNameWithoutExtension($InMods)
        if ($What -in "new", "installed") {               # installed: the map that is on in mods, nothing copied
            if ($What -eq "new") { Set-Active "magliaso_pura*" $false }
            Set-Active "magliasina_perf*" $false          # (the launcher would send the numbers of the test)
            Set-Active "magliasina_diario*" $false
            # the ramps as loose files of the level: they win over the zip. The folder can already hold files of other mods:
            # only the files listed here are ours, and only they go away with clean
            $list = Join-Path $Work "our_files.txt"
            if ($rampsZip -and -not (Test-Path $list)) {
                Add-Type -AssemblyName System.IO.Compression.FileSystem
                $z = [System.IO.Compression.ZipFile]::OpenRead((Join-Path $here $rampsZip))
                try { $ours = @($z.Entries | Where-Object { $_.Name } | ForEach-Object { $_.FullName -replace "/", "\" }) } finally { $z.Dispose() }
                foreach ($n in $ours) { if (Test-Path -LiteralPath (Join-Path $User $n)) { throw "$n exists in the user folder and is not ours" } }
                $ours | Set-Content $list
            }
            if ($rampsZip) { Expand-Archive (Join-Path $here $rampsZip) $User -Force }
            else { Copy-Item (Join-Path $here "noburst\mod.zip") $t -Force }          # a mod of its own: its modScript must load it
            if ($What -eq "new") { Copy-Item $Zip $t -Force; Use-NewCache }
            # silent from the very start; clean puts the settings back
            $sf = Join-Path $User "settings\settings.json"; $s = [System.IO.File]::ReadAllText($sf)
            $s = [regex]::Replace($s, '("AudioMasterVol"\s*:\s*)[-0-9.eE]+', '${1}0'); $null = $s | ConvertFrom-Json
            [System.IO.File]::WriteAllText($sf, $s, (New-Object System.Text.UTF8Encoding $false))
            if ((Get-Content (Join-Path $mods "db.json") -Raw) -match [regex]::Escape($key)) { Set-Active $key $true }
            # (a zip the game does not know yet is on at its first start)
        } else { throw "use new or use installed" }
        Show-Mods
    }
    "run" {
        if (-not $What) { throw "a label is needed" }
        $out = Join-Path $data "out\$What"
        if (Test-Path $out) { Remove-Item $out -Recurse -Force }
        New-Item -ItemType Directory -Force $out | Out-Null
        $run = @{ label = $What; quit = $true }
        [System.IO.File]::WriteAllText((Join-Path $data "run.json"), ($run | ConvertTo-Json), (New-Object System.Text.UTF8Encoding $false))
        $csv = Join-Path $out "mem.csv"
        "time,ws_gb,private_gb,vram_mb" | Set-Content $csv
        "before the game: VRAM $(Get-VramMB) MB"
        Start-Process -FilePath (Join-Path $Game "Bin64\BeamNG.drive.x64.exe") -WorkingDirectory $Game `
            -ArgumentList "-level magliaso_pura/main.level.json -onLevelLoad_ext mnggomme"
        $t0 = Get-Date; $n = 0
        while (((Get-Date) - $t0).TotalMinutes -lt $TimeoutMin) {
            Start-Sleep -Seconds 2; $n++
            $g = Get-Process "BeamNG.drive.x64" -ErrorAction SilentlyContinue | Sort-Object WorkingSet64 -Descending | Select-Object -First 1
            if ($g) {
                Add-Content $csv ([string]::Format([cultureinfo]::InvariantCulture, "{0},{1:F2},{2:F2},{3}", (Get-Date -Format "HH:mm:ss"), ($g.WorkingSet64 / 1GB), ($g.PrivateMemorySize64 / 1GB), (Get-VramMB))) -ErrorAction SilentlyContinue
            } elseif (((Get-Date) - $t0).TotalSeconds -gt 120) { break }
            if ($n % 15 -eq 0 -and (Test-Path (Join-Path $out "log.txt"))) { Get-Content (Join-Path $out "log.txt") -Tail 1 -ErrorAction SilentlyContinue }
        }
        Copy-Item (Join-Path $User "beamng.log") (Join-Path $out "beamng.log") -Force -ErrorAction SilentlyContinue
        if (Test-Path (Join-Path $out "done.txt")) { "$What : done" } else { "$What : NOT finished, look at beamng.log" }
        Select-String -Path (Join-Path $out "beamng.log") -Pattern "Level loaded in|loaded in " | Select-Object -Last 2 | ForEach-Object { $_.Line }
        (Select-String -Path (Join-Path $out "beamng.log") -Pattern "\|E\|").Count.ToString() + " error lines in beamng.log"
        Get-Content (Join-Path $out "log.txt") -Tail 12
    }
    "results" {
        New-Item -ItemType Directory -Force $Results | Out-Null
        Copy-Item (Join-Path $data "out\*") $Results -Recurse -Force
        Copy-Item (Join-Path $Work "reports") $Results -Recurse -Force -ErrorAction SilentlyContinue
        Get-ChildItem $Results -Recurse -File | Measure-Object Length -Sum | ForEach-Object { "{0} files, {1:N0} MB in {2}" -f $_.Count, ($_.Sum / 1MB), $Results }
    }
    "clean" {
        if (-not (Test-Path (Join-Path $bak "db.json"))) { throw "no backup in ${bak}: nothing restored" }
        foreach ($f in $ext, (Join-Path $mods $InMods)) { if (Test-Path $f) { Remove-Item $f -Force } }
        if (Test-Path $data) { Remove-Item $data -Recurse -Force }
        $list = Join-Path $Work "our_files.txt"
        if (Test-Path $list) {
            foreach ($n in Get-Content $list) {
                $p = Join-Path $User $n
                if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force }
                $dir = Split-Path $p                      # then the folders left empty, never above the level's own
                while ($dir.Length -ge $over.Length -and (Test-Path -LiteralPath $dir) -and -not (Get-ChildItem -LiteralPath $dir -Force)) {
                    Remove-Item -LiteralPath $dir -Force; $dir = Split-Path $dir
                }
            }
            Remove-Item $list
        }
        Copy-Item (Join-Path $bak "db.json") (Join-Path $mods "db.json") -Force
        Copy-Item (Join-Path $bak "settings\*") (Join-Path $User "settings") -Recurse -Force
        Restore-Cache
        Rename-Item $bak ("backup_used_" + (Get-Date -Format "yyyyMMdd_HHmmss"))     # (never an old one restored later)
        Show-Mods
        "left on purpose: $Work (the test zip and the backup)"
    }
    default { throw "unknown step $Step" }
}
