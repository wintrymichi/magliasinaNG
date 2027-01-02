class_name MiniMap
extends CanvasLayer
## The map at the bottom left while driving, a relief model seen from above and turned to where the car looks: ground, lakes and roads, the
## houses in the colours of their own roofs with a short shadow. Over its lower edge the road's name, its speed limit, high up the altitude.
## What it is drawn from is made by MapGround; a frame only moves it.

const SIZE := Vector2(300, 212)
const EDGE := 28.0                       ## px from the corner of the screen
const CAR_AT := Vector2(0.5, 0.55)       ## of SIZE
const TOWN := 2500.0                     ## m, how far a village may be whose name stands there on a road without one
const LOOK_S := 0.35                     ## s between two looks for the road's name
const CLOSE := 5.5                       ## m a pixel, beyond it houses and small roads are specks: only the far picture
const HIGH := 650.0                      ## m, from here on a driver wants to know the altitude
const SHADOW := Vector2(4.5, 5.5)        ## m, of a house; the sun stands in the north-west, as in the relief
const WIDE: Array[float] = [1.0, 3.4, 4.6, 7.0]      # px of a road by its class: track, small, road, main

const DAY := {"land": Color("b3ab9a"), "meadow": Color("8b9a5c"), "wood": Color("56703b"), "water": Color("4d8c9f"), "shore": Color("d8d2c2")}
const NIGHT := {"land": Color("4b463d"), "meadow": Color("39412b"), "wood": Color("242f1d"), "water": Color("16303b"), "shore": Color("4f4a40")}
const ROAD: Array[Color] = [Color("b59a72"), Color("d6d0c2"), Color("e6e1d4"), Color("fbf7ea")]
const ROAD_EDGE: Array[Color] = [Color("b59a72"), Color("6f695d"), Color("5f594e"), Color("4a453c")]
# at night the streets are lit
const ROAD_NIGHT: Array[Color] = [Color("5e4e38"), Color("a08a60"), Color("c7a767"), Color("edc778")]
const EDGE_NIGHT: Array[Color] = [Color("5e4e38"), Color("77684c"), Color("8c7850"), Color("b3935a")]
const DARK := Color("11110f")
const ARROW := Color("e2392b")

var game: Game
var ground := MapGround.new()
var _map := TicinoMap.one()
var _root := Control.new()
var _paper := Control.new()              # its frame
var _sheet := Control.new()              # cuts off what is larger
var _world := Node2D.new()               # map metres, north up, turned and moved as a whole
var _marks := Control.new()
var _layers := {}                        # name -> Node2D in _world
var _soil: Array[ShaderMaterial] = []    # of the far and the near ground
var _road: Array[ShaderMaterial] = []    # of the edges and the roads
var _tiles := ShaderMaterial.new()       # of the houses
var _m := 2.2                            # metres a pixel
var _mid := Vector2.INF
var _turn := 0.0
var _high := 0.0
var _night := -1.0                       # what the colours are set for
var _limit := 0                          # km/h, 0: none known
var _limit_old := 0.0                    # s since it was last seen
var _net: TrafficNet
var _kinds := {}                         # zone -> MapGround.kinds_of its layers
var _name := ""
var _look_in := 0.0
var _task := -1                          # the worker that looks for the road
var _found := {}
var _town := ""                          # the village near it
var _by_town := false                    # the name that stands there is the village's
var _reach := 0.0


func _init(the_game: Game) -> void:
	game = the_game
	layer = 4
	ground.roads = _map.roads


func _ready() -> void:
	add_child(_root)
	_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for c: Control in [_paper, _sheet]:
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
		c.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
		c.offset_left = EDGE
		c.offset_right = EDGE + SIZE.x
		c.offset_top = -EDGE - SIZE.y
		c.offset_bottom = -EDGE
		_root.add_child(c)
	_paper.draw.connect(func() -> void: _paper.draw_rect(Rect2(Vector2.ZERO, SIZE).grow(1.5), DARK))
	_sheet.clip_contents = true
	_sheet.add_child(_world)
	for i in 2:
		_soil.append(ShaderMaterial.new())
		_soil[i].shader = preload("res://shaders/mini_ground.gdshader")
		_soil[i].set_shader_parameter("inner", Vector2(MapGround.FAR_PX + 2, 1.0) if i == 0 else Vector2(MapGround.N, 0.5))
		_road.append(ShaderMaterial.new())
		_road[i].shader = preload("res://shaders/mini_roads.gdshader")
		_road[i].set_shader_parameter("edge", i == 0)
	_tiles.shader = preload("res://shaders/mini_roofs.gdshader")
	for l: Array in [["far", _soil[0], _draw_far], ["soil", _soil[1], _draw_soil], ["edges", _road[0], _draw_roads.bind("edges")],
			["roads", _road[1], _draw_roads.bind("roads")], ["shadows", _tiles, _draw_roofs.bind("shadows")], ["roofs", _tiles, _draw_roofs.bind("roofs")]]:
		var n := Node2D.new()
		n.material = l[1]
		n.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		n.draw.connect(l[2])
		# Godot works out where a mesh lies without the transform it is drawn with, and leaves it out as off the screen
		RenderingServer.canvas_item_set_custom_rect(n.get_canvas_item(), true, Rect2(-2e5, -2e5, 4e5, 4e5))
		_world.add_child(n)
		_layers[l[0]] = n
	_layers.shadows.position = SHADOW
	_layers.shadows.modulate = Color(0.0, 0.0, 0.0, 0.42)
	_marks.size = SIZE
	_marks.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_marks.draw.connect(_draw_marks)
	_sheet.add_child(_marks)
	for c: Vector2 in [Vector2.ZERO, Vector2(1, 0), Vector2(0, 1), Vector2.ONE]:
		_reach = maxf(_reach, (SIZE * (c - CAR_AT)).length())
	if game:
		ground.file_of = _file_of


## How much of the corner it takes, for what else wants to stand there.
func height() -> float:
	return SIZE.y + 14.0 if visible else 0.0


func update(at: Transform3D, speed: float, dt: float) -> void:
	visible = Settings.get_option("minimap") == 1 and not game.menu.visible and not game.free.on and not game.loading.visible
	if not visible:
		return
	_map.tiles.tick()
	var p := MapRoads.from_scene(at.origin)
	var f := -at.basis.z
	var turn := atan2(f.x, -f.z)             # 0 to the north, to the right positive
	# twice the view on the motorway; in the jet far more
	var want := clampf(1.9 + speed * 0.055, 1.9, 4.2) if not game.jet.on else clampf(speed * 0.1, 6.0, 22.0)
	_m = lerpf(_m, want, 1.0 - exp(-dt * 0.9))
	if Vector2(f.x, f.z).length() > 0.3:      # on its roof or straight up it has no direction
		_turn = lerp_angle(_turn, turn, 1.0 - exp(-dt * 9.0)) if _mid != Vector2.INF and _mid.distance_to(p) < 200.0 else turn
	_mid = p
	_high = at.origin.y
	look(game.daylight.night)
	_look_in -= dt
	_limit_old += dt
	if _look_in < 0.0 and _task < 0 and _map.roads.ready():
		_look_in = LOOK_S
		if _net == null and game.traffic.sim:
			_net = game.traffic.sim.net
		_task = WorkerThreadPool.add_task(_look.bind(p, at.origin.y, Vector2(f.x, -f.z), game.traffic.amount() == 0), false, "name of the road")
	elif _task >= 0 and WorkerThreadPool.is_task_completed(_task):
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1
		var n: String = _found.get("name", "") if _found.get("dist", INF) < 14.0 and not game.jet.on else ""
		_by_town = n == ""
		_name = _town if _by_town else n
		var limit: int = _found.get("limit", 0) if not game.jet.on else 0
		if limit or _limit_old > 3.0 or game.jet.on:       # a junction has none of its own
			_limit = limit
			_limit_old = 0.0


func _exit_tree() -> void:
	ground.finish()
	if _task >= 0:
		WorkerThreadPool.wait_for_task_completion(_task)


## Puts the picture to _mid, _turn, _m; `night` 0..1.
func look(night: float) -> void:
	var close := _m < CLOSE
	if ground.run(_mid, _reach * _m, close):
		for l: Node2D in _layers.values():
			l.queue_redraw()
	if _layers.roofs.visible != close:
		for l: String in ["soil", "shadows", "roofs"]:
			_layers[l].visible = close
		_layers.edges.queue_redraw()
		_layers.roads.queue_redraw()
	var q := Vector2(_mid.x, -_mid.y)
	_world.transform = Transform2D(-_turn, Vector2.ONE / _m, 0.0, SIZE * CAR_AT) * Transform2D(0.0, -q)
	# from a jet the streets are hairs
	var z := sqrt(minf(1.25, 2.2 / _m)) if close else pow(2.2 / _m, 0.72)
	_tiles.set_shader_parameter("m", _m)
	for i in 2:
		_road[i].set_shader_parameter("m", _m)
		_road[i].set_shader_parameter("wide", WIDE.map(func(w: float) -> float: return w * z))
	_road[0].set_shader_parameter("more", 1.6 if close else 0.9)
	if absf(night - _night) > 0.004 or _night < 0.0:
		_night = night
		for k: String in DAY:
			for s in _soil:
				s.set_shader_parameter(k, DAY[k].lerp(NIGHT[k], night))
		_road[0].set_shader_parameter("colour", _mixed(ROAD_EDGE, EDGE_NIGHT, night))
		_road[1].set_shader_parameter("colour", _mixed(ROAD, ROAD_NIGHT, night))
		var dim := lerpf(1.0, 0.42, night)
		_layers.roofs.modulate = Color(dim, dim, dim)
	_marks.queue_redraw()


static func _mixed(a: Array[Color], b: Array[Color], t: float) -> PackedColorArray:
	var out := PackedColorArray()
	for i in a.size():
		out.append(a[i].lerp(b[i], t))
	return out


## Where the terrain of a tile lies and what its layers are.
func _file_of(t: Vector2i) -> Array:
	var index := game.world.index
	var zone: String = index.tiles.get(t, "")
	if zone == "":
		return []
	if not _kinds.has(zone):
		_kinds[zone] = MapGround.kinds_of(index.zones[zone].layers)
	return [index.path(zone, "terrain/%d_%d.res" % [t.x, t.y]), _kinds[zone]]


## Worker: the road under the car and its speed limit.
func _look(p: Vector2, high: float, way: Vector2, alone: bool) -> void:
	var found := _map.roads.nearest(p, 30.0, high, way)
	_town = _map.places.town_near(p, TOWN) if _map.places.ready() else ""
	if _net == null and alone:                # nobody drives: then the traffic has not read its roads
		var n := TrafficNet.new()
		if n.load_file():
			_net = n
	if _net:
		found.limit = limit_at(_net, p, high, way)
	_found = found


## km/h on the lane under `p` (map metres) that leads the way one looks; 0 beside the roads and in a junction.
static func limit_at(net: TrafficNet, p: Vector2, high: float, way: Vector2) -> int:
	var x := p.x
	var z := -p.y
	var best := 9.0
	var out := 0
	for cy in range(floori(z / TrafficNet.CELL) - 1, floori(z / TrafficNet.CELL) + 2):
		for cx in range(floori(x / TrafficNet.CELL) - 1, floori(x / TrafficNet.CELL) + 2):
			for l: int in net.cells.get(Vector2i(cx, cy), PackedInt32Array()):
				if net.flags[l] & TrafficNet.ACROSS:
					continue
				for i in range(net.first_pt[l], net.first_pt[l + 1] - 1):
					var ax := net.pt[i * 3] * 0.01 - x
					var az := net.pt[i * 3 + 2] * 0.01 - z
					if ax * ax + az * az > 10000.0:
						continue
					var d := Vector2(net.pt[i * 3 + 3] * 0.01 - x - ax, net.pt[i * 3 + 5] * 0.01 - z - az)
					var t := clampf(-(ax * d.x + az * d.y) / maxf(d.length_squared(), 1e-6), 0.0, 1.0)
					var far := Vector2(ax + d.x * t, az + d.y * t).length()
					if far >= best or absf(net.pt[i * 3 + 1] * 0.01 - high) > 6.0:
						continue
					if d.x * way.x - d.y * way.y < 0.0:
						far += 3.0
					if far < best:
						best = far
						out = l + 1
	return roundi(net.limit[out - 1] * 0.12) * 10 if out else 0


func _draw_far() -> void:
	for t: Vector2i in ground.far:
		if ground.far[t][0]:
			_layers.far.draw_texture_rect(ground.far[t][0], ground.far_rect(t), false)


func _draw_soil() -> void:
	for t: Vector2i in ground.near:
		if ground.near[t][0]:
			_layers.soil.draw_texture_rect(ground.near[t][0], Rect2(Vector2(t.x, -t.y - 1) * MapGround.TILE, Vector2.ONE * MapGround.TILE), false)


static func _corner(t: Vector2i) -> Transform2D:
	return Transform2D(0.0, Vector2(t.x, -t.y) * MapGround.TILE)


func _draw_roads(who: String) -> void:
	if _m < CLOSE:
		for t: Vector2i in ground.near:
			if ground.near[t][1]:
				_layers[who].draw_mesh(ground.near[t][1], null, _corner(t))
	else:
		for t: Vector2i in ground.far:
			if ground.far[t][1]:
				var r := ground.far_rect(t)
				_layers[who].draw_mesh(ground.far[t][1], null, Transform2D(0.0, Vector2(r.position.x, r.end.y)))


func _draw_roofs(who: String) -> void:
	for t: Vector2i in ground.near:
		if ground.near[t][2]:
			_layers[who].draw_mesh(ground.near[t][2], null, _corner(t))


func _draw_marks() -> void:
	# a dark foot for the writing
	var y := SIZE.y - 58.0
	var fade := [[0.0, 0.0], [32.0, 0.72], [58.0, 0.86]]
	for i in 2:
		var a := Color(DARK, fade[i][1])
		var b := Color(DARK, fade[i + 1][1])
		_marks.draw_polygon(PackedVector2Array([Vector2(0, y + fade[i][0]), Vector2(SIZE.x, y + fade[i][0]), Vector2(SIZE.x, y + fade[i + 1][0]),
				Vector2(0, y + fade[i + 1][0])]), PackedColorArray([a, a, b, b]))
	# north, on the edge where it is
	var c := SIZE * CAR_AT
	var d := Vector2.UP.rotated(-_turn)
	var room := Rect2(Vector2.ONE * 11.0, SIZE - Vector2(22.0, 64.0))
	var far := INF
	for i in 2:
		if absf(d[i]) > 1e-4:
			far = minf(far, ((room.end[i] if d[i] > 0.0 else room.position[i]) - c[i]) / d[i])
	var n := c + d * far
	_marks.draw_rect(Rect2(n - Vector2(8, 8), Vector2(16, 16)), MapStyle.INK)
	_marks.draw_string(UiTheme.font(750, 100), n + Vector2(-8, 4.5), "N", HORIZONTAL_ALIGNMENT_CENTER, 16, 13, Color.WHITE)
	_draw_arrow(c, 11.5)
	# below
	var mid := SIZE.y - 19.0
	var right := SIZE.x - 11.0
	if _limit:
		_draw_limit(Vector2(SIZE.x - 21.0, mid), 14.5)
		right -= 34.0
	if _high > HIGH:
		var s := "%d m" % roundi(_high)
		var f := UiTheme.font(500, 100)
		var w := f.get_string_size(s, HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x
		_marks.draw_string(f, Vector2(right - w, mid + 5.5), s, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color.WHITE)
		right -= w + 12.0
	if _name:
		var f := UiTheme.font(500 if _by_town else 700, 100)
		_marks.draw_string(f, Vector2(11.0, mid + 6.5), _fit(f, _name, 18, right - 11.0), HORIZONTAL_ALIGNMENT_LEFT, -1, 18, Color.WHITE)


static func _fit(f: Font, text: String, size: int, wide: float) -> String:
	if f.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x <= wide:
		return text
	while text and f.get_string_size(text + "…", HORIZONTAL_ALIGNMENT_LEFT, -1, size).x > wide:
		text = text.left(-1)
	return text.strip_edges() + "…"


func _draw_arrow(at: Vector2, size: float) -> void:
	var p := PackedVector2Array([Vector2(0, -1.25), Vector2(0.85, 0.95), Vector2(0, 0.5), Vector2(-0.85, 0.95)])
	for i in p.size():
		p[i] = at + p[i] * size
	var edge := p.duplicate()
	edge.append(p[0])
	_marks.draw_polyline(edge, Color.WHITE, size * 0.5, true)
	for q in p:
		_marks.draw_circle(q, size * 0.25, Color.WHITE, true, -1.0, true)
	_marks.draw_colored_polygon(p, ARROW)


func _draw_limit(at: Vector2, r: float) -> void:
	_marks.draw_circle(at, r, Color.WHITE.lerp(Color("d9d6cb"), maxf(_night, 0.0)), true, -1.0, true)
	_marks.draw_circle(at, r * 0.86, MapStyle.RED, false, r * 0.24, true)
	var f := UiTheme.font(700, 88 if _limit >= 100 else 100)
	var size := 13 if _limit >= 100 else 15
	_marks.draw_string(f, at + Vector2(-r, size * 0.36), str(_limit), HORIZONTAL_ALIGNMENT_CENTER, r * 2.0, size, MapStyle.INK)
