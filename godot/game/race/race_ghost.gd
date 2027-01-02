class_name RaceGhost
extends Node3D
## The best run, driven again by a see-through car that nothing can touch.


## What a run was: ten times a second where the car stood. Positions are metres from the corner of the race's first tile.
class Tape:
	const HZ := 10.0
	var tile := Vector2i.ZERO
	var car := ""
	var time := 0.0
	var places := PackedVector3Array()
	var turns := PackedVector4Array()
	var driven := PackedFloat32Array()    ## metres along the road

	func add(p: Vector3, q: Quaternion, at: float) -> void:
		places.append(p)
		turns.append(Vector4(q.x, q.y, q.z, q.w))
		driven.append(at)

	func save(file: String) -> void:
		var f := FileAccess.open_compressed(file, FileAccess.WRITE, FileAccess.COMPRESSION_ZSTD)
		if f:
			f.store_var({"version": 1, "tile": tile, "car": car, "time": time, "places": places, "turns": turns, "driven": driven})

	static func read(file: String) -> Tape:
		if not FileAccess.file_exists(file):
			return null
		var f := FileAccess.open_compressed(file, FileAccess.READ, FileAccess.COMPRESSION_ZSTD)
		var d: Variant = f.get_var() if f else null
		if d is not Dictionary or d.get("version") != 1 or d.places.size() < 2:
			return null
		var t := Tape.new()
		for k: String in ["tile", "car", "time", "places", "turns", "driven"]:
			t.set(k, d[k])
		return t

	## Relative to the tape's tile.
	func at(t: float) -> Transform3D:
		var x := clampf(t * HZ, 0.0, places.size() - 1.001)
		var i := int(x)
		var n := places.size() - 1
		var a := places[i]
		var b := places[i + 1]
		var p := a.lerp(b, x - i)
		if a.distance_to(b) < 12.0:         # farther than a car goes in that time: it was put back on the road
			p = a.cubic_interpolate(b, places[maxi(i - 1, 0)], places[mini(i + 2, n)], x - i) \
					if places[maxi(i - 1, 0)].distance_to(a) < 12.0 and places[mini(i + 2, n)].distance_to(b) < 12.0 else p
		var q := Quaternion(turns[i].x, turns[i].y, turns[i].z, turns[i].w).slerp(
				Quaternion(turns[i + 1].x, turns[i + 1].y, turns[i + 1].z, turns[i + 1].w), x - i)
		return Transform3D(Basis(q), p)

	func driven_at(t: float) -> float:
		var x := clampf(t * HZ, 0.0, driven.size() - 1.001)
		return lerpf(driven[int(x)], driven[int(x) + 1], x - int(x))

	## When the run was `at` metres along the road for the first time.
	func time_at(at: float, from := 0) -> float:
		for i in range(maxi(from, 1), driven.size()):
			if driven[i] >= at:
				return (i - 1 + clampf((at - driven[i - 1]) / maxf(driven[i] - driven[i - 1], 0.001), 0.0, 1.0)) / HZ
		return time


var tape: Tape
var _body: Node3D
var _paint := ShaderMaterial.new()


func _init(t: Tape) -> void:
	tape = t
	var spec: CarSpec = null
	for s in Garage.cars():
		if s.name == t.car:
			spec = s
	var b := CarBody.new()
	if spec and b.has_method("fit"):
		b.call("fit", spec)
	_body = b
	add_child(b)
	_paint.shader = preload("res://shaders/ghost.gdshader")
	_dress(b, _paint)


func _dress(n: Node, m: Material) -> void:
	if n is Light3D:
		n.visible = false
	if n is GeometryInstance3D:
		n.material_override = m
		n.material_overlay = null
		n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for c in n.get_children():
		_dress(c, m)


## `car`: where the player is, whose car it does not hide.
func show_at(t: float, car: Vector3) -> void:
	var x := tape.at(t)
	x.origin = WorldOrigin.to_scene(tape.tile) + x.origin
	global_transform = x
	var there := smoothstep(2.0, 5.5, x.origin.distance_to(car))
	_paint.set_shader_parameter("there", there)
	visible = t < tape.time and there > 0.0
