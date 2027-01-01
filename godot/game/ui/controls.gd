extends Node
## The game's actions and their keys, buttons and axes (autoload Controls). The player's own choices are kept in
## user://controls.cfg; steering wheels work as plain axes (force feedback is a later phase).

const FILE := "user://controls.cfg"
## action -> [Italian name, defaults]. "k:" key, "b:" gamepad button, "a:" axis and its direction.
const ACTIONS := {
	"gas": ["Acceleratore", ["k:W", "k:Up", "a:5+"]],
	"brake": ["Freno / retromarcia", ["k:S", "k:Down", "a:4+"]],
	"left": ["Sterza a sinistra", ["k:A", "k:Left", "a:0-"]],
	"right": ["Sterza a destra", ["k:D", "k:Right", "a:0+"]],
	"handbrake": ["Freno a mano", ["k:Space", "b:0"]],
	"shift_up": ["Marcia su", ["k:E", "b:10"]],
	"shift_down": ["Marcia giù", ["k:Q", "b:9"]],
	"clutch": ["Frizione", ["k:X", "b:1"]],
	"gear_1": ["Leva: prima", ["k:1"]],
	"gear_2": ["Leva: seconda", ["k:2"]],
	"gear_3": ["Leva: terza", ["k:3"]],
	"gear_4": ["Leva: quarta", ["k:4"]],
	"gear_5": ["Leva: quinta", ["k:5"]],
	"gear_6": ["Leva: sesta", ["k:6"]],
	"gear_r": ["Leva: retromarcia", ["k:9"]],
	"gear_n": ["Leva: folle", ["k:0"]],
	"gearbox": ["Tipo di cambio", ["k:G", "b:11"]],
	"camera": ["Cambia visuale", ["k:C", "b:3"]],
	"horn": ["Clacson", ["k:H", "b:7"]],
	"high_beam": ["Abbaglianti sì / no", ["k:L", "a:3-"]],
	"next_car": ["Cambia auto", ["k:V", "b:14"]],
	"assists": ["Aiuti alla guida sì / no", ["k:T", "b:13"]],
	"drift": ["Modalità drift", ["k:F", "b:2"]],
	"look_back": ["Guarda dietro", ["k:B", "b:8"]],
	"reset": ["Rimetti in strada", ["k:R", "b:4"]],
	"race": ["Cronoscalata: parti / ricomincia", ["k:Enter", "b:12"]],
	"menu": ["Menu", ["k:Escape", "b:6"]],
	"jet_throttle_up": ["Caccia: più motore", ["k:W", "a:5+"]],
	"jet_throttle_down": ["Caccia: meno motore", ["k:S", "a:4+"]],
	"jet_burner": ["Caccia: postbruciatore", ["k:Shift", "b:0"]],
	"jet_left": ["Caccia: inclina a sinistra", ["k:A", "k:Left", "a:0-"]],
	"jet_right": ["Caccia: inclina a destra", ["k:D", "k:Right", "a:0+"]],
	"jet_nose_up": ["Caccia: muso su", ["k:Down", "a:1+"]],
	"jet_nose_down": ["Caccia: muso giù", ["k:Up", "a:1-"]],
	"jet_rudder_left": ["Caccia: timone a sinistra", ["k:Q", "b:9"]],
	"jet_rudder_right": ["Caccia: timone a destra", ["k:E", "b:10"]],
	"jet_brake": ["Caccia: freno", ["k:Space", "b:1"]],
	"jet_gear": ["Caccia: carrello", ["k:G", "b:11"]],
	"jet_smoke": ["Caccia: fumo", ["k:F", "b:2"]],
	"jet_assist": ["Caccia: aiuto al volo sì / no", ["k:T", "b:12"]],
}
## These work in the car and in the jet; the others only in one of the two, so a key can have a meaning in each.
const BOTH := ["camera", "next_car", "look_back", "reset", "menu"]
const DEADZONE := 0.08

signal changed


func _ready() -> void:
	for a: String in ACTIONS:
		if not InputMap.has_action(a):
			InputMap.add_action(a, DEADZONE)
	restore_defaults(false)
	var cfg := ConfigFile.new()
	if cfg.load(FILE) == OK:
		for a: String in ACTIONS:
			if cfg.has_section_key("controls", a):
				_set_events(a, cfg.get_value("controls", a))
		# an action that came with a later version leaves alone what the player has given to another one
		for a: String in ACTIONS:
			if not cfg.has_section_key("controls", a):
				for b: String in ACTIONS:
					if cfg.has_section_key("controls", b) and _same_time(a, b):
						var taken := codes(b)
						_set_events(a, codes(a).filter(func(c: String) -> bool: return c not in taken))


func restore_defaults(save := true) -> void:
	for a: String in ACTIONS:
		_set_events(a, ACTIONS[a][1])
	if save:
		DirAccess.remove_absolute(ProjectSettings.globalize_path(FILE))
		changed.emit()


func _set_events(action: String, codes: Array) -> void:
	InputMap.action_erase_events(action)
	for c: Variant in codes:
		var e := from_code(str(c))
		if e:
			InputMap.action_add_event(action, e)


func codes(action: String) -> Array:
	return InputMap.action_get_events(action).map(to_code)


## Do both listen at one time, in the car or in the jet?
static func _same_time(a: String, b: String) -> bool:
	return a in BOTH or b in BOTH or a.begins_with("jet_") == b.begins_with("jet_")


## Gives `event` to `action` in place of its input of the same kind (keyboard or gamepad), and takes it away from any
## other action. Returns the name of the action that lost it, or "".
func rebind(action: String, event: InputEvent) -> String:
	var code := to_code(event)
	if code == "":
		return ""
	var lost := ""
	for a: String in ACTIONS:
		if a != action and code in codes(a) and _same_time(a, action):
			lost = ACTIONS[a][0]
			_set_events(a, codes(a).filter(func(c: String) -> bool: return c != code))
	var pad := not code.begins_with("k:")
	var rest := codes(action).filter(func(c: String) -> bool: return pad == c.begins_with("k:"))
	_set_events(action, ([code] + rest) if not pad else (rest + [code]))
	var cfg := ConfigFile.new()
	for a: String in ACTIONS:
		cfg.set_value("controls", a, codes(a))
	cfg.save(FILE)
	changed.emit()
	return lost


static func to_code(e: InputEvent) -> String:
	if e is InputEventKey:
		var k: Key = e.physical_keycode if e.physical_keycode != KEY_NONE else e.keycode
		return "k:" + OS.get_keycode_string(k)
	if e is InputEventJoypadButton:
		return "b:%d" % e.button_index
	if e is InputEventJoypadMotion:
		return "a:%d%s" % [e.axis, "+" if e.axis_value >= 0.0 else "-"]
	return ""


static func from_code(c: String) -> InputEvent:
	var v := c.substr(2)
	match c.left(2):
		"k:":
			var e := InputEventKey.new()
			e.physical_keycode = OS.find_keycode_from_string(v)
			return e
		"b:":
			var e := InputEventJoypadButton.new()
			e.button_index = int(v) as JoyButton
			e.device = -1
			return e
		"a:":
			var e := InputEventJoypadMotion.new()
			e.axis = int(v.left(-1)) as JoyAxis
			e.axis_value = 1.0 if v.ends_with("+") else -1.0
			e.device = -1
			return e
	return null


static func label(c: String) -> String:
	const PAD := ["A", "B", "X", "Y", "Back", "Guida", "Start", "L3", "R3", "LB", "RB", "Su", "Giù", "Sinistra", "Destra"]
	const AXES := ["Levetta sx orizz.", "Levetta sx vert.", "Levetta dx orizz.", "Levetta dx vert.", "LT", "RT"]
	var v := c.substr(2)
	match c.left(2):
		"k:":
			# the letter printed on the player's own keyboard (QWERTZ in Switzerland)
			if DisplayServer.get_name() == "headless":
				return v
			var k := DisplayServer.keyboard_get_label_from_physical(OS.find_keycode_from_string(v))
			return OS.get_keycode_string(k) if k != KEY_NONE else v
		"b:":
			return PAD[int(v)] if int(v) < PAD.size() else "Tasto " + v
		"a:":
			var i := int(v.left(-1))
			return (AXES[i] if i < AXES.size() else "Asse %d" % i) + ("" if i in [4, 5] else " " + v.right(1))
	return c
