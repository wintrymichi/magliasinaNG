class_name RaceGate
extends Node3D
## What stands at the road for a race: the arch of the start and of the finish, two posts at a checkpoint. Only drawn, the car
## goes through them. The posts look for the walls and the ground beside the road once the map is there.

enum {START, CHECK, FINISH}

const TOP := 5.4
const SEE_M := 700.0

var gate: Dictionary
var _kind := CHECK
var _posts: Array[Node3D] = []
var _beam: Node3D
var _done := false
var _wait := 0.0
var _flags: StandardMaterial3D


func _init(g: Dictionary, kind: int, text := "") -> void:
	gate = g
	_kind = kind
	var half := maxf(g.r - 1.2, 3.2)
	for side: float in [-1.0, 1.0]:
		var p := _post(side, text)
		p.position = Vector3(side * half, 0, 0)
		add_child(p)
		_posts.append(p)
	if kind != CHECK:
		_beam = Node3D.new()
		add_child(_beam)
		_make_beam(text)
		_span()


static func mat(c: Color, glow := 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 0.55
	if glow > 0.0:
		m.emission_enabled = true
		m.emission = c
		m.emission_energy_multiplier = glow
	return m


static func box(to: Node3D, size: Vector3, at: Vector3, m: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new()
	b.size = size
	mi.mesh = b
	mi.material_override = m
	mi.position = at
	to.add_child(mi)
	return mi


func _colour() -> Color:
	return UiTheme.ORANGE if _kind != FINISH else Color("1b1d20")


func _post(side: float, text: String) -> Node3D:
	var n := Node3D.new()
	if _kind == CHECK:
		var pole := mat(Color(0.86, 0.87, 0.88))
		box(n, Vector3(0.06, 3.9, 0.06), Vector3(0, 0.95, 0), pole)
		_flags = _flags if _flags else mat(UiTheme.ORANGE, 0.55)
		# a feather flag, outwards of the pole
		box(n, Vector3(0.62, 1.9, 0.02), Vector3(side * 0.35, 1.9, 0), _flags)
		for s: float in [1.0, -1.0]:
			_letters(n, text, 0.0045, Vector3(side * 0.35, 2.1, 0.02 * s), s)
		return n
	# a square truss, on a foot that reaches into sloping ground
	var steel := mat(Color(0.62, 0.64, 0.66))
	steel.metallic = 0.7
	for x: float in [-0.17, 0.17]:
		for z: float in [-0.17, 0.17]:
			box(n, Vector3(0.05, TOP + 1.5, 0.05), Vector3(x, (TOP - 1.5) / 2.0, z), steel)
	for i in 8:
		var y := i * TOP / 8.0 + TOP / 16.0
		for k in 2:
			for s: float in [-0.17, 0.17]:
				var b := box(n, Vector3(0.03, 0.74, 0.03), Vector3(0 if k == 0 else s, y, s if k == 0 else 0.0), steel)
				b.rotation[2 if k == 0 else 0] = 0.46 * (1 if i % 2 == 0 else -1)
	box(n, Vector3(0.46, 1.1, 0.46), Vector3(0, 0.45, 0), mat(_colour()))
	return n


func _letters(to: Node3D, text: String, size: float, at: Vector3, facing: float) -> Label3D:
	var l := Label3D.new()
	l.text = text
	l.font = UiTheme.font(800)
	l.font_size = 96
	l.outline_size = 0
	l.pixel_size = size
	l.double_sided = false
	l.position = at
	l.rotation.y = 0.0 if facing > 0.0 else PI
	l.modulate = UiTheme.PAPER
	l.shaded = false
	to.add_child(l)
	return l


func _make_beam(text: String) -> void:
	# seen from both sides; the player comes from +z
	for s: float in [1.0, -1.0]:
		_letters(_beam, text, 0.0075, Vector3(0, TOP - 0.42, 0.21 * s), s)


## The banner between the two posts as they stand now, level at the height of the higher one.
func _span() -> void:
	for c in _beam.get_children():
		if c is MeshInstance3D:
			_beam.remove_child(c)
			c.queue_free()
	var a := _posts[0].position
	var b := _posts[1].position
	var w := b.x - a.x
	_beam.position = Vector3((a.x + b.x) / 2.0, maxf(a.y, b.y), 0)
	box(_beam, Vector3(w + 0.5, 0.95, 0.36), Vector3(0, TOP - 0.42, 0), mat(_colour()))
	# the chequered edge, two rows
	var n := maxi(8, roundi(w / 0.24)) / 2 * 2
	var white := mat(Color(0.92, 0.92, 0.9))
	var black := mat(Color(0.05, 0.05, 0.055))
	for i in n:
		for k in 2:
			box(_beam, Vector3((w + 0.5) / n, 0.16, 0.38), Vector3((i + 0.5) / n * (w + 0.5) - (w + 0.5) / 2.0, TOP - 0.98 - k * 0.16, 0),
					white if (i + k) % 2 == 0 else black)
	for i in 2:
		_posts[i].scale.y = (TOP + 1.5 + _beam.position.y - _posts[i].position.y) / (TOP + 1.5)
	if _done:
		_line(w)


## The line on the road.
func _line(w: float) -> void:
	var img := Image.create(64, 8, false, Image.FORMAT_RGBA8)
	for x in 64:
		for y in 8:
			img.set_pixel(x, y, Color.WHITE if _kind == START or (x / 2 + y / 4) % 2 == 0 else Color(0.03, 0.03, 0.03))
	var d := Decal.new()
	d.texture_albedo = ImageTexture.create_from_image(img)
	d.size = Vector3(w - 0.4, 3.0, 0.5 if _kind == START else 1.0)
	d.position = Vector3(_beam.position.x, 0, 0)
	d.cull_mask = 1
	add_child(d)


## The next one shines, the one after it does not.
func light(on: bool) -> void:
	if _flags:
		_flags.albedo_color = UiTheme.ORANGE if on else UiTheme.BLUE
		_flags.emission = _flags.albedo_color
		_flags.emission_energy_multiplier = 0.9 if on else 0.15


func stand() -> void:
	global_position = WorldOrigin.to_scene(gate.tile, gate.p)
	rotation = Vector3(0, gate.yaw, 0)


func _physics_process(dt: float) -> void:
	stand()
	if _done:
		return
	_wait -= dt
	var cam := get_viewport().get_camera_3d()
	if _wait > 0.0 or cam == null or cam.global_position.distance_to(global_position) > SEE_M * 0.5:
		return
	_wait = 0.4
	var space := get_world_3d().direct_space_state
	var mid := _ground(space, Vector3.ZERO)
	if mid == INF:
		return
	_done = true
	for i in 2:
		var side := -1.0 if i == 0 else 1.0
		var x := absf(_posts[i].position.x)
		var from := to_global(Vector3(0, mid + 1.0, 0))
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(from, to_global(Vector3(side * (x + 0.5), mid + 1.0, 0)), Car.GROUND))
		if hit:
			x = maxf(absf(to_local(hit.position).x) - 0.5, 2.3)
		var y := _ground(space, Vector3(side * x, 0, 0))
		_posts[i].position = Vector3(side * x, y if y != INF else mid, 0)
	if _beam:
		_span()


func _ground(space: PhysicsDirectSpaceState3D, at: Vector3) -> float:
	var from := to_global(at + Vector3(0, 2.5, 0))
	var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(from, from - Vector3(0, 8, 0), Car.GROUND))
	return to_local(hit.position).y if hit else INF
