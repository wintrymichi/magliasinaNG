extends Node
## Window, vertical sync, frame limit and the last place (autoload Settings), kept in user://settings.cfg.
## The look of the picture is not here: the autoload Graphics has it, the volumes are in Sound, the keys in Controls.

const FILE := "user://settings.cfg"
## key -> [Italian name, names of the choices, default]
const OPTIONS := {
	"window": ["Schermo", ["In finestra", "Intero"], 0],
	"vsync": ["Sincronia verticale", ["No", "Sì"], 1],
	"fps": ["Limite di fotogrammi", ["Nessuno", "30", "60", "120", "144"], 0],
	"minimap": ["Minimappa", ["No", "Sì"], 1],
	"intro": ["Video all'avvio", ["No", "Sì"], 1],
	"driver": ["Grafica con (dal prossimo avvio)", ["Automatico", "Vulkan", "Direct3D 12"], 0],
	"look_speed": ["Velocità della visuale", ["Lenta", "Normale", "Veloce"], 1],
	"look_flip": ["Su e giù della visuale", ["Normale", "Invertiti"], 0],
}
const LOOK := ["look_speed", "look_flip"]     ## shown with the controls, not with the picture
## The way to the graphics card, chosen by Godot before any script runs: it reads this file first (project_settings_override).
const DRIVER_FILE := "user://driver.cfg"
const DRIVERS := ["", "vulkan", "d3d12"]
const FPS := [0, 30, 60, 120, 144]
const CALM_FPS := 120
const SETTLE := 60                       # pictures after a change of the window, before the vertical sync goes off
var _calm := true
var _changes := 0

var last_place := ""
var last_spot := {}                      ## the place itself when it was chosen on the map: it is in no list
var _cfg := ConfigFile.new()


func _ready() -> void:
	_cfg.load(FILE)
	if Game.option("background") != "":
		get_window().unfocusable = true
		get_window().mouse_passthrough = true
	last_place = str(_cfg.get_value("game", "last_place", ""))
	last_spot = _cfg.get_value("game", "last_spot", {})
	for k: String in OPTIONS:
		if _cfg.has_section_key("display", k):
			_apply(k)


func get_option(key: String) -> int:
	return clampi(int(_cfg.get_value("display", key, OPTIONS[key][2])), 0, OPTIONS[key][1].size() - 1)


func set_option(key: String, choice: int) -> void:
	_cfg.set_value("display", key, choice)
	_cfg.save(FILE)
	_apply(key)


func remember_place(spawn_name: String, spot := {}) -> void:
	last_place = spawn_name
	last_spot = spot
	_cfg.set_value("game", "last_spot", spot)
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
		"window", "vsync":
			_show_window()
		"fps":
			calm(_calm)
		"driver":
			_write_driver(DRIVERS[v])


## Full screen and vertical sync together. Changing to full screen while pictures are sent off without vertical sync can stop NVIDIA's
## driver for ever, some seconds later (docs/lezioni/godot.md): so the change is made with the sync on, and it goes off afterwards.
## "No" is mailbox on such a card: neither a limit nor torn pictures. For tests: --present=immediate (as Godot's "disabled") or --present=hasty
## (that, and at once).
func _show_window() -> void:
	_changes += 1
	var mine := _changes
	var w := get_window()
	var mode := Window.MODE_FULLSCREEN if get_option("window") == 1 else Window.MODE_WINDOWED
	var how := Game.option("present")
	var nvidia := "NVIDIA" in RenderingServer.get_video_adapter_vendor()      # others may not have mailbox, and would stay with the sync on
	var off := DisplayServer.VSYNC_DISABLED if how in ["immediate", "hasty"] or not nvidia and how != "mailbox" else DisplayServer.VSYNC_MAILBOX
	if w.mode != mode and how != "hasty":
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
		for i in 3 if Engine.get_process_frames() > 0 else 0:       # the game starts with the sync on
			await get_tree().process_frame
		if mine != _changes:
			return
		w.mode = mode
		for i in SETTLE:
			await get_tree().process_frame
		if mine != _changes:
			return
	w.mode = mode
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if get_option("vsync") == 1 else off)


## "" removes the file: the game's own choice for Windows, whatever it is in that version.
func _write_driver(driver: String) -> void:
	if driver == "":
		if FileAccess.file_exists(DRIVER_FILE):
			DirAccess.remove_absolute(DRIVER_FILE)
		return
	var f := ConfigFile.new()
	f.set_value("rendering", "rendering_device/driver.windows", driver)
	f.save(DRIVER_FILE)


## While driving. With --background=1, for tests on a PC that somebody uses, the window never takes the mouse or the keys.
## Held, not only hidden: it moves the view, and a hidden pointer stops at the edge of the screen.
func hide_mouse() -> void:
	if Game.option("background") == "":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


## In the menu and while loading, where next to nothing is drawn, frames of a fraction of a millisecond do no good: the audio
## thread needs what the last two frames have freed (see Sound.loud), and the card runs hot.
func calm(on: bool) -> void:
	_calm = on
	var most: int = FPS[get_option("fps")]
	Engine.max_fps = most if not on else CALM_FPS if most == 0 else mini(most, CALM_FPS)


func _unhandled_key_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_F11:
		set_option("window", 1 - get_option("window"))
