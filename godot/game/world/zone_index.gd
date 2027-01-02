class_name ZoneIndex
extends RefCounted
## Which tiles and collision cells the loaded zone packages have.

const CACHE := "user://zones.cache"
const CACHE_FORMAT := 1                  # raise when what _read keeps changes
## Hashes and sources, by which the packages are made anew; the game does not need them.
const FOR_THE_BUILD := ["meshes", "mesh_src", "sources", "counts"]

var zones := {}          # zone name -> manifest
var tiles := {}          # Vector2i -> zone name
var radii := {}          # Vector2i -> [radius of each of the tile's object files]
var cells := {}          # Vector2i -> zone name
var far := FarView.new()
var spawns: Array[Dictionary] = []
var files := PackedStringArray()         # the packages that are open


## Mounts every .pck of the folders, then reads the zones' manifests. Returns the number of zones. A pack is
## <zone>.pck, <zone>.part1.pck... of a big zone, or textures_0.pck... (tools/pack_textures.gd).
func load_from(dirs: PackedStringArray) -> int:
	var there := {}
	var place := {}
	for dir in dirs:
		for f in DirAccess.get_files_at(dir) if DirAccess.dir_exists_absolute(dir) else PackedStringArray():
			if f.ends_with(".pck") and not there.has(f):
				place[f] = dir.path_join(f)
				there[f] = ProjectSettings.load_resource_pack(dir.path_join(f))
				if not there[f]:
					push_error("cannot open the package " + f)
				else:
					files.append(place[f])
	var names: Array = there.keys().filter(func(f: String) -> bool:
		return there[f] and not f.begins_with("textures") and not ".part" in f)
	# 87 zones are 110 MB of text, 3 s: what the game needs of it is kept for the next start
	var kept := _cached()
	var used := {}
	var fresh := false
	for f: String in names:
		var stamp := _stamp(place[f])
		var m: Variant = kept[f][1] if kept.has(f) and kept[f][0] == stamp else null
		if m == null:
			m = _read(f.get_basename())
			fresh = true
		if m is Dictionary:
			used[f] = [stamp, m]
		_add(f.get_basename(), m, there)
	if fresh or used.size() != kept.size():
		var out := FileAccess.open(CACHE, FileAccess.WRITE)
		if out:
			out.store_var([CACHE_FORMAT, used])
	return zones.size()


static func _cached() -> Dictionary:
	var f := FileAccess.open(CACHE, FileAccess.READ)
	if f == null or f.get_length() < 8:
		return {}
	var v: Variant = f.get_var()
	return v[1] if v is Array and v.size() == 2 and v[0] == CACHE_FORMAT and v[1] is Dictionary else {}


## Changes when another package is put in the place of this one.
static func _stamp(file: String) -> String:
	var f := FileAccess.open(file, FileAccess.READ)
	return "%s %d %d" % [file, f.get_length() if f else 0, FileAccess.get_modified_time(file)]


static func _read(zone: String) -> Variant:
	var m: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://zones/%s/manifest.json" % zone))
	if m is Dictionary:
		for k: String in FOR_THE_BUILD:
			m.erase(k)
		var cols: Array = m.get("col", {}).keys()
		m.col = PackedStringArray(cols)
	return m


func _add(zone: String, m: Variant, there: Dictionary) -> void:
	if m is not Dictionary or not m.get("format") in [1.0, 2.0]:
		push_error("package %s: no manifest of format 1 or 2" % zone)
		return
	for i in range(1, int(m.get("parts", 1))):
		if not there.get("%s.part%d.pck" % [zone, i], false):
			push_error("package %s: part %d is missing" % [zone, i])
			return
	zones[zone] = m
	for k: String in m.tiles:
		tiles[key(k)] = zone
		radii[key(k)] = m.tiles[k].get("radii", {}).keys().map(func(r: String) -> int: return int(r))
	far.add_zone(zone, m)
	for k: String in m.col:
		cells[key(k.trim_prefix("c_"))] = zone
	for s: Dictionary in m.get("spawns", []):
		# the map pipeline gives every zone these four, named after the first zone's places
		if s.name.get_slice("_spawn_", 1) in ["mid", "ligiaun"] or zone != "ti_0_0" and \
				s.name.ends_with("_spawn_magliaso") or zone != "ti_0_0" and s.name.ends_with("_spawn_pura"):
			continue
		spawns.append({"name": s.name, "zone": zone, "tile": Vector2i(int(s.tile[0]), int(s.tile[1])),
				"p": Vector3(s.p[0], s.p[1], s.p[2]), "yaw": float(s.yaw)})


static func key(k: String) -> Vector2i:
	return Vector2i(int(k.get_slice("_", 0)), int(k.get_slice("_", 1)))


func path(zone: String, file: String) -> String:
	return "res://zones/%s/%s" % [zone, file]
