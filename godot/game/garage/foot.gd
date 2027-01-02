extends RefCounted
## The player on foot: walks, runs, jumps, climbs kerbs and steps (garage/README.md). The figure is people/person.gd, its keys are foot_*.

const WALK := 1.75                       ## m/s
const RUN := 5.2
const JUMP := 4.1
const STEP := 0.36                       ## m, the capsule begins so high: what is lower is walked up
const GRAVITY := 9.8


static func spec() -> CarSpec:
	var s := CarSpec.new()
	s.name = "A piedi"
	s.about = "Scendi e fai due passi."
	s.kind = "foot"
	s.order = 90
	s.races = false
	s.mass = 80.0
	s.com = Vector3(0, 0.9, 0)
	s.inertia = Vector3(20, 4, 20)
	s.hull = [Vector3(0.5, 1.79, 0.5), Vector3(0, 0.9, 0)]
	s.circle = Vector2(3.4, 0.95)
	return s


static func ride(game: Game) -> Ride:
	return Foot.new(game)


## Goes where `walk` says. It hangs over the ground by a ray, so a step is no wall.
class Legs extends Mover:
	var walk := Vector3.ZERO             ## m/s in the scene, wished
	var jump := false                    ## wished; taken at the next step on the ground
	var grounded := true
	var above := 0.0                     ## m over the ground, while it jumps or falls
	var landed := 0.0                    ## m/s, of the last landing; who uses it sets it back to 0
	var _off := 0.0                      ## s since the jump
	var _ray := PhysicsRayQueryParameters3D.new()

	func step(car: Car, dt: float) -> void:
		var v := car.linear_velocity
		var p := car.global_position
		_off += dt
		var hit := _ground(car, p, v)
		var gap := INF
		if hit:
			gap = p.y - float(hit.position.y)
			above = maxf(gap, 0.0)
		else:
			above = 2.0
		var was := grounded
		# stays on its feet down a stair, but not over an edge
		grounded = gap < (0.34 if was and _off > 0.3 else 0.03) and (_off > 0.3 or v.y <= 0.0)
		var flat := Vector3(v.x, 0, v.z)
		var want := walk
		if grounded and hit:
			var n: Vector3 = hit.normal
			if n.y < 0.62 and want.dot(Vector3(n.x, 0, n.z)) < 0.0:       # too steep to go up
				want = want.slide(Vector3(n.x, 0, n.z).normalized())
			elif n.y < 0.93:
				want *= clampf(1.0 + 0.9 * want.normalized().dot(Vector3(n.x, 0, n.z)), 0.55, 1.1)
		flat = flat.move_toward(want, (16.0 if grounded else 3.0) * dt)
		if grounded:
			if not was:
				landed = maxf(landed, -v.y)
			if jump and _off > 0.3:
				v.y = JUMP
				_off = 0.0
				grounded = false
			else:
				# the engine pulls it down after this
				v.y = clampf(-gap * 13.0, -4.0, 3.2) + GRAVITY * dt
		jump = false
		v.x = flat.x
		v.z = flat.z
		car.linear_velocity = v
		car.speed = flat.length()

	## The ground under the feet and a little ahead, the higher one.
	func _ground(car: Car, p: Vector3, v: Vector3) -> Dictionary:
		var space := car.get_world_3d().direct_space_state
		_ray.exclude = [car.get_rid()]
		_ray.collision_mask = Car.GROUND | Car.LOOSE | Car.FIXED
		var best := {}
		var flat := Vector3(v.x, 0, v.z).limit_length(1.0)
		for d: Vector3 in [Vector3.ZERO, flat * 0.24] if flat.length() > 0.3 else [Vector3.ZERO]:
			_ray.from = p + d + Vector3(0, STEP + 0.24, 0)
			_ray.to = p + d - Vector3(0, 1.6, 0)
			var hit := space.intersect_ray(_ray)
			if hit and hit.normal.y > 0.35 and hit.position.y - p.y < STEP + 0.04 and (best.is_empty() or hit.position.y > best.position.y):
				best = hit
		return best


class Foot extends Ride:
	const FILE := "guidatore"
	const VIEWS := ["Dietro", "Più vicino", "Con i suoi occhi"]
	const BACK := [3.1, 1.75]                ## m, of the camera
	var legs := Legs.new()
	var person: Person
	var view := 0
	var view_yaw := 0.0
	var view_pitch := -0.12
	var facing := 0.0
	var running := false
	var _far := 3.1                          # of the camera now: walls push it
	var _rest := 0.0                         # s without a hand on the view
	var _from := Transform3D()               # where the camera was when the player got out
	var _blend := 0.0
	var _safe_in := 0.0
	var _at := Vector3.ZERO
	var _up := 0.0                           # the height is smoothed: no jolt at a kerb
	var _told := false

	func _init(g: Game) -> void:
		super(g)
		spec = (load("res://garage/foot.gd") as GDScript).spec()
		name = "Foot"
		WorldOrigin.shifted.connect(func(d: Vector3) -> void:
			_from.origin += d
			_up += d.y)

	func fetch() -> void:
		if person:
			return
		var files := [Person.file(FILE), "res://shaders/person.gdshader"]
		for f: String in files:
			ResourceLoader.load_threaded_request(f)
		while files.any(func(f: String) -> bool: return ResourceLoader.load_threaded_get_status(f) == ResourceLoader.THREAD_LOAD_IN_PROGRESS):
			await get_tree().process_frame
		if person:
			return                               # two asked at once
		Person.shader = ResourceLoader.load_threaded_get(files[1])
		person = Person.new(FILE, ResourceLoader.load_threaded_get(files[0]))
		person.visible = false
		person.mood = 0.25
		add_child(person)

	func board() -> void:
		super()
		var c := CapsuleShape3D.new()
		c.radius = 0.24
		c.height = 1.78 - STEP
		game.car.fly(legs, spec, [[c, Vector3(0, STEP + c.height / 2.0, 0)]])
		game.car.axis_lock_angular_x = true
		game.car.axis_lock_angular_y = true
		game.car.axis_lock_angular_z = true
		game.car.collision_mask |= People.LAYER
		legs.walk = Vector3.ZERO
		person.visible = true
		_from = game.camera.global_transform
		_blend = 1.0
		game.camera.h_offset = 0.0
		game.camera.v_offset = 0.0

	func leave() -> Dictionary:
		legs.walk = Vector3.ZERO
		game.car.collision_mask &= ~People.LAYER
		person.visible = false
		person.gesture = ""
		return super()

	## A little ahead of the door, looking the way the car looks.
	func put(at: Vector3, place: Dictionary) -> Array:
		game.car.place(at, 0.0)
		facing = place.yaw
		view_yaw = place.yaw
		view_pitch = -0.12
		person.yaw = facing
		person.rotation.y = facing
		_up = at.y
		legs.grounded = true
		if not _told and not game.testing:
			_told = true
			game.hud.message("A piedi. %s: parla, %s: sali in auto" % [_key("foot_talk"), _key("enter")])
		return []

	static func _key(action: String) -> String:
		var c := Controls.codes(action)
		return Controls.label(c[0]) if c else "?"

	func home() -> Dictionary:
		return game._safe if game._safe else super()

	func airborne() -> bool:
		return false

	func may_leave() -> bool:
		return true

	func tick(dt: float) -> void:
		_safe_in -= dt
		var p := game.car.global_position
		if legs.grounded and _safe_in <= 0.0 and game.world.index.tiles.has(WorldOrigin.tile_at(p)):
			_safe_in = 1.0
			game._safe = {"tile": WorldOrigin.tile_at(p), "p": WorldOrigin.local_at(p), "yaw": facing}
		elif game.world.fell_out(p, 20.0, [game.car.get_rid()]) or not game.world.index.tiles.has(WorldOrigin.tile_at(p)):
			back()

	func hands(_dt: float) -> void:
		var x := Input.get_action_strength("foot_right") - Input.get_action_strength("foot_left")
		var z := Input.get_action_strength("foot_back") - Input.get_action_strength("foot_forward")
		var way := Vector2(x, z).limit_length(1.0)
		running = Input.is_action_pressed("foot_run")
		var fast := way.length() * (RUN if running else WALK)
		legs.walk = Basis(Vector3.UP, view_yaw) * Vector3(way.x, 0, way.y).normalized() * fast if fast > 0.08 else Vector3.ZERO

	func takes(e: InputEvent) -> bool:
		if e.is_action_pressed("camera"):
			view = (view + 1) % VIEWS.size()
			game.hud.message(VIEWS[view])
			return true
		if e.is_action_pressed("foot_jump"):
			legs.jump = true
			return true
		# what belongs to a car
		for a: String in ["gearbox", "assists", "drift", "race"]:
			if e.is_action(a):
				return true
		return false

	func show_at(t: Transform3D, dt: float) -> void:
		var v := game.car.linear_velocity
		var flat := Vector3(v.x, 0, v.z)
		if legs.walk.length() > 0.2:
			facing = lerp_angle(facing, atan2(-legs.walk.x, -legs.walk.z), 1.0 - exp(-dt * 11.0))
		_up = lerpf(_up, t.origin.y, 1.0 - exp(-dt * (16.0 if legs.grounded else 60.0)))
		if absf(_up - t.origin.y) > 0.5:
			_up = t.origin.y
		_at = Vector3(t.origin.x, _up, t.origin.z)
		person.global_position = _at
		person.velocity = flat if legs.walk.length() > 0.05 or flat.length() > 0.4 else Vector3.ZERO
		person.yaw = facing
		person.air = 0.0 if legs.grounded else maxf(legs.above, 0.1)
		person.heat = move_toward(person.heat, 1.0 if flat.length() > 3.5 else 0.0, dt * (0.05 if flat.length() > 3.5 else 0.08))
		person.update(dt)
		person.mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if view == 2 else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		game.world.grass.press(Transform3D(Basis(), _at), Vector2(0.28, 0.28))
		if not (game.menu.at_start or game.menu.shows_car()):
			_camera(dt, flat)

	func _camera(dt: float, flat: Vector3) -> void:
		var cam := game.camera
		var by := cam.look                       # what the player turned since the last picture
		cam.look = Vector2.ZERO
		view_yaw = wrapf(view_yaw + by.x, -PI, PI)
		view_pitch = clampf(view_pitch + by.y, -1.25, 1.15)
		_rest = 0.0 if by != Vector2.ZERO else _rest + dt
		if view < 2 and _rest > 1.2 and flat.length() > 0.6 and not game.testing:
			# it comes round behind by itself, slowly, but not when one walks towards it
			var off := angle_difference(view_yaw, facing)
			view_yaw += off * (1.0 - exp(-dt * 1.3)) * clampf(1.3 - absf(off) / 1.6, 0.0, 1.0)
			view_pitch = lerpf(view_pitch, -0.12, 1.0 - exp(-dt * 0.8))
		var b := Basis(Vector3.UP, view_yaw + (PI if Input.is_action_pressed("look_back") else 0.0)) * Basis(Vector3.RIGHT, view_pitch)
		var head := _at + Vector3(0, 1.60, 0)
		cam.h_offset = 0.0
		cam.v_offset = 0.0
		var goal: Transform3D
		if view == 2:
			goal = Transform3D(b, _at + Vector3(0, 1.66 + 0.02 * sin(person.phase * TAU * 2.0) * clampf(flat.length() / 2.0, 0.0, 1.0), 0) + Basis(Vector3.UP, view_yaw) * Vector3(0, 0, -0.10))
		else:
			# a little beside the head, so that the way ahead is free
			var side := b * Vector3(0.42 if view == 0 else 0.36, 0.06, 0)
			var space := game.get_world_3d().direct_space_state
			var from := head + side * _free(space, head, side, 0.15)
			var back_: Vector3 = b * Vector3(0, 0, BACK[view])
			var free := _free(space, from, back_, 0.22) * float(BACK[view])
			_far = free if free < _far else lerpf(_far, free, 1.0 - exp(-dt * 4.0))
			goal = Transform3D(b, from + back_.normalized() * _far)
		if _blend > 0.0:
			_blend = maxf(_blend - dt / 0.7, 0.0)
			var k := smoothstep(0.0, 1.0, _blend)
			if _from.origin.distance_to(goal.origin) < 15.0:
				goal = goal.interpolate_with(_from, k)
		cam.global_transform = goal
		cam.fov = lerpf(cam.fov, 62.0 + 5.0 * clampf((flat.length() - 2.0) / 3.0, 0.0, 1.0), 1.0 - exp(-dt * 5.0))

	## How much of the way `by` is free, 0 ... 1, keeping `gap` metres from what is there.
	func _free(space: PhysicsDirectSpaceState3D, from: Vector3, by: Vector3, gap: float) -> float:
		var far := by.length()
		var q := PhysicsRayQueryParameters3D.create(from, from + by.normalized() * (far + gap), Car.GROUND | Car.FIXED, [game.car.get_rid()])
		var hit := space.intersect_ray(q)
		return clampf((from.distance_to(hit.position) - gap) / far, 0.05, 1.0) if hit else 1.0

	func blur_box() -> Dictionary:
		return {"car": Transform3D(Basis(Vector3.UP, facing), _at + Vector3(0, 0.95, 0)), "half": Vector3(0.6, 1.0, 0.6)}
