class_name ShopLights
extends Node
## The light of the shop windows on the pavement at night. The tiles bring their lit windows (meta "shops", eight numbers each: place of the
## foot in the tile, direction to the street as x and z, width, height, scene; written by build_pack.gd); one draw call a tile, no real lamp.

const ROW := 8
const EVERY := 0.5                       ## seconds between two looks for new tiles

var world: TicinoWorld
var on := false
var _box := BoxMesh.new()
var _lit := false
var _in := 0.0


func _ready() -> void:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/shop_light.gdshader")
	Graphics.changed.connect(func(k: String) -> void: if k == "lights": set_on(_lit))
	m.render_priority = -1               # before the halos and the smoke
	_box.size = Vector3.ONE
	_box.material = m


## v: the street lamps are on. With few night lights (Graphics) the pavement stays dark: the boxes read the depth, which costs a copy of it.
func set_on(v: bool) -> void:
	_lit = v
	on = v and Graphics.get_option("lights") >= 2
	_in = 0.0
	if not on and world:
		for k: String in world.loaded:
			var n: Node = world.loaded[k].get_node_or_null("ShopLight")
			if n:
				n.queue_free()


func _process(dt: float) -> void:
	_in -= dt
	if not on or _in > 0.0:
		return
	_in = EVERY
	for k: String in world.loaded:
		var n: Node3D = world.loaded[k]
		if n.has_meta("shops") and not n.has_node("ShopLight"):
			n.add_child(_light(n.get_meta("shops")))


func _light(a: PackedFloat32Array) -> MultiMeshInstance3D:
	var m := MultiMesh.new()
	m.transform_format = MultiMesh.TRANSFORM_3D
	m.use_custom_data = true
	m.mesh = _box
	m.instance_count = a.size() / ROW
	for i in m.instance_count:
		var j := i * ROW
		var out := Vector3(a[j + 3], 0, a[j + 4]).normalized()
		m.set_instance_transform(i, Transform3D(Basis(Vector3(out.z, 0, -out.x), Vector3.UP, out), Vector3(a[j], a[j + 1], a[j + 2])))
		m.set_instance_custom_data(i, Color(a[j + 5], a[j + 6], a[j + 7], 0))
	var mi := MultiMeshInstance3D.new()
	mi.name = "ShopLight"
	mi.multimesh = m
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.extra_cull_margin = 6.0
	return mi
