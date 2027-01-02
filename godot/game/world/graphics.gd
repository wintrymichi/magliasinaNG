extends Node
## The player's choices about the picture (autoload Graphics). The menu shows a row for each entry of OPTIONS and calls
## get_option / set_option; daylight.gd and the others listen to `changed`. Kept in user://graphics.cfg.
## On the command line (after --): --<key>=<index>.

signal changed(key: String)

const FILE := "user://graphics.cfg"
enum { BASSA, MEDIA, ALTA, ULTRA, CUSTOM }
enum { AO_OFF, AO_SCREEN, AO_HIGH }
enum { SKY_ONLY, SCREEN, RAYS }                 ## reflections
## key -> [Italian name, choices, default]. "quality" sets all those of PRESETS; changing one of them makes it CUSTOM.
const OPTIONS := {
	"quality": ["Qualità grafica", ["Bassa", "Media", "Alta", "Ultra", "Personalizzata"], 2],
	"scale": ["Risoluzione 3D", ["50%", "59%", "67%", "77%", "100%"], 4],
	"aa": ["Anti-aliasing", ["Nessuno", "FXAA", "SMAA", "MSAA 2x", "MSAA 4x", "MSAA 8x", "TAA (temporale)", "TAA + MSAA 2x"], 4],
	"shadows": ["Ombre", ["Basse", "Medie", "Alte", "Ultra"], 2],
	"ao": ["Occlusione ambientale", ["Spenta", "Normale", "Alta"], 1],
	"rays": ["Illuminazione a raggi", ["No", "Ray tracing", "Path tracing (foto, auto ferma)"], 0],
	"reflections": ["Riflessi", ["Solo cielo", "Normali", "Ray tracing (sperimentale)"], 1],
	"paint_mirror": ["Case e alberi riflessi sull'auto", ["No", "Sì"], 1],
	"indirect": ["Luce indiretta", ["Uguale ovunque", "Secondo il luogo"], 1],
	"bounce": ["Luce riflessa dalle superfici", ["No", "Sì"], 1],
	"view": ["Distanza visiva", ["Breve", "Media", "Lunga"], 2],
	"detail": ["Dettaglio di case e alberi", ["Basso", "Medio", "Alto"], 1],
	"grass": ["Erba", ["No", "Poca", "Media", "Tanta", "Massima"], 3],
	"tall": ["Erba alta fuori dai paesi", ["No", "Rada", "Folta"], 2],
	"woods": ["Cespugli e sottobosco", ["Pochi", "Tanti", "Foltissimi"], 1],
	"textures": ["Nitidezza delle superfici", ["Bassa", "Media", "Alta", "Massima"], 2],
	"relief": ["Rilievo e usura delle superfici", ["No", "Sì"], 1],
	"clouds": ["Nuvole", ["Basse", "Medie", "Alte", "Ultra"], 2],
	"lights": ["Luci notturne", ["Poche", "Medie", "Tante", "Massime"], 2],
	"glow": ["Bagliore delle luci", ["No", "Sì"], 1],
	"mist": ["Nebbia", ["No", "Leggera", "A banchi", "Fitta"], 2],
	"lake": ["Lago a specchio", ["Quello che si vede", "Completo (pesante)"], 0],
	"smoke": ["Fumo, polvere e spruzzi", ["No", "Leggeri", "Densi", "Volumetrici"], 3],
	"drops": ["Gocce di pioggia", ["Poche", "Medie", "Tante"], 1],
	"motion_blur": ["Sfocatura di movimento", ["No", "Leggera", "Forte"], 1],
	"focus": ["Messa a fuoco", ["Tutto nitido", "Sfondo sfocato nel menu", "Anche alla guida, da lontano"], 1],
	"exposure": ["Occhio che si abitua alla luce", ["No", "Sì"], 1],
	"film": ["Colori da film", ["No", "Leggeri", "Forti"], 1],
	"road": ["Strade", ["Asciutte", "Umide", "Bagnate, con pozzanghere"], 0],
	"time": ["Ora del giorno", ["Alba", "Mattina", "Mezzogiorno", "Pomeriggio", "Tramonto", "Crepuscolo", "Notte"], 3],
	"time_flow": ["Il tempo passa", ["No", "Lento (un giorno in 2 ore)", "Veloce (un giorno in 24 minuti)"], 0],
	"weather": ["Meteo", ["Sereno", "Poco nuvoloso", "Nuvoloso", "Coperto", "Pioggia leggera", "Pioggia", "Temporale"], 1],
	"flashes": ["Lampi", ["No", "Tenui", "Forti"], 2],
}
## Not the picture but the world: the menu shows these on its page "Ambiente", all the others on "Video".
const ENVIRONMENT := ["time", "time_flow", "weather", "flashes", "mist", "road"]
## What Bassa, Media, Alta and Ultra mean. Ray tracing is never part of them: it is the player's own choice.
const PRESETS := {
	"scale": [3, 4, 4, 4], "aa": [1, 3, 4, 4], "shadows": [0, 1, 2, 3], "ao": [0, 1, 1, 2], "reflections": [0, 0, 1, 1],
	"paint_mirror": [0, 0, 1, 1], "indirect": [0, 1, 1, 1], "bounce": [0, 0, 1, 1], "view": [0, 1, 2, 2], "detail": [0, 1, 1, 2], "grass": [1, 2, 3, 4], "tall": [0, 1, 2, 2], "woods": [0, 1, 1, 2], "textures": [0, 1, 2, 3], "relief": [0, 1, 1, 1],
	"clouds": [0, 1, 2, 3], "lights": [0, 1, 2, 3], "glow": [0, 1, 1, 1], "mist": [0, 1, 2, 2],
	"smoke": [1, 2, 3, 3], "drops": [0, 1, 1, 2], "motion_blur": [0, 0, 1, 1], "focus": [0, 1, 1, 1], "exposure": [0, 1, 1, 1],
	"film": [0, 1, 1, 1],
}

var _values := {}


func _enter_tree() -> void:
	var c := ConfigFile.new()
	c.load(FILE)
	var given := {}
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and OPTIONS.has(a.get_slice("=", 0).substr(2)):
			given[a.get_slice("=", 0).substr(2)] = a.get_slice("=", 1).to_int()
	for k: String in OPTIONS:
		_values[k] = _valid(k, int(c.get_value("graphics", k, OPTIONS[k][2])))
	_values.quality = _valid("quality", given.get("quality", _values.quality))
	if _values.quality != CUSTOM:
		_preset(_values.quality)
	given.erase("quality")
	for k: String in given:
		_values[k] = _valid(k, given[k])
		if PRESETS.has(k):
			_values.quality = CUSTOM


func _preset(q: int) -> void:
	for k: String in PRESETS:
		_values[k] = PRESETS[k][q]


func _valid(key: String, i: int) -> int:
	return clampi(i, 0, OPTIONS[key][1].size() - 1)


func get_option(key: String) -> int:
	return _values[key]


## Applies and, unless `keep` is false, saves. `changed` comes for every key that is another one now.
func set_option(key: String, index: int, keep := true) -> void:
	var before := _values.duplicate()
	_values[key] = _valid(key, index)
	if key == "quality" and _values.quality != CUSTOM:
		_preset(_values.quality)
	elif PRESETS.has(key) and _values[key] != before[key]:
		_values.quality = CUSTOM
	if keep:
		var c := ConfigFile.new()
		for k: String in _values:
			c.set_value("graphics", k, _values[k])
		c.save(FILE)
	for k: String in _values:
		if k == key or _values[k] != before[k]:
			changed.emit(k)
