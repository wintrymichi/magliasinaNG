class_name Tank
extends Ride
## The tank that the player drives: keys, views and sight. Driving is TankMover, the gun TankGun, the looks TankBody, cars under the
## tracks TankCrush; houses, trees and walls give way in Destruction, which reads the body's weight and speed as for any car.
##
## Gas, brake and steering are the car's keys. The view turns freely, the turret follows it at its own pace.

enum { BEHIND, HATCH, SCOPE }
const VIEWS := ["Inseguimento", "Portello"]
const HIGH := 0.55                       ## rad, how far up the player can look, and down
const DEEP := -0.75
const ZOOM := 13.0                       ## degrees, the picture in the gunner's sight
const AIR := 1.0                         ## s in the air after which a landing is worth a word

var mover: TankMover
var gun: TankGun
var body: TankBody
var sound: TankSound
var hud: TankHud
var crush: TankCrush
var view := BEHIND
var yaw := 0.0                           ## where the player looks, in the scene
var pitch := 0.0
var _seat := BEHIND                      # the view that the sight goes back to
var _shake := 0.0
var _lit := false
var _safe_in := 0.0
var _over := 0.0                         # s on its side or roof
var _smoke: GPUParticles3D
var _smoke_from := Vector3.INF


func _init(g: Game, s: CarSpec) -> void:
	super(g)
	spec = s
	name = "Tank"


func fetch() -> void:
	if body:
		return
	var files := [TankBody.FILE, TankBody.WEAR]
	for f: String in files:
		ResourceLoader.load_threaded_request(f)
	while files.any(func(f: String) -> bool: return ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
		await get_tree().process_frame
	if body:
		return                              # two asked at once
	set_meta("files", files.map(func(f: String) -> Resource: return ResourceLoader.load_threaded_get(f)))
	body = TankBody.new()
	body.visible = false
	add_child(body)
	mover = TankMover.new(spec)
	sound = TankSound.new(self)
	body.add_child(sound)
	gun = TankGun.new(self)
	add_child(gun)
	crush = TankCrush.new(self)
	add_child(crush)
	hud = TankHud.new(self)
	hud.visible = false
	add_child(hud)
	_smoke = JetBlast._cloud(60, 2.6, 0.0)
	_smoke.one_shot = false
	_smoke.explosiveness = 0.0
	add_child(_smoke)
	WorldOrigin.shifted.connect(func(_d: Vector3) -> void: _smoke_from = Vector3.INF)
	add_child(DrawAhead.new(_ahead))


## What comes into the picture with the first shot.
func _ahead() -> Array:
	var q := _smoke.duplicate() as GPUParticles3D
	q.amount = 2
	q.emitting = true
	var blast := MeshInstance3D.new()
	blast.mesh = gun._puffs[0].mesh
	blast.material_override = gun._puffs[0].material_override
	return [q, blast]


func board() -> void:
	super()
	# it breaks what stands in its way, and nothing bends it
	game.destruction.on = Driving.get_option("breaking") == 1
	game.car_sound.away = false
	game.car.spec = spec
	mover.take(game.car)
	body.repaint(paint)
	body.visible = true
	_lit = game.night_lights.on
	body.set_lamps(_lit)
	game.night_lights.carry(body, TankBody.LAMP)
	gun.yaw = 0.0
	gun.rise = 0.0
	gun.take(true)
	_see(BEHIND)


func leave() -> Dictionary:
	gun.take(false)
	gun.clear()
	crush.clear()
	mover.leave()
	body.visible = false
	hud.visible = false
	_smoke.emitting = false
	game.night_lights.carry(game.body)
	super()
	return {}


func standing(c: Color) -> Node3D:
	return TankBody.standing(c, gun.yaw, gun.rise)


func put(at: Vector3, place: Dictionary) -> Array:
	game.car.place(at, place.yaw, game._ground_up(at, place.yaw))
	yaw = place.yaw
	pitch = -0.04
	gun.yaw = 0.0
	gun.rise = 0.0
	gun.clear()
	_smoke_from = Vector3.INF
	return []


func back() -> void:
	if game._safe:
		game.jump_to(game._safe)


func blur_box() -> Dictionary:
	return {"car": body.global_transform * Transform3D(Basis(), Vector3(0, 1.2, 0)), "half": Vector3(1.9, 1.3, 3.8)}


# ---------------------------------------------------------------- every physics step
func tick(dt: float) -> void:
	var car := game.car
	var p := car.global_position
	gun.tick(dt)
	crush.tick()
	_shake = maxf(_shake - dt * 2.2, clampf(car.hit * 0.25, 0.0, 0.6))
	_safe_in -= dt
	if _safe_in <= 0.0 and car.global_basis.y.y > 0.9 and mover.grounded > 10:
		_safe_in = 1.0
		game._safe = {"tile": WorldOrigin.tile_at(p), "p": WorldOrigin.local_at(p), "yaw": car.global_rotation.y}
	_over = _over + dt if car.global_basis.y.y < 0.35 and car.linear_velocity.length() < 1.0 else 0.0
	if _over > 2.0:
		_over = -6.0
		game.hud.message("Ti sei ribaltato: %s per rimetterlo sui cingoli." % Controls.label(Controls.codes("reset")[0]))
	var t := WorldOrigin.tile_at(p)
	if not game.world.index.tiles.has(t) and not game._safe.is_empty():
		game.hud.message("Qui finisce la mappa installata.")
		game._safe.yaw += PI
		game.jump_to(game._safe)
	elif game.world.fell_out(p, 40.0, [car.get_rid()]):
		game.hud.message("Sei caduto sotto il terreno: segnala il punto, tile %s." % t)
		game.jump_to(game._safe)


# ---------------------------------------------------------------- every picture
func show_at(t: Transform3D, dt: float) -> void:
	if body == null:
		return
	var playing := not game.menu.visible and not game._moving and not game.free.on
	body.global_transform = t
	game.body.global_transform = t           # hidden, but the engine's sound hangs on it
	body.roll(mover.run, mover.lift)
	if game.night_lights.on != _lit:
		_lit = game.night_lights.on
		body.set_lamps(_lit)
	body.brakes(maxf(mover.brake if not mover.back else 0.0, mover.hold) > 0.05, _lit)
	gun.show_at(t, dt, playing)
	game.world.grass.press(t, Vector2(1.85, 3.7))
	_puff(t, dt, playing)
	hud.visible = playing
	sound.update(playing)
	if playing:
		_view(t)
		hud.update()


## The diesel: a haze when it idles, black when it gets all at once.
func _puff(t: Transform3D, _dt: float, playing: bool) -> void:
	var work := absf(mover.thrust)
	var late := clampf(work - mover.engine.boost, 0.0, 1.0)
	var at := t * TankBody.EXHAUST
	if _smoke_from == Vector3.INF or _smoke_from.distance_to(at) > 6.0:
		_smoke.global_position = at
		_smoke_from = at
	if at.distance_to(_smoke.global_position) > 400.0:
		_smoke.global_position = at
	var m: ShaderMaterial = _smoke.process_material
	m.set_shader_parameter("from", _smoke_from - _smoke.global_position)
	m.set_shader_parameter("to", at - _smoke.global_position)
	m.set_shader_parameter("push", t.basis.z * (2.0 + 5.0 * work) + game.car.linear_velocity * 0.4)
	m.set_shader_parameter("spread", 0.8)
	m.set_shader_parameter("kind", Vector4(1.7 + 1.0 * late, 0.8, 1.6, 0.8))
	m.set_shader_parameter("colour", Color(0.24, 0.23, 0.22, 0.10).lerp(Color(0.05, 0.048, 0.045, 0.55), late))
	_smoke.amount_ratio = clampf(0.15 + 0.35 * work + late, 0.0, 1.0)
	_smoke.visibility_aabb = AABB(at - _smoke.global_position - Vector3(40, 15, 40), Vector3(80, 50, 80))
	_smoke.emitting = playing
	_smoke_from = at


func _view(t: Transform3D) -> void:
	var cam := game.camera
	# what the player turned since the last picture; through the sight finer
	var fine := 0.22 if view == SCOPE else 1.0
	yaw = wrapf(yaw + cam.look.x * fine, -PI, PI)
	pitch = clampf(pitch + cam.look.y * fine, DEEP, HIGH)
	cam.look = Vector2.ZERO
	var look := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, pitch)
	if Input.is_action_pressed("look_back") and not game.testing and view != SCOPE:
		look = Basis(Vector3.UP, yaw + PI) * Basis(Vector3.RIGHT, -0.05)
	else:
		gun.want = -look.z
	cam.h_offset = 0.0
	cam.v_offset = 0.0
	match view:
		SCOPE:
			var b := Basis(Vector3.UP, gun.yaw)
			cam.global_transform = Transform3D(look, t * (TankBody.RING + b * (TankBody.SIGHT - TankBody.RING)) - look.z * 0.35)
			cam.fov = ZOOM
		HATCH:
			var b := Basis(Vector3.UP, gun.yaw)
			cam.global_transform = Transform3D(look, t * (TankBody.RING + b * (TankBody.HATCH - TankBody.RING)))
			cam.fov = 66.0
		_:
			# over the turret and a little to the right, so that the gun does not hide what it aims at
			var at := t.origin + Vector3(0, spec.chase.y, 0)
			var dir := look.z * spec.chase.x + Vector3(0, 0.55, 0)
			var q := PhysicsRayQueryParameters3D.create(at, at + dir * 1.04, Car.GROUND | Destruction.ONLY_SIGHT, [game.car.get_rid()])
			var hit := get_world_3d().direct_space_state.intersect_ray(q)
			if hit:
				dir = dir.normalized() * maxf(at.distance_to(hit.position) - 0.4, 2.5)
			cam.global_transform = Transform3D(look, at + dir)
			cam.fov = 62.0
	gun.eye = cam.global_position
	if _shake > 0.0:
		var m := _shake * _shake * (0.02 if view == SCOPE else 0.30)
		cam.h_offset = randf_range(-m, m)
		cam.v_offset = randf_range(-m, m)


func _see(v: int) -> void:
	view = v
	if v != SCOPE:
		_seat = v
	game.camera.mode = 2 if v == SCOPE else 0       # 2: the sound is that of the inside
	game.camera.look = Vector2.ZERO


# ---------------------------------------------------------------- the inputs
func hands(_dt: float) -> void:
	mover.gas = Input.get_action_strength("gas")
	mover.brake = Input.get_action_strength("brake")
	mover.hold = Input.get_action_strength("handbrake")
	var s := Input.get_action_strength("right") - Input.get_action_strength("left")
	mover.steer = signf(s) * pow(absf(s), 1.3)
	game.car_sound.horn(Input.is_action_pressed("horn"))
	if Input.is_action_pressed("tank_fire"):
		shoot()


func shoot() -> void:
	if gun.fire():
		_shake = 1.0


func takes(e: InputEvent) -> bool:
	if e.is_echo():
		return false
	if e.is_action_pressed("tank_scope"):
		_see(_seat if view == SCOPE else SCOPE)
	elif e.is_action_pressed("camera"):
		_see(HATCH if view == BEHIND else BEHIND)
		game.hud.message(VIEWS[view])
	elif ["menu", "map", "enter", "next_car", "reset", "radio", "radio_next"].any(func(a: String) -> bool: return e.is_action_pressed(a)):
		return false
	else:
		return e.is_pressed()                # gears, drift and the like are of the cars
	return true
