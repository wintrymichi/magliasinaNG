class_name FarLights
extends Node3D
## The lights of far villages at night: one point for every third building of the register (godot/export/night_points.py), one draw for
## each square of CELL_M. Near the car the tiles' own lamps and windows take over (shaders/far_lights.gdshader).

const FILE := "res://world/night_points.bin"
const CELL_M := 9000.0
const TONES := [Color(1.0, 0.80, 0.52), Color(1.0, 0.58, 0.28), Color(0.92, 0.96, 1.0)]

var _made := false


func set_on(v: bool) -> void:
	visible = v
	if v and not _made:
		_make()


func _make() -> void:
	_made = true
	var f := FileAccess.open(FILE, FileAccess.READ)
	if f == null:
		return
	var size := f.get_32()
	var b := f.get_buffer(f.get_length() - 4).decompress(size, FileAccess.COMPRESSION_GZIP)
	var n := b.decode_s32(0)
	var cells := {}
	for i in n:
		var p := Vector3(b.decode_s16(4 + i * 2) * 4.0, b.decode_s16(4 + (2 * n + i) * 2) * 0.25 + 5.0, -b.decode_s16(4 + (n + i) * 2) * 4.0)
		var c := Vector2i(floori(p.x / CELL_M), floori(p.z / CELL_M))
		if not cells.has(c):
			cells[c] = [PackedVector3Array(), PackedColorArray()]
		cells[c][0].append(p)
		cells[c][1].append(TONES[b.decode_s16(4 + (3 * n + i) * 2)])
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/far_lights.gdshader")
	for c: Vector2i in cells:
		var a := []
		a.resize(Mesh.ARRAY_MAX)
		a[Mesh.ARRAY_VERTEX] = cells[c][0]
		a[Mesh.ARRAY_COLOR] = cells[c][1]
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_POINTS, a)
		m.surface_set_material(0, mat)
		var mi := MeshInstance3D.new()
		mi.mesh = m
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi)


func _process(_dt: float) -> void:
	if visible:
		position = WorldOrigin.to_scene(Vector2i.ZERO)
