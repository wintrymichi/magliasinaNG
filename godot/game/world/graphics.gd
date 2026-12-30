extends Node
## The player's choices about the picture (autoload Graphics). The menu shows a row for each entry of OPTIONS and calls
## get_option / set_option; daylight.gd and the others listen to `changed`. Kept in user://graphics.cfg.
## On the command line (after --): --<key>=<index>.

signal changed(key: String)

const FILE := "user://graphics.cfg"
enum { BASSA, MEDIA, ALTA, ULTRA }
## key -> [Italian name, choices, default]
const OPTIONS := {
	"quality": ["Qualità grafica", ["Bassa", "Media", "Alta", "Ultra"], 2],
	"ray_tracing": ["Riflessi in ray tracing", ["Spenti", "Accesi (sperimentale)"], 0],
	"time": ["Ora del giorno", ["Alba", "Mattina", "Mezzogiorno", "Pomeriggio", "Tramonto", "Crepuscolo", "Notte"], 3],
	"time_flow": ["Il tempo passa", ["No", "Lento (un giorno in 2 ore)", "Veloce (un giorno in 24 minuti)"], 0],
	"weather": ["Cielo", ["Sereno", "Poco nuvoloso", "Nuvoloso", "Coperto"], 1],
}

var _values := {}


func _enter_tree() -> void:
	var c := ConfigFile.new()
	var ok := c.load(FILE) == OK
	for k: String in OPTIONS:
		var v: Variant = c.get_value("graphics", k, OPTIONS[k][2]) if ok else OPTIONS[k][2]
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--%s=" % k):
				v = a.get_slice("=", 1).to_int()
		_values[k] = _valid(k, int(v))


func _valid(key: String, i: int) -> int:
	return clampi(i, 0, OPTIONS[key][1].size() - 1)


func get_option(key: String) -> int:
	return _values[key]


## Applies and, unless `keep` is false, saves.
func set_option(key: String, index: int, keep := true) -> void:
	_values[key] = _valid(key, index)
	if keep:
		var c := ConfigFile.new()
		c.load(FILE)
		c.set_value("graphics", key, _values[key])
		c.save(FILE)
	changed.emit(key)
