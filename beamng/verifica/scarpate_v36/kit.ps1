# In-game test of v3.6 with one ground (2026-12-24, michi: "provalo sul pc"). Run on the main Windows PC, one step at a
# time, with the game closed (every step stops if it runs: michi may be playing):
#   .\kit.ps1 prep                 save mods\db.json and the settings, install the test script and its plan, show the mods
#   .\kit.ps1 get -Sha <sha256>    the test zip from the draft release scarpate-test (gh) into $Work, checked
#   .\kit.ps1 use new | use old    what the game loads: the test zip (copied into mods, v3.5 off), or v3.5 as installed
#   .\kit.ps1 run <label> [-Flight] [-Bus] [-NoPhotos] [-NoDrive] [-Short]    one start of the game; it quits by itself
#   .\kit.ps1 results              pictures, numbers and logs -> $Results
#   .\kit.ps1 clean                everything as it was before prep, and v3.5 on in the mods with the map's two small mods
param([Parameter(Mandatory = $true)][string]$Step, [string]$What = "", [string]$Sha = "", [switch]$Flight, [switch]$Bus, [switch]$NoPhotos, [switch]$NoDrive, [switch]$Short,
      [string]$Game = "G:\SteamLibrary\steamapps\common\BeamNG.drive",
      [string]$User = "$env:LOCALAPPDATA\BeamNG\BeamNG.drive\current",
      [string]$Work = "D:\scarpate_test2",
      [string]$Results = "$env:USERPROFILE\Desktop\claude code\scarpate_v36_prova2",
      [string]$Zip = "magliaso_pura_v3.6_nightly.zip", [int]$TimeoutMin = 90)
# (the public nightly of today has the same name as the test zip and can be installed: in mods the test has a name of its own)
$InMods = "magliaso_pura_scarpate_test.zip"
$temp = Join-Path $User "temp\levels\magliaso_pura"       # what the game keeps of the level (shapes and textures it converted)
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$data = Join-Path $User "mngscarpate"
$ext = Join-Path $User "lua\ge\extensions\mngscarpate.lua"
$mods = Join-Path $User "mods"
$bak = Join-Path $Work "backup"

function Assert-GameClosed {
    if (Get-Process "BeamNG.drive.x64" -ErrorAction SilentlyContinue) { throw "BeamNG is running (michi may be playing): ask before closing it" }
}

function Show-Mods {
    $db = Get-Content (Join-Path $mods "db.json") -Raw | ConvertFrom-Json
    $db.mods.PSObject.Properties | Where-Object { $_.Name -like "*magliaso*" -or $_.Name -like "*ticino*" } |
        ForEach-Object { "{0}: active={1} {2}" -f $_.Name, $_.Value.active, $_.Value.fullpath }
}

# files of the level in the user folder win over every zip: none may lie at the place of a file of the zips in use (others, such
# as the trees the mod WorldBreakup writes there, do no harm and stay)
function Assert-NothingOver([string[]]$zips) {
    $loose = Get-ChildItem (Join-Path $User "levels") -Filter "magliaso*" -ErrorAction SilentlyContinue |
        Get-ChildItem -Recurse -File | ForEach-Object { $_.FullName.Substring($User.Length + 1).Replace("\", "/").ToLower() }
    if (-not $loose) { return }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    foreach ($z in $zips) {
        $a = [System.IO.Compression.ZipFile]::OpenRead($z)
        try { $names = New-Object System.Collections.Generic.HashSet[string]; foreach ($e in $a.Entries) { $null = $names.Add($e.FullName.ToLower()) } }
        finally { $a.Dispose() }
        $over = $loose | Where-Object { $names.Contains($_) }
        if ($over) { throw "files in the user folder that win over those of ${z}: " + ($over -join ", ") }
    }
    "{0} loose files of the level in the user folder, none over a file of {1}" -f @($loose).Count, (($zips | Split-Path -Leaf) -join ", ")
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

# the launcher's two small mods: one would send the numbers of the test, the other writes them in a diary
function Set-Helpers([bool]$on) { Set-Active "magliasina_perf*" $on; Set-Active "magliasina_diario*" $on }

Assert-GameClosed
switch ($Step) {
    "prep" {
        New-Item -ItemType Directory -Force $Work, $data, (Split-Path $ext) | Out-Null
        if (-not (Test-Path $bak)) {                      # (a second prep must not save the test's own state)
            $tmp = "$bak.tmp"                             # (whole or not at all)
            if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
            New-Item -ItemType Directory -Force $tmp | Out-Null
            Copy-Item (Join-Path $mods "db.json") (Join-Path $tmp "db.json")
            Copy-Item (Join-Path $User "settings") (Join-Path $tmp "settings") -Recurse
            Get-ChildItem $mods | Select-Object Name, Length, LastWriteTime | Out-File (Join-Path $tmp "mods.txt")
            if (Test-Path $temp) { Rename-Item $temp "magliaso_pura_before_test" }
            Rename-Item $tmp (Split-Path $bak -Leaf)
        }
        Copy-Item (Join-Path $here "mngscarpate.lua") $ext -Force
        Copy-Item (Join-Path $here "plan.json") (Join-Path $data "plan.json") -Force
        Show-Mods
        Select-String -Path (Join-Path $User "settings\settings.json") -Pattern "vibrat|rumble|AudioMasterVol|fpsLimit|GraphicOverall|resolution" |
            ForEach-Object { $_.Line.Trim() }
        Get-PSDrive C, D | Select-Object Name, @{n = "FreeGB"; e = { [math]::Round($_.Free / 1GB) } }
    }
    "get" {
        if ($Sha -notmatch "^[0-9a-f]{64}$") { throw "the sha256 of the zip is needed (-Sha), as the thread gave it" }
        $gh = Get-Gh
        & $gh release download scarpate-test --repo wintrymichi/magliasinaNG --pattern $Zip --pattern scarpate_reports.zip --dir $Work --clobber
        Expand-Archive (Join-Path $Work "scarpate_reports.zip") (Join-Path $Work "reports") -Force
        $have = (Get-FileHash (Join-Path $Work $Zip) -Algorithm SHA256).Hash.ToLower()
        if ($Sha -ne $have) { throw "another zip, or not whole: $have, expected $Sha" }
        "{0}: {1:N0} bytes, sha256 ok" -f $Zip, (Get-Item (Join-Path $Work $Zip)).Length
    }
    "use" {
        $t = Join-Path $mods $InMods; $key = [System.IO.Path]::GetFileNameWithoutExtension($InMods)
        # (what lies in $temp after prep comes from the test's other version: each one starts without)
        if (-not (Test-Path $bak)) { throw "prep first" }
        if (Test-Path $temp) { Remove-Item $temp -Recurse -Force }
        if ($What -eq "new") {
            Assert-NothingOver @((Join-Path $Work $Zip))
            Set-Active "magliaso_pura*" $false
            Set-Helpers $false
            Copy-Item (Join-Path $Work $Zip) $t -Force
            if ((Get-Content (Join-Path $mods "db.json") -Raw) -match [regex]::Escape($key)) { Set-Active $key $true }
            # (a zip the game does not know yet is on at its first start)
        } elseif ($What -eq "old") {
            Assert-NothingOver (Get-ChildItem $mods -Recurse -File -Filter "magliaso_pura_v3.5*.zip").FullName
            if (Test-Path $t) { Remove-Item $t -Force }
            Copy-Item (Join-Path $bak "db.json") (Join-Path $mods "db.json") -Force
            Set-Active "magliaso_pura*" $false             # (a nightly can be on: only one version of the level at a time)
            Set-Active "magliaso_pura_v3.5*" $true
            Set-Helpers $false
        } else { throw "use new or use old" }
        Show-Mods
    }
    "run" {
        if (-not $What) { throw "a label is needed" }
        $out = Join-Path $data "out\$What"
        if (Test-Path $out) { Remove-Item $out -Recurse -Force }
        New-Item -ItemType Directory -Force $out | Out-Null
        $run = @{ label = $What; photos = (-not $NoPhotos); ground = (-not ($NoPhotos -or $Short)); drive = (-not $NoDrive); flight = [bool]$Flight; bus = [bool]$Bus; short = [bool]$Short; quit = $true }
        [System.IO.File]::WriteAllText((Join-Path $data "run.json"), ($run | ConvertTo-Json), (New-Object System.Text.UTF8Encoding $false))
        $csv = Join-Path $out "mem.csv"
        "time,ws_gb,private_gb,vram_mb" | Set-Content $csv
        "before the game: VRAM $(Get-VramMB) MB"
        Start-Process -FilePath (Join-Path $Game "Bin64\BeamNG.drive.x64.exe") -WorkingDirectory $Game `
            -ArgumentList "-level magliaso_pura/main.level.json -onLevelLoad_ext mngscarpate"
        $t0 = Get-Date; $n = 0; $sh = New-Object -ComObject WScript.Shell
        while (((Get-Date) - $t0).TotalMinutes -lt $TimeoutMin) {
            Start-Sleep -Seconds 2; $n++
            $g = Get-Process "BeamNG.drive.x64" -ErrorAction SilentlyContinue | Sort-Object WorkingSet64 -Descending | Select-Object -First 1
            if ($g) {
                Add-Content $csv ([string]::Format([cultureinfo]::InvariantCulture, "{0},{1:F2},{2:F2},{3}", (Get-Date -Format "HH:mm:ss"), ($g.WorkingSet64 / 1GB), ($g.PrivateMemorySize64 / 1GB), (Get-VramMB)))
                # a window in the background is slowed down by Windows: in front while the flights measure
                if ($Flight -and $n % 10 -eq 0) { $null = $sh.AppActivate($g.Id) }
            } elseif (((Get-Date) - $t0).TotalSeconds -gt 120) { break }
            if ($n % 15 -eq 0 -and (Test-Path (Join-Path $out "log.txt"))) { Get-Content (Join-Path $out "log.txt") -Tail 1 }
        }
        Copy-Item (Join-Path $User "beamng.log") (Join-Path $out "beamng.log") -Force -ErrorAction SilentlyContinue
        if (Test-Path (Join-Path $out "done.txt")) { "$What : done" } else {
            # (a run that is cut short leaves the settings of the test: audio 0, 30 fps)
            Copy-Item (Join-Path $bak "settings\*") (Join-Path $User "settings") -Recurse -Force
            "$What : NOT finished, look at beamng.log; the settings are put back from the backup"
        }
        Select-String -Path (Join-Path $out "beamng.log") -Pattern "Level loaded in|loaded in " | Select-Object -Last 2 | ForEach-Object { $_.Line }
        (Select-String -Path (Join-Path $out "beamng.log") -Pattern "\|E\|").Count.ToString() + " error lines in beamng.log"
        if ($Bus) { "lines about the bus in beamng.log:"; Select-String -Path (Join-Path $out "beamng.log") -Pattern "mng_?pasta" | Select-Object -First 12 | ForEach-Object { $_.Line } }
        Import-Csv $csv | Measure-Object ws_gb, private_gb, vram_mb -Maximum | ForEach-Object { "most of {0}: {1}" -f $_.Property, $_.Maximum }
        Get-Content (Join-Path $out "log.txt") -Tail 40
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
        $before = Join-Path (Split-Path $temp) "magliaso_pura_before_test"
        if (Test-Path $before) { if (Test-Path $temp) { Remove-Item $temp -Recurse -Force }; Rename-Item $before (Split-Path $temp -Leaf) }
        Copy-Item (Join-Path $bak "db.json") (Join-Path $mods "db.json") -Force
        Copy-Item (Join-Path $bak "settings\*") (Join-Path $User "settings") -Recurse -Force
        Rename-Item $bak ("backup_used_" + (Get-Date -Format "yyyyMMdd_HHmmss"))     # (never an old one restored later)
        Set-Active "magliaso_pura*" $false                                          # michi's rule: the newest version stays on
        Set-Active "magliaso_pura_v3.5*" $true
        Set-Helpers $true
        Show-Mods
        "left on purpose: $Work (the test zip and the backup), $Results"
    }
    default { throw "unknown step $Step" }
}
