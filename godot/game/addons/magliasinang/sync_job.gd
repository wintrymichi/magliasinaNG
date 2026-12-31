@tool
class_name MngSync
extends RefCounted
## Runs shared/sync.py and tools/build_pack.gd in other processes, without stopping the editor.

signal finished

const FILE := "user://magliasinang.cfg"
const DEFAULTS := {"python": "python", "maps": "", "package": "", "overlay": "", "assets": "", "author": ""}

var set_ := DEFAULTS.duplicate()
var busy := false
var log_text := ""


func _init() -> void:
	var c := ConfigFile.new()
	if c.load(FILE) == OK:
		for k: String in DEFAULTS:
			set_[k] = str(c.get_value("sync", k, DEFAULTS[k]))


func save_settings() -> void:
	var c := ConfigFile.new()
	for k: String in set_:
		c.set_value("sync", k, set_[k])
	c.save(FILE)


## What is missing before anything can run, "" when nothing is.
func missing() -> String:
	if set_.maps == "":
		return "Nelle impostazioni manca la cartella della mappa: quella che contiene levels/ticino (gli zip della mappa, estratti)."
	for d: String in set_.maps.split(";", false):
		if not DirAccess.dir_exists_absolute(d.strip_edges().path_join("levels/ticino")):
			return "In %s non c'è levels/ticino." % d
	if not FileAccess.file_exists(set_.package + "/manifest.json"):
		return "Nelle impostazioni manca la cartella del pacchetto Godot (quella con manifest.json)."
	if not FileAccess.file_exists(script_path()):
		return "Non trovo shared/sync.py: il progetto deve stare dentro il repository."
	return ""


static func script_path() -> String:
	return ProjectSettings.globalize_path("res://").path_join("../../shared/sync.py").simplify_path()


func zone_dir() -> String:
	return "res://zones/" + str(MngTile.json(set_.package + "/manifest.json").get("zone", ""))


## Runs sync.py; await it. The result is the report it writes, with "code" and "log".
func sync(command: String, more: PackedStringArray = []) -> Dictionary:
	var rep := ProjectSettings.globalize_path("user://mng_report.json")
	if FileAccess.file_exists(rep):
		DirAccess.remove_absolute(rep)
	var a := PackedStringArray([script_path(), command])
	a.append_array(more)
	for d: String in set_.maps.split(";", false):
		a.append_array(["--level", d.strip_edges()])
	a.append_array(["--package", set_.package, "--report", rep])
	if set_.overlay != "":
		a.append_array(["--overlay", set_.overlay])
	if set_.assets != "":
		a.append_array(["--assets", set_.assets])
	if set_.author != "":
		a.append_array(["--author", set_.author])
	var r: Dictionary = await run(set_.python, a)
	var got := MngTile.json(rep)
	if got.is_empty():
		got = {"code": 2, "error": "sync.py non è partito (Python con numpy è installato? percorso: %s)" % set_.python}
	got.log = r.out
	return got


## The exported package as Godot's own files, in a second Godot without a window.
func pack() -> Dictionary:
	return await run(OS.get_executable_path(), ["--headless", "--path", ProjectSettings.globalize_path("res://"), "--script",
			"res://tools/build_pack.gd", "--", set_.package])


func run(exe: String, args: PackedStringArray) -> Dictionary:
	busy = true
	var got := {}
	var th := Thread.new()
	th.start(func() -> void:
			var out := []
			got.code = OS.execute(exe, args, out, true)
			got.out = "".join(out)
			finished.emit.call_deferred())
	await finished
	th.wait_to_finish()
	busy = false
	log_text += "\n> %s\n%s" % [" ".join(args), got.out]
	return got
