class_name JetGun
extends Node3D
## The fighter's cannon: many explosive rounds a second where the nose points. A round flies straight, with the speed of the jet added,
## and goes off at the first thing it meets; what then happens is Explosions.blow().
##
## Far from the jet neither the houses nor the cars have a body. The world loads the collision round the place aimed at (World.aim),
## Destruction gets its meshes ready there, and the cars of the traffic are looked for among those that are drawn.

const RATE := 14.0                     ## rounds a second
const SPEED := 950.0                   ## m/s, from the muzzle
const LIFE := 2.4                      ## s; then it goes off in the air
const RADIUS := 4.5
const SPREAD := 0.0016                 ## rad
const MUZZLE := Vector3(-0.72, 2.28, -3.6)
const MEETS := Car.GROUND | Car.LOOSE | Car.FIXED | Car.RAILS
const AIM_M := 2100.0                  ## how far it looks for what it would hit
const LOAD_M := 1700.0                 ## the collision is loaded up to there
const TRACERS := 48

class Round:
	var at := Vector3.ZERO
	var v := Vector3.ZERO
	var age := 0.0
	var cars: Array = []               ## of the traffic that it may meet: [m from where it was fired, TrafficAgent], the nearest first
	var passed := 0                     ## so many of them lie behind it

var jet: Jet
var trigger := false
var fires := false                     ## it shoots now
var aim := Vector3.INF                 ## the place that it would hit, INF: nothing there
var hit_at := -10.0                    ## clock of the last hit on a car, for the sight
var fired := 0
var hits := {"ground": 0, "car": 0, "other": 0}
var clock := 0.0
var rounds: Array[Round] = []
var _next_in := 0.0
var _look_in := 0.0
var _tracers := MultiMeshInstance3D.new()
var _flash := MeshInstance3D.new()
var _light := OmniLight3D.new()
var _flash_left := 0.0
var _ray := PhysicsRayQueryParameters3D.new()


func _init(j: Jet) -> void:
	jet = j
	name = "Gun"


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void:
		for r in rounds:
			r.at += d
		if aim.is_finite():
			aim += d)
	_ray.collision_mask = MEETS
	_ray.exclude = [jet.game.car.get_rid()]
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.mesh = tracer()
	m.instance_count = TRACERS
	m.visible_instance_count = 0
	m.custom_aabb = AABB(Vector3(-5000, -5000, -5000), Vector3(10000, 10000, 10000))
	_tracers.multimesh = m
	_tracers.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_tracers)
	_flash.mesh = flash()
	_flash.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_flash.visible = false
	add_child(_flash)
	_light.light_color = Color(1.0, 0.72, 0.4)
	_light.omni_range = 14.0
	_light.visible = false
	add_child(_light)


static func _glow(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.disable_fog = true
	m.albedo_color = c
	return m


## A streak, 1 m long behind its tip and 1 m wide: it is scaled for each round. Two crossed faces that fade to the end.
static func tracer() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for side: Vector3 in [Vector3.RIGHT, Vector3.UP]:
		for k: float in [-0.5, 0.5]:
			var a := [[Vector3.ZERO, 1.0], [side * k + Vector3(0, 0, 0.12), 0.0], [Vector3(0, 0, 1), 0.0]]
			for q: Array in a:
				st.set_color(Color(1, 1, 1, q[1]))
				st.add_vertex(q[0])
	var m := _glow(Color(7.0, 2.7, 0.7))
	m.vertex_color_use_as_albedo = true
	st.set_material(m)
	return st.commit()


## The fire at the muzzle: a star of pointed faces, forward and to the sides.
static func flash() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 7:
		var b := Basis(Vector3.FORWARD, TAU * i / 7.0)
		var tip := b * Vector3(0.42, 0, -0.55) if i % 2 else b * Vector3(0.1, 0, -1.9)
		var side := b * Vector3(0, 0.13, 0)
		for q: Array in [[side, 1.0], [-side, 1.0], [tip, 0.0]]:
			st.set_color(Color(1, 1, 1, q[1]))
			st.add_vertex(q[0])
	var m := _glow(Color(7.0, 3.6, 1.4))
	m.vertex_color_use_as_albedo = true
	st.set_material(m)
	return st.commit()


## The player takes the jet, or leaves it.
func ready_to_fire(on: bool) -> void:
	trigger = false
	fires = false
	rounds.clear()
	aim = Vector3.INF
	jet.game.world.aim = Vector3.INF
	jet.game.traffic.everyone = on
	_watch(Vector3.INF)
	if on:
		jet.game.explosions.arm()


func clear() -> void:
	rounds.clear()
	trigger = false
	fires = false


func _watch(at: Vector3) -> void:
	if jet.game.destruction.has_method("watch"):
		jet.game.destruction.call("watch", at)


## Every physics step.
func tick(dt: float) -> void:
	clock += dt
	var t0 := Time.get_ticks_usec()
	var t := jet.game.car.global_transform
	_look_in -= dt
	if _look_in <= 0.0:
		_look_in = 0.05
		_look(t)
		SlowFrames.note("jet, aim", t0)
	fires = trigger and jet.over <= 0.0
	_next_in = _next_in - dt if fires else maxf(_next_in - dt, 0.0)
	while fires and _next_in <= 0.0:
		_next_in += 1.0 / RATE
		t0 = Time.get_ticks_usec()
		_shoot(t)
		SlowFrames.note("jet, shot", t0)
	t0 = Time.get_ticks_usec()
	for i in range(rounds.size() - 1, -1, -1):
		if _fly(rounds[i], dt):
			rounds.remove_at(i)
	SlowFrames.note("jet, rounds", t0)


func _way(t: Transform3D) -> Vector3:
	return -t.basis.z * SPEED + jet.game.car.linear_velocity


func _shoot(t: Transform3D) -> void:
	var r := Round.new()
	r.at = t * MUZZLE
	# the barrel is beside the nose: the rounds meet the line of sight where it ends
	var far := clampf(aim.distance_to(r.at) if aim.is_finite() else 1200.0, 150.0, 1600.0)
	var to := t * Jet.NOSE + _way(t).normalized() * far
	r.v = (to - r.at).normalized() * _way(t).length()
	r.v += (t.basis.x * randfn(0.0, SPREAD) + t.basis.y * randfn(0.0, SPREAD)) * r.v.length()
	r.cars = jet.game.traffic.along(r.at, r.at + r.v * LIFE, LIFE)
	rounds.append(r)
	fired += 1
	_flash_left = 0.035


## One step of a round. True when it is over.
func _fly(r: Round, dt: float) -> bool:
	var a := r.at
	var b := a + r.v * dt
	r.age += dt
	var best := 1.0
	var normal := Vector3.ZERO
	var what := ""
	_ray.from = a
	_ray.to = b
	var h := get_world_3d().direct_space_state.intersect_ray(_ray)
	if h:
		best = a.distance_to(h.position) / a.distance_to(b)
		normal = h.normal
		what = "car" if h.collider.has_meta("traffic") else ("ground" if normal.y > 0.7 else "other")
	else:
		# ground that is there without a body, or one that it passed through from behind
		var y := jet.game.world.height_at(b)
		if not is_nan(y) and b.y < y:
			var y0 := jet.game.world.height_at(a)
			best = clampf(inverse_lerp(a.y - (y if is_nan(y0) else y0), b.y - y, 0.0), 0.0, 1.0)
			normal = Vector3.UP
			what = "ground"
	var traffic := jet.game.traffic
	# only the cars that it can be near to now: along a motorway 34 rounds had a hundred cars each, in every step
	var gone := r.age * r.v.length()
	var slack := Traffic.reach(LIFE) + a.distance_to(b)
	while r.passed < r.cars.size() and r.cars[r.passed][0] < gone - slack:
		r.passed += 1
	for i in range(r.passed, r.cars.size()):
		if r.cars[i][0] > gone + slack:
			break
		var c: TrafficAgent = r.cars[i][1]
		var q := traffic.copy_of(c)
		if q.is_empty() or traffic.bodies.taken.has(c):
			continue
		var x := traffic.pose(q)
		if x.origin.distance_squared_to(a) > 900.0:
			continue
		var k: Dictionary = TrafficKinds.ALL[c.kind]
		var box := AABB(Vector3(-k.wide / 2.0, 0, -k.long / 2.0), Vector3(k.wide, k.high, k.long)).grow(0.5)
		var back := x.affine_inverse()
		var p: Variant = box.intersects_segment(back * a, back * b)
		if p != null:
			var s := a.distance_to(x * (p as Vector3)) / a.distance_to(b)
			if s < best:
				best = s
				normal = Vector3.ZERO
				what = "car"
	if what == "" and r.age < LIFE:
		r.at = b
		return false
	if what != "":
		hits[what] += 1
		if what == "car":
			hit_at = clock
		var t0 := Time.get_ticks_usec()
		jet.game.explosions.blow(a.lerp(b, best), RADIUS, 1.0, normal)
		SlowFrames.note("jet, blast", t0)
	return true


## Where it would hit: a body, or the ground as far as it is known; then the world gets ready there.
func _look(t: Transform3D) -> void:
	var from := t * Jet.NOSE
	var way := _way(t).normalized()
	_ray.from = from
	_ray.to = from + way * AIM_M
	var h := get_world_3d().direct_space_state.intersect_ray(_ray)
	var far := from.distance_to(h.position) if h else AIM_M
	var found := not h.is_empty()
	var world := jet.game.world
	# beyond what is loaded: as high as the last ground that is known
	var ground := jet._ground
	var m := 60.0
	while m < far:
		var p := from + way * m
		var y := world.height_at(p)
		if not is_nan(y):
			ground = y
		if p.y < ground and world.index.tiles.has(WorldOrigin.tile_at(p)):
			far = m - 20.0
			found = true
			break
		m += 40.0
	aim = from + way * far if found else Vector3.INF
	var near := aim if found and far < LOAD_M and jet.over <= 0.0 else Vector3.INF
	world.aim = near
	_watch(near)


## Every picture.
func show_at(t: Transform3D, dt: float, playing: bool) -> void:
	var m := _tracers.multimesh
	var eye := jet.game.camera.global_position
	_tracers.global_transform = Transform3D.IDENTITY
	var n := mini(rounds.size(), TRACERS) if playing else 0
	# the rounds stand at the last physics step, the jet is drawn between two
	var late := (Engine.get_physics_interpolation_fraction() - 1.0) / Engine.physics_ticks_per_second
	for i in n:
		var r := rounds[i]
		var z := -r.v.normalized()
		var long := minf(r.v.length() * r.age * 0.6, 45.0)     # the end stays well ahead of the pilot
		var wide := clampf((r.at + z * long).distance_to(eye) * 0.005, 0.03, 1.5)
		var x := z.cross(Vector3.UP).normalized() if absf(z.y) < 0.99 else Vector3.RIGHT
		m.set_instance_transform(i, Transform3D(Basis(x * wide, z.cross(x) * wide, z * maxf(long, 0.1)), r.at + r.v * late))
	m.visible_instance_count = n
	_flash_left -= dt
	_flash.visible = playing and _flash_left > 0.0 and fires
	_light.visible = _flash.visible
	if _flash.visible:
		_flash.global_transform = t * Transform3D(Basis(Vector3.FORWARD, randf() * TAU).scaled(Vector3.ONE * randf_range(0.8, 1.4)), MUZZLE)
		_light.global_position = t * (MUZZLE + Vector3(-0.3, 0.2, -1.0))
		_light.light_energy = randf_range(3.0, 6.0)
