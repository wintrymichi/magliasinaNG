@tool
class_name MngVersions
## The two versions of a conflict in the opened tile: orange is the edit, blue is what the map has now.

const MINE := Color(1.0, 0.5, 0.05)
const MAP := Color(0.1, 0.55, 1.0)
const NODE := "Conflitto"


static func clear(root: Node3D) -> void:
	var old := root.get_node_or_null(NODE)
	if old:
		root.remove_child(old)
		old.queue_free()


## Puts them into the scene (not saved with it) and says what is where. type_mesh: forest type -> mesh.
static func show(root: Node3D, conflicts: Array, type_mesh: Dictionary) -> String:
	clear(root)
	var box := Node3D.new()
	box.name = NODE
	root.add_child(box)
	var m: Dictionary = root.get_meta("mng")
	var text := PackedStringArray()
	for c: Dictionary in conflicts:
		if "%d_%d" % [c.tile[0], c.tile[1]] != m.tile:
			text.append("Un conflitto è nel riquadro %d_%d." % [c.tile[0], c.tile[1]])
			continue
		var w: Dictionary = c.get("where", {})
		for v: Array in [["after", MINE, "la tua modifica"], ["map", MAP, "la mappa adesso"]]:
			if w.get(v[0]) == null:
				text.append("%s: qui non c'è più" % v[2].capitalize())
				continue
			_ghost(box, w[v[0]], v[1], v[2], m.zone_dir, type_mesh)
		text.append(MngWords.conflicts([c])[0])
	return "\n".join(text) + "\nArancione: la tua modifica. Azzurro: com'è adesso nella mappa."


static func _ghost(box: Node3D, w: Dictionary, col: Color, what: String, zone_dir: String, type_mesh: Dictionary) -> void:
	var t: Array = w.t
	var b := Basis(Quaternion(t[3], t[4], t[5], t[6]).normalized()).scaled_local(Vector3(t[7], t[8], t[9]))
	var n := MeshInstance3D.new()
	var mesh_id: String = type_mesh.get(w.asset, "")
	if mesh_id != "":
		n.mesh = MngTile._mesh(zone_dir, mesh_id)
	else:
		n.mesh = BoxMesh.new()
	n.transform = Transform3D(b, Vector3(t[0], t[1], t[2]))
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.emission_enabled = true
	mat.emission = col * 0.5
	n.material_override = mat
	n.name = what.validate_node_name()
	box.add_child(n, true)
	var top: float = (n.transform * n.get_aabb()).end.y
	var l := Label3D.new()
	l.text = what
	l.font_size = 48
	l.outline_size = 16
	l.modulate = col
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.fixed_size = true
	l.pixel_size = 0.0009
	l.position = Vector3(t[0], top + 1.0, t[2])
	box.add_child(l)
