class_name BikeRider
extends Node3D
## The rider: hands on the grips, feet on the pegs or on the road, weight where the physics have it; and, thrown off, a body of
## eleven pieces held together by joints. The pieces come from godot/bikes/rider.py and hang from their joint, down is -Y, ahead -Z.

const FILE := "res://bike/models/rider.glb"
const ARM := Vector2(0.285, 0.255)
const WRIST := 0.090                     ## m from the wrist to the middle of the grip
const LEG := Vector2(0.425, 0.425)
const SHOULDER := Vector3(0.185, 0.405, 0.005)
const NECK := Vector3(0, 0.505, 0.0)
const HIP := Vector3(0.088, -0.030, 0.0)
const SOLE := 0.088                      ## m from the ankle to the ground
const MASSES := {"hips": 14.0, "chest": 24.0, "head": 6.0, "arm_u": 2.4, "arm_l": 2.0, "leg_u": 8.0, "leg_l": 4.5}

static var _scene: PackedScene

var parts := {}                          ## name, the left ones with _l -> Node3D
var bodies := {}                         ## when thrown off: name -> RigidBody3D
var head_at := Transform3D.IDENTITY      ## in the scene: for the view from the helmet
var _mats := {}
var _down := 0.0                         # how far the left foot is down
var _look := 0.0


func _init() -> void:
	if _scene == null:
		_scene = load(FILE)
	_mats = BikeBody.materials()
	var all := _scene.instantiate()
	for n: Node3D in all.get_children():
		for left: bool in [false, true] if "_" in str(n.name) or n.name == "hand" or n.name == "foot" else [false]:
			var root := Node3D.new()
			var mi := n.duplicate()
			mi.transform = Transform3D.IDENTITY
			if left:
				mi.scale.x = -1.0
			root.name = str(n.name) + ("_l" if left else "")
			root.add_child(mi)
			add_child(root)
			BikeBody.dress(root, _mats)
			parts[str(root.name)] = root
	all.free()


func _ready() -> void:
	WorldOrigin.shifted.connect(func(d: Vector3) -> void:
		for b: RigidBody3D in bodies.values():
			b.global_position += d)


func repaint(c: Color) -> void:
	_mats.paint.albedo_color = c


## A limb that hangs along `down`, its front towards `ahead`.
static func _hang(at: Vector3, down: Vector3, ahead: Vector3) -> Transform3D:
	var y := -down.normalized()
	var z := -(ahead.slide(y)).normalized()
	return Transform3D(Basis(y.cross(z), y, z), at)


## Two bones from `a` that reach `b`; the joint between goes towards `bend`. Returns the joint.
static func _reach(a: Vector3, b: Vector3, l: Vector2, bend: Vector3) -> Vector3:
	var d := b - a
	var far := clampf(d.length(), absf(l.x - l.y) + 0.02, l.x + l.y - 0.004)
	var on := d.normalized()
	var x := (far * far + l.x * l.x - l.y * l.y) / (2.0 * far)
	return a + on * x + bend.slide(on).normalized() * sqrt(maxf(l.x * l.x - x * x, 0.0))


## Sits on the bike. All in the bike's axes (this node lies in BikeBody).
func pose(m: BikeMover, body: BikeBody, dt: float) -> void:
	var s := m.spec
	var up := absf(m.tilt) * clampf(absf(m.rider.z) / 0.15, 0.0, 1.0)          # off the seat
	_down = move_toward(_down, m.feet, dt * 4.0)
	var low := smoothstep(0.45, 0.70, s.back)       # bars down at the fork: the arms leave less room to the back, the back lies lower
	var behind := maxf(m.rider.z, 0.0) * lerpf(1.0, 0.30, low) + minf(m.rider.z, 0.0) * lerpf(1.0, 0.7, low)
	var hips := s.seat + Vector3(m.rider.x * 0.85, 0.095 + 0.10 * up * (1.0 - 0.6 * low), 0) + Vector3(0, m.rider.y * 0.25, behind)
	hips.z += 0.07 * low * m.tuck
	hips.x -= 0.03 * _down
	var bow := s.back + m.tuck * lerpf(0.55 * (0.95 - s.back), 1.24 - s.back, low) + 0.30 * clampf(-m.rider.z / 0.23, 0.0, 1.0) - lerpf(0.10, 0.25, low) * clampf(m.rider.z / 0.23, 0.0, 1.0)
	var aside := clampf(-m.rider.x * 1.6, -0.3, 0.3)
	parts.hips.transform = Transform3D(Basis(Vector3.BACK, aside * 0.5) * Basis(Vector3.RIGHT, -bow * 0.45), hips)
	# the grips say how far the chest must come forward
	var grip := [body.turned * s.grips, body.turned * (s.grips * Vector3(-1, 1, 1))]
	var chest := Transform3D(Basis(Vector3.BACK, aside) * Basis(Vector3.RIGHT, -bow), hips + parts.hips.basis * Vector3(0, 0.11, 0))
	for i in 3:
		var far := maxf((chest * SHOULDER).distance_to(_wrist(grip[0], chest * SHOULDER)), (chest * (SHOULDER * Vector3(-1, 1, 1))).distance_to(_wrist(grip[1], chest * (SHOULDER * Vector3(-1, 1, 1)))))
		if far > ARM.x + ARM.y - 0.02:
			bow += (far - ARM.x - ARM.y + 0.02) / 0.40
			chest.basis = Basis(Vector3.BACK, aside) * Basis(Vector3.RIGHT, -bow)
	parts.chest.transform = chest
	# the head stays level with the road ahead, and looks into the bend
	_look = lerpf(_look, clampf(-m.lean * 0.45 - m.bars * 0.5, -0.5, 0.5), 1.0 - exp(-dt * 6.0))
	var level := Basis(Vector3.BACK, m.lean * 0.45) * Basis(Vector3.RIGHT, -0.12 - 0.15 * m.tuck - clampf(m.nose, -0.5, 0.8) * 0.7) * Basis(Vector3.UP, _look)
	parts.head.transform = Transform3D(level, chest * NECK)
	head_at = parts.head.transform
	for side: int in [1, -1]:
		var l := "" if side > 0 else "_l"
		var flip := Vector3(side, 1, 1)
		var from := chest * (SHOULDER * flip)
		var g: Vector3 = grip[0 if side > 0 else 1]
		var wrist := _wrist(g, from)
		var elbow := _reach(from, wrist, ARM, Vector3(side * 0.9, -0.55, 0.35))
		parts["arm_u" + l].transform = _hang(from, elbow - from, Vector3(0, 0.3, -1))
		parts["arm_l" + l].transform = _hang(elbow, wrist - elbow, Vector3(0, 1, -0.4))
		parts["hand" + l].transform = _hang(wrist, g - wrist, Vector3(0, 1, 0.1))
		# legs: knees at the tank, the inner one out in a bend; one foot on the road at the lights
		var hip: Vector3 = parts.hips.transform * (HIP * flip)
		var open := 0.25 + 1.6 * clampf(side * m.lean - 0.35, 0.0, 0.5)
		var ankle := s.pegs * flip + Vector3(0, SOLE + 0.012, 0.085)
		var toes := Vector3(side * 0.12, -0.12, -1)
		if side < 0 and _down > 0.0:
			var floor_y := SOLE + 0.27 * sin(m.lean)
			var ground := Vector3(-0.27, floor_y, s.seat.z - 0.16)
			var w := smoothstep(0.0, 1.0, _down)
			ankle = ankle.lerp(ground, w) + Vector3(-0.10, 0.03, 0) * sin(PI * w)
			toes = toes.lerp(Vector3(-0.25, 0, -1), w)
		var knee := _reach(hip, ankle, LEG, Vector3(side * open, 0.45, -1))
		var end := knee + (ankle - knee).normalized() * LEG.y
		parts["leg_u" + l].transform = _hang(hip, knee - hip, Vector3(0, 0.4, -1))
		parts["leg_l" + l].transform = _hang(knee, end - knee, Vector3(side * 0.1, 0.25, -1))
		var z := -toes.normalized()
		var x := Vector3.UP.cross(z).normalized()
		parts["foot" + l].transform = Transform3D(Basis(x, z.cross(x), z), end)


## The hand comes to the grip from the elbow's side: a little above and behind it.
static func _wrist(grip: Vector3, shoulder: Vector3) -> Vector3:
	return grip + ((shoulder - grip).normalized() + Vector3(0, 0.25, 0.25)).normalized() * WRIST


# ---------------------------------------------------------------- off the bike
## Thrown off with this speed: from now on the physics have the pieces. This node must lie in `home`, which does not move with the bike.
func let_go(velocity: Vector3, spin: Vector3, home: Node3D) -> void:
	var at := {}
	for n: String in parts:
		at[n] = parts[n].global_transform.orthonormalized()
	get_parent().remove_child(self)
	home.add_child(self)
	global_transform = Transform3D.IDENTITY
	for n: String in parts:
		parts[n].global_transform = at[n]
	var mid: Vector3 = at.chest.origin
	for n: String in MASSES:
		for l: String in ["", "_l"] if "_" in n else [""]:
			_body(n + l, n, at, velocity + spin.cross(at[n + l].origin - mid))
	_join("chest", "hips", at.chest.origin, 0.45, 0.35)
	_join("head", "chest", at.head.origin, 0.6, 0.6)
	for l: String in ["", "_l"]:
		_join("arm_u" + l, "chest", at["arm_u" + l].origin, 1.5, 0.9)
		_bend("arm_l" + l, "arm_u" + l, at["arm_l" + l], -2.5, 0.05)
		_join("leg_u" + l, "hips", at["leg_u" + l].origin, 1.1, 0.5)
		_bend("leg_l" + l, "leg_u" + l, at["leg_l" + l], -0.05, 2.4)


func _body(key: String, kind: String, at: Dictionary, v: Vector3) -> void:
	var b := RigidBody3D.new()
	b.mass = MASSES[kind]
	b.collision_layer = 0
	b.collision_mask = Car.GROUND | Car.FIXED | Car.RAILS
	b.continuous_cd = true
	b.can_sleep = false
	b.linear_damp = 0.05
	b.angular_damp = 1.2
	var mat := PhysicsMaterial.new()
	mat.friction = 0.55
	b.physics_material_override = mat
	var c := CollisionShape3D.new()
	match kind:
		"head":
			c.shape = SphereShape3D.new()
			c.shape.radius = 0.135
			c.position = Vector3(0, 0.13, -0.01)
		"chest":
			c.shape = BoxShape3D.new()
			c.shape.size = Vector3(0.34, 0.42, 0.22)
			c.position = Vector3(0, 0.23, 0)
		"hips":
			c.shape = BoxShape3D.new()
			c.shape.size = Vector3(0.31, 0.20, 0.22)
		_:
			c.shape = CapsuleShape3D.new()
			var long: float = {"arm_u": ARM.x, "arm_l": ARM.y + 0.08, "leg_u": LEG.x, "leg_l": LEG.y + SOLE}[kind]
			c.shape.radius = 0.050 if "arm" in kind else 0.062
			c.shape.height = long
			c.position = Vector3(0, -long / 2.0, 0)
	b.add_child(c)
	add_child(b)
	b.global_transform = at[key]
	b.linear_velocity = v
	bodies[key] = b


func _join(a: String, b: String, at: Vector3, swing: float, twist: float) -> void:
	var j := ConeTwistJoint3D.new()
	add_child(j)
	var down: Vector3 = bodies[a].global_basis.y
	j.global_transform = Transform3D(Basis(down, down.cross(bodies[a].global_basis.z).normalized(), bodies[a].global_basis.z).orthonormalized(), at)
	j.swing_span = swing
	j.twist_span = twist
	j.node_a = j.get_path_to(bodies[b])
	j.node_b = j.get_path_to(bodies[a])


## Elbow or knee: turns about the limb's x, within limits that count from how it is bent now.
func _bend(a: String, b: String, at: Transform3D, least: float, most: float) -> void:
	var j := HingeJoint3D.new()
	add_child(j)
	j.global_transform = Transform3D(Basis(at.basis.y, at.basis.z, at.basis.x), at.origin)
	var up: Basis = bodies[b].global_basis
	var now := atan2(-at.basis.y.dot(up.z), at.basis.y.dot(up.y))               # of the lower part against the upper
	j.set_flag(HingeJoint3D.FLAG_USE_LIMIT, true)
	j.set_param(HingeJoint3D.PARAM_LIMIT_LOWER, minf(least + now, -0.02))
	j.set_param(HingeJoint3D.PARAM_LIMIT_UPPER, maxf(most + now, 0.02))
	j.node_a = j.get_path_to(bodies[b])
	j.node_b = j.get_path_to(bodies[a])


## Draws the pieces where the physics have them.
func show_thrown() -> void:
	for n: String in bodies:
		parts[n].global_transform = bodies[n].get_global_transform_interpolated() if Engine.get_physics_interpolation_fraction() < 0.0 else bodies[n].global_transform
	for l: String in ["", "_l"]:
		parts["hand" + l].global_transform = parts["arm_l" + l].global_transform * Transform3D(Basis(), Vector3(0, -ARM.y, 0))
		parts["foot" + l].global_transform = parts["leg_l" + l].global_transform * Transform3D(Basis(), Vector3(0, -LEG.y, 0))
	head_at = parts.head.global_transform


func thrown() -> bool:
	return not bodies.is_empty()


func speed() -> float:
	return bodies.chest.linear_velocity.length() if bodies else 0.0


## Back on the bike.
func take_back(body: BikeBody) -> void:
	for n in get_children():
		if n is Joint3D or n is RigidBody3D:
			remove_child(n)
			n.queue_free()
	bodies.clear()
	if get_parent() != body:
		if get_parent():
			get_parent().remove_child(self)
		body.add_child(self)
	transform = Transform3D.IDENTITY
