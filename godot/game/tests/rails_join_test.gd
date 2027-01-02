extends Node
## Rows of guard rails as the packages lay them, level pieces on a bending slope, meet end to end afterwards:
##   godot --headless --path godot/game res://tests/rails_join_test.tscn


func _ready() -> void:
	var root := Node3D.new()
	var at := Vector3(30, 5, -40)
	var way := 0.3
	var chunks := []
	for n in 2:                                 # a row goes on in the next square
		var c := InstanceChunk.new()
		c.mesh = ArrayMesh.new()
		c.mesh.take_over_path("res://t/free.italy_guardrails_basic_%d_0.res" % n)
		c.position = Vector3(25 * n, 0, -30)
		for i in 10:
			var b := Basis(Vector3.UP, way)
			var t := Transform3D(b, at - c.position)
			c.xf.append_array([t.basis.x.x, t.basis.y.x, t.basis.z.x, t.origin.x, t.basis.x.y, t.basis.y.y, t.basis.z.y, t.origin.y, t.basis.x.z, t.basis.y.z, t.basis.z.z, t.origin.z])
			at += b.x * 2.8 + Vector3(0, 0.28, 0)
			way += 0.08
		root.add_child(c)
		chunks.append(c)
	var before := _worst(chunks)
	RoadRails.join(root)
	var now := _worst(chunks)
	var x := NearSolids._xf(chunks[0], 4)
	var ok := before > 0.25 and now < 0.07 and absf(x.basis.determinant() - 1.0) < 0.001 and x.basis.y.y > 0.99
	print("steps between the ends: %.3f m before, %.3f m now" % [before, now])
	print("all passed" if ok else "FAIL")
	root.free()
	get_tree().quit(0 if ok else 1)


func _worst(chunks: Array) -> float:
	var all := []
	for c: InstanceChunk in chunks:
		for i in c.xf.size() / 12:
			var x := NearSolids._xf(c, i)
			x.origin += c.position
			all.append(x)
	var w := 0.0
	for i in all.size() - 1:
		w = maxf(w, (all[i] * Vector3(1.4, 0, 0)).distance_to(all[i + 1] * Vector3(-1.4, 0, 0)))
	return w
