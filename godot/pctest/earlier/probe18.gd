extends Node
## Drives the exported game by itself: --plan=flow|road|fps. Not part of the game.

class Counter extends Logger:
	var seen := {}
	func _log_error(_f: String, file: String, l: int, code: String, why: String, _e: bool, t: int, _b: Array[ScriptBacktrace]) -> void:
		var k := "%s %s:%d %s %s" % ["WARN" if t == 1 else "ERROR", file.get_file(), l, code.left(90), why.left(160)]
		seen[k] = seen.get(k, 0) + 1

const OUT := "TD_ROOT/prova/out/"
var Self: GDScript = load("TD_ROOT/prova/self_driver.gd")
var Racer: GDScript = load("TD_ROOT/prova/race_driver.gd")
var log_ := Counter.new()
var g: Game
var tag := ""


func _enter_tree() -> void:
	OS.add_logger(log_)


func _ready() -> void:
	_go.call_deferred()
	process_mode = PROCESS_MODE_ALWAYS
	if Game.option("cap") != "":
		Engine.max_fps = int(Game.option("cap"))
	_hands_off()
	get_tree().process_frame.connect(_hands_off)


## Somebody works at the PC: the game must not hide or hold the mouse, nor come to the front.
func _hands_off() -> void:
	if Input.mouse_mode != Input.MOUSE_MODE_VISIBLE:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if Game.option("cap") != "" and Engine.max_fps != int(Game.option("cap")):
		Engine.max_fps = int(Game.option("cap"))
	if Game.option("asis") != "":
		return
	var w := get_window()
	if w.mode != Window.MODE_WINDOWED:
		print("HANDS OFF: was mode %d" % w.mode)
		w.mode = Window.MODE_WINDOWED
	if w.position != Vector2i(0, 0):
		w.position = Vector2i(0, 0)
	if w.size != Vector2i(2560, 1440):
		w.size = Vector2i(2560, 1440)


func say(s: String) -> void:
	print("PROBE %6.1f s  %s" % [Time.get_ticks_msec() / 1000.0, s])


func shot(name: String) -> void:
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_jpg(OUT + name + ".jpg", 0.9)


func wait(s: float) -> void:
	await get_tree().create_timer(s).timeout


func _go() -> void:
	tag = Game.option("tag", Game.option("plan"))
	while not get_tree().current_scene is Game:
		await get_tree().process_frame
	g = get_tree().current_scene
	g.testing = true
	await g.ready_to_drive
	say("ready; card %s, window %s, quality %d, hour choice %d, zones %d" % [RenderingServer.get_video_adapter_name(), get_window().size,
			Graphics.get_option("quality"), Graphics.get_option("time"), g.world.index.zones.size()])
	await call("_" + Game.option("plan"))
	for k: String in log_.seen:
		say("log %d x %s" % [log_.seen[k], k])
	say("instances message: %d" % log_.seen.keys().filter(func(k: String) -> bool: return "Too many instances" in k).size())
	say("end")
	get_tree().quit()


func _find(n: String) -> Dictionary:
	for s: Dictionary in g.world.index.spawns:
		if n in str(s.name).to_lower():
			return s
	return {}


func _travel(n: String) -> bool:
	var s := _find(n)
	if s.is_empty():
		say("no place " + n)
		return false
	var t := Time.get_ticks_msec()
	g.menu.jump.emit(s)
	await g.ready_to_drive
	g.menu.close()
	say("%s after %.1f s" % [s.name, (Time.get_ticks_msec() - t) / 1000.0])
	return true


## Drives for some seconds along the road; gives the frame times (ms) and how far it went.
func _along(seconds: float, kmh: float) -> Array:
	var d: RefCounted = Self.new()
	d.top_speed = kmh / 3.6
	var ms := PackedFloat32Array()
	var far := 0.0
	var end := Time.get_ticks_usec() + int(seconds * 1e6)
	var hits := 0
	while Time.get_ticks_usec() < end:
		d.drive(g.car, g.world)
		var a := Time.get_ticks_usec()
		var n := Engine.get_process_frames()
		await get_tree().physics_frame
		far += g.car.linear_velocity.length() / 120.0
		if g.car.hit > 0.3:
			hits += 1
	return [far, hits]


var _times := PackedFloat32Array()
var _keep := false
var _last := 0

func _process(_dt: float) -> void:
	var now := Time.get_ticks_usec()
	if _keep:
		_times.append((now - _last) / 1000.0)
	_last = now


func _flow() -> void:
	say("menu visible %s, at start %s" % [g.menu.visible, g.menu.at_start])
	await wait(1.5)
	await shot(tag + "_menu")
	for s: CarSpec in CarSpec.all():
		g.use_car(s, s.paint)
		await wait(0.8)
		say("car %s: body %s, visible parts %d" % [s.name, g.body.file, g.body.model.get_child_count()])
		await shot(tag + "_car_" + g.body.file)
	g.menu.close()
	for n: String in ["magliaso_paese", "lugano", "bellinzona", "airolo", "chiasso", "locarno", "biasca", "magliaso_paese"]:
		if await _travel(n):
			var r := await _along(5.0, 60)
			say("  drove %.0f m, blows %d, height %.0f, instances message so far %d" % [r[0], r[1], g.car.global_position.y,
					log_.seen.keys().filter(func(k: String) -> bool: return "Too many instances" in k).size()])
			await shot("%s_%s" % [tag, n])
	await _rest()


func _rest() -> void:
	await wait(1.0)
	g.menu.close()
	var race: Dictionary = g.trial.book.find("001")
	say("race %s, playable %s" % [race.get("name", "?"), g.trial.book.playable(race, g.world.index)])
	g.trial.start(race)
	await g.ready_to_drive
	await wait(1.5)
	await shot(tag + "_lights")
	while g.trial.state != TimeTrial.RUN:
		await get_tree().physics_frame
	var way: RefCounted = Racer.new(g.trial.line, 20.0, 5.0)
	g.car.handbrake = 0.0
	var t0 := Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < 25000 and g.trial.state == TimeTrial.RUN:
		way.drive(g.car)
		await get_tree().physics_frame
	await shot(tag + "_race")
	say("race after 25 s: gate %d of %d, clock %.1f, %d km/h" % [g.trial.next, race.gates.size(), g.trial.total(), g.car.speed * 3.6])
	g.trial.stop()
	# a crash: off the road with full gas
	await _travel("magliaso_paese")
	var most := 0.0
	t0 = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < 14000 and most < 8.0:
		var u := (Time.get_ticks_msec() - t0) / 1000.0
		g.car.gas = 1.0
		g.car.brake = 0.0
		g.car.handbrake = 0.0
		g.car.steer = 0.0 if u < 3.5 else 0.5
		await get_tree().physics_frame
		most = maxf(most, g.car.hit)
	g.car.gas = 0.0
	say("crash: hardest blow %.1f m/s, broken %s" % [most, str(g.damage.get("broken")).left(300)])
	await wait(0.6)
	await shot(tag + "_crash")
	await wait(1.5)
	await shot(tag + "_crash2")
	say("graphics memory %.0f MB" % (Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0))


func _fps() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	for n: String in Game.option("places", "magliaso_paese,lugano").split(","):
		if not await _travel(n):
			continue
		await wait(6.0)                       # the rest of the surroundings loads
		_times.clear()
		_keep = true
		var r := await _along(20.0, 50)
		_keep = false
		var a := _times.duplicate()
		a.sort()
		var sum := 0.0
		for x in a:
			sum += x
		var k := maxi(1, a.size() / 100)
		var bad := 0.0
		for i in k:
			bad += a[a.size() - 1 - i]
		say("FPS %s: mean %.0f, 1 %% worst %.0f, longest frame %.1f ms, over 25 ms %d; %d frames, %.0f m, blows %d" % [n, 1000.0 * a.size() / sum,
				1000.0 * k / bad, a[-1], Array(a).filter(func(x: float) -> bool: return x > 25.0).size(), a.size(), r[0], r[1]])
		await shot("%s_%s" % [tag, n])


## Slowly along the road, 60 pictures a second (start with --fixed-fps 60). The lower half of the picture is averaged in
## patches; one that jumps and comes straight back is flicker. The three pictures of the worst jumps are saved.
func _road() -> void:
	for n: String in Game.option("places", "magliaso_paese").split(","):
		if not await _travel(n):
			continue
		await wait(4.0)
		var d: RefCounted = Self.new()
		d.top_speed = 20.0 / 3.6
		g.hud.visible = false
		var small: Array[PackedByteArray] = []
		var pics: Array[Image] = []
		var top := []                          # [levels, frame, patch]
		var flick := 0
		var strong := 0
		var all := 0
		var far := 0.0
		var frames := int(Game.option("frames", "900"))
		for f in frames + 120:
			d.drive(g.car, g.world)
			await get_tree().physics_frame
			d.drive(g.car, g.world)
			await RenderingServer.frame_post_draw
			if f < 120:
				continue
			far += g.car.linear_velocity.length() / 60.0
			var img := get_viewport().get_texture().get_image()
			pics.append(img)
			var grey: Image = img.duplicate()
			grey.convert(Image.FORMAT_L8)
			grey.resize(1024, 512, Image.INTERPOLATE_BILINEAR)
			grey.generate_mipmaps()
			var from := grey.get_mipmap_offset(4)
			small.append(grey.get_data().slice(from, from + 64 * 32))
			if small.size() > 3:
				small.pop_front()
				pics.pop_front()
			if small.size() < 3:
				continue
			var worst := 0
			var at := 0
			for i in range(64 * 17, 64 * 32):
				var up := small[1][i] - small[0][i]
				var back := small[1][i] - small[2][i]
				if up * back > 0:
					var j := mini(absi(up), absi(back))
					flick += 1 if j >= 2 else 0
					strong += 1 if j >= 5 else 0
					if j > worst:
						worst = j
						at = i
			all += 64 * 15
			if worst >= 4 and top.size() < 6 and (top.is_empty() or f - top[-1][1] > 60):
				top.append([worst, f, Vector2i(at % 64, at / 64)])
				for i in 3:
					pics[i].save_jpg("%s%s_%s_f%d_%d.jpg" % [OUT, tag, n, f, i], 0.95)
			if f % 300 == 0:
				img.save_jpg("%s%s_%s_%d.jpg" % [OUT, tag, n, f], 0.95)
		say("ROAD %s: %.0f m at %.0f km/h, patches that jump %.4f %%, strongly %.4f %%, worst moments %s" % [n, far, far / frames * 216.0,
				100.0 * flick / all, 100.0 * strong / all, top])


func _crash() -> void:
	await wait(1.0)
	g.menu.close()
	for n: String in ["bre_sopra", "bellinzona"]:
		await _travel(n)
		var most := 0.0
		var top_ := 0.0
		var t0 := Time.get_ticks_msec()
		while Time.get_ticks_msec() - t0 < 7000:
			g.car.gas = 1.0
			g.car.brake = 0.0
			g.car.handbrake = 0.0
			g.car.steer = 0.25 if n == "bellinzona" else 0.0
			await get_tree().physics_frame
			most = maxf(most, g.car.hit)
			top_ = maxf(top_, g.car.speed)
		g.car.gas = 0.0
		say("crash %s: top %.0f km/h, hardest blow %.1f m/s, broken %s" % [n, top_ * 3.6, most, str(g.damage.get("broken")).left(300)])
		await shot("crash_" + n)
		g._rescue()
		await g.ready_to_drive
		await wait(0.5)
		say("after R: broken %s" % str(g.damage.get("broken")))
		await shot("crash_" + n + "_r")


## 20 km/h up the hill climb, 60 pictures a second: only the asphalt left and right in front of the car, in patches of 4, 8
## and 16 pixels. Counts patches that jump by 3 levels or more and come straight back.
func _asphalt() -> void:
	await wait(1.0)
	g.menu.close()
	var race: Dictionary = g.trial.book.find(Game.option("line", "001"))
	g.trial.start(race)
	await g.ready_to_drive
	while g.trial.state != TimeTrial.RUN:
		await get_tree().physics_frame
	g.car.handbrake = 0.0
	var way: RefCounted = Racer.new(g.trial.line, 20.0 / 3.6, 5.0)
	var last := {4: [], 8: [], 16: []}
	var jump := {4: 0, 8: 0, 16: 0}
	var all := {4: 0, 8: 0, 16: 0}
	var pics: Array[Image] = []
	var worst := []
	var from := g.trial.driven
	var frames := int(Game.option("frames", "1200"))
	for f in frames + 150:
		for i in 2:
			way.drive(g.car)
			await get_tree().physics_frame
		await RenderingServer.frame_post_draw
		if f < 150:
			from = g.trial.driven
			continue
		var img := get_viewport().get_texture().get_image()
		pics.append(img)
		if pics.size() > 3:
			pics.pop_front()
		var s := img.get_size()
		var part := img.get_region(Rect2i(int(s.x * 0.41) , int(s.y * 0.36), 256, 64))     # the road in front, beyond the car's roof
		part.convert(Image.FORMAT_L8)
		part.generate_mipmaps()
		for k: int in [4, 8, 16]:
			var l: Array = last[k]
			var level := int(log(k) / log(2) + 0.5)
			var o := part.get_mipmap_offset(level)
			l.append(part.get_data().slice(o, o + (256 / k) * (64 / k)))
			if l.size() > 3:
				l.pop_front()
			if l.size() < 3:
				continue
			for i in l[1].size():
				all[k] += 1
				var up: int = l[1][i] - l[0][i]
				var back: int = l[1][i] - l[2][i]
				if up * back > 0 and mini(absi(up), absi(back)) >= 3:
					jump[k] += 1
					if k == 8 and mini(absi(up), absi(back)) >= 6 and worst.size() < 4 and (worst.is_empty() or f - worst[-1][1] > 90):
						worst.append([mini(absi(up), absi(back)), f])
						for q in 3:
							pics[q].save_png("%sasphalt_f%d_%d.png" % [OUT, f, q])
		if f % 400 == 200:
			img.save_jpg("%sasphalt_%d.jpg" % [OUT, f], 0.95)
	say("ASPHALT %s: %.0f m; patches that jump and come back: 4 px %.4f %%, 8 px %.4f %%, 16 px %.4f %%; worst %s" % [race.name, g.trial.driven - from,
			100.0 * jump[4] / all[4], 100.0 * jump[8] / all[8], 100.0 * jump[16] / all[16], worst])


func _menu_race(id: String) -> bool:
	await wait(1.0)
	if not g.menu.visible:
		g.menu.open()
	var page: Control = g.menu.races
	var key := ""
	for k: String in g.menu._pages:
		if g.menu._pages[k] == page or g.menu._pages[k].is_ancestor_of(page):
			key = k
	g.menu._show_page(key)
	await wait(0.3)
	for k: String in page._buttons:
		if k.begins_with(id):
			page._buttons[k].pressed.emit()
	await wait(0.4)
	await shot("menu_race_" + id)
	page._go.pressed.emit()
	await g.ready_to_drive
	say("menu page '%s': race %s started, menu visible %s" % [key, g.trial.race.get("name", "?"), g.menu.visible])
	return true


## From the menu into a climb, and up it for a while.
func _climb() -> void:
	await _menu_race(Game.option("line", "001"))
	await _up(float(Game.option("seconds", "30")), 60.0)
	await shot("climb")
	say("climb: gate %d, %.0f m, clock %.1f, penalty %.0f, %d km/h" % [g.trial.next, g.trial.driven, g.trial.total(), g.trial.penalty, g.car.speed * 3.6])


var _slow := []

func _up(seconds: float, kmh: float) -> float:
	while g.trial.state != TimeTrial.RUN:
		await get_tree().physics_frame
	g.car.handbrake = 0.0
	var way: RefCounted = Racer.new(g.trial.line, kmh / 3.6, 5.0)
	_times.clear()
	_slow.clear()
	var from := g.trial.driven
	_keep = true
	var end := Time.get_ticks_usec() + int(seconds * 1e6)
	var last := _times.size()
	while Time.get_ticks_usec() < end and g.trial.state == TimeTrial.RUN:
		way.drive(g.car)
		await get_tree().physics_frame
		if _times.size() > last:
			last = _times.size()
			if _times[-1] > 40.0 and _slow.size() < 12:
				_slow.append("%.0f ms at %.0f m hit %.1f add %.0f %s" % [_times[-1], g.trial.driven, g.car.hit, g.world.stats.worst_add_ms, g.world.stats.worst_kind])
	_keep = false
	return g.trial.driven - from


## FPS on two roads that the driver knows: Magliaso (001) and Lugano (102, from Paradiso).
func _fps2() -> void:
	if Game.option("amount") != "":
		_amount(int(Game.option("amount")))
	if Game.option("full") != "":
		get_window().mode = Window.MODE_FULLSCREEN
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	for id: String in Game.option("lines", "001,102").split(","):
		g.trial.start(g.trial.book.find(id))
		await g.ready_to_drive
		var far := await _up(float(Game.option("seconds", "22")), 50.0)
		var a := _times.duplicate()
		a.sort()
		var sum := 0.0
		for x in a:
			sum += x
		var k := maxi(1, a.size() / 100)
		var bad := 0.0
		for i in k:
			bad += a[a.size() - 1 - i]
		say("%s" % get_window().size)
		say("FPS2 %s: mean %.0f, 1 %% worst %.0f, longest %.1f ms, over 25 ms %d of %d; %.0f m; slow: %s" % [g.trial.race.name, 1000.0 * a.size() / sum,
				1000.0 * k / bad, a[-1], Array(a).filter(func(x: float) -> bool: return x > 25.0).size(), a.size(), far, _slow])
		await shot("fps2_" + id)
		g.trial.stop()


## Trees at two places, from the car and from the side, still and a little later (what changes by itself).
func _trees() -> void:
	await wait(1.0)
	g.menu.close()
	g.hud.visible = false
	for n: String in Game.option("places", "magliaso_paese,paradiso,massagno").split(","):
		await _travel(n)
		await wait(5.0)
		g.set_process(false)
		g.hud.visible = false
		if Game.option("gallery") != "":
			for k in 8:
				var q: Array = []
				for i in 200:
					for w: Array in g.traffic.near:
						if w[0].kind == k:
							q = w
							break
					if q.size():
						break
					if i == 20 and g.traffic.near.size() > 2:
						g.traffic.near[2][0].kind = k
					await wait(0.05)
				if q.is_empty():
					say("no kind %d" % k)
					continue
				var who: Object = q[0]
				var half: float = TrafficKinds.ALL[k].size.z / 2.0 if TrafficKinds.ALL[k].has("size") else [1.8, 2.1, 2.4, 2.35, 2.25, 2.7, 4.3, 5.9][k]
				for v: Array in [["front", Vector3(2.9, 1.7, -half - 2.6), Vector3(0.0, 0.8, -half * 0.35)], ["rear", Vector3(2.9, 1.8, half + 2.6), Vector3(0.0, 0.8, half * 0.35)]]:
					var till := Time.get_ticks_msec() + 700
					while Time.get_ticks_msec() < till:
						for w: Array in g.traffic.near:
							if w[0] == who:
								var x: Transform3D = g.traffic.pose(w)
								g.camera.look_at_from_position(x * v[1], x * v[2])
						await get_tree().process_frame
					await shot("kind_%d_%s" % [k, v[0]])
		var c := g.car.global_transform
		for a in 3:
			var dir := (-c.basis.z).rotated(Vector3.UP, a * TAU / 3.0)
			g.camera.look_at_from_position(c.origin + Vector3(0, 2.6, 0) , c.origin + dir * 20 + Vector3(0, 4.0, 0))
			await wait(0.6)
			await shot("trees_%s_%d" % [n, a])
		g.set_process(true)


## Leaves like the menu's "Esci", at once, after a drive or while a place loads (--when=0,1,2).
func _leave() -> void:
	var when := int(Game.option("when", "0"))
	await wait(1.0)
	if when > 0:
		g.menu.close()
		await _travel("ti_1_0_spawn_paradiso")
	if when == 1:
		await wait(4.0)
	if when == 3:                      # nothing works in the background any more
		g.process_mode = Node.PROCESS_MODE_DISABLED
		await wait(4.0)
	if when == 4:                      # the scene goes first, the program a second later
		g.queue_free()
		await wait(1.5)
		return
	if when == 5:                      # no engine sound thread
		get_node("/root/Sound").queue_free()
		await wait(0.5)
	if when == 6:
		OS.remove_logger(log_)
		await wait(0.3)
	if when == 2:
		g.trial.start(g.trial.book.find("105"))
		await wait(0.4)


## The menu at the sloped start place, from the menu's own camera and from the side.
func _slope() -> void:
	await _travel("ti_0_0_spawn_magliaso")
	g.menu.open()
	await wait(2.5)
	await shot("slope_menu")
	g.menu.visible = false
	g.set_process(false)
	var c := g.car.global_transform
	g.camera.look_at_from_position(c * Vector3(-4.5, 0.9, 0.0), c * Vector3(0, 0.4, 0))
	await wait(0.6)
	await shot("slope_side")
	for n: String in ["ti_0_0_spawn_magliaso", "ti_0_0_spawn_magliaso_paese", "ti_1_0_spawn_paradiso"]:
		g.set_process(true)
		await _travel(n)
		g.menu.open()
		await wait(1.0)
		var gaps := []
		for w: Node3D in g.body.wheels:
			var q := PhysicsRayQueryParameters3D.create(w.global_position + Vector3.UP * 0.2, w.global_position - Vector3.UP * 2.0, 1, [g.car.get_rid()])
			var h := w.get_world_3d().direct_space_state.intersect_ray(q)
			gaps.append("none" if h.is_empty() else "%.3f" % (w.global_position.y - h.position.y))
		say("wheel centre above ground at %s: %s; frozen %s" % [n, gaps, g.car.freeze])


## Many place changes, to catch what breaks the memory. --uncap=1: as many pictures as the card can; --quiet=1: no Sound.
func _hop() -> void:
	if Game.option("uncap") != "":
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	var list := ["paradiso", "ti_0_0_spawn_magliaso_paese", "bellinzona", "bre_sopra", "airolo", "ti_0_0_spawn_agno", "locarno", "biasca"]
	for i in 24:
		await _travel(list[i % list.size()])
		await wait(1.0)
		print("hop %d" % i)


## Races and places in turn, uncapped, as in the run that broke.
func _mix() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var list := ["paradiso", "bellinzona", "ti_0_0_spawn_magliaso_paese", "tresa", "locarno"]
	var races := ["001", "102", "105"]
	for i in int(Game.option("rounds", "8")):
		g.trial.start(g.trial.book.find(races[i % 3]))
		await g.ready_to_drive
		await _up(5.0, 60.0)
		if i % 2:
			g.trial.stop()
		print("hop race %d" % i)
		if i % 3 != 2:
			g.trial.stop()
			await _travel(list[i % list.size()])
			await wait(1.0)
			print("hop %d" % i)


func _names() -> void:
	for s: Dictionary in g.world.index.spawns:
		if "tresa" in str(s.name).to_lower() or "agno" in str(s.name).to_lower() or "dogana" in str(s.name).to_lower():
			print(s)


func _measure(what: String, seconds: float) -> void:
	_times.clear()
	_keep = true
	await wait(seconds)
	_keep = false
	var a := _times.duplicate()
	a.sort()
	var sum := 0.0
	for x in a:
		sum += x
	var k := maxi(1, a.size() / 100)
	var bad := 0.0
	for i in k:
		bad += a[a.size() - 1 - i]
	say("FPS %s: mean %.0f, 1 %% worst %.0f, longest %.1f ms, over 25 ms %d of %d; traffic %s" % [what, 1000.0 * a.size() / sum, 1000.0 * k / bad, a[-1],
			Array(a).filter(func(x: float) -> bool: return x > 25.0).size(), a.size(), g.traffic.stats])


func _amount(n: int) -> void:
	Driving._cfg.set_value("driving", "traffic", n)


## The customs of Ponte Tresa, beside the queue: --amounts=0,2,4.
func _border() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	if Game.option("full") != "":
		get_window().mode = Window.MODE_FULLSCREEN
	await wait(1.0)
	g.menu.close()
	while g.traffic.sim == null:
		await get_tree().process_frame
	var n: TrafficNet = g.traffic.sim.net
	var which := -1
	for i in n.post_names.size():
		if "tresa" in str(n.post_names[i]).to_lower():
			which = i
	say("posts %s; this one %d %s" % [n.post_names, which, n.posts.slice(which * 5, which * 5 + 5)])
	var l := int(n.posts[which * 5])
	# back along the lanes to it
	var back := float(Game.option("back", "70"))
	var long := n.length(l)
	while long < back:
		var was := l
		for q in n.count:
			if n.way_out[q] == l and n.to_post[q] < 100000 and q != l:
				l = q
				break
		if l == was:
			break
		back -= long
		long = n.length(l)
	var s := maxf(long - back, 0.0)
	var p: Vector3 = n.place(l, s, 0, 0)
	var d: Vector3 = (n.place(l, minf(s + 4.0, long), 0, 0) - p).normalized()
	p += d.cross(Vector3.UP) * float(Game.option("aside", "3.4"))
	var tile := Vector2i(floori(p.x / 384.0), floori(-p.z / 384.0))
	for a: String in Game.option("amounts", "0,2,4").split(","):
		_amount(int(a))
		await _travel("ti_0_0_spawn_agno")
		g.jump_to({"name": "dogana", "tile": tile, "p": Vector3(p.x - tile.x * 384.0, p.y + 0.5, p.z + tile.y * 384.0), "yaw": atan2(-d.x, -d.z)})
		await g.ready_to_drive
		await wait(4.0)
		await _measure("dogana, traffico %s" % a, float(Game.option("seconds", "20")))
		await shot("border_%s_a" % a)
		if a == "0":
			continue
		g.set_process(false)
		g.hud.visible = false
		if Game.option("gallery") != "":
			for k in 8:
				var q: Array = []
				for i in 200:
					for w: Array in g.traffic.near:
						if w[0].kind == k:
							q = w
							break
					if q.size():
						break
					if i == 20 and g.traffic.near.size() > 2:
						g.traffic.near[2][0].kind = k
					await wait(0.05)
				if q.is_empty():
					say("no kind %d" % k)
					continue
				var who: Object = q[0]
				var half: float = TrafficKinds.ALL[k].size.z / 2.0 if TrafficKinds.ALL[k].has("size") else [1.8, 2.1, 2.4, 2.35, 2.25, 2.7, 4.3, 5.9][k]
				for v: Array in [["front", Vector3(2.9, 1.7, -half - 2.6), Vector3(0.0, 0.8, -half * 0.35)], ["rear", Vector3(2.9, 1.8, half + 2.6), Vector3(0.0, 0.8, half * 0.35)]]:
					var till := Time.get_ticks_msec() + 700
					while Time.get_ticks_msec() < till:
						for w: Array in g.traffic.near:
							if w[0] == who:
								var x: Transform3D = g.traffic.pose(w)
								g.camera.look_at_from_position(x * v[1], x * v[2])
						await get_tree().process_frame
					await shot("kind_%d_%s" % [k, v[0]])
		var c := g.car.global_transform
		for v: Array in [["b", Vector3(-7, 9, 14), Vector3(-2, 0, -30)], ["c", Vector3(3, 1.7, -2), Vector3(-5, 0.6, -13)], ["d", Vector3(1, 2.0, -20), Vector3(-6, 0.5, 6)], ["f", Vector3(-0.6, 1.5, 1), Vector3(-4, 0.8, -3)], ["g", Vector3(-0.6, 1.6, -9), Vector3(-4, 0.8, -5)]]:
			g.camera.look_at_from_position(c * v[1], c * v[2])
			await wait(0.4)
			await shot("border_%s_%s" % [a, v[0]])
		await wait(8.0)
		await shot("border_%s_e" % a)
		g.set_process(true)
		g.hud.visible = true


## The roads of two races with the traffic on them.
func _free() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	if Game.option("full") != "":
		get_window().mode = Window.MODE_FULLSCREEN
	_amount(int(Game.option("amount", "2")))
	await wait(1.0)
	g.menu.close()
	for id: String in Game.option("lines", "001,102").split(","):
		var line: RaceLine = await _start_on(id)
		await wait(4.0)
		g.car.handbrake = 0.0
		var way: RefCounted = Racer.new(line, float(Game.option("kmh", "50")) / 3.6, 5.0)
		var blows := 0
		var from := g.car.global_position
		var run := [true]
		var drive := func() -> void:
			while run[0]:
				way.drive(g.car)
				await get_tree().physics_frame
				if _times.size() and _times[-1] > 40.0:
					say("slow %.0f ms: %.0f km/h, last hit %.1f on %s, near %d, bodies frame %s" % [_times[-1], g.car.speed * 3.6, g.car.hit, g.car.hit_on, g.traffic.near.size(), g.traffic.stats.worst_frame_ms])
		drive.call()
		await _measure("road %s, traffic %s" % [id, Game.option("amount", "2")], float(Game.option("seconds", "40")))
		run[0] = false
		say("moved %.0f m straight, %.0f km/h, hit %.1f" % [g.car.global_position.distance_to(from), g.car.speed * 3.6, g.car.hit])
		await shot("free_" + id)


## A whole race, with the traffic: --line=001 --kmh=70.
func _race() -> void:
	if Game.option("amount") != "":
		_amount(int(Game.option("amount")))
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await _menu_race(Game.option("line", "001"))
	var far := await _up(float(Game.option("seconds", "420")), float(Game.option("kmh", "65")))
	var a := _times.duplicate()
	a.sort()
	say("race %s: state %d (4 is done), %.0f of %.0f m, gate %d, clock %.1f, penalty %.0f, longest frame %.1f ms, over 25 ms %d of %d; slow %s" % [g.trial.race.name, g.trial.state, far,
			g.trial.line.length, g.trial.next, g.trial.total(), g.trial.penalty, a[-1], Array(a).filter(func(x: float) -> bool: return x > 25.0).size(), a.size(), _slow])
	await wait(2.0)
	await shot("race_end")


## Fast along a race's road without traffic. How near unfinished tiles come, and pairs of pictures: at speed, and from the
## same place 2.5 s later, when all has come: --line=102 --kmh=100 --seconds=50 --pairs=8.
func _fast() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	if Game.option("full") != "":
		get_window().mode = Window.MODE_FULLSCREEN
	_amount(0)
	await wait(1.0)
	g.menu.close()
	var id := Game.option("line", "102")
	var line: RaceLine = await _start_on(id)
	await wait(5.0)
	g.hud.visible = false
	var w: Node = g.world
	var way: RefCounted = Racer.new(line, float(Game.option("kmh", "100")) / 3.6, 6.0)
	var near := {}                         # ring -> nearest unfinished tile (m)
	var late := {}                         # ring -> seconds with an unfinished tile nearer than 100 m
	var most := 0
	var top_ := 0.0
	var sum := 0.0
	var n := 0
	var pairs := int(Game.option("pairs", "8"))
	var seconds := float(Game.option("seconds", "50"))
	var used := 0.0
	var next := seconds / (pairs + 1.0)
	var k := 0
	var far := 0.0
	g.car.handbrake = 0.0
	while used < seconds:
		way.drive(g.car)
		await get_tree().physics_frame
		used += 1.0 / Engine.physics_ticks_per_second
		far += g.car.linear_velocity.length() / Engine.physics_ticks_per_second
		top_ = maxf(top_, g.car.speed)
		n += 1
		var kids := 0
		for j: Dictionary in w._reading + w._ready_list + w._growing:
			if j.kind != "objects":
				continue
			kids += j.get("kids", []).size()
			var o: Vector3 = w._place(j)
			var p := g.car.global_position
			var d := Vector2(maxf(maxf(o.x - p.x, p.x - o.x - 384.0), 0.0), maxf(maxf(o.z - 384.0 - p.z, p.z - o.z), 0.0)).length()
			near[j.r] = minf(near.get(j.r, 1e9), d)
			if d < 100.0:
				late[j.r] = late.get(j.r, 0.0) + 1.0 / Engine.physics_ticks_per_second
		most = maxi(most, kids)
		if used > next and k < pairs and g.car.speed > 8.0:
			var v := g.car.linear_velocity
			var q := g.car.angular_velocity
			var open_ := 0
			for j: Dictionary in w._reading + w._ready_list + w._growing:
				open_ += 1
			var kmh := g.car.speed * 3.6
			await shot("%s_%d_a" % [tag, k])
			g.car.freeze = true
			g.set_process(false)
			var eye := g.camera.global_transform
			await wait(2.5)
			g.camera.global_transform = eye
			await shot("%s_%d_b" % [tag, k])
			say("pair %d at %.0f m, %.0f km/h, unfinished jobs %d" % [k, far, kmh, open_])
			g.set_process(true)
			g.car.freeze = false
			g.car.linear_velocity = v
			g.car.angular_velocity = q
			k += 1
			next = used + seconds / (pairs + 1.0)
	say("FAST %s: %.0f m, mean %.0f, top %.0f km/h; nearest unfinished tile per ring %s m; seconds nearer than 100 m %s; most waiting things %d" % [id, far, far / used * 3.6, top_ * 3.6, near, late, most])


## To the start of a race's road ("102") or of a recorded one ("lac": prova/roads/lac.json).
func _start_on(id: String) -> RaceLine:
	if id.is_valid_int():
		g.trial.start(g.trial.book.find(id))
		await g.ready_to_drive
		var line: RaceLine = g.trial.line
		g.trial.stop()
		await _travel("race_" + id)
		return line
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))
	var flat := []
	for i in range(0, r.size(), 6):
		flat.append_array([r[i][0] * 384.0 + r[i][2], r[i][1] * 384.0 - r[i][4]])
	var l := RaceLine.new({"line": flat, "gates": [{"s": r.size() * 0.5}], "heights": [r[0][3], r[-1][3]]})
	var d := l.point(12.0) - l.point(6.0)
	var o: Array = r[12]
	g.jump_to({"name": id, "tile": Vector2i(int(o[0]), int(o[1])), "p": Vector3(o[2], o[3] + 0.4, o[4]), "yaw": atan2(-d.x, d.y)})
	await g.ready_to_drive
	return l


## The car carried along a recorded road at a fixed speed, all else as in the game: the same drive for every build.
## --line=lac --kmh=60 --amount=2 [--pairs=8]
func _rail() -> void:
	if Game.option("vsync") == "":
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	if Game.option("full") != "":
		get_window().mode = Window.MODE_FULLSCREEN
	_amount(int(Game.option("amount", "2")))
	await wait(1.0)
	g.menu.close()
	var id := Game.option("line", "lac")
	await _start_on(id)
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))
	await wait(float(Game.option("wait", "8")))
	var w: Node = g.world
	var rest: float = g.car.global_position.y - WorldOrigin.to_scene(Vector2i(int(r[12][0]), int(r[12][1])), Vector3(r[12][2], r[12][3], r[12][4])).y
	say("height above the recorded road %.2f, objects unfinished %d" % [rest, w._reading.size() + w._ready_list.size() + w._growing.size()])
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	var speed := float(Game.option("kmh", "60")) / 3.6
	var pairs := int(Game.option("pairs", "0"))
	g.hud.visible = pairs == 0
	var long := r.size() * 0.5 - 20.0
	long = minf(long, float(Game.option("long", "1e9")))
	say("window mode %d, vsync %d, size %s, quality %d, traffic %s" % [get_window().mode, DisplayServer.window_get_vsync_mode(), get_window().size, Graphics.get_option("quality"), Game.option("amount", "2")])
	var near := {}
	var late := {}
	var most := 0
	var k := 0
	var at := 6.0
	var slow := []
	var last := Time.get_ticks_usec()
	WorldOrigin.pinned = Game.option("pin") != ""
	var added: int = w.stats.added
	_times.clear()
	_keep = pairs == 0
	var built := _built()
	var first := built
	var card := 0
	while at < long:
		card = maxi(card, int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0))
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		var dt := (now - last) / 1e6
		last = now
		at += dt * speed
		if dt > 0.018 and slow.size() < 14:
			slow.append("%.0f ms at %.0f m, added %d" % [dt * 1000.0, at, w.stats.added - added])
		added = w.stats.added
		_rail_put(r, at, speed, rest)
		if pairs == 0 and _built() != built:
			say("PROGRAM built at %.0f m: %s -> %s; cars %s" % [at, built, _built(), g.traffic.near.size()])
			built = _built()
			if Game.option("shotnew") != "":
				await shot("%s_new_%d" % [tag, int(at)])
				last = Time.get_ticks_usec()
		if int(at / 25.0) != int((at - dt * speed) / 25.0):
			print("HEART %.0f m, %d ms, reading %d ready %d growing %d running %d" % [at, Time.get_ticks_msec(), w._reading.size(), w._ready_list.size(), w._growing.size(), w._running])
		var kids := 0
		for j: Dictionary in w._reading + w._ready_list + w._growing:
			if j.kind != "objects":
				continue
			kids += j.get("kids", []).size()
			var o: Vector3 = w._place(j)
			var p := g.car.global_position
			var d := Vector2(maxf(maxf(o.x - p.x, p.x - o.x - 384.0), 0.0), maxf(maxf(o.z - 384.0 - p.z, p.z - o.z), 0.0)).length()
			near[j.r] = minf(near.get(j.r, 1e9), snappedf(d, 1.0))
			if d < 150.0:
				late[j.r] = late.get(j.r, 0.0) + dt
		most = maxi(most, kids)
		if k < pairs and at > long * (k + 1.0) / (pairs + 1.0):
			var open_: int = w._reading.size() + w._ready_list.size() + w._growing.size()
			g.set_process(false)
			var eye := g.camera.global_transform
			await shot("%s_%d_a" % [tag, k])
			await wait(3.0)
			g.camera.global_transform = eye
			await shot("%s_%d_b" % [tag, k])
			g.set_process(true)
			say("pair %d at %.0f m, unfinished pieces %d, waiting things %d" % [k, at, open_, kids])
			k += 1
			last = Time.get_ticks_usec()
	_keep = false
	var after := _built()
	say("CARD at most %d MB; programs built while driving: drawn %d, surface %d, mesh %d, special %d" % [card, after[0] - first[0], after[1] - first[1], after[2] - first[2], after[3] - first[3]])
	if pairs == 0:
		var a := _times.duplicate()
		a.sort()
		var sum := 0.0
		for x in a:
			sum += x
		var m := maxi(1, a.size() / 100)
		var bad := 0.0
		for i in m:
			bad += a[a.size() - 1 - i]
		say("RAIL %s: mean %.1f, 1 %% worst %.1f, longest %.1f ms, over 18 ms %d, over 25 ms %d of %d; size %s; cars near %d; slow %s" % [id, 1000.0 * a.size() / sum, 1000.0 * m / bad, a[-1],
				Array(a).filter(func(x: float) -> bool: return x > 18.0).size(), Array(a).filter(func(x: float) -> bool: return x > 25.0).size(), a.size(), get_viewport().get_visible_rect().size, g.traffic.near.size(), slow])
	say("LATE nearest unfinished tile per ring %s m; seconds with one nearer than 150 m %s; most waiting things %d" % [near, late, most])


func _rail_put(r: Array, at: float, speed: float, rest: float) -> void:
	var p := _rail_at(r, at)
	WorldOrigin.follow(p)
	p = _rail_at(r, at)
	var d := (_rail_at(r, at + 5.0) - _rail_at(r, at - 3.0)).normalized()
	var x := Transform3D(Basis.looking_at(d), p + Vector3.UP * rest)
	g.car.global_transform = x
	g.car.linear_velocity = d * speed
	g._before = x
	g._now = x


func _rail_at(r: Array, at: float) -> Vector3:
	var i := clampi(int(at * 2.0), 0, r.size() - 2)
	var a := WorldOrigin.to_scene(Vector2i(int(r[i][0]), int(r[i][1])), Vector3(r[i][2], r[i][3], r[i][4]))
	var b := WorldOrigin.to_scene(Vector2i(int(r[i + 1][0]), int(r[i + 1][1])), Vector3(r[i + 1][2], r[i + 1][3], r[i + 1][4]))
	return a.lerp(b, clampf(at * 2.0 - i, 0.0, 1.0))


## How long after a jump until everything, also the far hills, is there.
func _settle() -> void:
	get_window().mode = Window.MODE_FULLSCREEN
	_amount(0)
	await wait(1.0)
	g.menu.close()
	for id: String in ["lac", "mag", "lac"]:
		await _start_on(id)
		var t0 := Time.get_ticks_msec()
		var w: Node = g.world
		var calm_ := 0
		while calm_ < 30 and Time.get_ticks_msec() - t0 < 60000:
			await get_tree().process_frame
			calm_ = calm_ + 1 if w._queue.is_empty() and w.index.far.queue.is_empty() and w._running == 0 and w._growing.is_empty() else 0
		say("SETTLE %s: all there %.1f s after the loading page" % [id, (Time.get_ticks_msec() - t0) / 1000.0])


## The white patches across the lake: the camera of the drive at --at metres of the road, now and when everything is loaded.
func _patch() -> void:
	get_window().mode = Window.MODE_FULLSCREEN
	_amount(0)
	await wait(1.0)
	g.menu.close()
	await _start_on("lac")
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/lac.json"))
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	g.hud.visible = false
	var w: Node = g.world
	_rail_put(r, float(Game.option("at", "117")), 0.0, 0.0)
	var begin := Time.get_ticks_msec()
	await wait(3.0)
	g.set_process(false)
	g.hud.visible = false
	var cam := g.camera
	var calm_ := 0
	var next := 3.0
	while calm_ < 60:
		if (Time.get_ticks_msec() - begin) / 1000.0 >= next:
			var by := {}
			for q: Array in [w._queue, w.index.far.queue, w._jobs.values()]:
				for j: Dictionary in q:
					var key: String = "%s %s" % [j.kind, "%s level %s" % [j.far, j.level] if j.kind == "far" else "r%s" % j.get("r", "")]
					by[key] = by.get(key, 0) + 1
			say("PATCH %.0f s after the loading page, still to load: %s" % [next, by])
			await shot("patch_%02d" % int(next))
			next += 4.0
		await get_tree().process_frame
		calm_ = calm_ + 1 if w._queue.is_empty() and w.index.far.queue.is_empty() and w._running == 0 and w._growing.is_empty() else 0
	await wait(1.0)
	await shot("patch_loaded")
	var t := WorldOrigin.tile_at(cam.global_position)
	say("camera tile %s local %s, map %s, height %.1f; looks along %s, yaw %.2f pitch %.2f deg, fov %.1f; quality %d, time choice %d" % [t, WorldOrigin.local_at(cam.global_position), RaceLine.flat(cam.global_position), cam.global_position.y,
			-cam.global_basis.z, cam.global_rotation_degrees.y, cam.global_rotation_degrees.x, cam.fov, Graphics.get_option("quality"), Graphics.get_option("time")])
	var size := get_viewport().get_visible_rect().size
	var px := Vector2(float(Game.option("px", "0.29")), float(Game.option("py", "0.32"))) * size
	var dir := cam.project_ray_normal(px)
	for m: float in [1000.0, 1500.0, 2000.0, 2500.0, 3000.0, 3500.0, 4000.0]:
		var p := cam.global_position + dir * m
		var a := WorldOrigin.tile_at(p)
		var on := []
		for n: Node in w.get_children():
			if n is GeometryInstance3D:
				var b: AABB = n.global_transform * n.get_aabb()
				if p.x >= b.position.x and p.x <= b.end.x and p.z >= b.position.z and p.z <= b.end.z and b.size.x < 20000.0:
					on.append("%s vis %s y %.0f..%.0f size %.0f" % [n.name, n.is_visible_in_tree(), b.position.y, b.end.y, b.size.x])
		say("ray %.0f m: tile %s height %.0f zone %s; there: %s" % [m, a, p.y, w.index.tiles.get(a, "NONE"), on.slice(0, 6)])
	cam.look_at(cam.global_position + dir * 1000.0)
	cam.fov = 14.0
	await wait(1.0)
	await shot("patch_zoom")


## A jump: how long the loading page takes, the first pictures, and the frames of the first 15 s (the car stands).
func _jump() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	get_window().mode = Window.MODE_FULLSCREEN
	_amount(2)
	await wait(1.0)
	g.menu.close()
	var k := 0
	for id: String in ["lac", "mag", "lac", "mag"]:
		var t0 := Time.get_ticks_msec()
		await _start_on(id)
		var took := (Time.get_ticks_msec() - t0) / 1000.0
		var w: Node = g.world
		if k == 2:                           # the pictures cost frames: only the third jump has them
			for s: Array in [[0.0, "00"], [1.0, "01"], [2.0, "03"], [5.0, "08"], [7.0, "15"]]:
				await wait(s[0])
				await shot("%s_view_%s" % [tag, s[1]])
			say("JUMP %d %s: page %.1f s (with pictures after it)" % [k, id, took])
		else:
			_times.clear()
			_keep = true
			await wait(15.0)
			_keep = false
			var a := _times.duplicate()
			a.sort()
			var sum := 0.0
			for x in a:
				sum += x
			var m := maxi(1, a.size() / 100)
			var bad := 0.0
			for i in m:
				bad += a[a.size() - 1 - i]
			say("JUMP %d %s: page %.1f s; the 15 s after it, standing: mean %.1f, 1 %% worst %.1f, longest %.1f ms, over 25 ms %d; still to load %d" % [k, id, took, 1000.0 * a.size() / sum, 1000.0 * m / bad, a[-1],
					Array(a).filter(func(x: float) -> bool: return x > 25.0).size(), w._queue.size() + w.index.far.queue.size() + w._running])
		k += 1
	var t1 := Time.get_ticks_msec()
	var w: Node = g.world
	while w._queue.size() + w.index.far.queue.size() + w._running > 0 and Time.get_ticks_msec() - t1 < 60000:
		await get_tree().process_frame
	say("JUMP: all there %.1f s after the last page" % (15.0 + (Time.get_ticks_msec() - t1) / 1000.0))


## The view from inside with the scene's zero --off tiles away and held there: does it tremble? Slowly along the road; the
## place of the body as the camera sees it, and pictures one after the other.
func _tremble() -> void:
	get_window().mode = Window.MODE_FULLSCREEN
	_amount(0)
	await wait(1.0)
	g.menu.close()
	await _start_on("mag")
	await wait(3.0)
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/mag.json"))
	var off := int(Game.option("off", "0"))
	if off:
		var t := WorldOrigin.tile + Vector2i(off, off)
		var delta := -WorldOrigin.to_scene(t)
		WorldOrigin.tile = t
		WorldOrigin.shifted.emit(delta)
	WorldOrigin.pinned = true
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	g.hud.visible = false
	g.camera.mode = 2
	var last := Vector3.INF
	var most := 0.0
	var sum := 0.0
	for f in 400:
		_rail_put(r, 20.0 + f * 0.05, 0.0, 0.0)
		await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var x: Transform3D = g.camera.global_transform.affine_inverse() * g.body.global_transform
		var p: Vector3 = x * Vector3(0.3, 0.8, -0.6)
		if f > 100:
			most = maxf(most, p.distance_to(last))
			sum += p.distance_to(last)
		last = p
		if f >= 380 and f < 392:
			get_viewport().get_texture().get_image().save_png("%s%s_%02d.png" % [OUT, tag, f - 380])
	say("TREMBLE off %d tiles, car at %s: a point of the dashboard moves against the camera by %.3f mm a frame, at most %.3f mm" % [off, g.car.global_position, sum / 299.0 * 1000.0, most * 1000.0])


## Long and fast on the motorway, everything as the saved settings have it: nothing is switched here. The car is carried, the
## speed goes up and down between --kmh and --kmh2. --line=a2 --from=0 --long=16000
func _far() -> void:
	await wait(1.0)
	g.menu.close()
	var id := Game.option("line", "a2")
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))
	var at := float(Game.option("from", "6"))
	var o: Array = r[int(at * 2.0)]
	var q: Array = r[int(at * 2.0) + 20]
	var d := Vector2(q[0] * 384.0 + q[2] - o[0] * 384.0 - o[2], q[1] * 384.0 - q[4] - o[1] * 384.0 + o[4])
	g.jump_to({"name": id, "tile": Vector2i(int(o[0]), int(o[1])), "p": Vector3(o[2], o[3] + 0.4, o[4]), "yaw": atan2(-d.x, d.y)}, true)
	await g.ready_to_drive
	await wait(3.0)
	var w: Node = g.world
	var rest: float = g.car.global_position.y - WorldOrigin.to_scene(Vector2i(int(o[0]), int(o[1])), Vector3(o[2], o[3], o[4])).y
	if absf(rest) > 1.5:
		rest = 0.0
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	say("FAR window mode %d, vsync %d, size %s, quality %d, time %d, traffic on %s, car %s, rest %.2f" % [get_window().mode, DisplayServer.window_get_vsync_mode(), get_window().size, Graphics.get_option("quality"), Graphics.get_option("time"), g.traffic.on, g.car.spec.name, rest])
	var a := float(Game.option("kmh", "120")) / 3.6
	var b := float(Game.option("kmh2", "200")) / 3.6
	var long := minf(r.size() * 0.5 - 20.0, at + float(Game.option("long", "1e9")))
	var begin := at
	var last := Time.get_ticks_usec()
	var t := 0.0
	_times.clear()
	_keep = true
	var said := 0
	var worst := 0.0
	var each := float(Game.option("shots", "0"))      # a picture every so many metres; the frames it spoils are left out
	var next := begin + each
	var skip := 0
	var spoilt := {}
	while at < long:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		var dt := minf((now - last) / 1e6, 0.25)
		if skip > 0:
			skip -= 1
		else:
			worst = maxf(worst, (now - last) / 1000.0)
		last = now
		t += dt
		var speed := lerpf(a, b, 0.5 - 0.5 * cos(t * TAU / 40.0))
		at += dt * speed
		_rail_put(r, at, speed, rest)
		if each > 0.0 and at >= next:
			await RenderingServer.frame_post_draw
			print("SHOT %d ms: %.0f m" % [Time.get_ticks_msec(), at])
			get_viewport().get_texture().get_image().save_jpg("%s%s_%05d.jpg" % [OUT, tag, int(next)], 0.9)
			next += each
			skip = 4
			for k in 5:
				spoilt[_times.size() + k] = true
			last = Time.get_ticks_usec()
		if int(t / 2.0) != said:
			said = int(t / 2.0)
			print("HEART %d ms: %.0f m, tile %s, %.0f km/h, worst frame %.0f ms, reading %d ready %d growing %d, cars %d, video %d MB" % [Time.get_ticks_msec(), at, WorldOrigin.tile_at(g.car.global_position), speed * 3.6, worst,
					w._reading.size(), w._ready_list.size(), w._growing.size(), g.traffic.near.size(), int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0)])
			worst = 0.0
	_keep = false
	var c: Array = []
	for k in _times.size():
		if not spoilt.has(k):
			c.append(_times[k])
	c.sort()
	var sum := 0.0
	for x in c:
		sum += x
	say("FAR %.0f m in %.0f s: mean %.1f fps, longest %.0f ms, over 50 ms %d of %d" % [at - begin, t, 1000.0 * c.size() / sum, c[-1], Array(c).filter(func(x: float) -> bool: return x > 50.0).size(), c.size()])
	await shot(tag + "_end")


func _built() -> Array:
	return [RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE, RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH,
			RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION].map(func(k: int) -> int: return RenderingServer.get_rendering_info(k))


## Relief off and on from the same eye: --line=mag --spots=40,150,300 ; at each spot ahead, left, right, low over the ground.
## With --seq=<m a frame>: at each spot 14 frames one after the other from the bonnet, for flicker.
func _looks() -> void:
	_amount(0)
	await wait(1.0)
	g.menu.close()
	var id := Game.option("line", "mag")
	await _start_on(id)
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))
	await wait(6.0)
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	g.hud.visible = false
	var w: Node = g.world
	for sp: String in Game.option("spots", "40").split(","):
		var at := float(sp)
		g.set_process(true)
		_rail_put(r, at, 0.0, 0.0)
		await wait(2.0)
		var t0 := Time.get_ticks_msec()
		while w._queue.size() + w._running + w._growing.size() > 0 and Time.get_ticks_msec() - t0 < 30000:
			await get_tree().process_frame
		await wait(1.5)
		g.set_process(false)
		g.car.visible = false
		g.body.visible = false
		g.hud.visible = false
		var p := _rail_at(r, at)
		var d := (_rail_at(r, at + 5.0) - _rail_at(r, at - 3.0)).normalized()
		var yaw := atan2(-d.x, -d.z)
		var cam: Camera3D = g.camera
		cam.h_offset = 0.0
		cam.v_offset = 0.0
		if Game.option("seq") == "":
			for v: Array in [["ahead", 0.0, -4.0, 1.3, 65.0], ["left", 80.0, 2.0, 1.6, 75.0], ["right", -80.0, 2.0, 1.6, 75.0], ["low", 25.0, -22.0, 1.0, 60.0]]:
				cam.global_transform = Transform3D(Basis.from_euler(Vector3(deg_to_rad(v[2]), yaw + deg_to_rad(v[1]), 0.0)), p + Vector3.UP * v[3])
				cam.fov = v[4]
				for rel in [0, 1]:
					Graphics.set_option("relief", rel, false)
					await wait(0.7)
					await shot("%s_%s_%s_%d" % [tag, sp, v[0], rel])
		else:
			cam.fov = 65.0
			for step: String in Game.option("seq").split(","):
				for rel in [0, 1]:
					Graphics.set_option("relief", rel, false)
					cam.global_transform = Transform3D(Basis.from_euler(Vector3(deg_to_rad(-6.0), yaw, 0.0)), p + Vector3.UP * 1.2)
					await wait(0.7)
					for f in 14:
						cam.global_position = p + d * float(step) * f + Vector3.UP * 1.2
						await get_tree().process_frame
						await RenderingServer.frame_post_draw
						get_viewport().get_texture().get_image().save_png("%s%s_%s_%s_%d_%02d.png" % [OUT, tag, sp, step, rel, f])
		g.car.visible = true
		g.body.visible = true
		say("LOOKS %s at %s m, tile %s" % [id, sp, WorldOrigin.tile_at(cam.global_position)])


# ------------------------------------------------------------------------------------------------ a slow place
func _still(most := 45.0) -> void:
	var w: Node = g.world
	var t0 := Time.get_ticks_msec()
	await wait(1.5)
	var calm_ := 0
	while calm_ < 30 and Time.get_ticks_msec() - t0 < most * 1000.0:
		await get_tree().process_frame
		calm_ = calm_ + 1 if w._queue.size() + w.index.far.queue.size() + w._running + w._growing.size() == 0 else 0
	await wait(1.0)


## Frames, card, draws; for `seconds`, standing, or along `path` (points in the scene of the tile) at `speed`.
func _look_at_it(what: String, seconds: float, path := [], speed := 0.0) -> void:
	var vp := get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(vp, true)
	for i in 5:
		await get_tree().process_frame
	var ms := PackedFloat32Array()
	var sum := {"draws": 0.0, "prims": 0.0, "objects": 0.0, "gpu": 0.0, "cpu": 0.0, "script": 0.0, "physics": 0.0}
	var card := 0.0
	var at := 0.0
	var last := Time.get_ticks_usec()
	var t := 0.0
	while t < seconds if path.is_empty() else at < path.size() * 0.5 - 6.0:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		var dt := (now - last) / 1e6
		last = now
		t += dt
		ms.append(dt * 1000.0)
		if path:
			at += minf(dt, 0.1) * speed
			_rail_put(path, at, speed, 0.0)
		sum.draws += RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
		sum.prims += RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
		sum.objects += RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME)
		sum.gpu += RenderingServer.viewport_get_measured_render_time_gpu(vp)
		sum.cpu += RenderingServer.viewport_get_measured_render_time_cpu(vp)
		sum.script += Performance.get_monitor(Performance.TIME_PROCESS) * 1000.0
		sum.physics += Performance.get_monitor(Performance.TIME_PHYSICS_PROCESS) * 1000.0
		card = maxf(card, Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0)
	var n := float(ms.size())
	var all := 0.0
	for x in ms:
		all += x
	ms.sort()
	var bad := 0.0
	var m := maxi(1, ms.size() / 100)
	for i in m:
		bad += ms[-1 - i]
	say("SPOT %-26s fps %.1f, 1 %% worst %.1f, longest %.0f ms | card's picture %.1f ms, drawing on the processor %.1f, scripts %.1f, physics %.1f | draws %d, triangles %.2f M, objects %d | card %d MB (pictures %d, buffers %d) | cars near %d" % [
			what, 1000.0 * n / all, 1000.0 * m / bad, ms[-1], sum.gpu / n, sum.cpu / n, sum.script / n, sum.physics / n, sum.draws / n, sum.prims / n / 1e6, sum.objects / n, card,
			Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1048576.0, Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED) / 1048576.0, g.traffic.near.size()])


func _spot() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var start := Driving.get_option("traffic")
	await wait(1.0)
	g.menu.close()
	var tile := Vector2i(36, 16)
	var points := [Vector3(83, 273.5, -88), Vector3(81, 274, -236), Vector3(76, 274, -221.5), Vector3(270, 274, -271)]
	g.jump_to({"name": "spot", "tile": tile, "p": points[2] + Vector3.UP * 0.4, "yaw": atan2(-194.0, 50.0)})
	await g.ready_to_drive
	await wait(6.0)
	await _still()
	say("options %s; traffic %d" % [Graphics._values, start])
	say("the car at %s %s" % [WorldOrigin.tile_at(g.car.global_position), WorldOrigin.local_at(g.car.global_position)])
	await _look_at_it("A standing", 10.0)
	await shot(tag + "_A")
	var base := Graphics._values.duplicate()
	if Game.option("switches") != "":
		_amount(0)
		await wait(12.0)
		await _look_at_it("traffic off", 7.0)
		_amount(start)
		await wait(12.0)
		await _look_at_it("base again", 7.0)
		for o: Array in [["shadows", 2], ["shadows", 1], ["grass", 0], ["woods", 0], ["grass+woods", 0], ["detail", 1], ["detail", 0], ["view", 1], ["textures", 2], ["ao", 1], ["reflections", 0], ["bounce", 0], ["mist", 0], ["relief", 0], ["clouds", 1], ["lights", 1], ["scale", 1]]:
			for k: String in str(o[0]).split("+"):
				Graphics.set_option(k, o[1], false)
			await _still()
			await _look_at_it("%s %d (was %s)" % [o[0], o[1], base[str(o[0]).get_slice("+", 0)]], 7.0)
			for k: String in str(o[0]).split("+"):
				Graphics.set_option(k, base[k], false)
			await _still()
		await _look_at_it("base at the end", 7.0)
	# the other place, looking north, then the way that was driven, twice
	g.jump_to({"name": "spot2", "tile": tile, "p": points[1] + Vector3.UP * 0.4, "yaw": 0.0})
	await g.ready_to_drive
	await wait(6.0)
	await _still()
	await _look_at_it("B standing, to the north", 10.0)
	await shot(tag + "_B")
	var path := []
	for i in 3:
		if i == 1:
			continue
		var a: Vector3 = points[i]
		var b: Vector3 = points[i + 1]
		for k in int(a.distance_to(b) * 2.0):
			var p := a.lerp(b, k / (a.distance_to(b) * 2.0))
			path.append([tile.x, tile.y, p.x, p.y, p.z])
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	for lap in 2:
		_rail_put(path, 4.0, 14.0, 0.0)
		await _still()
		await _look_at_it("driving 50 km/h, lap %d" % (lap + 1), 0.0, path, 14.0)


# ------------------------------------------------------------------------------------------------ grey windows and signs
func _go_there(tile: Vector2i, p: Vector3) -> void:
	g.jump_to({"name": "there", "tile": tile, "p": p + Vector3.UP * 0.4, "yaw": 0.0})
	await g.ready_to_drive
	await wait(6.0)
	await _still()


func _grey_round(what: String) -> void:
	await _go_there(Vector2i(35, 17), Vector3(54, 300, -293))
	say("GREY %s: car at %s %s" % [what, WorldOrigin.tile_at(g.car.global_position), WorldOrigin.local_at(g.car.global_position)])
	await _look_at_it("grey place, " + what, 6.0)
	g.hud.visible = false
	g.set_process(false)
	var p := g.car.global_position
	var cam := get_viewport().get_camera_3d()
	for k in 6:
		var dir := Basis(Vector3.UP, TAU / 6.0 * k) * Vector3(0, 0, 1)
		cam.global_position = p + dir * 6.0 + Vector3.UP * 2.4
		cam.look_at(p - dir * 20.0 + Vector3.UP * 2.0)
		await wait(1.5)
		await shot("%s_%s_%d" % [tag, what, k])
	g.set_process(true)
	g.hud.visible = true


## Fresh at the place of michi's grey picture, then again after the way michi had driven, with the card full.
func _grey() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	say("options %s" % [Graphics._values])
	await _grey_round("fresh")
	for a: Array in [[Vector2i(20, 9), Vector3(239, 304, -228)], [Vector2i(36, 16), Vector3(76, 274, -221.5)], [Vector2i(38, 16), Vector3(130, 273, -306)], [Vector2i(39, 16), Vector3(77, 274, -242)], [Vector2i(36, 16), Vector3(63, 275, -253)]]:
		await _go_there(a[0], a[1])
		await _look_at_it("on the way %s" % a[0], 4.0)
	await _grey_round("after")
	await _go_there(Vector2i(34, 16), Vector3(36, 332, -332))
	await _look_at_it("station", 6.0)
