@tool
class_name MngTile
## One tile of the exported package as an ordinary scene, every tree and lamp a node of its own, and back: what was changed
## in it as the draft that shared/sync.py from-godot reads (shared/draft.py describes it).

const MOVED := 0.002
const HANGS := 0.3                    ## metres a new house may hang or be buried before the panel tells


static func json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var d: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return d if d is Dictionary else {}


## The scene of tile `key`; package: the exported folder, zone_dir: what tools/build_pack.gd made of it.
static func build(package: String, zone_dir: String, key: String) -> Node3D:
	var man := json(package + "/manifest.json")
	var t := json("%s/tiles/%s.json" % [package, key])
	if man.is_empty() or t.is_empty():
		return null
	var root := Node3D.new()
	root.name = "Riquadro_" + key
	var ground := MngGround.new()
	ground.name = "Terreno"
	ground.setup(zone_dir, key, man.layers)
	_add(root, ground, root)
	var parts := {}
	for n in ["Alberi_e_arredo", "Oggetti", "Fissi_della_pipeline"]:
		parts[n] = Node3D.new()
		parts[n].name = n
		_add(root, parts[n], root)
	var all := {}
	for g: Dictionary in t.get("instances", []):
		if not g.has("ids"):
			continue                                   # grass: nobody moves it by hand
		var mesh := _mesh(zone_dir, g.mesh)
		for i in g.ids.size():
			var v: Array = g.xf[i]
			var b := Basis(Quaternion(v[3], v[4], v[5], v[6]).normalized()).scaled_local(Vector3.ONE * v[7])
			_thing(parts["Alberi_e_arredo"], root, g.ids[i], g.mesh, mesh, Transform3D(b, Vector3(v[0], v[1], v[2])), true, all)
	for o: Dictionary in t.get("objects", []):
		var q: Array = o.get("q", [0, 0, 0, 1])
		var s: Array = o.get("s", [1, 1, 1])
		var b := Basis(Quaternion(q[0], q[1], q[2], q[3]).normalized()).scaled_local(Vector3(s[0], s[1], s[2]))
		var can: bool = o.get("editable", false)
		_thing(parts["Oggetti" if can else "Fissi_della_pipeline"], root, o.id, o.mesh, _mesh(zone_dir, o.mesh),
				Transform3D(b, Vector3(o.p[0], o.p[1], o.p[2])), can, all)
	root.set_meta("mng", {"tile": key, "package": package, "zone_dir": zone_dir, "all": all,
			"objects": man.tiles[key].get("objects", ""), "terrain": man.tiles[key].get("terrain", "")})
	return root


static func _mesh(zone_dir: String, id: String) -> Mesh:
	return load("%s/mesh/%s_0.res" % [zone_dir, id])


static func _add(parent: Node, n: Node, root: Node) -> void:
	parent.add_child(n, true)
	n.owner = root


static func asset_name(id: String, mesh_id := "") -> String:
	if id.begins_with("n:") and mesh_id != "":
		return mesh_id.get_slice(".shared.", 1).get_slice("-", 0) if ".shared." in mesh_id else mesh_id.trim_prefix("gen.")
	return id.get_slice("@", 0).trim_prefix("i:").get_file().trim_prefix("s:")


static func _thing(parent: Node, root: Node, id: String, mesh_id: String, mesh: Mesh, t: Transform3D, can: bool, all: Dictionary) -> void:
	var n := MeshInstance3D.new()
	n.name = asset_name(id, mesh_id).validate_node_name()
	n.mesh = mesh
	n.transform = t
	n.set_meta("mng_id", id)
	n.set_meta("mng_mesh", mesh_id)
	n.set_meta("mng_can", can)
	n.set_meta("mng_was", t)
	all[id] = [t, mesh_id, can]
	_add(parent, n, root)


## A new thing: a forest type of the map with its mesh, or a house of a .glb file (as the editor shows it).
static func add_type(root: Node3D, type: String, mesh_id: String, at: Vector3) -> Node3D:
	var n := MeshInstance3D.new()
	n.name = ("nuovo_" + type).validate_node_name()
	n.mesh = _mesh(root.get_meta("mng").zone_dir, mesh_id)
	n.set_meta("mng_mesh", mesh_id)
	n.set_meta("mng_asset", type)
	n.position = at
	_add(root.get_node("Alberi_e_arredo"), n, root)
	return n


static func add_house(root: Node3D, path: String, at: Vector3) -> Node3D:
	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	if doc.append_from_file(path, st) != OK:
		return null
	var model := _drawable(doc.generate_scene(st))
	var n := Node3D.new()
	n.name = ("casa_" + path.get_file().get_basename()).validate_node_name()
	n.set_meta("mng_model", path)
	n.position = at
	_add(root.get_node("Oggetti"), n, root)
	n.add_child(model)
	for c: Node in _all(n):
		c.owner = root
	n.set_meta("_edit_group_", true)
	return n


## What to know about a new house on a slope, or "".
static func house_stands(root: Node3D, n: Node3D) -> String:
	var g := root.get_node_or_null("Terreno")
	if g is not MngGround:
		return ""
	var box := AABB()
	for c in _all(n):
		if c is MeshInstance3D and c.mesh:
			var b: AABB = _in_tile(root, c) * c.mesh.get_aabb()
			box = b if box.size == Vector3.ZERO else box.merge(b)
	var u: Vector2 = g.under(box)
	var t: Array[String] = []
	if u.x > HANGS:
		t.append("resta sospesa fino a %s m a valle" % ("%.1f" % u.x).replace(".", ","))
	if u.y > HANGS:
		t.append("è interrata fino a %s m a monte" % ("%.1f" % u.y).replace(".", ","))
	return "" if t.is_empty() else "La casa %s: spiana il terreno, abbassala o dalle uno zoccolo più alto." % " ed ".join(t)


static func houses(root: Node3D) -> Array[String]:
	var out: Array[String] = []
	for n in _all(root):
		if n is Node3D and n.has_meta("mng_model"):
			var t := house_stands(root, n)
			if t != "":
				out.append(t)
	return out


## In the editor a model read from a file has ImporterMeshInstance3D nodes, which are not drawn.
static func _drawable(n: Node) -> Node:
	for c in n.get_children():
		_drawable(c)
	if n is not ImporterMeshInstance3D:
		return n
	var m := MeshInstance3D.new()
	m.name = n.name
	m.mesh = n.mesh.get_mesh()
	m.transform = n.transform
	for c in n.get_children():
		n.remove_child(c)
		m.add_child(c)
	if n.get_parent():
		n.replace_by(m)
	n.queue_free()
	return m


static func add_note(root: Node3D, text: String, at: Vector3, about := "") -> Node3D:
	var n := Label3D.new()
	n.name = "Nota"
	n.text = text
	n.position = at + Vector3.UP * 3
	n.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	n.no_depth_test = true
	n.fixed_size = true
	n.pixel_size = 0.0015
	n.modulate = Color(1, 0.85, 0.2)
	n.set_meta("mng_note", about)
	_add(root, n, root)
	return n


static func _all(n: Node) -> Array[Node]:
	var out: Array[Node] = []
	for c in n.get_children():
		out.append(c)
		out.append_array(_all(c))
	return out


static func moved(a: Transform3D, b: Transform3D) -> bool:
	return a.origin.distance_to(b.origin) > MOVED or not a.basis.is_equal_approx(b.basis)


static func numbers(t: Transform3D) -> Array:
	var q := t.basis.get_rotation_quaternion()
	var s := t.basis.get_scale()
	return [t.origin.x, t.origin.y, t.origin.z, q.x, q.y, q.z, q.w, s.x, s.y, s.z]


## Everything that is not as it was when the tile was opened.
static func draft(root: Node3D) -> Dictionary:
	var m: Dictionary = root.get_meta("mng")
	var here := {}                                 # id -> [nodes]
	var out := {"format": 1, "tile": Array(str(m.tile).split("_")).map(func(v: String) -> int: return int(v)),
			"things": [], "added": [], "notes": []}
	for n: Node in _all(root):
		if n is not Node3D:
			continue
		var t := _in_tile(root, n)
		if n.has_meta("mng_model"):
			out.added.append({"model": n.get_meta("mng_model"), "now": numbers(t)})
		elif n.has_meta("mng_note"):
			var p := t.origin - Vector3.UP * 3
			var note := {"text": str(n.get("text")), "p": [p.x, p.y, p.z]}
			if str(n.get_meta("mng_note")) != "":
				note.id = n.get_meta("mng_note")
			out.notes.append(note)
		elif n.has_meta("mng_id"):
			here.get_or_add(n.get_meta("mng_id"), []).append([n, t])
		elif n.has_meta("mng_asset"):
			out.added.append({"asset": n.get_meta("mng_asset"), "mesh": n.get_meta("mng_mesh"), "now": numbers(t)})
	for id: String in m.all:
		var was: Transform3D = m.all[id][0]
		var c := {"id": id, "mesh": m.all[id][1], "was": numbers(was), "now": null}
		if not here.has(id):
			out.things.append(c)
			continue
		var list: Array = here[id]
		# a node copied with Ctrl+D has the ID too: the one nearest to the old place is the thing itself
		list.sort_custom(func(a: Array, b: Array) -> bool:
				return a[1].origin.distance_squared_to(was.origin) < b[1].origin.distance_squared_to(was.origin))
		var first: Node = list[0][0]
		if moved(list[0][1], was) or first.has_meta("mng_asset"):
			c.now = numbers(list[0][1])
			if first.has_meta("mng_asset"):
				c.asset = first.get_meta("mng_asset")
			out.things.append(c)
		for l: Array in list.slice(1):
			if l[0].has_meta("mng_asset"):
				out.added.append({"asset": l[0].get_meta("mng_asset"), "mesh": l[0].get_meta("mng_mesh"), "now": numbers(l[1])})
			elif m.all[id][2]:
				out.added.append({"copy_of": id, "mesh": m.all[id][1], "now": numbers(l[1])})
			else:
				out.things.append({"id": id, "mesh": m.all[id][1], "was": numbers(was), "now": numbers(l[1])})
	var g := root.get_node_or_null("Terreno")
	if g is MngGround:
		var d: Dictionary = g.changes()
		if not d.i.is_empty():
			out.ground = d
	return out


static func count(d: Dictionary) -> int:
	return d.things.size() + d.added.size() + d.notes.size() + (1 if d.has("ground") else 0)


static func _in_tile(root: Node3D, n: Node3D) -> Transform3D:
	var t := n.transform
	var p := n.get_parent()
	while p != root and p is Node3D:
		t = (p as Node3D).transform * t
		p = p.get_parent()
	return t


## Forest type -> mesh of everything the package has, for "add" and "replace".
static func types(package: String) -> Dictionary:
	var out := {}
	for f in DirAccess.get_files_at(package + "/tiles"):
		for g: Dictionary in json(package + "/tiles/" + f).get("instances", []):
			if g.has("ids"):
				for id: String in g.ids:
					if id.begins_with("i:"):
						out[asset_name(id)] = g.mesh
	return out


## Why a thing of the pipeline cannot be edited, for the panel.
static func why_not(id: String) -> String:
	var what := id.get_slice("/", 1)
	var names := {"roads": "strada", "buildings": "gruppo di case", "walls": "gruppo di muri", "props": "gruppo di oggetti",
			"railway": "binario", "tunnels": "galleria", "landmarks": "edificio particolare", "signs": "gruppo di cartelli"}
	if id.begins_with("water|"):
		return "L'acqua viene dai dati del lago e del fiume: si cambia nella pipeline. Puoi lasciare una nota qui."
	return "Questo è un pezzo unico (%s) che la pipeline costruisce dai dati ufficiali, spesso con molte cose fuse insieme: " % names.get(what, what) \
			+ "spostato a mano tornerebbe com'era alla prossima costruzione. Lascia una nota: diventa un lavoro per la pipeline."
