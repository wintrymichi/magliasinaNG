# test.sh <scene> [options]: a test of the repo without graphics, in a user folder of its own (never michi's)
export APPDATA='TD_ROOT\prova\user_test\Roaming' LOCALAPPDATA='TD_ROOT\prova\user_test\Local'
G=TD_ROOT/tools/godot/prova_test.exe
s=$1; shift; cd TD_ROOT/repo/godot/game
[ "$s" = import ] && exec timeout 550 nice -n 19 $G --headless --path . --import
exec timeout 280 nice -n 19 $G --headless --fixed-fps 120 --path . res://tests/$s.tscn -- "$@"
