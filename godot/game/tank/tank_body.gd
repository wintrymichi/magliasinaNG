class_name TankBody
extends Node3D
## The tank as it is drawn. The model is our own (godot/tank, made with code in Blender): hull, turret, gun (goes up and down), barrel (slides
## back), and one each of road wheel, idler, sprocket and link, which are set round both sides here.

const FILE := "res://tank/models/tank.glb"
const WEAR := "res://tank/models/tank_wear.png"
## The same numbers as in godot/tank/tank.py.
const TRACK_X := 1.43
const ROAD_Y := 0.424
const ROAD_R := 0.345
const ROAD_Z: Array[float] = [-2.36, -1.585, -0.81, -0.035, 0.74, 1.515, 2.29]
const IDLER := Vector3(-3.17, 0.80, 0.30)        ## z, y, radius
const SPROCKET := Vector3(3.17, 0.80, 0.32)
const RING := Vector3(0, 1.53, 0.20)
const TRUNNION := Vector3(0, 1.94, -1.22)
const MUZZLE_Z := -6.30
const PITCH := 0.158
const TOP_Y := 1.11
const SHOES := 110                               ## at most, a side
const EXHAUST := Vector3(0, 1.34, 3.80)
const HATCH := Vector3(0.52, 2.95, 0.72)         ## the commander's eyes, in the hull's axes with the gun ahead
const SIGHT := Vector3(0.54, 2.38, -0.62)        ## the gunner's
const LAMP := Vector3(0, 1.33, -3.66)

## name of the material -> [linear colour, roughness, metal, dust]; paint is the player's.
const TABLE := {
	"steel": [Color(0.115, 0.105, 0.095), 0.50, 0.75, 0.9], "rubber": [Color(0.020, 0.020, 0.020), 0.90, 0.0, 0.9],
	"black": [Color(0.016, 0.016, 0.017), 0.55, 0.0, 0.25], "canvas": [Color(0.17, 0.15, 0.10), 0.95, 0.0, 0.3], "rope": [Color(0.12, 0.115, 0.105), 0.55, 0.7, 0.5],
}

static var _scene: PackedScene                   ## what has been loaded once stays

var mats := {}
var turret := Node3D.new()
var gun := Node3D.new()
var barrel: MeshInstance3D
var back := 0.0                                  ## m that the barrel has slid
var _roads: Array[MeshInstance3D] = []           ## left 0 to 6, right 7 to 13
var _ends: Array[MeshInstance3D] = []            ## idler, sprocket left, then right
var _shoes := MultiMeshInstance3D.new()
var _drawn := PackedFloat32Array()               ## what the links were last drawn for


func _init() -> void:
	if _scene == null:
		_scene = load(FILE)
	mats = _materials()
	var from := _scene.instantiate()
	var hull := _part(from, "hull", Vector3.ZERO)
	add_child(hull)
	turret.position = RING
	add_child(turret)
	turret.add_child(_part(from, "turret", RING))
	gun.position = TRUNNION - RING
	turret.add_child(gun)
	gun.add_child(_part(from, "gun", TRUNNION))
	barrel = _part(from, "barrel", TRUNNION)
	gun.add_child(barrel)
	for s in [-1, 1]:
		for z in ROAD_Z:
			_roads.append(_wheel(from, "road", Vector3(s * TRACK_X, ROAD_Y, z)))
		_ends.append(_wheel(from, "idler", Vector3(s * TRACK_X, IDLER.y, IDLER.x)))
		_ends.append(_wheel(from, "sprocket", Vector3(s * TRACK_X, SPROCKET.y, SPROCKET.x)))
	var link := _part(from, "shoe", Vector3.ZERO)
	var mesh: ArrayMesh = link.mesh.duplicate()
	for i in mesh.get_surface_count():
		mesh.surface_set_material(i, link.get_surface_override_material(i))
	link.free()
	from.free()
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.mesh = mesh
	m.instance_count = SHOES * 2
	m.custom_aabb = AABB(Vector3(-1.9, -0.3, -3.8), Vector3(3.8, 1.8, 7.6))
	_shoes.multimesh = m
	add_child(_shoes)
	roll(PackedFloat32Array([0, 0]), PackedFloat32Array())


func _materials() -> Dictionary:
	var out := {}
	var shader: Shader = load("res://shaders/tank.gdshader")
	var wear: Texture2D = load(WEAR)
	for n: String in ["paint"] + TABLE.keys():
		var m := ShaderMaterial.new()
		m.shader = shader
		m.set_shader_parameter("wear", wear)
		if n != "paint":
			var t: Array = TABLE[n]
			m.set_shader_parameter("tone_a", (t[0] as Color).linear_to_srgb())
			m.set_shader_parameter("rough", t[1])
			m.set_shader_parameter("metal", t[2])
			m.set_shader_parameter("dirt", t[3])
			m.set_shader_parameter("camo", 0.0)
		out[n] = m
	out.glass = _plain(Color(0.012, 0.022, 0.030), 0.04, 0.3)
	out.lamp_front = _plain(Color(0.85, 0.86, 0.84), 0.12, 0.0)
	out.lamp_rear = _plain(Color(0.45, 0.008, 0.006), 0.2, 0.0)
	out.plate = _plain(Color.WHITE, 0.45, 0.0)
	out.plate.albedo_texture = null
	out.lamp_front.emission_enabled = true
	out.lamp_front.emission = Color(1.0, 0.95, 0.85)
	out.lamp_rear.emission_enabled = true
	out.lamp_rear.emission = Color(1.0, 0.05, 0.03)
	return out


static func _plain(c: Color, rough: float, metal: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c.linear_to_srgb()
	m.roughness = rough
	m.metallic = metal
	return m


func _part(from: Node, n: String, seat: Vector3) -> MeshInstance3D:
	var was := from.find_child(n, true, false) as MeshInstance3D
	var mi := MeshInstance3D.new()
	mi.name = n
	mi.mesh = was.mesh
	for i in mi.mesh.get_surface_count():
		var k := mi.mesh.surface_get_material(i)
		mi.set_surface_override_material(i, mats.get(k.resource_name if k else "", mats.black))
	mi.lod_bias = 3.0
	mi.set_instance_shader_parameter("seat", seat)
	return mi


func _wheel(from: Node, n: String, at: Vector3) -> MeshInstance3D:
	var mi := _part(from, n, Vector3(0, 0.45, 0))
	mi.position = at
	add_child(mi)
	return mi


## The player's colour is the lightest of the three.
func repaint(c: Color) -> void:
	mats.paint.set_shader_parameter("tone_a", c)
	var l := c.srgb_to_linear()
	var grey := l.get_luminance()
	mats.paint.set_shader_parameter("tone_b", (l.lerp(Color(0.040, 0.026, 0.014), 0.72)).linear_to_srgb())
	mats.paint.set_shader_parameter("tone_c", Color(0.006, 0.0065, 0.006).lerp(l, minf(0.06, grey)).linear_to_srgb())


func set_lamps(on: bool) -> void:
	mats.lamp_front.emission_energy_multiplier = 4.0 if on else 0.0
	mats.lamp_rear.emission_energy_multiplier = 1.0 if on else 0.05


func brakes(on: bool, lit: bool) -> void:
	mats.lamp_rear.emission_energy_multiplier = 3.0 if on else (1.0 if lit else 0.05)


## yaw: of the turret, + to the left; rise: of the gun; slid: m that the barrel is back.
func aim(yaw: float, rise: float, slid := 0.0) -> void:
	turret.rotation.y = yaw
	gun.rotation.x = rise
	barrel.position.z = slid


func muzzle() -> Transform3D:
	return gun.global_transform * Transform3D(Basis(), Vector3(0, 0, MUZZLE_Z - TRUNNION.z))


## Wheels and links. `run`: m that each track has gone; `lift`: how far each road wheel is above its place at rest, [] for none.
func roll(run: PackedFloat32Array, lift: PackedFloat32Array) -> void:
	var now := run.duplicate()
	now.append_array(lift)
	if now.size() == _drawn.size():
		var same := true
		for i in now.size():
			if absf(now[i] - _drawn[i]) > 0.0008:
				same = false
				break
		if same:
			return
	_drawn = now
	var buffer := PackedFloat32Array()
	buffer.resize(SHOES * 2 * 12)
	for s in 2:
		var x := TRACK_X * (-1.0 if s == 0 else 1.0)
		var flip := Basis(Vector3.UP, PI) if s == 0 else Basis.IDENTITY
		var ys := PackedFloat32Array()
		for i in 7:
			var up := lift[s * 7 + i] if lift else 0.0
			ys.append(ROAD_Y + up)
			_roads[s * 7 + i].transform = Transform3D(Basis(Vector3.RIGHT, -run[s] / ROAD_R) * flip, Vector3(x, ROAD_Y + up, ROAD_Z[i]))
		_ends[s * 2].basis = Basis(Vector3.RIGHT, -run[s] / IDLER.z) * flip
		_ends[s * 2 + 1].basis = Basis(Vector3.RIGHT, -run[s] / SPROCKET.z) * flip
		_lay(buffer, s * SHOES * 12, x, run[s], ys)
	_shoes.multimesh.buffer = buffer


static var _front := PackedVector2Array()        ## (z, y) round the idler, from the top over the front; and round the sprocket
static var _rear := PackedVector2Array()

## One side's links along the line round its wheels.
static func _lay(b: PackedFloat32Array, at: int, x: float, run: float, ys: PackedFloat32Array) -> void:
	if _front.is_empty():
		for i in 11:
			var a := lerpf(PI * 0.5, PI * 1.5 - 0.55, i / 10.0)
			_front.append(Vector2(IDLER.x + cos(a) * IDLER.z, IDLER.y + sin(a) * IDLER.z))
			a = lerpf(-PI * 0.5 + 0.55, PI * 0.5, i / 10.0)
			_rear.append(Vector2(SPROCKET.x + cos(a) * SPROCKET.z, SPROCKET.y + sin(a) * SPROCKET.z))
	var p := _front.duplicate()
	for i in 7:
		var c := Vector2(ROAD_Z[i], ys[i])
		if i == 0:
			p.append(c + Vector2(-0.52, -0.854) * ROAD_R)
			p.append(c + Vector2(-0.22, -0.975) * ROAD_R)
		p.append(c + Vector2(0, -ROAD_R))
		if i == 6:
			p.append(c + Vector2(0.22, -0.975) * ROAD_R)
			p.append(c + Vector2(0.52, -0.854) * ROAD_R)
	p.append_array(_rear)
	for i in range(1, 12):                       # it hangs between the rollers
		var k := i / 12.0
		p.append(Vector2(lerpf(SPROCKET.x, IDLER.x, k), TOP_Y - 0.03 * pow(sin(PI * 3.0 * k), 2.0)))
	p.append(p[0])
	var long := 0.0
	for i in p.size() - 1:
		long += p[i].distance_to(p[i + 1])
	# a whole number of links: they give a little, as real ones do
	var n := mini(roundi(long / PITCH), SHOES)
	var step := long / n
	var left := fposmod(run, step)
	var j := at
	for i in p.size() - 1:
		var d := p[i + 1] - p[i]
		var m := d.length()
		if m < 1e-5:
			continue
		d /= m
		while left < m and j < at + n * 12:
			var q := p[i] + d * left
			# along the track is z, towards the wheels is y
			b[j] = 1.0
			b[j + 3] = x
			b[j + 5] = d.x
			b[j + 6] = d.y
			b[j + 7] = q.y
			b[j + 9] = -d.y
			b[j + 10] = d.x
			b[j + 11] = q.x
			j += 12
			left += step
		left -= m


## What stays when the player gets off.
static func standing(paint: Color, yaw: float, rise: float) -> TankBody:
	var t := TankBody.new()
	t.repaint(paint)
	t.set_lamps(false)
	t.aim(yaw, rise)
	return t
