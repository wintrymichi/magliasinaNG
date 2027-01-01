# everything of the car work stays on D:
export B=TD_ROOT
export TEMP='TD_ROOT\tmp' TMP='TD_ROOT\tmp' TMPDIR='TD_ROOT\tmp'
export BLENDER="/c/Program Files/Blender Foundation/Blender 5.3/blender.exe"
export BLENDER_USER_RESOURCES='TD_ROOT\cache\blender'
export GODOT=$B/tools/godot/Godot_v4.8-stable_win64_console.exe
gd() { APPDATA='TD_ROOT\userdata\Roaming' LOCALAPPDATA='TD_ROOT\userdata\Local' "$GODOT" "$@"; }
bl() { "$BLENDER" --background --factory-startup --python-exit-code 1 "$@"; }
