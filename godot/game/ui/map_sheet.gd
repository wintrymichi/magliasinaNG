class_name MapSheet
extends Control
## A piece of a printed map, drawn from the zones' own ground and the traffic's roads: no picture of a map is in the game for it.
## The reading is done by a worker while the place loads; until it is there, this shows plain paper.

const PER_TILE := 128                     ## samples of a tile, every second one of the terrain
const TILE := WorldOrigin.TILE_M
## LV95 of the level's zero, and how much longer a metre is there (beamng/pipeline/config.py)
const LV95 := Vector2(2710830.0, 1094360.0)
const ORIGIN := Vector2(-7230.0, -4731.0)  ## of tile 0_0 in the level's coordinates
## Of the canton, where each name goes in kilometres of LV95
const TOWNS := [["Airolo", 2689.9, 1153.6], ["Faido", 2704.5, 1148.3], ["Biasca", 2717.9, 1135.2], ["Bellinzona", 2722.3, 1117.1],
	["Locarno", 2704.9, 1114.0], ["Lugano", 2717.0, 1096.0], ["Mendrisio", 2719.9, 1080.9], ["Chiasso", 2723.4, 1077.3],
	["Cevio", 2689.6, 1130.1], ["Olivone", 2715.2, 1153.6]]
const CERESIO := 270.6
const VERBANO := 193.6

static var _net: TrafficNet
const NEAR := 3.1
const CANTON := Rect2(2673000.0, 1073000.0, 69000.0, 92000.0)      ## in LV95, with a little room
var metres_px := NEAR                      ## how much ground a pixel shows
var at := Vector2.ZERO                    ## middle, metres east and north of the corner of tile 0_0
var _at95 := Vector2.ZERO                 # the same in LV95; zero: nothing is shown
var _grid_m := 1000.0
var mark_name := ""
var _index: ZoneIndex
var _ground := ColorRect.new()
var _over := Control.new()                ## roads and names
## They are drawn once, into a picture: the canton's 50,000 lines in every frame took 50 ms of it, and the map loaded at 18 frames a second.
var _once := SubViewport.new()
var _picture := TextureRect.new()
var _roads: Array = []                    ## [rank, points in metres from `at`, y down]
var _small := PackedVector2Array()        ## the lesser roads of the canton, two points for each piece
var _names: Array = []                    ## [name, place from `at`]
var _named := true                        # false while the list of names is still being read
var _run := 0
var _drawn_at := 0
var _task := -1


func _init() -> void:
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/map_sheet.gdshader")
	m.set_shader_parameter("paper", UiTheme.SHEET)
	m.set_shader_parameter("wood", UiTheme.WOOD)
	m.set_shader_parameter("water", UiTheme.WATER)
	m.set_shader_parameter("contour", UiTheme.CONTOUR)
	_ground.material = m
	_ground.visible = false
	add_child(_ground)
	_over.set_anchors_preset(Control.PRESET_FULL_RECT)
	_over.draw.connect(_draw_over)
	_once.disable_3d = true
	_once.transparent_bg = true
	_once.render_target_update_mode = SubViewport.UPDATE_DISABLED
	_once.size_2d_override_stretch = true
	add_child(_once)
	_once.add_child(_over)
	_picture.texture = _once.get_texture()
	_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_picture.set_anchors_preset(Control.PRESET_FULL_RECT)
	_picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var flat := ShaderMaterial.new()
	flat.shader = preload("res://shaders/picture_over.gdshader")
	_picture.material = flat
	add_child(_picture)
	resized.connect(_draw_again)


func _draw_again() -> void:
	if not is_inside_tree() or size.x < 1.0 or size.y < 1.0:
		return
	_once.size = Vector2i((size * get_screen_transform().get_scale()).round())
	_once.size_2d_override = Vector2i(size.round())
	_over.queue_redraw()
	_drawn_at = Engine.get_process_frames()
	_once.render_target_update_mode = SubViewport.UPDATE_ONCE


func _exit_tree() -> void:
	if _task >= 0:
		Pool.wait(_task)


func clear() -> void:
	_run += 1
	_at95 = Vector2.ZERO
	_ground.visible = false
	_roads = []
	_small = PackedVector2Array()
	_names = []
	_draw_again()


## All the canton by its main roads, for the time before a place is known. Needs no zones.
func show_canton() -> void:
	clear()
	metres_px = CANTON.size.y / maxf(size.y, 100.0)
	_grid_m = 20000.0
	_at95 = CANTON.get_center()
	if _task >= 0:
		Pool.wait(_task)
	_task = WorkerThreadPool.add_task(_read_canton.bind(_run))


func _read_canton(run: int) -> void:
	if not _load_net():
		return
	var out := []
	var small := PackedVector2Array()
	# tile 0_0 begins where every zone says (../FORMAT.md)
	var mid := CANTON.get_center() - LV95 - ORIGIN
	for l in _net.count:
		var fast := _net.flags[l] & TrafficNet.FAST != 0
		if _net.road[l] < 0:
			continue
		var p := PackedVector2Array()
		var a := _net.first_pt[l]
		var b := _net.first_pt[l + 1] - 1
		for i in range(a, b + 1):
			var q := Vector2(_net.pt[i * 3] * 0.01 - mid.x, _net.pt[i * 3 + 2] * 0.01 + mid.y)
			if i == a or i == b or p[-1].distance_squared_to(q) > 22500.0:      # a pixel
				p.append(q)
		if fast or _net.rank[l] >= 95:
			out.append([200 if fast else 100, p])
		else:
			for i in p.size() - 1:
				small.append(p[i])
				small.append(p[i + 1])
	out.sort_custom(func(u: Array, v: Array) -> bool: return u[0] < v[0])
	if run == _run:
		_show_roads.call_deferred(run, out, small)


func _show_roads(run: int, roads: Array, small: PackedVector2Array) -> void:
	if run != _run:
		return
	_roads = roads
	_small = small
	for t: Array in TOWNS:
		_names.append([t[0], Vector2(t[1] * 1000.0 - _at95.x, _at95.y - t[2] * 1000.0)])
	_picture.modulate.a = 0.0
	create_tween().tween_property(_picture, "modulate:a", 1.0, 0.5)
	_draw_again()


## Draws the map round the place, when it is read.
func show_place(index: ZoneIndex, tile: Vector2i, p: Vector3) -> void:
	clear()
	if index.zones.is_empty():
		return
	_index = index
	metres_px = NEAR
	_grid_m = 1000.0
	var o: Array = index.zones.values()[0].origin
	var origin := Vector2(o[0], o[1])
	at = Vector2(tile) * TILE + Vector2(p.x, -p.z)
	_at95 = LV95 + origin + at
	var half := size * metres_px / 2.0
	var from := Vector2i(((at - half) / TILE).floor())
	var to := Vector2i(((at + half) / TILE).floor())
	var files := {}
	for y in range(from.y, to.y + 1):
		for x in range(from.x, to.x + 1):
			var c := Vector2i(x, y)
			if index.tiles.has(c):
				files[c] = index.path(index.tiles[c], "terrain/%d_%d.res" % [x, y])
	var woods := {}
	for c: Vector2i in files:
		var z: String = index.tiles[c]
		if not woods.has(z):
			woods[z] = index.zones[z].layers.map(func(l: Dictionary) -> bool: return "Forest" in l.name or "Wood" in l.name)
	var zone_of := index.tiles
	if _task >= 0:
		Pool.wait(_task)
	_task = WorkerThreadPool.add_task(_read.bind(_run, files, woods, zone_of, from, to, at, half))
	_named = false
	_draw_again()


func _read(run: int, files: Dictionary, woods: Dictionary, zone_of: Dictionary, from: Vector2i, to: Vector2i, mid: Vector2, half: Vector2) -> void:
	var n := to - from + Vector2i.ONE
	var all := Image.create(n.x * PER_TILE, n.y * PER_TILE, false, Image.FORMAT_RF)
	all.fill(Color(-5000, 0, 0))
	var kinds := Image.create(n.x * PER_TILE, n.y * PER_TILE, false, Image.FORMAT_R8)
	for c: Vector2i in files:
		if run != _run:
			return
		var d := ResourceLoader.load(files[c], "", ResourceLoader.CACHE_MODE_REUSE) as TerrainTileData
		if d == null:
			continue
		var h := Image.create_from_data(257, 257, false, Image.FORMAT_RF, d.heights.to_byte_array())
		h.flip_y()                            # rows come from the south
		h = h.get_region(Rect2i(0, 1, 256, 256))
		h.resize(PER_TILE, PER_TILE, Image.INTERPOLATE_BILINEAR)
		var spot := Vector2i(c.x - from.x, to.y - c.y) * PER_TILE
		all.blit_rect(h, Rect2i(0, 0, PER_TILE, PER_TILE), spot)
		var b := d.layers.get_data()
		var wood: Array = woods[zone_of[c]]
		var out := PackedByteArray()
		out.resize(64 * 64)
		for j in 64:
			for i in 64:
				var l := b[((63 - j) * 4 + 3) * 258 + i * 4 + 3]
				if l < wood.size() and wood[l]:
					out[j * 64 + i] = 255
		var k := Image.create_from_data(64, 64, false, Image.FORMAT_R8, out)
		k.resize(PER_TILE, PER_TILE, Image.INTERPOLATE_BILINEAR)
		kinds.blit_rect(k, Rect2i(0, 0, PER_TILE, PER_TILE), spot)
	var roads := _find_roads(mid, half)
	if run == _run:
		_show.call_deferred(run, all, kinds, roads, from, to, half)


static func _load_net() -> bool:
	if _net == null:
		var net := TrafficNet.new()
		if not net.load_file():
			return false
		_net = net
	return true


func _find_roads(mid: Vector2, half: Vector2) -> Array:
	if not _load_net():
		return []
	var out := []
	var seen := {}
	var a := Vector2i(((mid - half) / TrafficNet.CELL).floor())
	var b := Vector2i(((mid + half) / TrafficNet.CELL).floor())
	for y in range(a.y, b.y + 1):
		for x in range(a.x, b.x + 1):
			# the net's z grows to the south
			for l: int in _net.cells.get(Vector2i(x, -y - 1), PackedInt32Array()):
				if seen.has(l):
					continue
				seen[l] = true
				var p := PackedVector2Array()
				for i in range(_net.first_pt[l], _net.first_pt[l + 1]):
					p.append(Vector2(_net.pt[i * 3] * 0.01 - mid.x, _net.pt[i * 3 + 2] * 0.01 + mid.y))
				if p.size() > 1:
					out.append([_net.rank[l] + (100 if _net.flags[l] & TrafficNet.FAST else 0), p])
	out.sort_custom(func(u: Array, v: Array) -> bool: return u[0] < v[0])
	return out


func _show(run: int, heights: Image, kinds: Image, roads: Array, from: Vector2i, to: Vector2i, half: Vector2) -> void:
	if run != _run:
		return
	var n := Vector2(to - from + Vector2i.ONE) * TILE
	var m: ShaderMaterial = _ground.material
	m.set_shader_parameter("heights", ImageTexture.create_from_image(heights))
	m.set_shader_parameter("kinds", ImageTexture.create_from_image(kinds))
	m.set_shader_parameter("size_m", n)
	m.set_shader_parameter("lake", CERESIO if _at95.y > 1084000.0 and _at95.y < 1104000.0 and _at95.x > 2706500.0 else VERBANO)
	_ground.size = n / metres_px
	_ground.position = size / 2.0 + Vector2(from.x * TILE - at.x, at.y - (to.y + 1) * TILE) / metres_px
	_ground.visible = true
	_roads = roads
	m.set_shader_parameter("shown", 0.0)
	_picture.modulate.a = 0.0
	var t := create_tween().set_parallel()
	t.tween_property(m, "shader_parameter/shown", 1.0, 0.5)
	t.tween_property(_picture, "modulate:a", 1.0, 0.5)
	_draw_again()


## The names come from the map's list of places, which a worker reads in the same moment.
func _process(_dt: float) -> void:
	if _named or not TicinoMap.one().places.ready():
		return
	_named = true
	var half := size * metres_px / 2.0
	for l: Array in TicinoMap.one().places.labels(Rect2(at - half, half * 2.0)):
		_names.append([l[1], Vector2(l[0].x - at.x, at.y - l[0].y), l[2]])
	_draw_again()


## Its roads have been drawn, and a picture ago.
func drawn() -> bool:
	return not _roads.is_empty() and Engine.get_process_frames() > _drawn_at + 2


func known() -> bool:
	return _at95 != Vector2.ZERO


## Where the lines of the national grid are: [metres east, metres north], each with its place from the middle, in pixels.
func grid() -> Array:
	var out := [[], []]
	var half := size * metres_px / 2.0
	for axis in 2:
		for k in range(ceili((_at95[axis] - half[axis]) / _grid_m), floori((_at95[axis] + half[axis]) / _grid_m) + 1):
			out[axis].append([k * _grid_m, (k * _grid_m - _at95[axis]) / metres_px * (1.0 if axis == 0 else -1.0)])
	return out


func _draw_over() -> void:
	var mid := _over.size / 2.0
	_over.draw_set_transform(mid, 0.0, Vector2.ONE / metres_px)
	if _small:
		_over.draw_multiline(_small, Color(UiTheme.INK_TEXT, 0.55), 0.9 * metres_px, true)
	for pass_: int in 2:
		for r: Array in _roads:
			var w := 6.5 if r[0] >= 180 else 4.6 if r[0] >= 95 else 3.4 if r[0] >= 70 else 2.0
			if _grid_m > 1000.0:
				w *= 0.55
			var c := Color(UiTheme.INK_TEXT, 0.85) if pass_ == 0 else Color("ee8b2d") if r[0] >= 180 else Color("f9d64f") if r[0] >= 95 else Color.WHITE
			_over.draw_polyline(r[1], c, (w + (1.8 if pass_ == 0 and _grid_m <= 1000.0 else 1.0 if pass_ == 0 else 0.0)) * metres_px, pass_ == 0)
	_over.draw_set_transform(Vector2.ZERO)
	if not known():
		return
	# the kilometre net, where it crosses
	var g := grid()
	for e: Array in g[0]:
		for n: Array in g[1]:
			var p := mid + Vector2(e[1], n[1])
			_over.draw_line(p - Vector2(9, 0), p + Vector2(9, 0), UiTheme.INK_TEXT, 1.0)
			_over.draw_line(p - Vector2(0, 9), p + Vector2(0, 9), UiTheme.INK_TEXT, 1.0)
	var f := UiTheme.font(650, 88)
	# the most important first; what would touch another name, the mark or the edge is left out
	var taken: Array[Rect2] = []
	if mark_name and _grid_m <= 1000.0:
		taken.append(Rect2(mid, Vector2.ZERO).grow(14.0))
	var small := 0
	for n: Array in _names:
		var kind: String = n[2] if n.size() > 2 else "town"
		var px := 17 if kind == "town" else 15
		var face: Font = f if kind == "town" else UiTheme.font(500, 88)
		var w := face.get_string_size(n[0], HORIZONTAL_ALIGNMENT_LEFT, -1, px).x
		var p: Vector2 = mid + n[1] / metres_px + Vector2(8, -6)
		if kind == "lake":
			p.x -= w / 2.0
		var box := Rect2(p - Vector2(0, px), Vector2(w, px + 4.0))
		if n[0] == mark_name or small >= 8 and (kind == "part" or kind == "peak") or not Rect2(Vector2.ZERO, _over.size).grow(-4.0).encloses(box) \
				or taken.any(func(t: Rect2) -> bool: return t.intersects(box.grow(14.0 if _grid_m <= 1000.0 else 2.0))):
			continue
		taken.append(box)
		small += int(kind == "part" or kind == "peak")
		if kind == "peak":
			var top: Vector2 = mid + n[1] / metres_px
			_over.draw_colored_polygon(PackedVector2Array([top + Vector2(-4.5, 4), top + Vector2(4.5, 4), top + Vector2(0, -4.5)]), UiTheme.INK_TEXT)
		_over.draw_string_outline(face, p, n[0], HORIZONTAL_ALIGNMENT_LEFT, -1, px, 5, Color(UiTheme.SHEET, 0.85))
		_over.draw_string(face, p, n[0], HORIZONTAL_ALIGNMENT_LEFT, -1, px, MapStyle.ENAMEL if kind == "lake" else UiTheme.INK_TEXT)
	if mark_name != "" and _grid_m <= 1000.0:
		_over.draw_circle(mid, 19.0, UiTheme.MARK, false, 4.0, true)
		_over.draw_circle(mid, 3.5, UiTheme.MARK, true, -1.0, true)
