class_name Rumble
extends Node
## Vibration of the gamepad: ground, slides, blows, the rev limiter. Only while the last input came from a gamepad;
## --rumble=0 or the setting turns it off.

const FILE := "user://sound.cfg"

static var enabled := true

var car: Car
var _pad := -1
var _blow := 0.0
var _wait := 0.0


static func set_enabled(on: bool) -> void:
	enabled = on
	var cfg := ConfigFile.new()
	cfg.load(FILE)
	cfg.set_value("gamepad", "rumble", on)
	cfg.save(FILE)


func _init(c: Car) -> void:
	car = c
	var cfg := ConfigFile.new()
	if cfg.load(FILE) == OK:
		enabled = cfg.get_value("gamepad", "rumble", true)
	if "--rumble=0" in OS.get_cmdline_user_args():
		enabled = false


func _input(e: InputEvent) -> void:
	if e is InputEventJoypadButton or e is InputEventJoypadMotion and absf(e.axis_value) > 0.3:
		_pad = e.device
	elif e is InputEventKey and _pad >= 0:
		Input.stop_joy_vibration(_pad)
		_pad = -1


func _physics_process(dt: float) -> void:
	_blow = maxf(_blow - dt * 4.0, clampf(car.hit / 6.0, 0.0, 1.0))
	_wait -= dt
	if _wait > 0.0 or _pad < 0:
		return
	_wait = 0.05
	if not enabled or car.freeze:
		Input.stop_joy_vibration(_pad)
		return
	var fast := clampf(absf(car.speed) / 20.0, 0.0, 1.0)
	var rough := 0.0
	var slip := 0.0
	for w in car.wheels:
		rough += w.rough * 25.0 * fast
		slip += smoothstep(0.95, 2.5, w.slip) * smoothstep(0.5, 4.0, w.slide.length()) * 0.2
	var weak := clampf(slip + (0.25 if car.abs_on else 0.0) + (0.15 if car.engine.cut else 0.0) + rough * 0.4, 0.0, 1.0)
	var strong := clampf(_blow + rough * 0.45, 0.0, 1.0)
	if weak < 0.03 and strong < 0.03:
		Input.stop_joy_vibration(_pad)
	else:
		Input.start_joy_vibration(_pad, weak, strong, 0.12)
