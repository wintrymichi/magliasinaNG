$ErrorActionPreference = 'Stop'
$N='TD_GAME_nuova_37'; $I='TD_GAME'; $O='TD_GAME_versione_26'
$src='TD_ROOT\prova\zip37\x\TicinoDrive'
$want=@{'TicinoDrive.exe'='085E71F73C850DD98489014E28DC8CEDE2BE45907D0720DC989A3554F1FD80ED';'engine_sim.dll'='1BD87B8820DEC8D2E5780AE9DFDA484A738CD0621126E3A310A5E5EEE32C584B';'LEGGIMI.txt'='B98D9A53C823B270C550C4A04BF933D5F7EA171D9AD42C96B88C14B30506E833'}
if (-not ((Get-Content TD_ROOT\work\inst37.log -Tail 1) -match '^END 94 files, bad: \[\]')) { throw 'copy not complete' }
if (@(Get-ChildItem "$N\zones" -Filter *.pck).Count -ne 94) { throw 'not 94 packs' }
foreach ($f in $want.Keys) { if (-not (Test-Path "$N\$f")) { Copy-Item "$src\$f" "$N\$f" }; if ((Get-FileHash "$N\$f").Hash -ne $want[$f]) { throw "$f differs" } }
if (Test-Path $O) { throw 'folder for version 26 is there already' }
if (Get-Process -Name TicinoDrive -ErrorAction SilentlyContinue) { throw 'the game is running' }
$extra = @(Get-ChildItem $I -Force | Where-Object { $_.Name -notin 'zones','TicinoDrive.exe','engine_sim.dll' })
if ($extra.Count) { throw ("unknown in the game folder: " + ($extra.Name -join ', ')) }
# settings, races and records of michi: a copy beside version 26
Rename-Item $I 'TicinoDrive_versione_26'
try { Rename-Item $N 'TicinoDrive' } catch { Rename-Item $O 'TicinoDrive'; throw }
New-Item -ItemType Directory "$O\impostazioni_copia" | Out-Null
$a="$env:APPDATA\Godot\app_userdata\Ticino Drive"
Get-ChildItem $a -File | Copy-Item -Destination "$O\impostazioni_copia"
if (Test-Path "$a\races") { Copy-Item "$a\races" "$O\impostazioni_copia\races" -Recurse }
cmd /c "dir TD_GAME TD_GAME_versione_26 | findstr /v /c:Volume"
"packs now {0}, version 26 {1}" -f @(Get-ChildItem TD_GAME\zones -Filter *.pck).Count, @(Get-ChildItem TD_GAME_versione_26\zones -Filter *.pck).Count
Get-PSDrive G | ForEach-Object { '{0:N1} GB free' -f ($_.Free/1e9) }
