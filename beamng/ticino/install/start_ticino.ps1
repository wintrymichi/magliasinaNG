<#
  Starts BeamNG.drive straight into the Ticino map with, beside it, the Ticino server (ticino_server.exe, when the
  map was installed in server mode: install.json "mode": "server") or, if the settings allow it, the streaming helper
  (ticino_helper.exe). Both stop by themselves when the game ends. Installed by install_ticino.ps1 into
  <user folder>\ticino_tools with install.json (game and user folder, mode, data folder).
    start_ticino.ps1                 game + server or helper
    start_ticino.ps1 -NoHelper       game only
    start_ticino.ps1 -Menu           to the game's main menu instead of the map
    start_ticino.ps1 -Online         for a BeamMP server with the Ticino (beamng/ticino/beammp/README.md): the main menu
                                     and always the Ticino server. BeamMP switches off every mod its server does not
                                     send, the zone zips too, and this server gives the game the zones all the same

  Every start writes start_log.txt beside this script: the launcher runs it in a hidden window, so the log is the only
  place a failed start can be read (launcher 1.5.0, 2026-12-21: "il Ticino non si avvia", nothing to read). The exit
  code is 1 when the game was not started.
  Before the game starts (only when it is not running): Ticino mods turned off in mods\db.json (a game update turns
  every mod off) are turned on again, and a second folder link in mods to the same zones is removed (the launcher's
  "Zones in" made mods\ticino_zones beside the player's own link to the same folder: every zone zip twice).
#>
param([switch]$NoHelper, [switch]$Menu, [switch]$Online)

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$logFile = Join-Path $here 'start_log.txt'
try { Set-Content -Path $logFile -Value ("Ticino start {0}" -f (Get-Date).ToString('s')) -Encoding ASCII } catch { }

function Say([string]$text, [string]$colour = 'Gray') {
    Write-Host $text -ForegroundColor $colour
    try { Add-Content -Path $logFile -Value ("{0}  {1}" -f (Get-Date).ToString('HH:mm:ss'), $text) -Encoding ASCII } catch { }
}

# A folder's real place: the target of a junction or link, else the folder itself (no trailing \, lower case).
function Real-Dir([string]$path) {
    $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
    if (-not $item) { return $null }
    $real = $item.FullName
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -and $item.Target) { $real = "$(@($item.Target)[0])" }
    $real = $real -replace '^\\(\?\?|\\\?)\\', ''
    return $real.TrimEnd('\').ToLowerInvariant()
}

# Folders of mods that lead to the same place as another one: the game mounts every zip in them twice. Our own junction
# mods\ticino_zones goes (rmdir of a junction never touches its target); any other pair is only reported.
function Remove-DuplicateLinks([string]$mods) {
    $seen = @{}
    $dirs = @(Get-ChildItem -LiteralPath $mods -Directory -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'unpacked' })
    # ours last, so the player's own link is the one kept
    $dirs = @($dirs | Where-Object { $_.Name -ne 'ticino_zones' }) + @($dirs | Where-Object { $_.Name -eq 'ticino_zones' })
    foreach ($d in $dirs) {
        $real = Real-Dir $d.FullName
        if (-not $real) { continue }
        if ($seen.ContainsKey($real)) {
            $isLink = [bool]($d.Attributes -band [IO.FileAttributes]::ReparsePoint)
            if ($d.Name -eq 'ticino_zones' -and $isLink) {
                cmd /c rmdir "$($d.FullName)" | Out-Null
                Say ("mods\ticino_zones led to the same folder as mods\{0} ({1}): removed (every zone zip was there twice)." -f `
                    $seen[$real], $real) 'Yellow'
            } else {
                Say ("WARNING: mods\{0} and mods\{1} are the same folder ({2}): the game sees every zip in it twice. Remove one of the two links." -f `
                    $seen[$real], $d.Name, $real) 'Red'
            }
            continue
        }
        $seen[$real] = $d.Name
    }
}

# The same ticino_*.zip in two folders of mods (two copies, not links): the game has two mods of one name.
function Report-DuplicateZips([string]$mods) {
    $where = @{}
    $dirs = @($mods) + @(Get-ChildItem -LiteralPath $mods -Directory -Force -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -ne 'unpacked' } | ForEach-Object { $_.FullName })
    foreach ($d in $dirs) {
        foreach ($z in @(Get-ChildItem -LiteralPath $d -Filter 'ticino_*.zip' -File -ErrorAction SilentlyContinue)) {
            $k = $z.Name.ToLowerInvariant()
            if ($where.ContainsKey($k)) { Say ("WARNING: {0} is in {1} and in {2}: keep one." -f $z.Name, $where[$k], $d) 'Red' }
            else { $where[$k] = $d }
        }
    }
    return $where
}

# After a game update BeamNG turns every mod off in mods\db.json: the Ticino zips on again (the installer does the
# same at an install; a start after an update did not).
function Enable-TicinoMods([string]$mods) {
    $db = Join-Path $mods 'db.json'
    if (-not (Test-Path $db)) { return }
    try {
        $j = Get-Content $db -Raw | ConvertFrom-Json
        $changed = 0
        if ($j.mods) {
            foreach ($prop in $j.mods.PSObject.Properties) {
                $m = $prop.Value
                if ($prop.Name -like 'ticino_*' -and $m.PSObject.Properties['active'] -and -not $m.active) {
                    $m.active = $true
                    $changed++
                }
            }
        }
        if ($changed) {
            Copy-Item $db (Join-Path $here 'db.json.bak') -Force
            [IO.File]::WriteAllText($db, ($j | ConvertTo-Json -Depth 50), (New-Object System.Text.UTF8Encoding $false))
            Say "Turned $changed Ticino mods back on in mods\db.json (the old file is in $here\db.json.bak)." 'Yellow'
        }
    } catch { Say "mods\db.json not read ($($_.Exception.Message)): check in the game's Mods menu that the Ticino mods are on." 'Yellow' }
}

try {
    $infoPath = Join-Path $here 'install.json'
    if (-not (Test-Path $infoPath)) { throw "install.json is missing in ${here}: run the installer (or the launcher's Ticino tab) again." }
    $info = Get-Content $infoPath -Raw | ConvertFrom-Json
    $gameDir = "$($info.game)"
    $userDir = "$($info.user)".TrimEnd('\')
    Say "install.json: tag $($info.tag), mode $($info.mode), base $($info.base), game '$gameDir', user '$userDir'"
    if (-not $gameDir) { throw 'install.json has no game folder: run the installer again with -GameFolder <BeamNG.drive folder>.' }
    $exe = Join-Path $gameDir 'Bin64\BeamNG.drive.x64.exe'
    if (-not (Test-Path $exe)) { throw "BeamNG not found at ${exe}: run the installer again with -GameFolder <path>." }
    $mods = Join-Path $userDir 'mods'
    if (-not (Test-Path $mods)) { throw "The mods folder $mods is missing: is the user folder in install.json right?" }

    $serverExe = Join-Path $here 'ticino_server.exe'
    $serveMode = $info.PSObject.Properties['mode'] -and $info.mode -eq 'server'
    $packsMode = -not $serveMode
    if ($Online) {
        if (-not (Test-Path $serverExe)) { throw 'ticino_server.exe is missing: run the installer again. Online the map has no towns and no roads without it.' }
        $Menu = $true
    }
    $useHelper = (-not $NoHelper) -and $packsMode -and (-not $Online)
    $settingsPath = Join-Path $userDir 'settings\ticino.json'
    if (Test-Path $settingsPath) {
        try {
            $cfg = Get-Content $settingsPath -Raw | ConvertFrom-Json
            if ($cfg.PSObject.Properties['helper'] -and -not $cfg.helper) { $useHelper = $false }
        } catch { Say "settings\ticino.json is not valid JSON: the game ignores it too." 'Yellow' }
    }

    $running = Get-Process -Name 'BeamNG.drive.x64' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $running) {
        # what the game will mount: checked only while it is closed (it holds the zips and db.json)
        Remove-DuplicateLinks $mods
        $zips = Report-DuplicateZips $mods
        $baseName = "$($info.base)".Split('|')[0].ToLowerInvariant()
        if ($baseName -and -not $zips.ContainsKey($baseName)) {
            if ($serveMode -or $Online) { Say "The base zip $baseName is not in mods: the map will not be found. Run the installer again." 'Red' }
            else { throw "The base zip $baseName is not in mods or its folders: run the installer again." }
        }
        $zones = @($zips.Keys | Where-Object { $_ -notlike 'ticino_base_*' }).Count
        Say ("Ticino zips seen by the game: {0} ({1} zone zips)" -f $zips.Count, $zones)
        if (-not $serveMode -and $zones -eq 0) { Say 'No zone zip in mods: the map loads with no town. Run the installer again.' 'Red' }
        if (Test-Path (Join-Path $userDir 'levels\ticino')) {
            Say "WARNING: $userDir\levels\ticino exists: its files win over the zips (old test files). Run the installer again to move them out." 'Red'
        }
        Enable-TicinoMods $mods
    }

    if ($running) {
        Say 'BeamNG is already running: only the server or helper is started.' 'Yellow'
        $proc = $running
    } else {
        $gameArgs = @()
        if (-not $Menu) { $gameArgs = @('-level', 'ticino/main.level.json') }
        Say "Starting $exe $($gameArgs -join ' ')"
        if ($gameArgs.Count) { $proc = Start-Process -FilePath $exe -ArgumentList $gameArgs -WorkingDirectory $gameDir -PassThru }
        else { $proc = Start-Process -FilePath $exe -WorkingDirectory $gameDir -PassThru }
        # Steam may start the game again in a process of its own: follow the one that runs
        $deadline = (Get-Date).AddSeconds(90)
        do {
            Start-Sleep -Seconds 3
            $live = Get-Process -Name 'BeamNG.drive.x64' -ErrorAction SilentlyContinue | Select-Object -First 1
        } while (-not $live -and (Get-Date) -lt $deadline)
        if ($live) {
            if ($live.Id -ne $proc.Id) { Say "The game runs as pid $($live.Id), not the one started ($($proc.Id)): Steam restarted it (the -level option may be lost)." 'Yellow' }
            $proc = $live
        } else {
            $code = '?'
            try { $code = $proc.ExitCode } catch { }
            throw "BeamNG.drive.x64 is not running 90 s after the start (exit code $code). Read $userDir\beamng.log."
        }
        Say "Game running, pid $($proc.Id)"
    }

    if ($serveMode -or $Online) {
        if (-not (Test-Path $serverExe)) {
            Say 'ticino_server.exe is missing: run the installer again (without it the map finds no zones).' 'Red'
        } elseif (Get-Process -Name 'ticino_server' -ErrorAction SilentlyContinue) {
            Say 'The Ticino server is already running (another window or the Ticino app): not started again.' 'Yellow'
        } elseif ($proc) {
            # ticino_server.json beside the exe holds the user and data folders; --game-pid ends it with the game
            # (-Online with the zone zips in mods: they are read from there)
            $srvArgs = @('--game-pid', $proc.Id)
            if ($packsMode) { $srvArgs += @('--user', "`"$userDir`"", '--data', "`"$mods`"") }
            Start-Process -FilePath $serverExe -ArgumentList $srvArgs -WorkingDirectory $here `
                -WindowStyle Minimized | Out-Null
            Say "Ticino server started beside the game (pid $($proc.Id)); it stops when the game ends." 'Green'
        }
    }

    $helperExe = Join-Path $here 'ticino_helper.exe'
    if ($useHelper -and (Test-Path $helperExe) -and $proc) {
        if (Get-Process -Name 'ticino_helper' -ErrorAction SilentlyContinue) {
            Say 'A helper is already running: not started again.' 'Yellow'
        } else {
            # the user folder without a trailing \ (a \" would end the quoted argument and swallow --game-pid)
            Start-Process -FilePath $helperExe -ArgumentList @('--user', "`"$userDir`"", '--game-pid', $proc.Id) `
                -WorkingDirectory $here -WindowStyle Minimized | Out-Null
            Say "Helper started beside the game (pid $($proc.Id)); it stops when the game ends." 'Green'
        }
    } elseif ($useHelper) {
        Say 'No helper (not installed): the map works without it.' 'Yellow'
    }
    Say 'Started. The first load of the Ticino takes minutes; "not responding" while it mounts the zips is no crash.' 'Green'
    exit 0
} catch {
    Say ("START FAILED: {0}" -f $_.Exception.Message) 'Red'
    exit 1
}
