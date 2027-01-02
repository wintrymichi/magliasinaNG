extends Node
## Files of keys written by older versions. The player's own file is put back.
##   godot --headless --path godot/game res://tests/controls_test.tscn

var bad := 0


func _read(change: Dictionary, without := [], defaults := {}) -> void:
	var cfg := ConfigFile.new()
	for a: String in Controls.ACTIONS:
		if a not in without:
			cfg.set_value("controls", a, change.get(a, Controls.ACTIONS[a][1]))
			if defaults:
				cfg.set_value("defaults", a, defaults.get(a, Controls.ACTIONS[a][1]))
	cfg.save(Controls.FILE)
	Controls._ready()


func _is(what: String, want: Dictionary) -> void:
	var ok := true
	for a: String in want:
		if Controls.codes(a) != want[a]:
			ok = false
			print("     %s: %s, not %s" % [a, Controls.codes(a), want[a]])
	print(("ok   " if ok else "FAIL ") + what)
	bad += int(not ok)


func _ready() -> void:
	var had := FileAccess.file_exists(Controls.FILE)
	var kept := FileAccess.get_file_as_bytes(Controls.FILE)
	var fire: Array = Controls.ACTIONS.jet_fire[1]
	var smoke: Array = Controls.ACTIONS.jet_smoke[1]
	var old := {"jet_smoke": ["k:F", "b:2"]}
	_read(old, ["jet_fire"])
	_is("a file from before the cannon: square fires", {"jet_fire": fire, "jet_smoke": smoke})
	_read({"jet_smoke": ["k:F", "b:2"], "jet_fire": ["k:Ctrl", "m:1"], "horn": ["k:J"]})
	_is("the same, saved again by build 41", {"jet_fire": fire, "jet_smoke": smoke, "horn": ["k:J"]})
	_read({"jet_smoke": ["k:F"]})
	_is("square given to the cannon by hand: the smoke gets its new button", {"jet_fire": fire, "jet_smoke": smoke})
	_read({"jet_smoke": ["k:H", "b:2"]}, ["jet_fire"])
	_is("a key that was changed stays", {"jet_fire": fire, "jet_smoke": ["k:H", "b:14"]})
	_read({"jet_smoke": ["k:F"], "jet_gear": ["k:G", "b:2"]}, ["jet_fire"])
	_is("a button that the player gave away stays there", {"jet_fire": ["k:Ctrl", "m:1"], "jet_gear": ["k:G", "b:2"], "jet_smoke": smoke})
	_read({"jet_assist": ["k:T", "b:20"], "jet_smoke": ["k:F", "b:2"]}, [], {"jet_assist": ["k:T", "b:20"]})
	_is("with the defaults in the file: old ones are renewed, chosen ones stay", {"jet_assist": Controls.ACTIONS.jet_assist[1], "jet_smoke": ["k:F", "b:2"], "jet_fire": ["k:Ctrl", "m:1"]})
	Controls.restore_defaults()
	Controls.rebind("jet_smoke", Controls.from_code("b:2"))
	Controls._ready()
	_is("chosen now and read again", {"jet_smoke": ["k:F", "b:2"], "jet_fire": ["k:Ctrl", "m:1"]})
	Controls.restore_defaults()
	if had:
		FileAccess.open(Controls.FILE, FileAccess.WRITE).store_buffer(kept)
	print("FAILED: %d" % bad if bad else "all passed")
	get_tree().quit(1 if bad else 0)
