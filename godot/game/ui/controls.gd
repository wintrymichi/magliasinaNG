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
	"radio": ["Radio: altra stazione / spenta", ["k:K", "b:15", "b:20"]],
	"radio_next": ["Radio: prossima canzone", ["k:J"]],
	"high_beam": ["Abbaglianti sì / no", ["k:L", "b:14"]],
	"next_car": ["Cambia auto", ["k:V"]],
	"assists": ["Aiuti alla guida sì / no", ["k:T", "b:13"]],
	"drift": ["Modalità drift", ["k:F", "b:2"]],
	"look_back": ["Guarda dietro", ["k:B", "b:8"]],
	"look_left": ["Muovi la visuale a sinistra (o mouse)", ["a:2-"]],
	"look_right": ["Muovi la visuale a destra (o mouse)", ["a:2+"]],
	"look_up": ["Muovi la visuale in su (o mouse)", ["a:3-"]],
	"look_down": ["Muovi la visuale in giù (o mouse)", ["a:3+"]],
	"enter": ["Scendi / sali", ["k:N"]],
	"reset": ["Sulla strada più vicina", ["k:R", "b:4"]],
	"map": ["Mappa", ["k:M"]],
	"race": ["Cronoscalata: parti / ricomincia", ["k:Enter", "b:12"]],
	"free_camera": ["Camera libera (o L3 + R3)", ["k:P"]],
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
	"jet_fire": ["Caccia: cannone (o tasto sinistro del mouse)", ["k:Ctrl", "m:1", "b:2"]],
	"jet_gear": ["Caccia: carrello", ["k:G", "b:11"]],
	"jet_smoke": ["Caccia: fumo", ["k:F", "b:14"]],
	"jet_assist": ["Caccia: aiuto al volo sì / no", ["k:T", "b:12"]],
	"bike_back": ["Moto: peso indietro (impennata)", ["k:Shift", "a:1+"]],
	"bike_front": ["Moto: peso avanti (stoppie)", ["k:Ctrl", "a:1-"]],
	"bike_aid": ["Moto: aiuto alla guida sì / no", ["k:F", "b:2"]],
	"boat_gas": ["Barca: gas", ["k:W", "k:Up", "a:5+"]],
	"boat_back": ["Barca: indietro / frena", ["k:S", "k:Down", "a:4+"]],
	"boat_left": ["Barca: timone a sinistra", ["k:A", "k:Left", "a:0-"]],
	"boat_right": ["Barca: timone a destra", ["k:D", "k:Right", "a:0+"]],
	"boat_horn": ["Barca: sirena", ["k:H", "b:7"]],
	"tank_fire": ["Carro armato: spara (o tasto sinistro del mouse)", ["k:Ctrl", "m:1", "b:10"]],
	"tank_scope": ["Carro armato: mirino", ["k:Shift", "m:2", "b:9"]],
	"foot_forward": ["A piedi: avanti", ["k:W", "k:Up", "a:1-"]],
	"foot_back": ["A piedi: indietro", ["k:S", "k:Down", "a:1+"]],
	"foot_left": ["A piedi: a sinistra", ["k:A", "k:Left", "a:0-"]],
	"foot_right": ["A piedi: a destra", ["k:D", "k:Right", "a:0+"]],
	"foot_run": ["A piedi: corri", ["k:Shift", "a:5+"]],
	"foot_jump": ["A piedi: salta", ["k:Space", "b:0"]],
	"foot_talk": ["A piedi: parla", ["k:E", "b:2"]],
	"free_forward": ["Camera libera: avanti", ["k:W", "k:Up", "a:1-"]],
	"free_back": ["Camera libera: indietro", ["k:S", "k:Down", "a:1+"]],
	"free_left": ["Camera libera: a sinistra", ["k:A", "k:Left", "a:0-"]],
	"free_right": ["Camera libera: a destra", ["k:D", "k:Right", "a:0+"]],
	"free_up": ["Camera libera: su", ["k:E", "k:Space", "a:5+"]],
	"free_down": ["Camera libera: giù", ["k:Q", "k:Ctrl", "a:4+"]],
	"free_faster": ["Camera libera: più veloce", ["m:4", "k:PageUp", "b:10"]],
	"free_slower": ["Camera libera: più lenta", ["m:5", "k:PageDown", "b:9"]],
	"free_boost": ["Camera libera: quattro volte più veloce", ["k:Shift"]],
	"free_zoom_in": ["Camera libera: avvicina", ["k:Z", "b:11"]],
	"free_zoom_out": ["Camera libera: allontana", ["k:X", "b:12"]],
	"free_still": ["Camera libera: ferma traffico e persone", ["k:F", "b:2"]],
	"free_photo": ["Camera libera: scatta una foto", ["k:Enter", "b:0"]],
	"free_hide": ["Camera libera: nascondi le scritte", ["k:H", "b:14"]],
	"free_leave": ["Camera libera: esci", ["b:1"]],
}
## What an action of a Ride begins with (garage/README.md); the others are the car's. A key can have a meaning in each.
## What these actions had in versions whose files do not say so (no section "defaults"). The fire came on the smoke's button, and a file
## written then has the fire without a button; a smoke that lost its button to the fire gets its new one.
const BEFORE := {
	"high_beam": [["k:L", "a:3-"]],
	"next_car": [["k:V", "b:14"]],
	"jet_smoke": [["k:F", "b:2"], ["k:F"]],
	"jet_fire": [["k:Ctrl", "m:1"]],
}
const GROUPS := ["jet_", "boat_", "bike_", "tank_", "foot_", "free_"]
## These work in all of them.
const BOTH := ["free_camera", "enter", "camera", "next_car", "look_back", "reset", "map", "menu", "look_left", "look_right", "look_up", "look_down", "radio", "radio_next"]
const DEADZONE := 0.08
const LOOK_DEADZONE := 0.15                ## a worn stick must not turn the view by itself
const LOOK_STICK := 2.6                    ## radians a second with the stick at its end
const LOOK_MOUSE := 0.0022                 ## radians a pixel
const LOOK_SPEEDS := [0.5, 1.0, 1.8]

signal changed

var _mouse := Vector2.ZERO                 # moved since the last take_look(), pixels
var pads: Array[int] = []                  ## tests: these count as gamepads too


func _ready() -> void:
	for a: String in ACTIONS:
		if not InputMap.has_action(a):
			InputMap.add_action(a, DEADZONE)
	restore_defaults(false)
	var cfg := ConfigFile.new()
	if cfg.load(FILE) == OK:
		_take_over(cfg)


## The file holds every action, also those that the player never touched. Where keys or buttons are still what the game gave them when
## the file was written, they become what the game gives now; what the player chose stays, and nothing new is laid on top of it.
func _take_over(cfg: ConfigFile) -> void:
	var chosen := {}                       # [action, pad or not] -> codes
	for a: String in ACTIONS:
		if not cfg.has_section_key("controls", a):
			continue
		var was: Array = []
		if cfg.has_section_key("defaults", a):
			was = [cfg.get_value("defaults", a)]
		else:
			was = BEFORE.get(a, [])
			if a in ["high_beam", "next_car"] and cfg.has_section_key("controls", "look_up"):
				was = []
		for pad: bool in [false, true]:
			var has := _kind_of(cfg.get_value("controls", a), pad)
			if has != _kind_of(ACTIONS[a][1], pad) and was.all(func(w: Array) -> bool: return _kind_of(w, pad) != has):
				chosen[[a, pad]] = has
	for a: String in ACTIONS:
		var out := []
		for pad: bool in [false, true]:
			if chosen.has([a, pad]):
				out += chosen[[a, pad]]
				continue
			for c: String in _kind_of(ACTIONS[a][1], pad):
				if not chosen.keys().any(func(k: Array) -> bool: return k[0] != a and c in chosen[k] and _same_time(a, k[0])):
					out.append(c)
		_set_events(a, out)


## Of some codes those of the gamepad, or those of keyboard and mouse.
static func _kind_of(codes_of: Array, pad: bool) -> Array:
	return codes_of.filter(func(c: String) -> bool: return pad != (c.left(2) in ["k:", "m:"]))


func _input(e: InputEvent) -> void:
	# only while the game holds the mouse: in the menu it points, and with --background=1 it is somebody else's
	if e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		_mouse += e.screen_relative


## How far the player turned the view since the last call, in radians: x to the left, y up.
func take_look(dt: float) -> Vector2:
	var out := -_mouse * LOOK_MOUSE
	_mouse = Vector2.ZERO
	var stick := Vector2(strength("look_left") - strength("look_right"),
			strength("look_up") - strength("look_down")).limit_length(1.0)
	out += stick * stick.length() * LOOK_STICK * dt      # finer near the middle
	if Settings.get_option("look_flip") == 1:
		out.y = -out.y
	return out * LOOK_SPEEDS[Settings.get_option("look_speed")]


## Not Input.get_action_strength: the pedals of a steering wheel have the same axis numbers as the right stick, and rest at an end.
func strength(action: String) -> float:
	var most := 0.0
	for e in InputMap.action_get_events(action):
		if e is InputEventKey:
			most = maxf(most, 1.0 if Input.is_physical_key_pressed(e.physical_keycode) else 0.0)
			continue
		for pad in Input.get_connected_joypads() + pads:
			if e is InputEventJoypadButton:
				most = maxf(most, 1.0 if Input.is_joy_button_pressed(pad, e.button_index) else 0.0)
			elif e is InputEventJoypadMotion and (Input.is_joy_known(pad) or pad in pads):
				most = maxf(most, inverse_lerp(LOOK_DEADZONE, 1.0, Input.get_joy_axis(pad, e.axis) * signf(e.axis_value)))
	return clampf(most, 0.0, 1.0)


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
	return a in BOTH or b in BOTH or group_of(a) == group_of(b)


static func group_of(a: String) -> String:
	for g: String in GROUPS:
		if a.begins_with(g) and a != "free_camera":
			return g
	return ""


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
	var pad := not code.left(2) in ["k:", "m:"]
	var rest := codes(action).filter(func(c: String) -> bool: return c.left(2) in ["k:", "m:"] if pad else c.left(2) != code.left(2))
	_set_events(action, ([code] + rest) if not pad else (rest + [code]))
	var cfg := ConfigFile.new()
	for a: String in ACTIONS:
		cfg.set_value("controls", a, codes(a))
		cfg.set_value("defaults", a, ACTIONS[a][1])
	cfg.save(FILE)
	changed.emit()
	return lost


static func to_code(e: InputEvent) -> String:
	if e is InputEventKey:
		var k: Key = e.physical_keycode if e.physical_keycode != KEY_NONE else e.keycode
		return "k:" + OS.get_keycode_string(k)
	if e is InputEventJoypadButton:
		return "b:%d" % e.button_index
	if e is InputEventMouseButton:
		return "m:%d" % e.button_index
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
		"m:":
			var e := InputEventMouseButton.new()
			e.button_index = int(v) as MouseButton
			e.device = -1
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
		"m:":
			return ["", "Mouse sinistro", "Mouse destro", "Rotella", "Rotella su", "Rotella giù"][int(v)] if int(v) < 6 else "Mouse " + v
		"b:":
			return PAD[int(v)] if int(v) < PAD.size() else "Tasto " + v
		"a:":
			var i := int(v.left(-1))
			return (AXES[i] if i < AXES.size() else "Asse %d" % i) + ("" if i in [4, 5] else " " + v.right(1))
	return c
