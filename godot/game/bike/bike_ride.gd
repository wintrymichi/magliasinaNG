class_name BikeRide
extends Ride
## The motorbike that the player rides: keys, views, falling off and getting on again. The riding itself is BikeMover, the looks are
## BikeBody and BikeRider. Gas, brake, steering, gears and clutch are the car's keys; the handbrake is the rear brake alone.

const VIEWS := ["Inseguimento", "Casco", "Da vicino"]
const UP_AGAIN := 1.3                    ## s on the ground before the player can get up
const SHOWS := 1.6                       ## s of a wheelie or stoppie that is worth a word
const HEAD_LAMP := Vector3(0, 1.20, -0.75)

var mover: BikeMover
var body: BikeBody
var rider: BikeRider
var view := 0
var falls := 0
var _down_s := 0.0                       # since the fall
var _pad := false
var _yaw := 0.0                          # where it looked while it was ridden
var _safe_in := 0.0
var _trick := 0.0                        # m on one wheel so far
var _trick_s := 0.0
var _trick_up := false
var _lit := false
var _eye := Vector3.ZERO                 # in the scene: what the camera follows after a fall


func _init(g: Game, s: BikeSpec) -> void:
	super(g)
	spec = s
	only_words = false
	name = s.file.capitalize()


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: _eye += d)


func fetch() -> void:
	if body:
		return
	var files := [BikeBody.file_of(spec), BikeRider.FILE, BikeBody.FOLDER + "bike_plate.png"]
	for f: String in files:
		ResourceLoader.load_threaded_request(f)
	while files.any(func(f: String) -> bool: return ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
		await get_tree().process_frame
	if body:
		return                              # two asked at once
	set_meta("files", files.map(func(f: String) -> Resource: return ResourceLoader.load_threaded_get(f)))
	body = BikeBody.new(spec)
	body.visible = false
	add_child(body)
	rider = BikeRider.new()
	body.add_child(rider)
	mover = BikeMover.new(spec)
	mover.fell.connect(_on_fell)


func board() -> void:
	super()
	game.destruction.on = Driving.get_option("breaking") == 1
	game.car_sound.away = false
	mover.take(game.car)
	Driving.apply(game.car)
	mover.aid = Driving.get_option("bike_aid") == 1
	body.repaint(paint)
	rider.repaint(paint)
	body.visible = true
	body.set_lamps(game.night_lights.on)
	_lit = game.night_lights.on
	game.night_lights.carry(body, HEAD_LAMP)
	_see(0)


func leave() -> Dictionary:
	rider.take_back(body)
	mover.leave(game.car)
	body.visible = false
	game.night_lights.carry(game.body)
	super()
	return {}


func standing(c: Color) -> Node3D:
	return BikeBody.standing(spec, c)


func may_leave() -> bool:
	return mover.state == BikeMover.RIDES and absf(mover.speed_now(game.car)) < 2.0


func put(at: Vector3, place: Dictionary) -> Array:
	rider.take_back(body)
	_down_s = 0.0
	_yaw = place.yaw
	game.car.place(at, place.yaw, _stand_up(at, place.yaw))
	return []


## Up for a bike that stands there: along the road's slope it follows the ground, across it the rider holds it upright.
func _stand_up(at: Vector3, yaw: float) -> Vector3:
	var right := Basis(Vector3.UP, yaw).x
	return game._ground_up(at, yaw).slide(right).normalized()


func blur_box() -> Dictionary:
	return {"car": body.global_transform * Transform3D(Basis(), Vector3(0, 0.75, 0)), "half": Vector3(0.42, 0.95, 1.08)}


# ---------------------------------------------------------------- every physics step
func tick(dt: float) -> void:
	var car := game.car
	var p := car.global_position
	if car.drift:
		car.drift = false                   # the drift mode is for cars
	if mover.state == BikeMover.DOWN:
		_down_s += dt
	else:
		_yaw = car.global_rotation.y
		_tricks(dt)
		_safe_in -= dt
		if _safe_in <= 0.0 and absf(mover.lean) < 0.3 and mover.front().contact and mover.rear().contact:
			_safe_in = 1.0
			game._safe = {"tile": WorldOrigin.tile_at(p), "p": WorldOrigin.local_at(p), "yaw": _yaw}
	var t := WorldOrigin.tile_at(p)
	if not game.world.index.tiles.has(t) and not game._safe.is_empty():
		game.hud.message("Qui finisce la mappa installata.")
		game._safe.yaw += PI
		game.jump_to(game._safe)
	elif game.world.fell_out(p, 40.0, [car.get_rid()]):
		game.hud.message("Sei caduto sotto il terreno: segnala il punto, tile %s." % t)
		game.jump_to(game._safe)


## Says how long a wheelie or a stoppie was.
func _tricks(dt: float) -> void:
	if mover.wheelie or mover.stoppie:
		_trick += absf(game.car.speed) * dt
		_trick_s += dt
		_trick_up = mover.wheelie
	elif _trick_s > 0.0:
		if _trick_s > SHOWS and mover.state == BikeMover.RIDES:
			game.hud.message("%s: %.1f s, %d m" % ["Impennata" if _trick_up else "Stoppie", _trick_s, roundi(_trick)])
		_trick_s = 0.0
		_trick = 0.0


func _on_fell(why: String, v: Vector3) -> void:
	if not on:
		return
	falls += 1
	_down_s = 0.0
	_trick_s = 0.0
	_trick = 0.0
	rider.let_go(v, game.car.angular_velocity * 0.6, self)
	_eye = game.car.global_position + Vector3(0, 0.8, 0)
	game.hud.message("%s  %s o gas per rialzarti." % [why, Controls.label(Controls.codes("reset")[0])])


## Up again, bike and rider, where the bike lies.
func get_up() -> void:
	var car := game.car
	var at := car.global_position
	var q := PhysicsRayQueryParameters3D.create(at + Vector3(0, 1.2, 0), at - Vector3(0, 6, 0), Car.GROUND, [car.get_rid()])
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	if hit.is_empty() or hit.normal.y < 0.75:
		game.jump_to(game._safe)
		return
	rider.take_back(body)
	_down_s = 0.0
	car.place(hit.position, _yaw, _stand_up(hit.position, _yaw))
	game._now = car.global_transform
	game._before = game._now


func back() -> void:
	if mover.state == BikeMover.DOWN:
		get_up()
	elif game._safe:
		game.jump_to(game._safe)


# ---------------------------------------------------------------- every picture
func show_at(t: Transform3D, dt: float) -> void:
	if body == null:
		return
	body.global_transform = t
	game.body.global_transform = t           # hidden, but the tyres' sounds and the exhaust hang on it
	body.pose(mover)
	if game.night_lights.on != _lit:
		_lit = game.night_lights.on
		body.set_lamps(_lit)
	body.brakes(game.car.brake > 0.05 or game.car.handbrake > 0.05)
	game.world.grass.press(t, Vector2(0.20, 1.0))
	if rider.thrown():
		rider.show_thrown()
	else:
		rider.pose(mover, body, 0.0 if game.car.freeze else dt)
	if not game.menu.visible:
		_view(t, dt)


func _view(t: Transform3D, dt: float) -> void:
	var cam := game.camera
	var space := get_world_3d().direct_space_state
	var rid := game.car.get_rid()
	var back_look := Input.is_action_pressed("look_back") and not game.testing
	rider.parts.head.visible = true
	if rider.thrown():
		# between the two that slide, and not too close
		_eye = _eye.lerp((rider.parts.chest.global_position * 2.0 + t.origin) / 3.0 + Vector3(0, 0.3, 0), 1.0 - exp(-dt * 6.0))
		cam.h_offset = 0.0
		cam.v_offset = 0.0
		var away := cam.global_position - _eye
		away.y = maxf(away.y, 1.2)
		away = away.normalized() * clampf(away.length(), 3.6, 6.5)
		cam.global_position = cam.global_position.lerp(_eye + away, 1.0 - exp(-dt * 5.0))
		cam.look_at(_eye)
		cam.fov = 60.0
		return
	if view == 1:
		rider.parts.head.visible = false
		cam.h_offset = 0.0
		cam.v_offset = 0.0
		var h: Transform3D = body.global_transform * rider.head_at
		cam.global_transform = Transform3D(h.basis.orthonormalized(), h * Vector3(0, 0.150, -0.10)) * Transform3D(cam.head(back_look), Vector3.ZERO)
		cam.fov = 78.0
		return
	# behind, upright however it leans, and steady in a wheelie; a little to the inside of the bend
	var level := Transform3D(Basis(Vector3.UP, t.basis.get_euler().y if absf(t.basis.z.y) < 0.9 else _yaw) * Basis(Vector3.RIGHT, _rise()), t.origin)
	var was := cam.chase
	if view == 2:
		cam.chase = Vector2(2.5, 0.75)
	cam.follow(level, game.car.linear_velocity, dt, back_look, space, rid)
	cam.chase = was
	cam.rotate_object_local(Vector3.BACK, -mover.lean * 0.10)


## Of the road under it, for the camera.
func _rise() -> float:
	var ahead := Basis(Vector3.UP, _yaw) * Vector3(0, 0, -1)
	return atan2(-mover.slope().dot(ahead), maxf(mover.slope().y, 0.2))


func _see(v: int) -> void:
	view = v
	game.camera.mode = 1 if v == 1 else 0
	game.camera.look = Vector2.ZERO


# ---------------------------------------------------------------- the inputs
func hands(_dt: float) -> void:
	var car := game.car
	car.gas = Input.get_action_strength("gas")
	car.brake = Input.get_action_strength("brake")
	car.handbrake = Input.get_action_strength("handbrake")
	car.clutch = Input.get_action_strength("clutch")
	var s := Input.get_action_strength("right") - Input.get_action_strength("left")
	car.steer = signf(s) * pow(absf(s), 1.3)
	var w := Input.get_action_strength("bike_back") - Input.get_action_strength("bike_front")
	mover.tilt = signf(w) * smoothstep(0.25, 0.95, absf(w)) if _pad else w
	game.car_sound.horn(Input.is_action_pressed("horn"))
	if mover.state == BikeMover.DOWN and _down_s > UP_AGAIN and car.gas > 0.6 and car.linear_velocity.length() < 3.0 and rider.speed() < 3.0:
		get_up()


func takes(e: InputEvent) -> bool:
	if e is InputEventJoypadMotion and absf(e.axis_value) > 0.3 or e is InputEventJoypadButton:
		_pad = true
	elif e is InputEventKey:
		_pad = false
	if e.is_echo():
		return false
	if e.is_action_pressed("camera"):
		_see((view + 1) % VIEWS.size())
		game.hud.message(VIEWS[view])
	elif e.is_action_pressed("bike_aid"):
		mover.aid = not mover.aid
		Driving.set_option("bike_aid", 1 if mover.aid else 0)
		game.hud.message("Aiuto alla guida acceso: tiene impennate, stoppie e pieghe" if mover.aid else "Guida libera: se esageri, cadi")
	elif game._gears(e):
		pass
	elif game._flicks(e):
		if game.night_lights.on:
			game.night_lights.high = not game.night_lights.high
			game.hud.message("Abbaglianti " + ("accesi" if game.night_lights.high else "spenti"))
		else:
			game.hud.message("Abbaglianti: solo al buio")
	elif e.is_action_pressed("drift") or e.is_action_pressed("race"):
		pass                                # of the cars
	else:
		return false
	return true
