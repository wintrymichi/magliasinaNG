extends Node
## Every cell of the far view has shader numbers of its own (covered). Past the limit Godot gives none ("Too many
## instances using shader instance variables"), and the cell draws the coarse ground through the roads. Needs a real
## renderer (xvfb-run in the cloud): the headless one has no limit. Fails if any of 6,000 cells does not get its number.
##   godot --path godot/game res://tests/instance_limit_test.tscn

class Counter extends Logger:
	var n := 0
	func _log_error(_f: String, _file: String, _l: int, code: String, why: String, _e: bool, _t: int, _b: Array[ScriptBacktrace]) -> void:
		n += 1 if "Too many instances" in code + why else 0

const CELLS := 6000


func _ready() -> void:
	var c := Counter.new()
	OS.add_logger(c)
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/far.gdshader")
	var mesh := QuadMesh.new()
	mesh.material = mat
	for i in CELLS:
		var m := MeshInstance3D.new()
		m.mesh = mesh
		add_child(m)
		m.set_instance_shader_parameter("covered", 1)
	for i in 3:
		await get_tree().process_frame
	OS.remove_logger(c)
	print("%d cells, %d without shader numbers: %s" % [CELLS, c.n, "all passed" if c.n == 0 else "FAILED"])
	get_tree().quit(0 if c.n == 0 else 1)
