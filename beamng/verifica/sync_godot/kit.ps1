# The edits made in Godot, tried in BeamNG on the main Windows PC (README.md beside this file). One step at a time, with
# the game closed:
#   .\kit.ps1 prep          looks at what is installed, saves mods\db.json and the settings, installs the test script
#   .\kit.ps1 mods          the Ticino mods on, the launcher's two small mods off (only with michi's yes; clean puts it back)
#   .\kit.ps1 use before    the map as installed
#   .\kit.ps1 use after     puts the 5 changed files into <user>\levels\ticino, made from the installed zip and patch.json
#   .\kit.ps1 run <label>   one start of the game; it quits by itself (about 4 minutes)
#   .\kit.ps1 clean         takes every test file away and puts db.json and the settings back
param([Parameter(Mandatory = $true)][string]$Step, [string]$What = "",
      [string]$Game = "G:\SteamLibrary\steamapps\common\BeamNG.drive",
      [string]$User = "$env:LOCALAPPDATA\BeamNG\BeamNG.drive\current",
      [string]$Work = "$env:USERPROFILE\Desktop\claude code\sync_godot", [int]$TimeoutMin = 20)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression.FileSystem
$here = $PSScriptRoot
$data = Join-Path $User "mngsync"
$ext = Join-Path $User "lua\ge\extensions\mngsync.lua"
$mods = Join-Path $User "mods"
$bak = Join-Path $Work "backup"
$list = Join-Path $Work "installed_files.txt"     # what `use after` wrote: only these are removed again
$utf8 = New-Object System.Text.UTF8Encoding $false

function Assert-GameClosed {
    if (Get-Process "BeamNG.drive.x64" -ErrorAction SilentlyContinue) { throw "BeamNG is running (michi may be playing): ask before going on" }
}

function Get-Sha([byte[]]$bytes) {
    $s = [System.Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($s.ComputeHash($bytes)) -replace "-", "").ToLower() } finally { $s.Dispose() }
}

function Get-ZonePath {
    # (-Recurse does not go into a junction, and mods\ticino_zones is one when the zones lie on another disk)
    $dirs = @($mods) + @(Get-ChildItem $mods -Directory | ForEach-Object { $_.FullName })
    $z = @($dirs | ForEach-Object { Get-ChildItem (Join-Path $_ "ticino_ti_0_0_1.zip") -File -ErrorAction SilentlyContinue })
    if ($z.Count -ne 1) { throw "ticino_ti_0_0_1.zip found $($z.Count) times under mods: the test needs it there exactly once (is Ticino installed, in packs mode?)" }
    return $z[0].FullName
}

function Show-Mods {
    $db = Get-Content (Join-Path $mods "db.json") -Raw | ConvertFrom-Json
    $t = @($db.mods.PSObject.Properties | Where-Object { $_.Name -like "*ticino*" })
    "{0} Ticino mods in db.json, {1} on" -f $t.Count, @($t | Where-Object { $_.Value.active }).Count
    $t | Where-Object { -not $_.Value.active } | ForEach-Object { "  off: " + $_.Name }
}

# only the word after "active" changes, the rest of the file stays as the game wrote it
function Set-Active([string]$like, [bool]$on) {
    $f = Join-Path $mods "db.json"
    $s = [System.IO.File]::ReadAllText($f)
    foreach ($n in @(($s | ConvertFrom-Json).mods.PSObject.Properties.Name | Where-Object { $_ -like $like })) {
        $rx = '("' + [regex]::Escape($n) + '"\s*:\s*\{[^{}]*?"active"\s*:\s*)(true|false)'
        if ($s -notmatch $rx) { throw "no 'active' found for $n in db.json: nothing written" }
        $s = [regex]::Replace($s, $rx, ('${1}' + $(if ($on) { "true" } else { "false" })))
    }
    $null = $s | ConvertFrom-Json
    [System.IO.File]::WriteAllText($f, $s, $utf8)
}

# the changed files, made in memory from the installed ones; every one is checked before the first is written
function Get-NewFiles {
    $patch = [System.IO.File]::ReadAllText((Join-Path $here "patch.json")) | ConvertFrom-Json
    $zip = [System.IO.Compression.ZipFile]::OpenRead((Get-ZonePath))
    try {
        foreach ($f in $patch.files) {
            $old = New-Object byte[] 0
            if ($f.before) {
                $e = $zip.GetEntry($f.path)
                if (-not $e) { throw "$($f.path) is not in the installed zone" }
                $m = New-Object System.IO.MemoryStream; $s = $e.Open()
                try { $s.CopyTo($m) } finally { $s.Dispose() }
                $old = $m.ToArray()
                $have = Get-Sha $old
                if ($have -ne $f.before) { throw "$($f.path) of the installed zone is another version: $have, expected $($f.before)" }
            }
            $o = New-Object System.IO.MemoryStream; $at = 0
            foreach ($p in $f.splices) {
                $o.Write($old, $at, $p.o - $at)
                $b = [Convert]::FromBase64String($p.b)
                $o.Write($b, 0, $b.Length)
                $at = $p.o + $p.n
            }
            $o.Write($old, $at, $old.Length - $at)
            $new = $o.ToArray(); $have = Get-Sha $new
            if ($have -ne $f.after) { throw "$($f.path) came out wrong: $have, expected $($f.after)" }
            [pscustomobject]@{ Path = (Join-Path $User ($f.path -replace "/", "\")); Bytes = $new }
        }
    } finally { $zip.Dispose() }
}

function Remove-NewFiles {
    if (-not (Test-Path -LiteralPath $list)) { return }
    foreach ($p in [System.IO.File]::ReadAllLines($list)) {
        if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force }
        $d = Split-Path $p                                # the folders the test made, only when nothing is left in them
        while ($d.Length -gt (Join-Path $User "levels").Length -and (Test-Path -LiteralPath $d) -and -not (Get-ChildItem -LiteralPath $d -Force)) {
            Remove-Item -LiteralPath $d -Force; $d = Split-Path $d
        }
    }
    Remove-Item -LiteralPath $list -Force
}

Assert-GameClosed
switch ($Step) {
    "prep" {
        "zone: $(Get-ZonePath)"
        Show-Mods
        $n = @(Get-NewFiles).Count
        "$n files can be made from the installed zone, sha256 right"
        $loose = Join-Path $User "levels\ticino"
        if (Test-Path $loose) { "ATTENTION: $loose exists already:"; Get-ChildItem $loose -Recurse -File | Select-Object -First 20 | ForEach-Object { "  " + $_.FullName } }
        Get-Process | Where-Object { $_.Name -match "MagliasinaNG|ticino_" } | ForEach-Object { "running: $($_.Name) ($($_.Id))" }
        New-Item -ItemType Directory -Force $Work, $data, (Split-Path $ext) | Out-Null
        if (-not (Test-Path $bak)) {                      # (a second prep must not save the test's own state)
            $tmp = "$bak.tmp"
            if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
            New-Item -ItemType Directory -Force $tmp | Out-Null
            Copy-Item (Join-Path $mods "db.json") (Join-Path $tmp "db.json")
            Copy-Item (Join-Path $User "settings") (Join-Path $tmp "settings") -Recurse
            Rename-Item $tmp (Split-Path $bak -Leaf)
        }
        Copy-Item (Join-Path $here "mngsync.lua") $ext -Force
        Copy-Item (Join-Path $here "plan.json") (Join-Path $data "plan.json") -Force
        "backup in $bak"
    }
    "mods" {
        if (-not (Test-Path $bak)) { throw "prep first" }
        Set-Active "ticino_*" $true
        Set-Active "magliasina_perf*" $false
        Set-Active "magliasina_diario*" $false
        Show-Mods
    }
    "use" {
        if (-not (Test-Path $bak)) { throw "prep first" }
        Remove-NewFiles
        if ($What -eq "after") {
            $new = @(Get-NewFiles)
            foreach ($f in $new) { if (Test-Path -LiteralPath $f.Path) { throw "$($f.Path) is there already and is not of this test: nothing written" } }
            [System.IO.File]::WriteAllLines($list, [string[]]($new | ForEach-Object { $_.Path }), $utf8)
            foreach ($f in $new) {
                New-Item -ItemType Directory -Force (Split-Path $f.Path) | Out-Null
                [System.IO.File]::WriteAllBytes($f.Path, $f.Bytes)
                "written: $($f.Path) ($($f.Bytes.Length) bytes)"
            }
        } elseif ($What -eq "before") { "the map as installed" } else { throw "use before or use after" }
    }
    "run" {
        if (-not $What) { throw "a label is needed" }
        if (-not (Test-Path $bak)) { throw "prep first" }
        $out = Join-Path $data "out\$What"
        if (Test-Path $out) { Remove-Item $out -Recurse -Force }
        New-Item -ItemType Directory -Force $out | Out-Null
        [System.IO.File]::WriteAllText((Join-Path $data "run.json"), (@{ label = $What } | ConvertTo-Json), $utf8)
        # the sound is off from the first second, not only once the level is loaded
        $sf = Join-Path $User "settings\settings.json"
        if (Test-Path $sf) {
            $s = [System.IO.File]::ReadAllText($sf)
            [System.IO.File]::WriteAllText($sf, [regex]::Replace($s, '("AudioMasterVol"\s*:\s*)[0-9.eE+-]+', '${1}0'), $utf8)
        }
        $p = Start-Process -FilePath (Join-Path $Game "Bin64\BeamNG.drive.x64.exe") -WorkingDirectory $Game -PassThru `
            -ArgumentList "-level ticino/main.level.json -onLevelLoad_ext mngsync"
        "started, pid $($p.Id)"
        $t0 = Get-Date; $seen = ""
        while (((Get-Date) - $t0).TotalMinutes -lt $TimeoutMin) {
            Start-Sleep -Seconds 3
            $l = Join-Path $out "log.txt"
            if (Test-Path $l) { $x = Get-Content $l -Tail 1 -ErrorAction SilentlyContinue; if ($x -ne $seen) { $x; $seen = $x } }
            if (-not (Get-Process "BeamNG.drive.x64" -ErrorAction SilentlyContinue) -and ((Get-Date) - $t0).TotalSeconds -gt 90) { break }
        }
        Copy-Item (Join-Path $User "beamng.log") (Join-Path $out "beamng.log") -Force -ErrorAction SilentlyContinue
        # the volume and the rest of the settings as they were, whether the run ended well or not
        Copy-Item (Join-Path $bak "settings\*") (Join-Path $User "settings") -Recurse -Force
        if (Test-Path (Join-Path $out "done.txt")) { "$What : done" } else { "$What : NOT finished (is the game still open? pid $($p.Id)), look at beamng.log" }
        "lines of the log about the edits:"
        Select-String -Path (Join-Path $out "beamng.log") -Pattern "casa-cc8d87|mngsync.*(FAILED|error)|Failed to load.*ticino" | Select-Object -First 15 | ForEach-Object { $_.Line }
        New-Item -ItemType Directory -Force (Join-Path $Work "results") | Out-Null
        Copy-Item $out (Join-Path $Work "results") -Recurse -Force
        Get-Content (Join-Path $out "log.txt")
    }
    "clean" {
        if (-not (Test-Path (Join-Path $bak "db.json"))) { throw "no backup in ${bak}: nothing restored" }
        Remove-NewFiles
        if (Test-Path $ext) { Remove-Item $ext -Force }
        if (Test-Path $data) { Remove-Item $data -Recurse -Force }
        Copy-Item (Join-Path $bak "db.json") (Join-Path $mods "db.json") -Force
        Copy-Item (Join-Path $bak "settings\*") (Join-Path $User "settings") -Recurse -Force
        Rename-Item $bak ("backup_used_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
        "test files left in levels\ticino: " + $(if (Test-Path (Join-Path $User "levels\ticino")) { "the folder is still there, look inside" } else { "none" })
        Show-Mods
        "left on purpose: $Work (pictures, logs, the used backup)"
    }
    default { throw "unknown step $Step" }
}
