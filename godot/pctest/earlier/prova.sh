# bash prova.sh <plan> <seconds> [engine args] -- [game args]
P=TD_ROOT/prova; plan=$1; sec=$2; shift 2; e=(); while [ $# -gt 0 ] && [ "$1" != "--" ]; do e+=("$1"); shift; done; shift
cd $P/gioco
APPDATA='TD_ROOT\prova\user\Roaming' LOCALAPPDATA='TD_ROOT\prova\user\Local' TEMP='TD_ROOT\tmp' TMP='TD_ROOT\tmp' timeout $sec ./TicinoDrive.exe "${e[@]}" -- --mute=1 --rumble=0 --packages=TD_GAME/zones --plan=$plan "$@" > $P/out/$plan.log 2>&1
echo "exit $?"; grep -E "PROBE|SCRIPT ERROR|Parse" $P/out/$plan.log | cut -c1-420 | head -80
