class_name FreeCamera
extends Node
## The camera without the car, a drone to look at the map and take photos: it flies anywhere at any speed. It moves the game's own
## camera, and the map loads round it. The car, or what the player rides, is held meanwhile as in the menu and goes on afterwards.

const SLOWEST := 0.3                      ## m/s
const FASTEST := 1000.0
const WHEEL := 1.25                       ## one notch of the mouse's wheel
const BOOST := 4.0
const STEEPEST := 1.55                    ## radians up and down
const FOV := Vector2(8.0, 100.0)
const TEXT_S := 7.0
const NEAR_CAR_M := 800.0                 ## nearer than this the map round the car is still there

var on := false
var still := false                       ## traffic and people stand as in a photo
var speed := 15.0                        ## m/s, chosen; it stays for the next time
var velocity := Vector3.ZERO
var at := Vector3.ZERO
var game: Game
var _yaw := 0.0
var _pitch := 0.0
var _fov := 62.0
var _ground := NAN
var _was := {}                           # of the game, to be put back
var _layer := CanvasLayer.new()
var _text := Label.new()
var _left := 0.0
var _hidden := false
var _photo := false
var _pad := false                        # the last input came from a gamepad


func _init(g: Game) -> void:
	game = g


func _ready() -> void:
	_layer.layer = 4
	_layer.visible = false
	add_child(_layer)
	Hud._style(_text, 20)
	_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_text.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM, Control.PRESET_MODE_MINSIZE, 30)
	_text.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_text.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_layer.add_child(_text)
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: at += d)


func begin() -> void:
	if on or game.is_moving():
		return
	on = true
	still = false
	var cam := game.camera
	at = cam.global_position
	var e := cam.global_basis.get_euler()
	_yaw = e.y
	_pitch = clampf(e.x, -STEEPEST, STEEPEST)
	_fov = cam.fov
	_ground = game.world.height_at(at)
	velocity = Vector3.ZERO
	_was = {"mode": cam.mode, "flight": game.world.flight, "above": game.world.above, "away": game.car_sound.away}
	cam.mode = 0                             # a model that is drawn from the seat is drawn whole
	cam.look = Vector2.ZERO
	game.world.flight = true
	game.car_sound.away = true
	_hidden = false
	_layer.visible = true
	tell()


## Everything as it was, but the camera's place: for a jump, which puts the car and the view somewhere else anyway.
func drop() -> void:
	if not on:
		return
	on = false
	still = false
	velocity = Vector3.ZERO
	_layer.visible = false
	game.camera.mode = _was.mode
	game.camera.fov = 62.0
	game.world.flight = _was.flight
	game.world.above = _was.above
	game.car_sound.away = _was.away


## Back to the car; from far away its map has to be loaded again.
func leave() -> void:
	if not on:
		return
	var far := at.distance_to(game.car.global_position) > NEAR_CAR_M or not game.world.ready_at(game.car.global_position)
	drop()
	if far:
		await game.load_round_car()
	game.camera.snap(game.car.global_transform)


## Every picture, after everybody else has placed the camera. `turned`: Controls.take_look.
func run(dt: float, turned: Vector2) -> void:
	_layer.visible = not game.menu.visible and not _photo
	if not game.menu.visible and not game.is_moving():
		_fly(dt, turned * _fov / 62.0)       # zoomed in, the same push turns less
	var cam := game.camera
	cam.h_offset = 0.0
	cam.v_offset = 0.0
	cam.fov = _fov
	cam.global_transform = Transform3D(Basis(Vector3.UP, _yaw) * Basis(Vector3.RIGHT, _pitch), at)
	var w := game.world
	w.above = maxf(at.y - _ground, 0.0) if not is_nan(_ground) else w.above
	_left -= dt
	_text.visible = _left > 0.0 and not _hidden


func _fly(dt: float, turned: Vector2) -> void:
	_yaw = wrapf(_yaw + turned.x, -PI, PI)
	_pitch = clampf(_pitch + turned.y, -STEEPEST, STEEPEST)
	var faster: float = Controls.strength("free_faster") - Controls.strength("free_slower")
	if faster != 0.0:
		_set_speed(speed * pow(6.0, faster * dt))
	_fov = clampf(_fov * pow(2.0, (Controls.strength("free_zoom_out") - Controls.strength("free_zoom_in")) * dt), FOV.x, FOV.y)
	var b := Basis(Vector3.UP, _yaw) * Basis(Vector3.RIGHT, _pitch)
	var way := b * Vector3(Controls.strength("free_right") - Controls.strength("free_left"), 0, Controls.strength("free_back") - Controls.strength("free_forward")) \
			+ Vector3.UP * (Controls.strength("free_up") - Controls.strength("free_down"))
	velocity = velocity.lerp(way.limit_length(1.0) * speed * (BOOST if Controls.strength("free_boost") > 0.5 else 1.0), 1.0 - exp(-dt * 7.0))
	if velocity.length_squared() < 1e-4:
		velocity = Vector3.ZERO
	var step := velocity * dt
	at += step
	# it slides over the ground, but flies on into a tunnel: there the height leaps up over it
	var h := game.world.height_at(at)
	if not is_nan(h):
		var rise := 0.0 if is_nan(_ground) else h - _ground
		var over := is_nan(_ground) or at.y - step.y > _ground
		if over and at.y < h + 0.25 and rise < 0.5 + Vector2(step.x, step.z).length() * 2.0:
			at.y = h + 0.25
		_ground = h


func _set_speed(to: float) -> void:
	speed = clampf(to, SLOWEST, FASTEST)
	tell()


static func _key(action: String, pad: bool) -> String:
	for c: String in Controls.codes(action):
		if pad != (c.left(2) in ["k:", "m:"]):
			return GameMenu.key_name(c)
	return "?"


func tell(what := "") -> void:
	_left = TEXT_S
	var kmh := speed * 3.6
	var k := func(a: String) -> String: return _key(a, _pad)
	var speeds := "%s / %s" % [k.call("free_slower"), k.call("free_faster")]
	_text.text = "%s\n%s\n%s" % [what if what else "Camera libera", "%s km/h" % (("%.1f" if kmh < 10.0 else "%.0f") % kmh),
			"%s velocità   %s su   %s giù   %s zoom   %s %s   %s foto   %s nascondi   %s esci" % [speeds, k.call("free_up"), k.call("free_down"),
			k.call("free_zoom_in"), k.call("free_still"), "riparti" if still else "ferma il mondo", k.call("free_photo"), k.call("free_hide"),
			k.call("free_leave") if _pad else k.call("free_camera")]]


## Its own keys. True if it took the event; the menu and the radio are the game's.
func takes(e: InputEvent) -> bool:
	if e is InputEventJoypadButton or e is InputEventJoypadMotion and absf(e.axis_value) > 0.3:
		_pad = true
	elif e is InputEventKey or e is InputEventMouseButton:
		_pad = false
	if e.is_echo():
		return true
	if e.is_action_pressed("menu") or e.is_action_pressed("radio") or e.is_action_pressed("radio_next"):
		return false
	if e.is_action_pressed("free_leave") or e.is_action_pressed("free_camera"):
		leave()
	elif e is InputEventMouseButton and e.is_action_pressed("free_faster"):
		_set_speed(speed * WHEEL)
	elif e is InputEventMouseButton and e.is_action_pressed("free_slower"):
		_set_speed(speed / WHEEL)
	elif e.is_action_pressed("free_still"):
		still = not still
		tell("Il mondo è fermo" if still else "Il mondo va avanti")
	elif e.is_action_pressed("free_hide"):
		_hidden = not _hidden
		if not _hidden:
			tell()
	elif e.is_action_pressed("free_photo"):
		take_photo()
	return true


## The picture without any text, in the player's folder of pictures. Returns the file, "" if it could not be written.
func take_photo() -> String:
	if _photo:
		return ""
	_photo = true
	_layer.visible = false
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	_photo = false
	Sound.ui("click")
	var dir := Game.option("photos", BlackBox._folder())
	DirAccess.make_dir_recursive_absolute(dir)
	var file := dir.path_join("Ticino Drive %s-%03d.png" % [Time.get_datetime_string_from_system().replace("T", " ").replace(":", "."), Time.get_ticks_msec() % 1000])
	var ok := img.save_png(file) == OK
	tell("Foto salvata in %s" % dir if ok else "La foto non si può salvare in %s" % dir)
	return file if ok else ""
