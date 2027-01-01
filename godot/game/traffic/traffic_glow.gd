class_name TrafficGlow
extends Node3D
## The traffic lights at night: each lit lamp glows in the damp air, and the nearest ones, with the brake lights of the cars that wait
## before them, throw their red and green on the road and into the fog (world/night_lights.gd takes `shine` for its free lights).

const EVERY := 0.2                       ## seconds between two looks at the lights
const SEARCH := 2.0                      ## seconds between two looks for the poles round the car
const COLOURS := [Color(1.0, 0.035, 0.02), Color(1.0, 0.42, 0.03), Color(0.05, 1.0, 0.42)]
## for each kind of pole its heads as TrafficModels._make_signals() makes them: middle of the head, radius of a lamp
const HEADS := [
	[[Vector3(0, 2.85, 0.28), 0.105]],
	[[Vector3(-3.0, 5.50, 0.27), 0.150], [Vector3(0, 2.75, 0.32), 0.105]],
	[[Vector3(-6.0, 5.50, 0.27), 0.150], [Vector3(-2.7, 5.50, 0.27), 0.150], [Vector3(0, 2.75, 0.32), 0.105]],
	[[Vector3(0, 2.55, 0.26), 0.105]],
]
const SHINE := 0.045                      ## energy of the light of a lamp
const SLOW := 2.5                        ## m/s: a brake light that moves faster would be seen to jump

var traffic: Traffic
var shine: Array = []                    ## [place in the scene, colour, energy, where it shines to], for NightLights
var _mesh := MultiMesh.new()
var _near := PackedInt32Array()
var _in := 0.0
var _search := 0.0


func _init(t: Traffic) -> void:
	traffic = t


func _ready() -> void:
	WorldOrigin.shifted.connect(func(_d: Vector3) -> void: _in = 0.0)
	_mesh.transform_format = MultiMesh.TRANSFORM_3D
	_mesh.use_colors = true
	_mesh.mesh = picture()
	_mesh.instance_count = 512
	_mesh.visible_instance_count = 0
	var mi := MultiMeshInstance3D.new()
	mi.multimesh = _mesh
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.custom_aabb = AABB(Vector3(-2500, -2000, -2500), Vector3(5000, 6000, 5000))
	add_child(mi)


## The glow of one lamp; its colour comes with the instance.
static func picture() -> QuadMesh:
	var quad := QuadMesh.new()
	var look := ShaderMaterial.new()
	look.shader = load("res://shaders/lamp_halo.gdshader")
	look.render_priority = CarShade.ON_GLASS
	look.set_shader_parameter("cone_part", 0.0)
	look.set_shader_parameter("head", 0.13)
	look.set_shader_parameter("power", 0.22)
	look.set_shader_parameter("wide", 1.3)
	quad.material = look
	return quad


func _process(dt: float) -> void:
	_in -= dt
	_search -= dt
	if _in > 0.0:
		return
	_in = EVERY
	shine = []
	var on := traffic.sim != null and traffic.game.daylight.lamps_on and traffic.amount() > 0
	if not on:
		_mesh.visible_instance_count = 0
		return
	var net := traffic.sim.net           # its poles and lights never change after loading
	var o := traffic.to_map(Vector3.ZERO)
	if _search <= 0.0:
		_search = SEARCH
		_near.clear()
		var here := traffic.to_map(traffic.game.car.global_position)
		for i in range(0, net.poles.size(), TrafficNet.POLE):
			if Vector2(net.poles[i + 1] - here.x, net.poles[i + 3] - here.z).length_squared() < Traffic.SIGNALS_M * Traffic.SIGNALS_M:
				_near.append(i)
	var eye := traffic.game.camera.global_position
	var n := 0
	for i in _near:
		var state := int(net.lamp(int(net.poles[i]), traffic.sim.time))
		var d := Vector3(net.poles[i + 4], 0, net.poles[i + 5]).normalized()
		var turn := Basis(d.cross(Vector3.UP), Vector3.UP, -d)
		var foot := Vector3(net.poles[i + 1], net.poles[i + 2], net.poles[i + 3]) - o
		for h: Array in HEADS[int(net.poles[i + 6])]:
			var middle := foot + turn * (h[0] as Vector3)
			if (h[0] as Vector3).x < 0.0:
				middle -= turn.x * net.poles[i + 7]           # a longer arm (TrafficModels: UV2.x -9)
			var seen := maxf((eye - middle).normalized().dot(-d), 0.0)
			for lamp: int in ([0, 1] if state == 3 else [state]):
				var at := middle + Vector3.UP * (1 - lamp) * 2.9 * (h[1] as float)
				if seen > 0.02 and n < _mesh.instance_count:
					_mesh.set_instance_transform(n, Transform3D(Basis(), at))
					_mesh.set_instance_color(n, COLOURS[lamp] * (smoothstep(0.0, 0.7, seen) * (h[1] as float) / 0.15))
					n += 1
				if lamp != 1 and h == HEADS[int(net.poles[i + 6])][-1]:      # one light a pole, from its lowest head
					shine.append([at - d * 1.2, COLOURS[lamp], SHINE, -d])
	_mesh.visible_instance_count = n
	for q: Array in traffic.near:
		var c: TrafficAgent = q[0]
		if c.lamp > 0.5 and (q[3] - q[1]).length() < SLOW * Traffic.STEP:
			var kind: Dictionary = TrafficKinds.ALL[c.kind]
			shine.append([traffic.pose(q) * Vector3(0, kind.tail, kind.long * 0.5 + 0.35), COLOURS[0], SHINE * 0.8, traffic.pose(q).basis.z])
