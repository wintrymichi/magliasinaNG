extends Node3D
## Draws one box with every 3D shader of shaders/, so that each variant is compiled. A variant with a mistake hides everything
## that wears it. Look for "SHADER ERROR" in the output. ~20 s.
##   xvfb-run godot --path godot/game res://tests/shaders_test.tscn

func _ready() -> void:
	Surfaces.setup()
	var x := 0
	for f in DirAccess.get_files_at("res://shaders"):
		if not f.ends_with(".gdshader"): continue
		var sh := load("res://shaders/" + f) as Shader
		if sh.get_mode() != Shader.MODE_SPATIAL: continue
		var m := MeshInstance3D.new(); m.mesh = BoxMesh.new(); var sm := ShaderMaterial.new(); sm.shader = sh; m.material_override = sm
		m.position = Vector3(x % 8, x / 8, -12); add_child(m); x += 1
	var c := Camera3D.new(); add_child(c); c.make_current()
	for k in 3: await RenderingServer.frame_post_draw
	# a shader of the packs that the game does not draw first and keep can stop the loading for ever (docs/lezioni/godot.md)
	var w := TicinoWorld.new(); add_child(w)
	var kept := w._kept.map(func(s: Shader) -> String: return s.resource_path.get_file())
	for f in DirAccess.get_files_at("res://shaders"):
		if f.ends_with(".gdshader") and f.begins_with("world_") and not (f.get_basename() in ShaderWarmup.SHADERS and f in kept):
			push_error("not in ShaderWarmup.SHADERS or World._kept: " + f)
	print("shaders drawn: ", x); get_tree().quit()
