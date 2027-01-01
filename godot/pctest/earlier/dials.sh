. TD_ROOT/env.sh; cd TD_ROOT/repo/godot/game
gd --headless --path . --import > ../../../tmp/import.log 2>&1; echo import $?; grep -i "error" ../../../tmp/import.log | head -8
APPDATA='TD_ROOT\userdata\Roaming' LOCALAPPDATA='TD_ROOT\userdata\Local' timeout 200 "$GODOT" --headless --fixed-fps 120 --path . res://tests/dials_test.tscn 2>&1 | grep -v "^$" | cut -c1-220 | head -60
