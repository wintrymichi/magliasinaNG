class_name Jet
extends Ride
## The fighter that the player flies: hands, views, start and landing, crash. The flying itself is JetFlight, which moves the
## game's one body (Car.wings); the map, the origin and the sounds of the place go on following that body.
##
## It starts on the runway of Lugano-Agno; a place chosen in the menu puts it in the air above.

const VIEWS := ["Inseguimento", "Muso", "Abitacolo"]
const NOSE := Vector3(0, 2.15, -8.2)
## The runway's south end, looking along it, and its middle.
const RUNWAY := {"name": "caccia_agno", "tile": Vector2i(26, 14), "p": Vector3(244.99, 273.92, -209.6), "yaw": -0.30975, "jet": true}
const AIRFIELD := "agno_aeroporto"
const UP_M := 650.0                    ## over the place that was chosen
const UP_SPEED := 135.0                ## m/s
const SITS := 0.10                     ## m that the springs give under its weight
const SAFE_S := 7.0                    ## after a crash in the air it goes on where it was so long before
const OVER_S := 3.2                    ## the picture of the crash
const BLOW := 3.0                      ## m/s
const LOST_S := 8.0
## What collides: [size, place].
const BOXES := [[Vector3(1.5, 1.2, 12.6), Vector3(0, 1.95, -0.6)], [Vector3(9.0, 0.22, 3.0), Vector3(0, 1.9, 2.9)], [Vector3(3.0, 1.6, 1.6), Vector3(0, 3.0, 5.0)]]

var ready_to_show := false             ## its files are read
var flight := JetFlight.new()
var body: JetBody
var hud: JetHud
var sound: JetSound
var blast: JetBlast
var gun: JetGun
var above := 0.0                       ## m over the ground
var over := 0.0                        ## s left of the picture of a crash
var flown := false                     ## it has moved since it was chosen
var crashes := 0
var smoke := false
var _vapour: Array[JetTrail] = []
var _smoke: JetTrail
var _look := Basis.IDENTITY
var _was := [0.0, 0.0]                 # stick, as the hand moved it so far
var _pad := false
var _auto_gear := true
var _ground := 0.0
var _safe := []                        # [clock, place], the newest last
var _safe_in := 0.0
var _clock := 0.0
var _lost := 0.0
var _scrape := 0.0
var _home := {}                        # where the car stood
var _crash_at := Vector3.ZERO
var _reading := PackedStringArray()


func _init(g: Game) -> void:
	super(g)
	spec = CarSpec.jet()
	name = "Jet"


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void: _crash_at += d)
	hud = JetHud.new(self)
	add_child(hud)
	hud.visible = false


## Reads its files beside everything else: load() on the main thread could wait for the map's threads for ever.
func fetch() -> void:
	if ready_to_show:
		return
	if _reading.is_empty():
		_reading = [JetBody.FILE, "res://air/models/jet_skin.png", "res://air/models/jet_orm.png", "res://air/models/jet_n.png"]
		for f in _reading:
			ResourceLoader.load_threaded_request(f)
	while Array(_reading).any(func(f: String) -> bool: return ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
		await get_tree().process_frame
	if ready_to_show:
		return                              # two asked at once
	var keep := Array(_reading).map(func(f: String) -> Resource: return ResourceLoader.load_threaded_get(f))
	body = JetBody.new()
	set_meta("files", keep)
	body.visible = false
	add_child(body)
	sound = JetSound.new(self)
	body.add_child(sound)
	blast = JetBlast.new()
	add_child(blast)
	gun = JetGun.new(self)
	add_child(gun)
	for i in 2:
		var t := JetTrail.new(Color(1, 1, 1, 0.34), 1.1, Vector2(0.12, 0.7))
		add_child(t)
		_vapour.append(t)
	_smoke = JetTrail.new(Color(0.95, 0.95, 0.96, 0.85), 14.0, Vector2(0.8, 9.0))
	add_child(_smoke)
	add_child(DrawAhead.new(DrawAhead.jet.bind(self)))
	ready_to_show = true


## The jet takes the car's place. The caller then jumps somewhere with it.
func board() -> void:
	if on:
		return
	super()
	flown = false
	_home = game._safe.duplicate()
	if _home:
		_home.name = Settings.last_place if Settings.last_place else "magliaso_paese"
	over = 0.0
	flight.assist = Driving.get_option("jet_assist") == 1
	game.car.fly(flight, spec, BOXES)
	game.world.flight = true
	body.visible = true
	body.set_lamps(game.night_lights.on)
	flight.reset(0.0)
	gun.ready_to_fire(true)


## The car again. Returns the place where it must be put, {} if it can stand where the jet stood.
func leave() -> Dictionary:
	if not on:
		return {}
	var stays := flown and flight.on_wheels > 0 and flight.speed < 3.0 and over <= 0.0
	super()
	over = 0.0
	smoke = false
	gun.ready_to_fire(false)
	game.world.flight = false
	game.world.above = 0.0
	body.visible = false
	hud.visible = false
	_clear()
	if stays:
		return {}
	return _home if _home else runway()


func airborne() -> bool:
	return on and flight.on_wheels == 0


func home() -> Dictionary:
	return runway()


func may_leave() -> bool:
	return flight.on_wheels > 0 and flight.speed < 3.0 and over <= 0.0


## It stays on the ground as it was left: engine off, nobody in it.
func standing(_paint: Color) -> Node3D:
	var b := JetBody.new()
	var f := JetFlight.new()
	f.squat = flight.squat.duplicate()
	f.engine = 0.0
	b.pose(f, 0.0)
	b.inside(true)
	return b


func blur_box() -> Dictionary:
	return {"car": body.global_transform * Transform3D(Basis(), Vector3(0, 2.0, 3.0)), "half": JetBody.HALF}


func runway() -> Dictionary:
	if game.world.index.tiles.has(RUNWAY.tile):
		return RUNWAY.duplicate()
	return _over_place(game._find_spawn("magliaso_paese"))


## Where the jet goes when the menu says `place`.
func place_for(place: Dictionary) -> Dictionary:
	if place.has("jet"):
		return place
	return runway() if AIRFIELD in str(place.get("name", "")) else _over_place(place)


static func _over_place(place: Dictionary) -> Dictionary:
	var out := place.duplicate()
	out.p = place.p + Vector3(0, UP_M, 0)
	out.air = UP_SPEED
	out.jet = true
	return out


## A jump begins: what the map loads depends on the height.
func before_jump(place: Dictionary) -> void:
	above = 1000.0 if place.has("air") else 0.0
	game.world.above = above
	over = 0.0
	body.visible = true
	_clear()


## Puts it there; returns the speeds that it has when the game lets it go.
func put(at: Vector3, place: Dictionary) -> Array:
	var up_there: float = place.get("air", 0.0)
	flight.reset(up_there)
	flight.assist = Driving.get_option("jet_assist") == 1
	_auto_gear = true
	_lost = 0.0
	_scrape = 0.0
	_was = [0.0, 0.0]
	_clear()
	_safe.clear()
	var h := game.world.height_at(at)
	if up_there > 0.0:
		if not is_nan(h):
			at.y = maxf(at.y, h + 60.0)
		_ground = h if not is_nan(h) else at.y - UP_M
		game.car.place(at, place.yaw)
	else:
		_ground = at.y
		game.car.place(at - Vector3(0, SITS, 0), place.yaw)
	above = at.y - _ground
	flight.height = above
	_look = Basis(Vector3.UP, place.yaw)
	return [Basis(Vector3.UP, place.yaw) * Vector3(0, 0, -up_there), Vector3.ZERO] if up_there > 0.0 else []


func _clear() -> void:
	if gun:
		gun.clear()
	for t in _vapour:
		t.clear()
	if _smoke:
		_smoke.clear()


## The map must be there under a jet that flies low; high up it goes on.
func must_wait() -> bool:
	if over > 0.0:
		return true
	return not game.world.ready_at(game.car.global_position) and (not airborne() or above < 400.0)


# ---------------------------------------------------------------- every physics step, before the body's own
func tick(dt: float) -> void:
	var car := game.car
	var p := car.global_position
	_clock += dt
	var h := game.world.height_at(p)
	if not is_nan(h):
		_ground = h
	above = p.y - _ground
	flight.height = above
	game.world.above = above
	gun.tick(dt)
	flown = flown or flight.speed > 5.0
	if flight.on_wheels > 0:
		_auto_gear = true
	elif flight.assist and _auto_gear and flight.gear_down and above > 50.0 and flight.throttle > 0.5 and car.linear_velocity.y > 1.0:
		flight.gear_down = false
		_auto_gear = false
	_remember(dt, p)
	_scrape = _scrape + dt if car.scrape > 12.0 else 0.0
	if flight.broken:
		crash(flight.broken)
	elif car.hit > BLOW or car.hit > 0.4 and flight.speed > 45.0 and flight.on_wheels == 0:
		crash("Hai toccato terra." if above < 12.0 else "Hai urtato qualcosa.")
	elif _scrape > 0.4:
		crash("Hai strisciato sulla pancia: serve il carrello.")
	elif above < -3.0:
		crash("Hai toccato terra.")
	flight.no_ground = not game.world.index.tiles.has(WorldOrigin.tile_at(p))
	if airborne() and flight.no_ground:
		if _lost == 0.0:
			game.hud.message("Qui finisce la mappa: torna indietro.")
		_lost += dt
		if _lost > LOST_S:
			_turn_back()
	else:
		_lost = 0.0


## The same place and the same height, the other way.
func _turn_back() -> void:
	var car := game.car
	_lost = 0.0
	var v := car.linear_velocity
	var out := Vector3(-v.x, maxf(v.y, 0.0), -v.z)
	var yaw := atan2(-out.x, -out.z)
	car.place(car.global_position, yaw)
	car.linear_velocity = out
	_look = Basis(Vector3.UP, yaw)
	_clear()
	game.hud.message("Qui finisce la mappa: ti ho girato io.")


func _remember(dt: float, p: Vector3) -> void:
	_safe_in -= dt
	if _safe_in > 0.0 or not airborne() or above < 180.0 or flight.pull_up or flight.speed < 65.0:
		return
	_safe_in = 1.0
	var v := game.car.linear_velocity
	_safe.append([_clock, {"name": "", "tile": WorldOrigin.tile_at(p), "p": WorldOrigin.local_at(p), "yaw": atan2(-v.x, -v.z),
			"air": clampf(flight.speed, 100.0, 180.0), "jet": true}])
	if _safe.size() > 40:
		_safe.pop_front()


func crash(why: String) -> void:
	if over > 0.0:
		return
	crashes += 1
	over = OVER_S
	var car := game.car
	_crash_at = car.global_position + Vector3(0, 1.0, 0)
	blast.start(_crash_at, car.linear_velocity * 0.25)
	sound.blast()
	body.visible = false
	smoke = false
	hud.tell_crash(why)


## Where it goes on: in the air a little before, or on the runway.
func back() -> void:
	for i in range(_safe.size() - 1, -1, -1):
		if _clock - _safe[i][0] >= SAFE_S:
			game.jump_to(_safe[i][1])
			return
	game.jump_to(runway(), not game.world.ready_at(WorldOrigin.to_scene(RUNWAY.tile, RUNWAY.p)))


# ---------------------------------------------------------------- every picture
func show_at(t: Transform3D, dt: float) -> void:
	var playing := not game.menu.visible and not game._moving and not game.free.on
	if over > 0.0 and not game.menu.visible and not game.free.on:
		over -= dt
		if over <= 0.0:
			over = 0.001                    # until the jump has begun
			back()
	body.global_transform = t
	body.pose(flight, 0.0 if game.car.freeze else dt)
	body.show_flight(flight, t.basis, t.origin.y)
	body.inside(game.camera.mode == 2 and playing)
	var tips := clampf((flight.load - 3.2) / 3.0, 0.0, 1.0) * smoothstep(70.0, 110.0, flight.speed) if over <= 0.0 else 0.0
	for i in 2:
		_vapour[i].amount = tips
		_vapour[i].update(t * JetBody.PODS[i], dt if playing else 0.0)
	_smoke.amount = 1.0 if smoke and over <= 0.0 and flight.speed > 30.0 else 0.0
	_smoke.update(t * (JetBody.NOZZLE + Vector3(0, -0.2, 3.5)), dt if playing else 0.0)
	gun.show_at(t, dt, playing)
	hud.visible = playing
	sound.update(dt, playing)
	if playing:
		_view(t, dt)
		hud.update(t, dt)


func hands(dt: float) -> void:
	var f := flight
	var up := Input.get_action_strength("jet_throttle_up") - Input.get_action_strength("jet_throttle_down")
	f.throttle = clampf(f.throttle + up * dt * 0.65, 0.0, 1.0)
	f.burner = Input.is_action_pressed("jet_burner")
	if f.burner:
		f.throttle = 1.0
	# the lever at its end goes on into the brake
	f.brake = Input.is_action_pressed("jet_brake") or up < -0.5 and f.throttle == 0.0 and f.on_wheels > 0
	f.rudder = Input.get_action_strength("jet_rudder_right") - Input.get_action_strength("jet_rudder_left")
	var x := Input.get_action_strength("jet_right") - Input.get_action_strength("jet_left")
	var y := Input.get_action_strength("jet_nose_up") - Input.get_action_strength("jet_nose_down")
	if not _pad:                              # a key is all or nothing: the hand needs a moment
		_was[0] = move_toward(_was[0], x, dt * (5.0 if signf(x) != signf(_was[0]) else 3.0))
		_was[1] = move_toward(_was[1], y, dt * (5.0 if signf(y) != signf(_was[1]) else 2.5))
	else:
		_was = [signf(x) * pow(absf(x), 1.5), signf(y) * pow(absf(y), 1.4)]
	f.stick = Vector2(_was[0], _was[1])
	gun.trigger = Input.is_action_pressed("jet_fire")


## The pressed keys that are the jet's. True if it took the event.
func takes(e: InputEvent) -> bool:
	if e is InputEventJoypadMotion and absf(e.axis_value) > 0.3 or e is InputEventJoypadButton:
		_pad = true
	elif e is InputEventKey:
		_pad = false
	if e.is_echo():
		return false
	if e.is_action_pressed("camera"):
		game.camera.next_mode()
		game.hud.message(VIEWS[game.camera.mode])
	elif e.is_action_pressed("jet_gear"):
		if flight.on_wheels > 0:
			game.hud.message("A terra il carrello resta fuori.")
		else:
			flight.gear_down = not flight.gear_down
			_auto_gear = false
			game.hud.message("Carrello " + ("fuori" if flight.gear_down else "dentro"))
	elif e.is_action_pressed("jet_smoke"):
		smoke = not smoke
		game.hud.message("Fumo " + ("acceso" if smoke else "spento"))
	elif e.is_action_pressed("jet_assist"):
		flight.assist = not flight.assist
		Driving.set_option("jet_assist", 1 if flight.assist else 0)
		game.hud.message("Aiuto al volo acceso" if flight.assist else "Volo libero: attento, non si raddrizza da solo")
	elif e.is_action_pressed("reset"):
		if over <= 0.0:
			back()
	elif e.is_action_pressed("next_car"):
		if flight.on_wheels > 0 and flight.speed < 3.0:
			game.next_car()
		else:
			game.hud.message("Per cambiare mezzo, atterra e fermati, oppure usa il menu.")
	elif not e.is_action_pressed("menu") and not e.is_action_pressed("enter"):
		return true                         # the car's own keys do nothing here
	else:
		return false
	return true


# ---------------------------------------------------------------- views
func _view(t: Transform3D, dt: float) -> void:
	var cam := game.camera
	cam.h_offset = 0.0
	cam.v_offset = 0.0
	if over > 0.0:
		# stays behind and looks at the fire
		var from := cam.global_position
		cam.global_position = _over_ground(from + Vector3(0, 4.0, 0) * dt, 4.0)
		cam.look_at(_crash_at + Vector3(0, 6, 0))
		cam.fov = 62.0
		return
	var back_look := Input.is_action_pressed("look_back") and not game.testing
	if cam.mode > 0:
		var eye := NOSE if cam.mode == 1 else JetBody.EYE
		cam.global_transform = t * Transform3D(cam.head(back_look), eye)
		cam.fov = 70.0
		_shake(0.012)
		return
	# where it goes more than where it points; with the assist the horizon stays nearly level
	var v := game.car.linear_velocity
	var ahead := -t.basis.z
	if v.length() > 40.0:
		ahead = ahead.slerp(v.normalized(), 0.35) if ahead.dot(v) > 0.0 else ahead
	var up := t.basis.y
	if flight.assist:
		up = Vector3.UP.slerp(t.basis.y, 0.3) if t.basis.y.y > -0.9 else up
	if absf(ahead.dot(up)) < 0.98:
		_look = _look.orthonormalized().slerp(Basis.looking_at(ahead, up), 1.0 - exp(-dt * (5.0 if flight.assist else 7.0)))
	var b := _look
	if back_look:
		b = b * Basis(Vector3.UP, PI)
	elif cam.look != Vector2.ZERO:
		b = b * Basis(Vector3.UP, cam.look.x) * Basis(Vector3.RIGHT, cam.look.y)
	var far := 14.5 + minf(flight.speed * 0.012, 3.0) + 2.0 * flight.heat
	var target := t.origin + t.basis * Vector3(0, 2.0, 0)
	cam.global_position = _over_ground(target + b * Vector3(0, 3.0, far), 1.6)
	cam.global_basis = b * Basis(Vector3.RIGHT, -0.10)
	if above < 30.0:                         # lifted off the ground, it must still look at the jet
		cam.look_at(target + b * Vector3(0, 1.3, -6.0), b.y)
	cam.fov = 60.0 + clampf(flight.speed * 0.045, 0.0, 12.0) + 3.0 * flight.heat
	_shake(0.05)


## The cannon is felt.
func _shake(m: float) -> void:
	if gun.fires:
		game.camera.h_offset = randf_range(-m, m)
		game.camera.v_offset = randf_range(-m, m)


func _over_ground(p: Vector3, least: float) -> Vector3:
	var h := game.world.height_at(p)
	if not is_nan(h):
		p.y = maxf(p.y, h + least)
	return p
