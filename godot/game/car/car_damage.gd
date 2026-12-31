class_name CarDamage
extends Node3D
## What blows do to the car: they bend its body (car_cage.gd), loosen and tear off its parts, break lamps and glass and,
## if wanted, spoil steering, engine and tyres. It stands in the world, not on the car: torn off parts lie here.
##
## It works with any body: a mesh node with one of the names below is a part, the rest only bends. The origin of a
## part is its hinge or its fixing. What a blow is worth is its speed change in m/s, less with the distance.

enum { OFF, LOOKS, FULL }

## name -> [blow that loosens it, blow that tears it off, axis it swings on (sign: the way it opens), most (rad), kg]
const PARTS := {
	"bonnet": [5.0, 15.0, Vector3(1, 0, 0), 1.15, 14.0], "boot": [5.0, 15.0, Vector3(-1, 0, 0), 1.2, 14.0],
	"door_fl": [5.0, 12.0, Vector3(0, -1, 0), 1.1, 24.0], "door_fr": [5.0, 12.0, Vector3(0, 1, 0), 1.1, 24.0],
	"door_rl": [5.0, 12.0, Vector3(0, -1, 0), 1.1, 22.0], "door_rr": [5.0, 12.0, Vector3(0, 1, 0), 1.1, 22.0],
	"bumper_front": [4.0, 9.0, Vector3(0, 0, 1), 0.12, 6.0], "bumper_rear": [4.0, 9.0, Vector3(0, 0, 1), 0.12, 6.0],
	"wing_fl": [99.0, 16.0, Vector3.ZERO, 0.0, 5.0], "wing_fr": [99.0, 16.0, Vector3.ZERO, 0.0, 5.0],
	"mirror_l": [99.0, 3.0, Vector3.ZERO, 0.0, 1.0], "mirror_r": [99.0, 3.0, Vector3.ZERO, 0.0, 1.0],
	"spoiler": [99.0, 8.0, Vector3.ZERO, 0.0, 3.0], "exhaust": [99.0, 9.0, Vector3.ZERO, 0.0, 5.0],
}
const LAMPS := ["headlight_l", "headlight_r", "taillight_l", "taillight_r"]
const PANES := ["windscreen", "rear_window", "window_fl", "window_fr", "window_rl", "window_rr"]
const LAMP_BLOW := 3.0
const PANE_CRACK := 3.5                ## the windscreen first cracks; the others are gone at once
const PANE_BLOW := 7.0
const REACH := 0.95                    ## metres from the blow at which a part feels a third of it
const LEAST := 1.2                     ## slower blows leave no mark
const PIECES := 12

var car: Car
var body: CarBody
var sound: CarSound
var mode := FULL
var cage := CarCage.new()
var broken := {}                       ## name of a part, lamp or pane -> true
var hurt := false                      ## the driving is spoilt
var _parts := {}                       ## name -> {node, home, parent, mid, wear, open, turn, state}
var _bent := []                        ## [source material, the bent one]
var _pieces: Array[RigidBody3D] = []
var _ahead: Array[GeometryInstance3D] = []
var _drawn := 0
var _dark: ShaderMaterial               ## of a broken lamp
var _steam: CPUParticles3D

## Made once and kept: a material that is new at the first blow is compiled then, and the picture stands still.
static var _crack: StandardMaterial3D
static var _shard: BoxMesh
static var _puff: QuadMesh

signal spoilt                          ## the first time the driving suffers


func _init(c: Car, b: CarBody, s: CarSound = null) -> void:
	car = c
	body = b
	sound = s
	car.struck_all.connect(_on_blow)
	car.placed.connect(repair)
	WorldOrigin.shifted.connect(_on_shifted)
	_make()
	var dark := StandardMaterial3D.new()
	dark.albedo_color = Color(0.05, 0.05, 0.055)
	dark.roughness = 0.6
	_dark = cage.bend(dark, false)
	bind()


static func _make() -> void:
	if _crack:
		return
	_crack = StandardMaterial3D.new()
	_crack.albedo_color = Color(0.72, 0.76, 0.78, 0.55)
	_crack.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_crack.render_priority = CarShade.ON_GLASS
	_crack.roughness = 0.8
	var n := FastNoiseLite.new()
	n.noise_type = FastNoiseLite.TYPE_CELLULAR
	n.frequency = 0.05
	n.cellular_return_type = FastNoiseLite.RETURN_DISTANCE2_SUB
	var t := NoiseTexture2D.new()
	t.noise = n
	t.invert = true
	_crack.albedo_texture = t
	_crack.uv1_triplanar = true
	_crack.uv1_scale = Vector3.ONE * 2.0
	_shard = BoxMesh.new()
	_shard.size = Vector3(0.012, 0.004, 0.015)
	_shard.material = StandardMaterial3D.new()
	_shard.material.albedo_color = Color(0.75, 0.85, 0.88)
	_shard.material.roughness = 0.1
	_puff = QuadMesh.new()
	_puff.size = Vector2(0.5, 0.5)
	var mat := StandardMaterial3D.new()
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.render_priority = CarShade.SMOKE_BEFORE
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.vertex_color_use_as_albedo = true
	mat.billboard_keep_scale = true      # puffs not born yet have the scale 0
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var g := GradientTexture2D.new()
	g.fill = GradientTexture2D.FILL_RADIAL
	g.fill_from = Vector2(0.5, 0.5)
	g.fill_to = Vector2(0.5, 0.0)
	g.gradient = Gradient.new()
	g.gradient.colors = PackedColorArray([Color(1, 1, 1, 0.28), Color(1, 1, 1, 0)])
	mat.albedo_texture = g
	_puff.material = mat


## Draws one of each thing that only a blow brings into the picture, too small to be seen, in the first pictures of the
## world: the card's programs for them are then made behind the loading screen. ShaderWarmup is not enough, its little
## picture has other effects switched on, and for the card that is another program.
func draw_ahead() -> void:
	for n in _ahead:
		n.queue_free()
	var out: Array[GeometryInstance3D] = []
	for m: Mesh in [_shard, _puff]:
		var p := CPUParticles3D.new()
		p.mesh = m
		p.amount = 4
		p.gravity = Vector3.ZERO
		p.initial_velocity_max = 0.0
		p.preprocess = 0.5
		out.append(p)
	if _parts.has("windscreen"):
		# the pane's own mesh: a program also depends on what the mesh stores for each point
		var w: Node3D = _parts.windscreen.node
		for mi: Node in [w] + w.find_children("*", "MeshInstance3D", true, false):
			if mi is MeshInstance3D and mi.mesh:
				var pane := MeshInstance3D.new()
				pane.mesh = mi.mesh
				pane.material_override = _crack
				out.append(pane)
	for n in out:
		n.scale = Vector3.ONE * 0.001
		n.extra_cull_margin = 1000.0           # also when the camera looks elsewhere
		add_child(n)
	_ahead = out
	_drawn = 0


func _ready() -> void:
	draw_ahead()
	Graphics.changed.connect(func(_key: String) -> void: draw_ahead())     # other effects, other programs


## Takes the body as it is now; again when the car got another model.
func bind() -> void:
	if _parts:
		repair()
	_parts.clear()
	var done := {}                     # source material -> bent one
	for m: Array in _bent:
		done[m[0]] = m[1]
	for mi: MeshInstance3D in body.find_children("*", "MeshInstance3D", true, false):
		if mi.mesh == null or body.wheels.any(func(w: Node3D) -> bool: return w == mi or w.is_ancestor_of(mi)):
			continue
		CarCage.set_place(mi, _in_car(mi))
		if mi.material_override is StandardMaterial3D:
			mi.material_override = _bend(mi.material_override, done)
		elif mi.material_override == null:
			for i in mi.mesh.get_surface_count():
				var m := mi.get_active_material(i)
				if m is StandardMaterial3D:
					mi.set_surface_override_material(i, _bend(m, done))
	for k: String in PARTS.keys() + LAMPS + PANES:
		var n := body.find_child(k, true, false) as Node3D
		if n:
			_parts[k] = {"node": n, "home": n.transform, "parent": n.get_parent(), "mid": _box(n).get_center(), "wear": 0.0,
					"open": 0.0, "turn": 0.0, "loose": false}
	if is_inside_tree():
		draw_ahead()


func _bend(from: StandardMaterial3D, done: Dictionary) -> Material:
	if not done.has(from):
		done[from] = cage.bend(from, "paint" in from.resource_name.to_lower() or from == body._mats.get("paint"))
		_bent.append([from, done[from]])
	return done[from]


## Where a node lies in the car's axes, with all doors shut.
func _in_car(n: Node3D) -> Transform3D:
	var t := Transform3D.IDENTITY
	while n != body and n != null:
		t = n.transform * t
		n = n.get_parent() as Node3D
	return t


## The space a node and what hangs on it takes, in the car's axes.
func _box(n: Node3D) -> AABB:
	var out := AABB(_in_car(n).origin, Vector3.ZERO)
	var first := true
	for m: Node in [n] + n.find_children("*", "MeshInstance3D", true, false):
		if m is MeshInstance3D and m.mesh:
			var b: AABB = _in_car(m) * m.mesh.get_aabb()
			out = b if first else out.merge(b)
			first = false
	return out


# ---------------------------------------------------------------- a blow
## `a` and `b`: the ends of what touched, in the car's axes; `change`: of the car's speed there (m/s), the way it was pushed.
func _on_blow(a: Vector3, b: Vector3, change: Vector3) -> void:
	var v := change.length()
	if mode == OFF or v < LEAST:
		return
	var way := change / v
	if way.y > 0.75 and maxf(a.y, b.y) < 0.45:
		if v < 5.0:
			return                         # the underside on a hump
		v *= 0.4
	cage.push(a, b, way, clampf((v - LEAST) * 0.034, 0.01, 0.5))
	# what collides gets shorter with it, so that the next wall is not met half a metre too early
	car.crush(maxf(cage.at(Vector3(0, 0.55, -1.95)).z, 0.0) * 0.8, maxf(-cage.at(Vector3(0, 0.55, 1.95)).z, 0.0) * 0.8)
	var mid := (a + b) / 2.0
	for k: String in _parts:
		var p: Dictionary = _parts[k]
		if broken.has(k):
			continue
		var near := Geometry3D.get_closest_point_to_segment(p.mid, a, b)
		var d: float = near.distance_to(p.mid) / REACH
		p.wear += v * exp(-d * d)
		if k in LAMPS:
			if p.wear > LAMP_BLOW:
				_break_lamp(k)
		elif k in PANES:
			if p.wear > PANE_BLOW or p.wear > PANE_CRACK and k != "windscreen":
				_break_pane(k)
			elif p.wear > PANE_CRACK:
				_dress(p.node, _crack)
		elif p.wear > PARTS[k][1]:
			_tear_off(k, change)
		elif p.wear > PARTS[k][0] and not p.loose:
			p.loose = true
			p.turn = 2.0
	if mode == FULL:
		_spoil(mid, v)


func _break_lamp(k: String) -> void:
	broken[k] = true
	_dress(_parts[k].node, _dark)
	_shards(_parts[k].mid, 14)


func _break_pane(k: String) -> void:
	broken[k] = true
	_parts[k].node.visible = false
	_shards(_parts[k].mid, 40)
	if sound:
		sound.shot(sound._any("hit_glass"), _parts[k].mid, 0.5)


## Another material on a node; what it had is kept for the repair.
func _dress(n: Node3D, m: Material) -> void:
	for mi: Node in [n] + n.find_children("*", "MeshInstance3D", true, false):
		if mi is MeshInstance3D:
			if not mi.has_meta("whole"):
				mi.set_meta("whole", [mi.material_override])
			mi.material_override = m


func _undress(n: Node) -> void:
	for mi: Node in [n] + n.find_children("*", "MeshInstance3D", true, false):
		if mi.has_meta("whole"):
			(mi as MeshInstance3D).material_override = mi.get_meta("whole")[0]
			mi.remove_meta("whole")


func _tear_off(k: String, change: Vector3) -> void:
	broken[k] = true
	var p: Dictionary = _parts[k]
	var n: Node3D = p.node
	var box := _box(n)
	var size := box.size.max(Vector3.ONE * 0.05) * 0.9
	var rb := RigidBody3D.new()
	rb.mass = PARTS[k][4]
	rb.collision_layer = Car.LOOSE
	rb.collision_mask = Car.GROUND | Car.LOOSE | Car.FIXED
	rb.angular_damp = 0.8
	rb.linear_damp = 0.15
	rb.set_meta("stuff", "plastic" if k.begins_with("bumper") or k.begins_with("mirror") else "metal")
	var cs := CollisionShape3D.new()
	cs.shape = BoxShape3D.new()
	cs.shape.size = size
	rb.add_child(cs)
	add_child(rb)
	rb.add_collision_exception_with(car)   # it would shoot out of the car's own box
	rb.global_transform = body.global_transform * Transform3D(Basis.IDENTITY, box.get_center())
	n.reparent(rb)
	var arm := car.global_basis * (box.get_center() - car.center_of_mass)
	rb.linear_velocity = car.linear_velocity + car.angular_velocity.cross(arm) - car.global_basis * change * 0.25 \
			+ car.global_basis * Vector3(signf(box.get_center().x) * 1.2, 1.5, 0)
	rb.angular_velocity = Vector3(randf_range(-4, 4), randf_range(-3, 3), randf_range(-4, 4))
	_pieces.append(rb)
	if _pieces.size() > PIECES:
		_pieces.pop_front().visible = false        # kept for the repair, only out of sight
	if sound:
		sound.shot(sound._any("hit_plastic" if k.begins_with("bumper") else "hit_metal"), box.get_center(), 0.6)


## Steering, tyres and engine: always enough left to drive on slowly.
func _spoil(at: Vector3, v: float) -> void:
	for w in car.wheels:
		var hub := w.hub - Vector3(0, 0.2, 0)
		var d := hub.distance_to(at) / 0.8
		var here := v * exp(-d * d)
		if here > 2.5:
			# pushed towards the back the wheel turns out, from the side it turns in
			w.toe = clampf(w.toe + randf_range(0.4, 1.0) * here * 0.0045 * signf(hub.x) * (-1.0 if absf(at.x) > 0.8 else 1.0), -0.09, 0.09)
		if here > 9.0:
			w.flat = true
	if at.z < -1.2 and v > 5.0:
		car.engine.health = maxf(car.engine.health - (v - 5.0) * 0.035, 0.4)
	var now := car.engine.health < 0.9 or car.wheels.any(func(w: Tyre) -> bool: return w.flat or absf(w.toe) > 0.015)
	if now and not hurt:
		hurt = true
		spoilt.emit()


# ---------------------------------------------------------------- small things that fly
func _shards(at: Vector3, n: int) -> void:
	var p := CPUParticles3D.new()
	p.mesh = _shard
	p.amount = n
	p.one_shot = true
	p.explosiveness = 0.95
	p.lifetime = 1.1
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(0.25, 0.15, 0.15)
	p.direction = Vector3(0, 1, 0)
	p.spread = 80.0
	p.initial_velocity_min = 0.8
	p.initial_velocity_max = 3.5
	p.angle_max = 360.0
	p.particle_flag_rotate_y = true
	add_child(p)
	p.global_position = body.global_transform * at
	p.emitting = true
	p.finished.connect(p.queue_free)


func _smoke(on: bool) -> void:
	if on and _steam == null:
		_steam = CPUParticles3D.new()
		_steam.mesh = _puff
		_steam.amount = 26
		_steam.lifetime = 1.8
		_steam.local_coords = false
		_steam.direction = Vector3.UP
		_steam.spread = 18.0
		_steam.gravity = Vector3(0, 0.8, 0)
		_steam.initial_velocity_min = 0.5
		_steam.initial_velocity_max = 1.2
		_steam.scale_amount_min = 0.7
		_steam.scale_amount_max = 2.0
		_steam.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
		_steam.emission_box_extents = Vector3(0.4, 0.02, 0.1)
		var fade := Gradient.new()
		fade.colors = PackedColorArray([Color(0.85, 0.87, 0.9, 0.9), Color(0.8, 0.82, 0.85, 0)])
		_steam.color_ramp = fade
		_steam.position = Vector3(0, 0.95, -1.55)
		body.add_child(_steam)
	if _steam:
		if _steam.emitting != on:
			_steam.emitting = on
		var day := lerpf(0.10, 0.85, smoothstep(5.5, 8.0, Sound.hour) * (1.0 - smoothstep(18.0, 20.5, Sound.hour)))
		_steam.color = Color(day, day, day)


# ---------------------------------------------------------------- every picture
## After CarBody.pose, which puts the wheels where the suspension has them.
func update(dt: float) -> void:
	if _ahead and not get_viewport().disable_3d:
		_drawn += 1
		for n in _ahead:
			n.global_position = body.global_position + Vector3(0, 0.6, 0)
			if _drawn > 20:
				n.queue_free()
		if _drawn > 20:
			_ahead.clear()
	for m: Array in _bent:
		CarCage.follow(m[0], m[1])
	cage.update(dt)
	if mode == OFF:
		return
	for i in 4:
		var w := car.wheels[i]
		if w.toe != 0.0 or w.flat:
			var push := cage.at(w.hub - Vector3(0, 0.2, 0))
			body.wheels[i].position += (push * 0.5).limit_length(0.10) - Vector3(0, 0.035 if w.flat else 0.0, 0)
			body.wheels[i].rotation.z = clampf(w.toe * 1.6, -0.14, 0.14)
	for l in body.get_children():
		if l is SpotLight3D and broken.has("headlight_l" if l.position.x < 0.0 else "headlight_r"):
			l.light_energy = 0.0
	_smoke(mode == FULL and car.engine.health < 0.75)
	_swing(minf(dt, 0.03))


## Loose lids and doors: gravity, wind and what the car does move them.
func _swing(dt: float) -> void:
	for k: String in _parts:
		var p: Dictionary = _parts[k]
		if not p.loose or broken.has(k):
			continue
		var most: float = PARTS[k][3]
		var push := 0.0
		var v := car.speed
		if k == "bonnet":
			push = -7.0 * cos(p.open) + v * absf(v) * 0.022 - car.acc.y * 0.5
		elif k == "boot":
			push = -5.0 * cos(p.open) - car.acc.y * 0.4 + car.acc.z * 0.5
		elif k.begins_with("door"):
			# it stays behind when the car turns or pulls away; the wind shuts it
			push = car.acc.x * (0.8 if k.ends_with("l") else -0.8) + car.acc.z * p.open * 0.6 - v * absf(v) * 0.012 * p.open + 0.3
		else:
			push = sin(Time.get_ticks_msec() * 0.03) * clampf(absf(v) * 2.0, 0.0, 40.0) + (0.10 - p.open) * 200.0
		p.turn += (push - p.turn * 0.9) * dt
		p.open += p.turn * dt
		if p.open < 0.0 or p.open > most:
			p.open = clampf(p.open, 0.0, most)
			if absf(p.turn) > 1.5 and sound and most > 0.5:
				sound.shot(sound._any("hit_metal"), p.mid, clampf(absf(p.turn) * 0.06, 0.05, 0.35))
			p.turn *= -0.3
			if k == "bonnet" and p.open >= most and v > 28.0:
				_tear_off(k, Vector3(0, 0, -8))
				continue
		var n: Node3D = p.node
		n.transform = p.home * Transform3D(Basis(PARTS[k][2].normalized(), p.open), Vector3.ZERO)


## As new.
func repair() -> void:
	for k: String in _parts:
		var p: Dictionary = _parts[k]
		if not is_instance_valid(p.node) or not is_instance_valid(p.parent):
			continue                       # the body has another model now
		var n: Node3D = p.node
		if n.get_parent() != p.parent:
			n.reparent(p.parent, false)
		n.transform = p.home
		n.visible = true
		_undress(n)
		p.wear = 0.0
		p.open = 0.0
		p.turn = 0.0
		p.loose = false
	for rb in find_children("*", "RigidBody3D", false, false):
		rb.queue_free()
	_pieces.clear()
	for l in body.get_children():
		if l is SpotLight3D and l.light_energy == 0.0:
			l.light_energy = 14.0
	broken.clear()
	hurt = false
	cage.clear()
	car.crush(0.0, 0.0)
	for w in car.wheels:
		w.toe = 0.0
		w.flat = false
	car.engine.health = 1.0
	_smoke(false)


func set_mode(m: int) -> void:
	if m < mode:
		repair()
	mode = m


func _on_shifted(delta: Vector3) -> void:
	for rb: RigidBody3D in find_children("*", "RigidBody3D", false, false):
		var t := rb.global_transform
		t.origin += delta
		rb.global_transform = t
		PhysicsServer3D.body_set_state(rb.get_rid(), PhysicsServer3D.BODY_STATE_TRANSFORM, t)
