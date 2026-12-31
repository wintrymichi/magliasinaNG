extends Node
## A thing of a chunk is hidden (knocked over): the others of the chunk are still drawn.
func _ready() -> void:
	var c := InstanceChunk.new()
	c.mesh = BoxMesh.new()
	for x in 3:
		c.xf.append_array([1, 0, 0, x * 4.0, 0, 1, 0, 0, 0, 0, 1, 0])
	c.build(true)
	var ok := c.multimesh == null and c.made != null
	add_child(c)
	ok = ok and c.multimesh != null and c.multimesh.instance_count == 3
	var s := NearSolids.new(null, null)
	s._draw(c, 1, false)
	s._redraw()
	ok = ok and c.multimesh != null and c.multimesh.instance_count == 3 and c.multimesh.buffer[12] == 0.0 and c.multimesh.buffer[24] == 1.0
	print("ok   the others of the chunk are still drawn" if ok else "FAILED: the others of the chunk are gone")
	print("all passed" if ok else "FAILED")
	s.free()
	get_tree().quit(0 if ok else 1)
