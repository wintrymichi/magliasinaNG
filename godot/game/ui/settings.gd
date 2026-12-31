extends Node
## Window, vertical sync, frame limit and the last place (autoload Settings), kept in user://settings.cfg.
## The look of the picture is not here: the autoload Graphics has it, the volumes are in Sound, the keys in Controls.

const FILE := "user://settings.cfg"
## key -> [Italian name, names of the choices, default]
const OPTIONS := {
	"window": ["Schermo", ["In finestra", "Intero"], 0],
	"vsync": ["Sincronia verticale", ["No", "Sì"], 1],
	"fps": ["Limite di fotogrammi", ["Nessuno", "30", "60", "120", "144"], 0],
	"intro": ["Video all'avvio", ["No", "Sì"], 1],
}
const FPS := [0, 30, 60, 120, 144]
const CALM_FPS := 120
var _calm := true

var last_place := ""
var _cfg := ConfigFile.new()


func _ready() -> void:
	_cfg.load(FILE)
	last_place = str(_cfg.get_value("game", "last_place", ""))
	for k: String in OPTIONS:
		if _cfg.has_section_key("display", k):
			_apply(k)


func get_option(key: String) -> int:
	return clampi(int(_cfg.get_value("display", key, OPTIONS[key][2])), 0, OPTIONS[key][1].size() - 1)


func set_option(key: String, choice: int) -> void:
	_cfg.set_value("display", key, choice)
	_cfg.save(FILE)
	_apply(key)


func remember_place(spawn_name: String) -> void:
	last_place = spawn_name
	_cfg.set_value("game", "last_place", spawn_name)
	_cfg.save(FILE)


## The graphics driver translates the shaders of a new game, or on a new card, only once: that start is a slow one.
func first_pictures() -> bool:
	return str(_cfg.get_value("game", "drawn_with", "")) != _drawn_with()


func remember_pictures() -> void:
	_cfg.set_value("game", "drawn_with", _drawn_with())
	_cfg.save(FILE)


static func _drawn_with() -> String:
	return "%s %s %d" % [RenderingServer.get_video_adapter_name(), RenderingServer.get_video_adapter_api_version(),
			FileAccess.get_modified_time(OS.get_executable_path())]


## The car chosen last: [name, colour], or [] when none was.
func last_car() -> Array:
	var n := str(_cfg.get_value("game", "car", ""))
	return [n, _cfg.get_value("game", "paint", Color.WHITE)] if n != "" else []


func remember_car(car_name: String, paint: Color) -> void:
	_cfg.set_value("game", "car", car_name)
	_cfg.set_value("game", "paint", paint)
	_cfg.save(FILE)


func _apply(key: String) -> void:
	var v := get_option(key)
	match key:
		"window":
			get_window().mode = Window.MODE_FULLSCREEN if v == 1 else Window.MODE_WINDOWED
		"vsync":
			DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if v == 1 else DisplayServer.VSYNC_DISABLED)
		"fps":
			calm(_calm)


## In the menu and while loading, where next to nothing is drawn, frames of a fraction of a millisecond do no good: the audio
## thread needs what the last two frames have freed (see Sound.loud), and the card runs hot.
func calm(on: bool) -> void:
	_calm = on
	var most: int = FPS[get_option("fps")]
	Engine.max_fps = most if not on else CALM_FPS if most == 0 else mini(most, CALM_FPS)


func _unhandled_key_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_F11:
		set_option("window", 1 - get_option("window"))
