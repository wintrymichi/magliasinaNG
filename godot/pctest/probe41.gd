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


func _choose(o: String) -> void:
	for p in o.split("/", false):
		Graphics.set_option(p.get_slice("=", 0), int(p.get_slice("=", 1)), false)


func _stats(a_: PackedFloat32Array) -> String:
	var a := a_.duplicate()
	a.sort()
	var sum := 0.0
	for x in a:
		sum += x
	var m := maxi(1, a.size() / 100)
	var bad := 0.0
	for i in m:
		bad += a[a.size() - 1 - i]
	return "mean %.1f, 1 %% worst %.1f, longest %.1f ms, over 25 ms %d of %d" % [1000.0 * a.size() / sum, 1000.0 * m / bad, a[-1], Array(a).filter(func(x: float) -> bool: return x > 25.0).size(), a.size()]


func _card() -> int:
	return int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0)


## One stretch of a road again and again, each time with other choices: --line=mag --a=60 --b=260 --kmh=100 --list=;lake=1;... ("" = the base)
## after each the base again is one more entry. A picture at --at=<m>, not in the numbers.
const BASE := "lake=0/mist=0/smoke=0/motion_blur=0/focus=0/exposure=0/film=0/road=0"
func _laps() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	_amount(0)
	await wait(1.0)
	g.menu.close()
	var id := Game.option("line", "mag")
	await _start_on(id)
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))
	await wait(8.0)
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	if Game.option("cam") != "":
		g.camera.mode = int(Game.option("cam"))
	var a := float(Game.option("a", "60"))
	var b := float(Game.option("b", "260"))
	var pic := float(Game.option("at", "160"))
	var speed := float(Game.option("kmh", "100")) / 3.6
	var n := 0
	for o: String in Game.option("list", "").split(";"):
		if not "=" in Game.option("base", "") or o != "":
			pass
		_choose(BASE + ("/" + Game.option("more") if Game.option("more") != "" else ""))
		_choose(o)
		_rail_put(r, a, speed, 0.0)
		await wait(2.0)
		var before := _built()
		for round_ in 2:                    # the first lap is for the numbers, the second for the picture
			var at := a
			var last := Time.get_ticks_usec()
			_times.clear()
			_keep = round_ == 0
			var card := 0
			while at < b:
				await get_tree().process_frame
				var now := Time.get_ticks_usec()
				var dt := (now - last) / 1e6
				last = now
				at += minf(dt, 0.1) * speed
				_rail_put(r, at, speed, 0.0)
				card = maxi(card, _card())
				if round_ == 1 and at >= pic:
					await shot("%s_%02d" % [tag, n])
					break
			_keep = false
			if round_ == 0:
				var after := _built()
				say("LAP %02d [%s]: %s; card %d MB; programs %s" % [n, o, _stats(_times), card, [after[0] - before[0], after[1] - before[1], after[2] - before[2], after[3] - before[3]]])
		n += 1


## Standing pictures and numbers from a free eye: --spot=330 --yaw=-80 (or sun) --pitch= --high= --list=...
func _stand() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	_amount(0)
	await wait(1.0)
	g.menu.close()
	var id := Game.option("line", "lac")
	await _start_on(id)
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))
	await wait(8.0)
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	var w: Node = g.world
	var n := 0
	for sp: String in Game.option("spots", "30").split(","):
		_choose(BASE)
		g.set_process(true)
		_rail_put(r, float(sp), 0.0, 0.0)
		await wait(2.0)
		var t0 := Time.get_ticks_msec()
		while w._queue.size() + w._running + w._growing.size() > 0 and Time.get_ticks_msec() - t0 < 30000:
			await get_tree().process_frame
		await wait(1.0)
		g.set_process(false)
		g.body.visible = false
		var p := _rail_at(r, float(sp))
		var d := (_rail_at(r, float(sp) + 5.0) - _rail_at(r, float(sp) - 3.0)).normalized()
		var yaw := atan2(-d.x, -d.z)
		if Game.option("yaw") == "sun":
			var s: Vector3 = g.daylight.sun.global_basis.z
			yaw = atan2(-s.x, -s.z)
			say("sun %s" % s)
		else:
			yaw += deg_to_rad(float(Game.option("yaw", "0")))
		var cam: Camera3D = g.camera
		cam.h_offset = 0.0
		cam.v_offset = 0.0
		cam.fov = 65.0
		cam.global_transform = Transform3D(Basis.from_euler(Vector3(deg_to_rad(float(Game.option("pitch", "0"))), yaw, 0.0)), p + Vector3.UP * float(Game.option("high", "2.0")))
		for o: String in Game.option("list", "").split(";"):
			_choose(BASE)
			_choose(o)
			await wait(2.0)
			_times.clear()
			_keep = true
			await wait(5.0)
			_keep = false
			say("STAND %02d %s m [%s]: %s; card %d MB" % [n, sp, o, _stats(_times), _card()])
			await shot("%s_%02d" % [tag, n])
			n += 1
		if Game.option("sweep") != "":      # turns until the lake is in view: two pictures one after the other each step
			_choose(BASE)
			_choose(Game.option("sweep"))
			for k in 40:
				cam.global_basis = Basis.from_euler(Vector3(deg_to_rad(float(Game.option("pitch", "0"))), yaw + deg_to_rad(-120.0 + 4.0 * k), 0.0))
				await get_tree().process_frame
				await shot("%s_sw%02d" % [tag, k])


## Tyres: --list=<name>,<km/h>,<handbrake 0/1>,<ground or ->,<options>;...  Real physics, the eye behind the car.
func _slide() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	_amount(0)
	await wait(1.0)
	g.menu.close()
	await _start_on(Game.option("line", "mag"))
	await wait(6.0)
	var start := g.car.global_transform
	var n := 0
	for item: String in Game.option("list").split(";"):
		var v := item.split(",")
		_choose(BASE)
		_choose(v[4])
		if Game.option("order") != "":           # the trial: the dark sheet before, the smoke after all glass
			CarShade.material().render_priority = -1
			for s: Node in g.get_children():
				if s is TyreSmoke:
					for e: GPUParticles3D in s._emitters:
						e.draw_pass_1.material.render_priority = 2
		var kind: String = v[3]
		g.car.ground_of = g.world.ground_name if kind == "-" else func(_b: Object, _p: Vector3) -> String: return kind
		g.car.handbrake = 0.0
		g.car.steer = 0.0
		g.car.gas = 0.0
		g.car.place(start.origin + Vector3.UP * 0.3, start.basis.get_euler().y)
		await wait(4.5)
		var ms := float(v[1]) / 3.6
		g.car.linear_velocity = -g.car.global_basis.z * ms
		for w in g.car.wheels:
			w.spin = ms / w.radius
		g.camera.snap(g.car.global_transform)
		var hand := v[2] == "1"
		var before := _built()
		_times.clear()
		_keep = true
		var t0 := Time.get_ticks_msec()
		var pics := 0
		var most := [0.0, ""]
		while Time.get_ticks_msec() - t0 < 3500:
			g.car.handbrake = 1.0 if hand else 0.0
			g.car.steer = 0.8 if hand else 0.0
			g.car.gas = 0.0 if hand else 0.6
			await get_tree().process_frame
			for s: Node in g.get_children():
				if s is TyreSmoke:
					var sum: float = s.amounts[0] + s.amounts[1] + s.amounts[2] + s.amounts[3]
					if sum > most[0]:
						most = [sum, "%s %s" % [s.kinds, s.amounts]]
		_keep = false
		var after := _built()
		say("SLIDE %02d %s: %s; most %s; speed at the end %.0f; programs %s; card %d MB" % [n, item, _stats(_times), most, g.car.speed * 3.6, [after[0] - before[0], after[1] - before[1], after[2] - before[2], after[3] - before[3]], _card()])
		await shot("%s_%02d_b" % [tag, n])
		# once more for the pictures
		g.car.place(start.origin + Vector3.UP * 0.3, start.basis.get_euler().y)
		g.car.handbrake = 0.0
		g.car.steer = 0.0
		await wait(4.0)
		g.car.linear_velocity = -g.car.global_basis.z * ms
		for w in g.car.wheels:
			w.spin = ms / w.radius
		g.camera.snap(g.car.global_transform)
		t0 = Time.get_ticks_msec()
		while Time.get_ticks_msec() - t0 < 1100:
			g.car.handbrake = 1.0 if hand else 0.0
			g.car.steer = 0.8 if hand else 0.0
			g.car.gas = 0.0 if hand else 0.6
			await get_tree().process_frame
		await shot("%s_%02d_a" % [tag, n])
		n += 1


## Mean light of the picture along a road, for the eye that gets used to it: --line=a2 --from= --long= --kmh=
func _eye() -> void:
	_amount(0)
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
	await wait(4.0)
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	_choose(BASE)
	_choose(Game.option("more", "exposure=1"))
	var speed := float(Game.option("kmh", "100")) / 3.6
	var end := at + float(Game.option("long", "1500"))
	var last := Time.get_ticks_usec()
	var next := 0.0
	var t := 0.0
	var line := []
	var before := -1.0
	while at < end:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		var dt := minf((now - last) / 1e6, 0.1)
		last = now
		at += dt * speed
		t += dt
		_rail_put(r, at, speed, 0.0)
		if t >= next:
			next = t + 0.2
			await RenderingServer.frame_post_draw
			var im := get_viewport().get_texture().get_image()
			im.resize(64, 36, Image.INTERPOLATE_BILINEAR)
			var sum := 0.0
			var black := 0
			var white := 0
			for y in 36:
				for x in 64:
					var l := im.get_pixel(x, y).get_luminance()
					sum += l
					black += 1 if l < 0.02 else 0
					white += 1 if l > 0.97 else 0
			var m := sum / 2304.0
			line.append("%.0f:%.2f/%d/%d" % [at, m, black * 100 / 2304, white * 100 / 2304])
			if before >= 0.0 and absf(m - before) > 0.06:
				await shot("%s_%05d" % [tag, int(at)])
			before = m
			last = Time.get_ticks_usec()
	for i in range(0, line.size(), 25):
		say("EYE m:light/black %%/white %% %s" % " ".join(line.slice(i, i + 25)))


## The start menu with the background sharp and soft.
func _menu_focus() -> void:
	await wait(4.0)
	say("menu visible %s, at start %s" % [g.menu.visible, g.menu.at_start])
	for i in [0, 1, 2]:
		Graphics.set_option("focus", i, false)
		await wait(1.5)
		await shot("%s_%d" % [tag, i])


## As the player gets it: starts, stands, drives a little, looks round. Errors are listed at the end.
func _plain() -> void:
	await wait(3.0)
	await shot(tag + "_menu")
	g.menu.close()
	await _start_on(Game.option("line", "mag"))
	await _along(12.0, 50.0)
	await shot(tag + "_drive")
	say("PLAIN card %d MB" % _card())


# ------------------------------------------------------------------------------------------------ build 17
func _calm(most := 30.0) -> void:
	var w: Node = g.world
	var t0 := Time.get_ticks_msec()
	await wait(1.0)
	while w._queue.size() + w._running + w._growing.size() > 0 and Time.get_ticks_msec() - t0 < most * 1000.0:
		await get_tree().process_frame
	await wait(1.0)


func _eye_at(from: Vector3, to: Vector3, fov := 62.0) -> void:
	var cam: Camera3D = g.camera
	cam.h_offset = 0.0
	cam.v_offset = 0.0
	cam.fov = fov
	cam.global_position = from
	cam.look_at(to)


## The car stands at a place of the map: --tile=25,16 --local=127,281,-141 --to=-0.4,0.9 ; pictures from behind and round it.
func _place_look() -> void:
	_amount(int(Game.option("amount", "2")))
	await wait(1.0)
	g.menu.close()
	var a := Game.option("tile").split(",")
	var l := Game.option("local").split(",")
	var d := Game.option("to").split(",")
	g.jump_to({"name": "look", "tile": Vector2i(int(a[0]), int(a[1])), "p": Vector3(float(l[0]), float(l[1]) + 0.4, float(l[2])), "yaw": atan2(-float(d[0]), -float(d[1]))})
	await g.ready_to_drive
	await wait(6.0)
	await _calm()
	say("PLACE tile %s local %s, options %s" % [WorldOrigin.tile_at(g.car.global_position), WorldOrigin.local_at(g.car.global_position), Graphics._values])
	await shot(tag + "_chase")
	g.hud.visible = false
	g.set_process(false)
	var p := g.car.global_position
	for k in 4:
		var dir := Basis(Vector3.UP, g.car.rotation.y + PI * 0.5 * k + 0.5) * Vector3(0, 0, 1)
		_eye_at(p + dir * 7.0 + Vector3.UP * 2.0, p + Vector3.UP * 0.8)
		await wait(0.5)
		await shot("%s_round%d" % [tag, k])
	g.set_process(true)


## The seams of the car without and with anti-aliasing, at several distances, and frames one after the other as the eye moves.
func _seams() -> void:
	_amount(0)
	await wait(1.0)
	g.menu.close()
	await _start_on(Game.option("line", "mag"))
	await wait(5.0)
	await _calm()
	g.hud.visible = false
	g.set_process(false)
	var p := g.car.global_position
	for aa: String in Game.option("aas", "0,4").split(","):
		Graphics.set_option("aa", int(aa), false)
		for v: Array in [["side", 1.45], ["back", 0.45], ["front", 2.6]]:
			for far: float in [3.5, 6.0, 9.0, 14.0]:
				for f in (4 if far == 6.0 else 1):
					var dir := Basis(Vector3.UP, g.car.rotation.y + v[1] + 0.004 * f) * Vector3(0, 0, 1)
					_eye_at(p + dir * far + Vector3.UP * (1.2 + far * 0.08), p + Vector3.UP * 0.6)
					await wait(0.6 if f == 0 else 0.0)
					await get_tree().process_frame
					await RenderingServer.frame_post_draw
					get_viewport().get_texture().get_image().save_png("%s%s_aa%s_%s_%02d_%d.png" % [OUT, tag, aa, v[0], int(far), f])
	say("SEAMS done")


## The dark sheet under the cars: the own one on the steepest part of the road, and cars of the traffic from low beside.
func _under() -> void:
	_amount(2)
	await wait(1.0)
	g.menu.close()
	var id := Game.option("line", "a2")
	await _start_on(id)
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))
	var best := [0.0, 12]
	for i in range(12, r.size() - 40, 8):
		var o := Vector2(r[i][0] * 384.0 + r[i][2], r[i][1] * 384.0 - r[i][4])
		var q := Vector2(r[i + 20][0] * 384.0 + r[i + 20][2], r[i + 20][1] * 384.0 - r[i + 20][4])
		var s := absf(r[i + 20][3] - r[i][3]) / maxf(o.distance_to(q), 1.0)
		if s > best[0] and s < 0.25:
			best = [s, i]
	var i: int = best[1]
	var d := Vector2(r[i + 10][0] * 384.0 + r[i + 10][2] - r[i][0] * 384.0 - r[i][2], r[i + 10][1] * 384.0 - r[i + 10][4] - r[i][1] * 384.0 + r[i][4])
	g.jump_to({"name": "slope", "tile": Vector2i(int(r[i][0]), int(r[i][1])), "p": Vector3(r[i][2], r[i][3] + 0.4, r[i][4]), "yaw": atan2(-d.x, d.y)}, true)
	await g.ready_to_drive
	g.car.handbrake = 1.0
	await wait(6.0)
	await _calm()
	say("SLOPE %.1f %% at %.0f m, car pitch %.1f deg" % [best[0] * 100.0, i * 0.5, rad_to_deg(g.car.rotation.x)])
	g.hud.visible = false
	g.set_process(false)
	for k in 4:
		for f in 5:
			var p := g.car.global_position
			var dir := Basis(Vector3.UP, g.car.rotation.y + 0.8 + PI * 0.5 * k + 0.01 * f) * Vector3(0, 0, 1)
			_eye_at(p + dir * 4.0 + Vector3.UP * 0.9, p + Vector3.UP * 0.25)
			if f == 0:
				await wait(0.4)
			await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s%s_slope%d_%d.png" % [OUT, tag, k, f])
	g.set_process(true)
	# the traffic: go along the town road until there is one near, then five frames from beside it
	await _start_on("mag")
	await wait(6.0)
	g.hud.visible = false
	var n := 0
	var t0 := Time.get_ticks_msec()
	while n < 6 and Time.get_ticks_msec() - t0 < 90000:
		await get_tree().process_frame
		var pick: Array = []
		for q: Array in g.traffic.near:
			if g.traffic.pose(q).origin.distance_to(g.car.global_position) < 45.0:
				pick = q
				break
		if pick.is_empty():
			continue
		g.set_process(false)
		var agent: Object = pick[0]
		for f in 5:
			var now: Array = []
			for q: Array in g.traffic.near:
				if q[0] == agent:
					now = q
			if now.is_empty():
				break
			var x: Transform3D = g.traffic.pose(now)
			var side := -1.0 if n % 2 == 0 else 1.0
			_eye_at(x.origin + x.basis.x * 3.6 * side + x.basis.z * 1.5 + Vector3.UP * 0.8, x.origin + Vector3.UP * 0.2)
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_png("%s%s_car%d_%d.png" % [OUT, tag, n, f])
		g.set_process(true)
		say("CAR %d: %s" % [n, pick[0]])
		n += 1
		await wait(4.0)


## A planter near --at of the road: a picture of it, then the car runs into it. --kmh=40
func _planter() -> void:
	_amount(0)
	await wait(1.0)
	g.menu.close()
	var id := Game.option("line", "lac")
	await _start_on(id)
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))
	await wait(5.0)
	var i := int(float(Game.option("at", "120")) * 2.0)
	var d := Vector2(r[i + 10][0] * 384.0 + r[i + 10][2] - r[i][0] * 384.0 - r[i][2], r[i + 10][1] * 384.0 - r[i + 10][4] - r[i][1] * 384.0 + r[i][4])
	g.jump_to({"name": "pl", "tile": Vector2i(int(r[i][0]), int(r[i][1])), "p": Vector3(r[i][2], r[i][3] + 0.4, r[i][4]), "yaw": atan2(-d.x, d.y)})
	await g.ready_to_drive
	await wait(4.0)
	await _calm()
	var found := []
	var kinds := {}
	for n: Variant in g.solids._tiles:
		if not is_instance_valid(n):
			continue
		for e: Dictionary in g.solids._tiles[n]:
			var name := str(e.chunk.mesh.resource_path.get_file())
			if not ("planter" in name or "tree_pot" in name):
				continue
			kinds[name] = kinds.get(name, 0) + e.chunk.xf.size() / 12
			for k in e.chunk.xf.size() / 12:
				var o: Vector3 = n.position + e.chunk.position + g.solids._xf(e.chunk, k).origin
				found.append([o.distance_to(g.car.global_position), o, name, e, k])
	found.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	say("PLANTERS %s; nearest %s" % [kinds, found.slice(0, 4).map(func(q: Array) -> Array: return [snappedf(q[0], 0.1), q[2]])])
	if found.is_empty():
		return
	var it: Array = found[0]
	var o: Vector3 = it[1]
	g.hud.visible = false
	g.set_process(false)
	var from := (g.car.global_position - o) * Vector3(1, 0, 1)
	from = from.normalized()
	for v: Array in [["near", 2.6, 1.5], ["far", 9.0, 1.8]]:
		_eye_at(o + from * v[1] + Vector3.UP * v[2], o + Vector3.UP * 0.6)
		await wait(0.8)
		await shot("%s_%s" % [tag, v[0]])
	g.set_process(true)
	g.hud.visible = true
	g.car.place(o + from * minf(it[0], 11.0) + Vector3.UP * 0.5, atan2(from.x, from.z))
	await wait(2.5)
	var ms := float(Game.option("kmh", "40")) / 3.6
	g.car.linear_velocity = -g.car.global_basis.z * ms
	for w in g.car.wheels:
		w.spin = ms / w.radius
	g.camera.snap(g.car.global_transform)
	for k in 14:
		await wait(0.12)
		await shot("%s_hit%02d" % [tag, k])
	say("PLANTER after: broken %s, speed %.0f km/h, distance to its place %.1f" % [g.solids.broken.get(it[3].key, {}), g.car.speed * 3.6, g.car.global_position.distance_to(o)])
	await wait(2.0)
	await shot(tag + "_after")


## What is new in the picture when a program is built: as the rail, slowly, 0.25 m a frame between --from and --till.
func _new_things() -> void:
	_amount(int(Game.option("amount", "2")))
	await wait(1.0)
	g.menu.close()
	var id := Game.option("line", "mag")
	await _start_on(id)
	var r: Array = JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))
	await wait(8.0)
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	var at := 6.0
	var from := float(Game.option("from", "380"))
	var till := float(Game.option("till", "440"))
	var built := _built()
	var seen := {}
	var last := []
	var now := Time.get_ticks_usec()
	while at < till:
		await get_tree().process_frame
		var t := Time.get_ticks_usec()
		at += 0.25 if at > from else minf((t - now) / 1e6, 0.1) * 60.0 / 3.6
		now = t
		_rail_put(r, at, 60.0 / 3.6, 0.0)
		if at < from:
			continue
		var fresh := []
		var cam: Camera3D = g.camera
		var planes := cam.get_frustum()
		for n: GeometryInstance3D in get_tree().root.find_children("*", "GeometryInstance3D", true, false):
			if not n.is_visible_in_tree():
				continue
			var box: AABB = n.global_transform * n.get_aabb()
			var far := box.get_center().distance_to(cam.global_position)
			if n.visibility_range_end > 0.0 and far > n.visibility_range_end + n.visibility_range_end_margin or far < n.visibility_range_begin - n.visibility_range_begin_margin:
				continue
			var out := false
			for q: Plane in planes:
				out = out or q.distance_to(box.get_support(-q.normal)) > 0.0
			if out:
				continue
			var m: Mesh = n.mesh if n is MeshInstance3D else (n.multimesh.mesh if n is MultiMeshInstance3D and n.multimesh else null)
			if m == null:
				continue
			for s in m.get_surface_count():
				var mat: Material = n.material_override if n.material_override else (n.get_surface_override_material(s) if n is MeshInstance3D and n.get_surface_override_material(s) else m.surface_get_material(s))
				var key := "%s|%s|%d|%s" % [n.get_class(), mat.get_rid() if mat else "none", m.surface_get_format(s) if m is ArrayMesh else -1, n.transparency > 0.0]
				if not seen.has(key):
					seen[key] = true
					var how := "none"
					if mat is ShaderMaterial:
						how = "%s (%s)" % [mat.shader.resource_path.get_file(), mat.resource_path.get_file()]
					elif mat:
						how = "%s %s" % [mat.get_class(), mat.resource_path.get_file() if mat.resource_path else mat.resource_name]
					fresh.append("%.1f m: %s of %s, mesh %s, material %s, format %d" % [at, n.name, n.get_parent().name, m.resource_path.get_file(), how, m.surface_get_format(s) if m is ArrayMesh else -1])
		last.append(fresh)
		if last.size() > 9:
			last.pop_front()
		if _built() != built:
			say("PROGRAM built at %.1f m: %s -> %s; lights in reach %d; new in the last 9 frames:" % [at, built, _built(), get_tree().root.find_children("*", "Light3D", true, false).filter(func(l: Light3D) -> bool: return l.is_visible_in_tree()).size()])
			built = _built()
			for q: Array in last:
				for s: String in q:
					say("   " + s)
			await shot("%s_%d" % [tag, int(at)])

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




# ------------------------------------------------------------------------------------------------ build 20
func _press(words: String) -> bool:
	for b: Node in g.menu.find_children("*", "BaseButton", true, false):
		var all := str(b.get("text")) if b is Button else ""
		for l: Node in b.find_children("*", "Label", true, false):
			all += " " + l.text
		if words in all and b.is_visible_in_tree():
			b.pressed.emit()
			say("pressed '%s'" % all.strip_edges())
			return true
	say("FAIL no button '%s'" % words)
	return false


func _key(k: Key) -> void:
	for down in [true, false]:
		var e := InputEventKey.new()
		e.physical_keycode = k
		e.keycode = k
		e.pressed = down
		Input.parse_input_event(e)
		await get_tree().process_frame


## By the real menu: the jet, take-off, back to the car, a short drive, and out by "Esci".
func _menu() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(2.0)
	await shot(tag + "_0menu")
	g.menu._show_page("cars")
	await wait(1.0)
	await shot(tag + "_1cars")
	var done := [false]
	g.ready_to_drive.connect(func() -> void: done[0] = true, CONNECT_ONE_SHOT)
	_press(CarSpec.jet().name)
	var t0 := Time.get_ticks_msec()
	while not done[0] and Time.get_ticks_msec() - t0 < 60000:
		await get_tree().process_frame
	say("jet on %s after %.1f s, at %s %s" % [g.jet.on, (Time.get_ticks_msec() - t0) / 1000.0, WorldOrigin.tile_at(g.car.global_position), WorldOrigin.local_at(g.car.global_position)])
	await wait(3.0)
	await shot(tag + "_2jetmenu")
	g.menu.close()
	await wait(1.0)
	var f: Object = g.jet.flight
	f.throttle = 1.0
	f.burner = true
	t0 = Time.get_ticks_msec()
	while Time.get_ticks_msec() - t0 < 30000 and g.jet.above < 150.0:
		f.stick = Vector2(0, 0.5 if f.speed > 82.0 and f.height < 140.0 else 0.0)
		await get_tree().process_frame
	say("take-off: %.0f m over the ground after %.1f s, %.0f km/h, crashes %d" % [g.jet.above, (Time.get_ticks_msec() - t0) / 1000.0, f.speed * 3.6, g.jet.crashes])
	await shot(tag + "_3air")
	await _key(KEY_PRINT)
	g.menu.open()
	await wait(1.5)
	g.menu._show_page("cars")
	await wait(0.5)
	done = [false]
	g.ready_to_drive.connect(func() -> void: done[0] = true, CONNECT_ONE_SHOT)
	_press("Sportiva")
	t0 = Time.get_ticks_msec()
	while not done[0] and Time.get_ticks_msec() - t0 < 60000:
		await get_tree().process_frame
	await wait(2.0)
	say("back in the car: jet %s, %s, after %.1f s at %s %s" % [g.jet.on, g.car.spec.name, (Time.get_ticks_msec() - t0) / 1000.0, WorldOrigin.tile_at(g.car.global_position), WorldOrigin.local_at(g.car.global_position)])
	g.menu.close()
	await _still()
	await shot(tag + "_4car")
	var r: Array = await _along(15.0, 60.0)
	say("drove %.0f m, hits %d, height over the ground fine: %s" % [r[0], r[1], WorldOrigin.local_at(g.car.global_position)])
	await shot(tag + "_5drive")
	for k: String in log_.seen:
		say("log %d x %s" % [log_.seen[k], k])
	g.menu.open()
	await wait(1.0)
	say("end by the menu")
	_press("Esci")
	await wait(20.0)
	say("FAIL still here")


## Standing with the car where the memory was measured with build eleven, and what the new effects cost there.
func _places() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	say("options %s" % [Graphics._values])
	for a: Array in [["36,16", Vector2i(36, 16), Vector3(76, 274, -221.5)], ["35,17", Vector2i(35, 17), Vector3(54, 300, -293)], ["36,16 again", Vector2i(36, 16), Vector3(76, 274, -221.5)]]:
		g.jump_to({"name": "there", "tile": a[1], "p": a[2] + Vector3.UP * 0.4, "yaw": 0.0})
		await g.ready_to_drive
		await wait(6.0)
		await _still()
		await _look_at_it(a[0], 8.0)
		if a[0] != "36,16 again":
			await shot(tag + "_" + a[0].replace(",", "_"))
	var was := Graphics._values.duplicate()
	for o: String in ["motion_blur", "focus", "exposure", "film", "smoke"]:
		Graphics.set_option(o, 0, false)
	await _still()
	await _look_at_it("36,16 without 17's effects", 8.0)
	for o: String in ["motion_blur", "focus", "exposure", "film", "smoke"]:
		Graphics.set_option(o, was[o], false)
	await wait(2.0)
	await _look_at_it("36,16 with them", 8.0)


## A drive with traffic, tyre smoke from behind and in front, and the picture at 100 km/h without and with motion blur.
func _fx() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	await _start_on("mag")
	await _still()
	say("smoke %d, blur %d, aa %d" % [Graphics.get_option("smoke"), Graphics.get_option("motion_blur"), Graphics.get_option("aa")])
	_times.clear()
	_keep = true
	var r: Array = await _along(40.0, 60.0)
	_keep = false
	say("DRIVE %.0f m in 40 s, hits %d: %s; at %s %s, broken %s" % [r[0], r[1], _stats(_times), WorldOrigin.tile_at(g.car.global_position), WorldOrigin.local_at(g.car.global_position), g.damage.broken.keys()])
	await shot(tag + "_drive")
	await _start_on("mag")
	await wait(5.0)
	var start := g.car.global_transform
	for blur in 2:
		Graphics.set_option("motion_blur", blur, false)
		g.car.place(start.origin + Vector3.UP * 0.3, start.basis.get_euler().y)
		await wait(3.0)
		g.car.linear_velocity = -g.car.global_basis.z * 27.8
		for w in g.car.wheels:
			w.spin = 27.8 / w.radius
		g.camera.snap(g.car.global_transform)
		var t0 := Time.get_ticks_msec()
		while Time.get_ticks_msec() - t0 < 1100:
			g.car.gas = 0.5
			await get_tree().process_frame
		say("BLUR %d at %.0f km/h" % [blur, g.car.speed * 3.6])
		await shot("%s_blur%d" % [tag, blur])
	for side in 2:
		g.car.place(start.origin + Vector3.UP * 0.3, start.basis.get_euler().y)
		await wait(3.0)
		g.car.linear_velocity = -g.car.global_basis.z * 17.0
		for w in g.car.wheels:
			w.spin = 17.0 / w.radius
		g.camera.snap(g.car.global_transform)
		var t0 := Time.get_ticks_msec()
		var most := 0.0
		while Time.get_ticks_msec() - t0 < 1500:
			g.car.handbrake = 1.0
			g.car.steer = 0.8
			await get_tree().process_frame
			for s: Node in g.get_children():
				if s is TyreSmoke:
					most = maxf(most, s.amounts[0] + s.amounts[1] + s.amounts[2] + s.amounts[3])
		say("SMOKE most %.2f" % most)
		if side == 1:
			g.set_process(false)
			var p := g.car.global_position
			_eye_at(p + -g.car.global_basis.z * 7.0 + Vector3.UP * 1.8, p + Vector3.UP * 0.8)
		await get_tree().process_frame
		await shot("%s_smoke%d" % [tag, side])
		g.set_process(true)
		g.car.handbrake = 0.0
		g.car.steer = 0.0


## The way michi drove through Lugano (places from michi's log), carried along at 25 m/s without a jump, with stops; then at the slow place one
## choice after the other, each between two looks at the same picture with everything as michi has it.
func _town() -> void:
	const WAY := [[35, 15, 151, 272, -351], [36, 16, 32, 272, -47], [36, 16, 83, 273, -88], [36, 16, 76, 274, -222], [36, 16, 270, 274, -271], [37, 16, 341, 274, -332],
			[38, 16, 130, 273, -306], [39, 16, 82, 274, -248], [38, 16, 230, 273, -285], [37, 16, 121, 277, -295], [36, 16, 76, 274, -222], [35, 17, 63, 297, -253], [35, 17, 54, 300, -293],
			[34, 17, 329, 311, -171], [34, 17, 231, 317, -110], [34, 16, 63, 335, -284], [33, 16, 262, 338, -167], [34, 16, 63, 335, -284], [34, 17, 329, 311, -171], [35, 17, 54, 300, -293], [36, 16, 76, 274, -222]]
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	g.jump_to({"name": "there", "tile": Vector2i(35, 15), "p": Vector3(151, 272.4, -351), "yaw": 0.0})
	await g.ready_to_drive
	await _still()
	say("options %s" % [Graphics._values])
	for k in WAY.size() - 1:
		var a: Array = WAY[k]
		var b: Array = WAY[k + 1]
		var pa := Vector3(a[0] * 384.0 + a[2], a[3] + 0.6, a[1] * 384.0 - a[4])
		var pb := Vector3(b[0] * 384.0 + b[2], b[3] + 0.6, b[1] * 384.0 - b[4])
		var r := []
		for i in int(pa.distance_to(pb) * 2.0) + 1:
			var q := pa.move_toward(pb, i * 0.5)
			var tx := floori(q.x / 384.0)
			var ty := floori(q.z / 384.0)
			r.append([tx, ty, q.x - tx * 384.0, q.y, -(q.z - ty * 384.0)])
		if r.size() > 20:
			await _look_at_it("way %02d to %d,%d" % [k, b[0], b[1]], 0.0, r, 25.0)
		g.car.linear_velocity = Vector3.ZERO
		if b[0] == 36 and b[2] == 76 or b[0] == 35 and b[2] == 54:
			await wait(3.0)
			await _look_at_it("stop %02d at %d,%d" % [k, b[0], b[1]], 6.0)
	await _still()
	g.set_process(false)                   # the picture stays the same
	await shot(tag + "_place")
	await _look_at_it("base", 6.0)
	for o: String in ["shadows=2", "shadows=0", "grass=2", "grass=0", "reflections=0", "ao=1", "ao=0", "bounce=0", "clouds=1", "mist=0", "lights=1", "glow=0", "woods=0", "relief=0", "detail=1", "view=1", "smoke=0/motion_blur=0/focus=0/exposure=0/film=0", "scale=3"]:
		var was := Graphics._values.duplicate()
		_choose(o)
		await wait(2.0)
		await _still(20.0)
		await _look_at_it(o.left(26), 5.0)
		for p in o.split("/", false):
			Graphics.set_option(p.get_slice("=", 0), was[p.get_slice("=", 0)], false)
		await wait(2.0)
		await _still(20.0)
		await _look_at_it("base", 4.0)
	g.set_process(true)


# ------------------------------------------------------------------------------------------------ build 22
func _road_of(id: String) -> Array:
	return JSON.parse_string(FileAccess.get_file_as_string("TD_ROOT/prova/roads/%s.json" % id))


## Four places, standing, as michi has it and with "Ultra"; then the road through (22..20,9) with the choices of the tall grass.
func _check() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var mine := Graphics._values.duplicate()
	say("options %s" % [mine])
	for a: Array in [["36,16", Vector2i(36, 16), Vector3(76, 274, -221.5)], ["35,17", Vector2i(35, 17), Vector3(54, 300, -293)], ["20,9", Vector2i(20, 9), Vector3(373.2, 300.5, -236.8)], ["Magliaso", null, null]]:
		if a[1] == null:
			await _travel("magliaso_paese")
		else:
			g.jump_to({"name": "there", "tile": a[1], "p": a[2] + Vector3.UP * 0.4, "yaw": 0.0})
			await g.ready_to_drive
		await wait(5.0)
		await _still()
		await _look_at_it(a[0] + " michi", 7.0)
		await shot("%s_%s" % [tag, a[0].replace(",", "_")])
		Graphics.set_option("quality", 3, false)
		await wait(3.0)
		await _still()
		await _look_at_it(a[0] + " Ultra", 7.0)
		for k: String in mine:
			if k != "quality":
				Graphics.set_option(k, mine[k], false)
		await wait(2.0)
	say("options %s" % [Graphics._values])
	var r := _road_of("mag")
	await _start_on("mag")
	await _still()
	for ultra in 2:
		if ultra:
			Graphics.set_option("quality", 3, false)
		await _look_at_it("warm up", 0.0, r, 25.0)
		for tall in ([0, 1, 2, 1, 2] if mine.has("tall") else [0]):
			if mine.has("tall"):
				Graphics.set_option("tall", tall, false)
			_rail_put(r, 4.0, 0.0, 0.0)
			await wait(3.0)
			await _still()
			await _look_at_it("mag %s tall %d" % ["Ultra" if ultra else "michi", tall], 0.0, r, 22.0)


## One hard crash after everything is loaded, programs never built on this folder: frame times round the blow.
func _hard() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	for n: String in ["bre_sopra", "bellinzona"]:
		await _travel(n)
		await wait(4.0)
		await _still()
		var t0 := Time.get_ticks_msec()
		var last := Time.get_ticks_usec()
		var ms := PackedFloat32Array()
		var hit_at := -1
		var most := 0.0
		while Time.get_ticks_msec() - t0 < 12000 and (hit_at < 0 or ms.size() - hit_at < 200):
			g.car.gas = 1.0
			g.car.brake = 0.0
			g.car.handbrake = 0.0
			g.car.steer = 0.25 if n == "bellinzona" else 0.0
			await get_tree().process_frame
			var now := Time.get_ticks_usec()
			ms.append((now - last) / 1000.0)
			last = now
			most = maxf(most, g.car.hit)
			if hit_at < 0 and g.car.hit > 4.0:
				hit_at = ms.size() - 1
		var i := hit_at if hit_at >= 0 else ms.size() - 1
		var before := ms.slice(maxi(0, i - 200), maxi(0, i - 3))
		var after := ms.slice(maxi(0, i - 3))
		say("HARD %s: blow %.1f m/s at frame %d; before %s; after %s; broken %s" % [n, most, hit_at, _stats(before) if before.size() else "-", _stats(after), g.damage.broken.keys()])
		await shot("%s_%s" % [tag, n])


## Pictures: blur at 67 km/h over grass, woods from 250 m up and fast, and the road with all shadows or the picked ones (--casters=all).
func _eyes22() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	_amount(0)
	g.menu.close()
	var r := _road_of("mag")
	await _start_on("mag")
	await _still()
	if Game.option("casters") == "":
		for blur in 2:
			Graphics.set_option("motion_blur", blur, false)
			for at0: float in [150.0, 420.0]:
				var at := at0
				_rail_put(r, at, 18.6, 0.0)
				await _still()
				for f in 90:
					await get_tree().process_frame
					at += 18.6 * minf(get_process_delta_time(), 0.05)
					_rail_put(r, at, 18.6, 0.0)
				await shot("%s_grass%d_%d" % [tag, int(at0), blur])
		say("blur pictures done")
		for up: float in [250.0]:
			_rail_put(r, 100.0, 0.0, up)
			await _still()
			for f in 12:
				_rail_put(r, 100.0 + f * 12.0, 0.0, up)
				await get_tree().process_frame
				await get_tree().process_frame
				await shot("%s_woods_%02d" % [tag, f])
		say("woods pictures done")
	g.set_physics_process(false)
	g.car.set_physics_process(false)
	g.car.freeze = true
	for id: String in ["lac", "mag"]:
		var l := _road_of(id)
		await _start_on(id)
		g.car.freeze = true
		_rail_put(l, 60.0, 0.0, 0.0)
		await _still()
		for f in 16:
			_rail_put(l, 60.0 + f * 4.0, 0.0, 0.0)
			g.camera.snap(g.car.global_transform)
			for k in 40:
				await get_tree().process_frame
			await shot("%s_sh_%s_%02d" % [tag, id, f])
		say("shadow pictures of %s done" % id)


## What ended build 22 in _check: a leap back of 680 m along the road, a change of the tall grass, or both together. --do=leap|tall|both
func _breaks() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var r := _road_of("mag")
	await _start_on("mag")
	await _still()
	var what := Game.option("do")
	for k in int(Game.option("times", "12")):
		await _look_at_it("%s round %d" % [what, k], 0.0, r, 60.0)
		if what != "leap":
			Graphics.set_option("tall", k % 3, false)
			say("tall now %d" % (k % 3))
		if what == "menu":                       # as a player can: chosen in the menu, with the loading page
			await _start_on("mag")
			say("jumped back by the menu")
		elif what != "tall":
			_rail_put(r, 4.0, 0.0, 0.0)
			say("leapt back")
		await wait(1.5)
		say("round %d survived" % k)


## The road through (22..20,9) with each choice of the tall grass, back to the start by the loading page. --ultra=1
func _grass_fps() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	if Game.option("ultra") != "":
		Graphics.set_option("quality", 3, false)
	var r := _road_of("mag")
	await _start_on("mag")
	await _still()
	await _look_at_it("warm up", 0.0, r, 40.0)
	for tall in [2, 1, 0, 2, 1, 0]:
		Graphics.set_option("tall", tall, false)
		await _start_on("mag")
		await _still()
		await _look_at_it("tall %d" % tall, 0.0, r, 22.0)


func _short() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	for round_ in 2:
		g.jump_to({"name": "there", "tile": Vector2i(36, 16), "p": Vector3(76, 274.4, -221.5), "yaw": 0.0})
		await g.ready_to_drive
		await wait(4.0)
		await _still()
		await _look_at_it("36,16", 7.0)
		if round_ == 0:
			await shot(tag + "_36_16")
		await _travel("magliaso_paese")
		await wait(4.0)
		await _still()
		await _look_at_it("Magliaso", 7.0)


## The same two places at several hours.
func _hours() -> void:
	await wait(1.0)
	g.menu.close()
	for n: String in ["magliaso_paese", "spot_lugano_lungolago"]:
		await _travel(n)
		await _still()
		for h in [2, 3, 4, 5]:
			Graphics.set_option("time", h, false)
			await wait(4.0)
			await shot("%s_%s_h%d" % [tag, n, h])


## The lighter Lugano against the installed one: standing at (36,16), slow drives, the same pictures from both.
func _lugano() -> void:
	const WAY := [[33, 16, 262, 338, -167], [34, 16, 63, 335, -284], [34, 17, 231, 317, -110], [34, 17, 329, 311, -171], [35, 17, 54, 300, -293], [35, 17, 63, 297, -253], [36, 16, 76, 274, -222]]
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var r := []
	for k in WAY.size() - 1:
		var a: Array = WAY[k]
		var b: Array = WAY[k + 1]
		var pa := Vector3(a[0] * 384.0 + a[2], a[3] + 0.6, a[1] * 384.0 - a[4])
		var pb := Vector3(b[0] * 384.0 + b[2], b[3] + 0.6, b[1] * 384.0 - b[4])
		for i in int(pa.distance_to(pb) * 2.0):
			var q := pa.move_toward(pb, i * 0.5)
			var tx := floori(q.x / 384.0)
			var ty := floori(q.z / 384.0)
			r.append([tx, ty, q.x - tx * 384.0, q.y, -(q.z - ty * 384.0)])
	for n in 2:
		g.jump_to({"name": "there", "tile": Vector2i(36, 16), "p": Vector3(76, 274.4, -221.5), "yaw": 0.0})
		await g.ready_to_drive
		await wait(5.0)
		await _still()
		await _look_at_it("stand 36,16", 8.0)
	for yaw in 4:
		g.jump_to({"name": "there", "tile": Vector2i(36, 16), "p": Vector3(76, 274.4, -221.5), "yaw": yaw * PI / 2.0})
		await g.ready_to_drive
		await wait(3.0)
		await _still()
		await shot("%s_p%d" % [tag, yaw])
	for w: Array in [["33,16", Vector2i(33, 16), Vector3(262, 338.6, -167)], ["34,17", Vector2i(34, 17), Vector3(231, 317.6, -110)], ["35,17", Vector2i(35, 17), Vector3(54, 300.6, -293)]]:
		for yaw in 2:
			g.jump_to({"name": "there", "tile": w[1], "p": w[2], "yaw": yaw * PI + 0.8})
			await g.ready_to_drive
			await wait(3.0)
			await _still()
			await shot("%s_%s_%d" % [tag, w[0].replace(",", "_"), yaw])
	for n in 2:
		g.jump_to({"name": "there", "tile": Vector2i(33, 16), "p": Vector3(262, 338.6, -167), "yaw": 0.0})
		await g.ready_to_drive
		await _still()
		await _look_at_it("drive there", 0.0, r, 25.0)
		g.car.linear_velocity = Vector3.ZERO
		var back := r.duplicate()
		back.reverse()
		await _look_at_it("drive back", 0.0, back, 25.0)
		g.car.linear_velocity = Vector3.ZERO


## New house fronts: standing views, a wall close up, a drive through central Lugano. The same in two builds.
func _fronts() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	for n: String in ["lugano", "magliaso"]:
		for yaw in 2:
			if n == "lugano":
				g.jump_to({"name": "there", "tile": Vector2i(36, 16), "p": Vector3(76, 274.4, -221.5), "yaw": yaw * PI})
				await g.ready_to_drive
			elif yaw == 0:
				await _travel("magliaso_paese")
			else:
				continue
			await wait(4.0)
			await _still()
			await _look_at_it("%s view %d" % [n, yaw], 7.0)
			await shot("%s_%s_%d" % [tag, n, yaw])
		var at: Vector3 = g.car.global_position + Vector3.UP * 1.8
		var space := g.get_world_3d().direct_space_state
		var walls := []
		for k in 72:
			var d := Vector3(sin(k * TAU / 72.0), 0, cos(k * TAU / 72.0))
			var q := PhysicsRayQueryParameters3D.create(at, at + d * 70.0, 0xffffffff, [g.car.get_rid()])
			var h := space.intersect_ray(q)
			var q2 := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 4.0, at + Vector3.UP * 4.0 + d * 70.0, 0xffffffff, [g.car.get_rid()])
			if h and space.intersect_ray(q2) and absf(h.normal.y) < 0.2:
				walls.append([at.distance_to(h.position), h.position, h.normal])
		walls.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
		say("walls %d, nearest %s" % [walls.size(), walls.slice(0, 1)])
		var cam := Camera3D.new()
		add_child(cam)
		cam.fov = 70.0
		cam.far = 20000.0
		var was := get_viewport().get_camera_3d()
		for j in mini(2, walls.size()):
			var w: Array = walls[j * walls.size() / 3]
			for away: float in [1.5, 6.0]:
				cam.global_position = w[1] + w[2] * away + Vector3.UP * 0.5
				cam.look_at(w[1] + Vector3.UP * 0.8)
				cam.make_current()
				await wait(2.0)
				say("camera %s" % [get_viewport().get_camera_3d() == cam])
				await _look_at_it("%s wall %d from %.1f m" % [n, j, away], 6.0)
				await shot("%s_%s_wall%d_%d" % [tag, n, j, int(away)])
		if was:
			was.make_current()
		cam.queue_free()
	const WAY := [[33, 16, 262, 338, -167], [34, 16, 63, 335, -284], [34, 17, 231, 317, -110], [34, 17, 329, 311, -171], [35, 17, 54, 300, -293], [35, 17, 63, 297, -253], [36, 16, 76, 274, -222], [36, 16, 270, 274, -271], [37, 16, 341, 274, -332], [38, 16, 130, 273, -306], [39, 16, 82, 274, -248]]
	var r := []
	for k in WAY.size() - 1:
		var a: Array = WAY[k]
		var b: Array = WAY[k + 1]
		var pa := Vector3(a[0] * 384.0 + a[2], a[3] + 0.6, a[1] * 384.0 - a[4])
		var pb := Vector3(b[0] * 384.0 + b[2], b[3] + 0.6, b[1] * 384.0 - b[4])
		for i in int(pa.distance_to(pb) * 2.0):
			var q := pa.move_toward(pb, i * 0.5)
			var tx := floori(q.x / 384.0)
			var ty := floori(q.z / 384.0)
			r.append([tx, ty, q.x - tx * 384.0, q.y, -(q.z - ty * 384.0)])
	for n in 2:
		g.jump_to({"name": "there", "tile": Vector2i(33, 16), "p": Vector3(262, 338.6, -167), "yaw": 0.0})
		await g.ready_to_drive
		await _still()
		await _look_at_it("drive %d" % n, 0.0, r, 25.0)
		g.car.linear_velocity = Vector3.ZERO


## Start, a few seconds of play, then the window is closed the way its X does it.
func _quick() -> void:
	await wait(3.0)
	g.menu.close()
	await wait(4.0)
	say("closing; menu open %s, car %s" % [g.menu.visible, g.car.spec.name])
	get_tree().root.close_requested.emit()
	await wait(5.0)
	say("still here 5 s after the X")


## New houses: two standing places, two fronts at each from 5 and 9 m, then 16 pictures in a row over the roofs and along the street
## with a camera that moves 6 cm between them (for the shimmer, worked out by shimmer.py).
func _case() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var cam := Camera3D.new()
	add_child(cam)
	cam.fov = 70.0
	cam.far = 20000.0
	for w: Array in [["36_16", Vector2i(36, 16), Vector3(76, 274.4, -221.5)], ["40_20", Vector2i(40, 20), Vector3(33, 380.6, -294)]]:
		for yaw in 2:
			g.jump_to({"name": "there", "tile": w[1], "p": w[2], "yaw": yaw * PI})
			await g.ready_to_drive
			await wait(5.0)
			await _still()
			await _look_at_it("stand %s %d" % [w[0], yaw], 8.0)
			await shot("%s_%s_%d" % [tag, w[0], yaw])
		var at: Vector3 = g.car.global_position + Vector3.UP * 1.8
		var space := g.get_world_3d().direct_space_state
		var walls := []
		for k in 72:
			var d := Vector3(sin(k * TAU / 72.0), 0, cos(k * TAU / 72.0))
			var q := PhysicsRayQueryParameters3D.create(at, at + d * 70.0, 0xffffffff, [g.car.get_rid()])
			var h := space.intersect_ray(q)
			var q2 := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 4.0, at + Vector3.UP * 4.0 + d * 70.0, 0xffffffff, [g.car.get_rid()])
			if h and space.intersect_ray(q2) and absf(h.normal.y) < 0.2:
				walls.append([at.distance_to(h.position), h.position, h.normal])
		walls.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
		say("walls %d, nearest %s" % [walls.size(), walls.slice(0, 1)])
		var was := get_viewport().get_camera_3d()
		for j in mini(2, walls.size()):
			var x: Array = walls[j * walls.size() / 2]
			for away: float in [5.0, 9.0]:
				cam.global_position = x[1] + x[2] * away + Vector3.UP * 0.5
				cam.look_at(x[1] + Vector3.UP * 2.0)
				cam.make_current()
				await wait(2.0)
				await _look_at_it("%s wall %d from %.0f m" % [w[0], j, away], 6.0)
				await shot("%s_%s_wall%d_%d" % [tag, w[0], j, int(away)])
		for up: float in [28.0, 1.5]:
			for i in 16:
				cam.global_position = at + Vector3(0, up, 0) + Vector3(0.06, 0, 0) * i
				cam.rotation = Vector3(-0.25 if up > 5.0 else 0.05, 0.6, 0)
				cam.make_current()
				if i == 0:
					await wait(3.0)
				await get_tree().process_frame
				await RenderingServer.frame_post_draw
				get_viewport().get_texture().get_image().save_png("TD_ROOT/prova/out/seq/%s_%s_%d_%02d.png" % [tag, w[0], int(up), i])
		if was:
			was.make_current()
	cam.queue_free()


## Standing at (36,16) for 25 s, for the engine's own --gpu-profile. The two marks bound the lines that count.
func _passes() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	g.jump_to({"name": "there", "tile": Vector2i(36, 16), "p": Vector3(76, 274.4, -221.5), "yaw": 0.0})
	await g.ready_to_drive
	await wait(8.0)
	await _still()
	say("MARK begin")
	await wait(25.0)
	say("MARK end")


## The four standing places, 20 s each, between "MARK begin <place>" and "MARK end <place>", for --gpu-profile.
func _four() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	for w: Array in [["36_16", Vector2i(36, 16), Vector3(76, 274.4, -221.5)], ["40_20", Vector2i(40, 20), Vector3(33, 380.6, -294)]]:
		for yaw in 2:
			g.jump_to({"name": "there", "tile": w[1], "p": w[2], "yaw": yaw * PI})
			await g.ready_to_drive
			await wait(6.0)
			await _still()
			say("MARK begin %s_%d" % [w[0], yaw])
			await wait(20.0)
			say("MARK end %s_%d" % [w[0], yaw])


## The camera glides 120 m forward from the standing places, 1 m a picture, from above and at a driver's height: do things jump
## when they change over? Full pictures at 0, 40, 80 m, small ones of every metre.
func _glide() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var cam := Camera3D.new()
	add_child(cam)
	cam.fov = 70.0
	cam.far = 20000.0
	for w: Array in [["36_16", Vector2i(36, 16), Vector3(76, 274.4, -221.5), 1], ["40_20", Vector2i(40, 20), Vector3(33, 380.6, -294), 0]]:
		g.jump_to({"name": "there", "tile": w[1], "p": w[2], "yaw": w[3] * PI})
		await g.ready_to_drive
		await wait(5.0)
		await _still()
		var was := get_viewport().get_camera_3d()
		var d := -was.global_basis.z
		d = Vector3(d.x, 0, d.z).normalized()
		var at: Vector3 = g.car.global_position
		for up: float in [30.0, 1.7]:
			for i in 121:
				cam.global_position = at + Vector3.UP * up + d * i
				cam.look_at(cam.global_position + d * 10.0 - Vector3.UP * (4.0 if up > 5.0 else 0.6))
				cam.make_current()
				if i == 0:
					await wait(3.0)
				await get_tree().process_frame
				await RenderingServer.frame_post_draw
				var p := get_viewport().get_texture().get_image()
				if i % 40 == 0:
					p.save_jpg("TD_ROOT/prova/out/%s_glide_%s_%d_%03d.jpg" % [tag, w[0], int(up), i], 0.93)
				p.resize(1280, 720, Image.INTERPOLATE_BILINEAR)
				p.save_png("TD_ROOT/prova/out/seq/%s_glide_%s_%d_%03d.png" % [tag, w[0], int(up), i])
		was.make_current()
	cam.queue_free()


## The junction at Cappella Agnuzzo (map 10,770 5,435): its traffic lights from both sides, the frames, at four times of day.
func _agnuzzo() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	g.jump_to({"name": "there", "tile": Vector2i(28, 14), "p": Vector3(99.6, 312.4, -90.7), "yaw": 0.0})
	await g.ready_to_drive
	await wait(5.0)
	var has: bool = "poles" in g.traffic.sim.net          # build 30 has none, and a released game dies at a missing field
	var at: PackedFloat32Array = g.traffic.sim.net.get("poles") if has else PackedFloat32Array()
	var near_ := []
	for k: int in (g.traffic.get("_poles").size() if has else 0):
		for i: int in g.traffic.get("_poles")[k]:
			var d := Vector2(at[i + 1] - 10770.0, at[i + 3] + 5435.0).length()
			if d < 150.0:
				near_.append([d, k, int(at[i]), Vector3(at[i + 1], at[i + 2], at[i + 3]), Vector3(at[i + 4], 0, at[i + 5]).normalized()])
	near_.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	say("poles within 150 m: %d" % near_.size())
	for q: Array in near_:
		say("pole %s" % [q])
	# always the same three places, so that a build without these lights can be compared
	near_ = [[0, 0, 0, Vector3(10768.56, 281.0181, -5437.867), Vector3(-0.625638, 0.0, 0.780113)], [0, 3, 0, Vector3(10767.17, 280.4011, -5437.687), Vector3(0.946822, 0.0, 0.321757)], [0, 1, 0, Vector3(10763.9, 280.4011, -5428.062), Vector3(0.946822, 0.0, 0.321757)]]
	var p0: Vector3 = near_[0][3]
	var t := Vector2i(floori(p0.x / 384.0), floori(-p0.z / 384.0))
	g.jump_to({"name": "there", "tile": t, "p": Vector3(p0.x - t.x * 384.0, p0.y + 1.0, p0.z + t.y * 384.0) + near_[0][4] * 22.0, "yaw": 0.0})
	await g.ready_to_drive
	await wait(4.0)
	await _still()
	await wait(15.0)
	# what is under the foot of each mast: the road, an island, the verge?
	for q: Array in near_:
		var c := WorldOrigin.to_scene(Vector2i(0, 0), q[3])
		var out_ := []
		for off: Vector3 in [Vector3(0.5, 0, 0), Vector3(-0.5, 0, 0), Vector3(0, 0, 0.5), Vector3(0, 0, -0.5)]:
			var ray := PhysicsRayQueryParameters3D.create(c + off + Vector3.UP * 2.0, c + off - Vector3.UP * 3.0)
			var hit := g.get_world_3d().direct_space_state.intersect_ray(ray)
			out_.append([snappedf(hit.position.y - c.y, 0.01), hit.collider.name, hit.get("shape", -1)] if hit else "nothing")
		say("foot %s: %s" % [q[3], out_])
	var cam := Camera3D.new()
	add_child(cam)
	cam.fov = 65.0
	cam.far = 20000.0
	for h: int in Array(Game.option("hours", "2,4,5").split(",")).map(func(x: String) -> int: return int(x)):
		Graphics.set_option("time", h, false)
		await wait(5.0)
		for k in mini(3, near_.size()):
			var q: Array = near_[k]
			var c := WorldOrigin.to_scene(Vector2i(0, 0), q[3])
			for side: float in [1.0, -1.0]:
				var from: Vector3 = c + q[4] * 20.0 * side + Vector3.UP * 2.2
				cam.global_position = from
				cam.look_at(c + Vector3.UP * 3.0)
				cam.make_current()
				await wait(1.5)
				if h != 4:
					await _look_at_it("agnuzzo h%d pole %d side %d" % [h, k, int(side)], 5.0)
				await shot("%s_h%d_%d_%s" % [tag, h, k, "a" if side > 0.0 else "b"])
	g.camera.make_current() if "camera" in g and g.camera is Camera3D else null
	cam.queue_free()


## Night with every level of fog (--mists=0,1,2,3): central Lugano, Cappella Agnuzzo, the road from Magliaso to Ponte Tresa.
func _nights() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	Graphics.set_option("time", 6, false)
	Graphics.set_option("smoke", 3, false)
	var r: Array = _road_of("mag")
	var cam := Camera3D.new()
	add_child(cam)
	cam.fov = 65.0
	cam.far = 20000.0
	var spots := [["lugano_a", Vector2i(36, 16), Vector3(76, 274.4, -221.5), 0.0], ["lugano_b", Vector2i(36, 16), Vector3(76, 274.4, -221.5), PI], ["lugano_c", Vector2i(40, 20), Vector3(33, 380.6, -294), PI]]
	for i: int in [100, 700]:
		var a := WorldOrigin.to_scene(Vector2i(int(r[i][0]), int(r[i][1])), Vector3(r[i][2], r[i][3], r[i][4]))
		var b := WorldOrigin.to_scene(Vector2i(int(r[i + 12][0]), int(r[i + 12][1])), Vector3(r[i + 12][2], r[i + 12][3], r[i + 12][4]))
		var d := b - a
		spots.append(["tresa_%d" % i, Vector2i(int(r[i][0]), int(r[i][1])), Vector3(r[i][2], r[i][3] + 0.6, r[i][4]), atan2(-d.x, -d.z)])
	spots.append(["agnuzzo", Vector2i(28, 14), Vector3(99.6, 312.4, -90.7), 0.0])
	for w: Array in spots:
		g.jump_to({"name": "there", "tile": w[1], "p": w[2], "yaw": w[3]})
		await g.ready_to_drive
		await wait(5.0)
		await _still()
		if w[0] == "agnuzzo":             # the two slow views of the plan agnuzzo
			for k in 2:
				var c := WorldOrigin.to_scene(Vector2i(0, 0), [Vector3(10767.17, 280.4011, -5437.687), Vector3(10768.56, 281.0181, -5437.867)][k])
				var d: Vector3 = [Vector3(-0.946822, 0.0, -0.321757), Vector3(-0.625638, 0.0, 0.780113)][k]
				cam.global_position = c + d * 20.0 + Vector3.UP * 2.2
				cam.look_at(c + Vector3.UP * 3.0)
				cam.make_current()
				await wait(1.5)
				await _mists("%s%d" % [w[0], k])
		else:
			await _mists(w[0])


func _mists(name_: String) -> void:
	for m in Game.option("mists", "0,1,2,3").split(","):
		Graphics.set_option("mist", int(m), false)
		await wait(3.0)
		await _look_at_it("%s mist %s" % [name_, m], 6.0)
		await shot("%s_%s_m%s" % [tag, name_, m])


## Tyre smoke, dense (2) against volumetric (3): the driven wheels spinning on the spot, and a slide with the handbrake, by day and at night.
func _puffs() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	await _start_on("mag")
	await wait(4.0)
	await _still()
	var start := g.car.global_transform
	for h: int in [3, 6]:
		Graphics.set_option("time", h, false)
		for s: int in [0, 2, 3]:
			Graphics.set_option("smoke", s, false)
			for what: String in ["burnout", "drift"]:
				for side in (1 if s == 0 else 2):
					g.car.handbrake = 0.0
					g.car.steer = 0.0
					g.car.gas = 0.0
					g.car.place(start.origin + Vector3.UP * 0.3, start.basis.get_euler().y)
					await wait(7.0)
					var there := g.car.global_transform
					if what == "drift":
						g.car.linear_velocity = -g.car.global_basis.z * 20.0
						for w in g.car.wheels:
							w.spin = 20.0 / w.radius
						g.camera.snap(g.car.global_transform)
					_times.clear()
					_keep = true
					var t0 := Time.get_ticks_msec()
					var most := 0.0
					while Time.get_ticks_msec() - t0 < (5000 if what == "burnout" else 2200):
						if what == "burnout":
							g.car.linear_velocity = Vector3(0, g.car.linear_velocity.y, 0)
							g.car.angular_velocity = Vector3.ZERO
							for k: int in [2, 3]:
								g.car.wheels[k].spin = 22.0 / g.car.wheels[k].radius
						else:
							g.car.handbrake = 1.0
							g.car.steer = float(Game.option("turn", "0.8"))
						await get_tree().process_frame
						for q: Node in g.get_children():
							if q is TyreSmoke:
								most = maxf(most, q.amounts[0] + q.amounts[1] + q.amounts[2] + q.amounts[3])
					_keep = false
					say("PUFF h%d smoke %d %s %d: %s; most %.2f, moved %.1f m" % [h, s, what, side, _stats(_times), most, there.origin.distance_to(g.car.global_position)])
					if side == 1:
						g.set_process(false)
						var p := g.car.global_position
						_eye_at(p + g.car.global_basis.x * 7.5 + g.car.global_basis.z * 2.0 + Vector3.UP * 1.6, p + g.car.global_basis.z * 2.0 + Vector3.UP * 0.9)
						await get_tree().process_frame
					await shot("%s_h%d_s%d_%s_%s" % [tag, h, s, what, "side" if side else "behind"])
					g.set_process(true)


## Traffic lights: does every mast stand on the ground and off the lanes? Cappella Agnuzzo and the fullest junction near each of some
## other towns; two pictures from above and two from a driver's height at each.
func _masts() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var net: RefCounted = g.traffic.sim.net
	var at: PackedFloat32Array = net.get("poles")
	var all := []
	var kinds: Array = g.traffic.get("_poles")
	for k in kinds.size():
		for i: int in kinds[k]:
			all.append([Vector3(at[i + 1], at[i + 2], at[i + 3]), Vector3(at[i + 4], 0, at[i + 5]).normalized(), k])
	say("masts in the whole net: %d" % all.size())
	var spots := [["agnuzzo", Vector3(10770, 280, -5435)]]
	for w: Array in [["lugano", Vector2(13900, -6370)], ["bellinzona", Vector2(22100, -28300)], ["locarno", Vector2(4700, -25500)], ["mendrisio", Vector2(18500, 7500)]]:
		var best := [-1, Vector3.ZERO]
		for a: Array in all:
			if Vector2(a[0].x, a[0].z).distance_to(w[1]) > 3000.0 or a[0].distance_to(spots[0][1]) < 400.0:
				continue
			var t0 := Vector2i(floori(a[0].x / 384.0), floori(-a[0].z / 384.0))
			if not g.world.index.radii.has(t0):
				continue
			var n := all.filter(func(b: Array) -> bool: return b[0].distance_to(a[0]) < 40.0).size()
			if n > best[0]:
				best = [n, a[0]]
		if best[0] > 0:
			spots.append([w[0], best[1]])
		else:
			say("no masts near %s" % w[0])
	var cam := Camera3D.new()
	add_child(cam)
	cam.fov = 65.0
	cam.far = 20000.0
	for w: Array in spots:
		var p: Vector3 = w[1]
		var mine := all.filter(func(a: Array) -> bool: return a[0].distance_to(p) < 80.0)
		mine.sort_custom(func(a: Array, b: Array) -> bool: return a[0].distance_to(p) < b[0].distance_to(p))
		p = mine[0][0]
		var t := Vector2i(floori(p.x / 384.0), floori(-p.z / 384.0))
		g.jump_to({"name": w[0], "tile": t, "p": Vector3(p.x - t.x * 384.0, p.y + 1.0, p.z + t.y * 384.0) + mine[0][1] * 22.0, "yaw": 0.0})
		await g.ready_to_drive
		await wait(4.0)
		await _still()
		await wait(8.0)
		var bad := 0
		var mid := Vector3.ZERO
		for a: Array in mine:
			var c := WorldOrigin.to_scene(Vector2i(0, 0), a[0])
			mid += a[0] / mine.size()
			var hits := []
			for off: Vector3 in [Vector3.ZERO, Vector3(0.5, 0, 0), Vector3(-0.5, 0, 0), Vector3(0, 0, 0.5), Vector3(0, 0, -0.5)]:
				var ray := PhysicsRayQueryParameters3D.create(c + off + Vector3.UP * 1.5, c + off - Vector3.UP * 3.0, 0xffffffff, [g.car.get_rid()])
				var hit := g.get_world_3d().direct_space_state.intersect_ray(ray)
				hits.append(snappedf(c.y - hit.position.y, 0.01) if hit else 9.0)
			var lane := _from_lane(net, a[0])
			if absf(hits[0]) > 0.1 or lane < 1.5:
				bad += 1
			say("MAST %s kind %d (%.1f, %.2f, %.1f): above ground %.2f (round it %s), %.1f m from the nearest lane's middle" % [w[0], a[2], a[0].x, a[0].y, a[0].z, hits[0], hits.slice(1), lane])
		say("JUNCTION %s: %d masts, %d not good" % [w[0], mine.size(), bad])
		var m := WorldOrigin.to_scene(Vector2i(0, 0), mid)
		for k in 2:
			cam.global_position = m + Vector3(28, 20, 0).rotated(Vector3.UP, k * PI + 0.6)
			cam.look_at(m)
			cam.make_current()
			await wait(2.0)
			await shot("%s_%s_top%d" % [tag, w[0], k])
		for k in mini(3, mine.size()):
			var c := WorldOrigin.to_scene(Vector2i(0, 0), mine[k][0])
			cam.global_position = c + mine[k][1] * 9.0 + mine[k][1].cross(Vector3.UP) * 3.0 + Vector3.UP * 1.6
			cam.look_at(c + Vector3.UP * 1.5)
			await wait(1.5)
			await shot("%s_%s_foot%d" % [tag, w[0], k])
	cam.queue_free()


func _from_lane(net: RefCounted, p: Vector3) -> float:
	var best := 999.0
	var q := Vector2(p.x, p.z)
	var pt: PackedInt32Array = net.pt
	for l: int in net.count:
		var i0: int = net.first_pt[l]
		var i1: int = net.first_pt[l + 1] - 1
		if Vector2(pt[i0 * 3], pt[i0 * 3 + 2]).distance_to(q * 100.0) * 0.01 > 60.0 + net.length(l):
			continue
		for i in range(i0, i1):
			if absf(pt[i * 3 + 1] * 0.01 - p.y) > 4.0:
				continue
			var s := Geometry2D.get_closest_point_to_segment(q, Vector2(pt[i * 3], pt[i * 3 + 2]) * 0.01, Vector2(pt[i * 3 + 3], pt[i * 3 + 5]) * 0.01)
			best = minf(best, s.distance_to(q))
	return best


## Night with few, middling, many lamps (--sets=1,2,3) at the slow places, without fog.
func _lamps() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	Graphics.set_option("time", 6, false)
	var cam := Camera3D.new()
	add_child(cam)
	cam.fov = 65.0
	cam.far = 20000.0
	for w: Array in [["lugano_a", Vector2i(36, 16), Vector3(76, 274.4, -221.5), 0.0], ["lugano_c", Vector2i(40, 20), Vector3(33, 380.6, -294), PI], ["agnuzzo0", Vector2i(28, 14), Vector3(99.6, 312.4, -90.7), 0.0]]:
		g.jump_to({"name": "there", "tile": w[1], "p": w[2], "yaw": w[3]})
		await g.ready_to_drive
		await wait(5.0)
		await _still()
		if w[0] == "agnuzzo0":
			var c := WorldOrigin.to_scene(Vector2i(0, 0), Vector3(10767.17, 280.4011, -5437.687))
			cam.global_position = c + Vector3(-0.946822, 0.0, -0.321757) * 20.0 + Vector3.UP * 2.2
			cam.look_at(c + Vector3.UP * 3.0)
			cam.make_current()
		for n in 2:
			for l in Game.option("sets", "1,2,3").split(","):
				Graphics.set_option("lights", int(l), false)
				await wait(4.0)
				await _look_at_it("%s lights %s" % [w[0], l], 6.0)
				if n == 0:
					await shot("%s_%s_l%s" % [tag, w[0], l])


## The new shop windows of Lugano: fps at the four usual places and in a street with shops, by day and at night, and pictures.
## The street is looked for in the first run (surfaces named *shop_scene*) and kept in prova/shops.json for a pack without them.
func _shops() -> void:
	const KEPT := "TD_ROOT/prova/shops.json"
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var cam := Camera3D.new()
	add_child(cam)
	cam.fov = 70.0
	cam.far = 20000.0
	var hours := Array(Game.option("hours", "2,6").split(",")).map(func(x: String) -> int: return int(x))
	var views := []
	for w: Array in [["36_16", Vector2i(36, 16), Vector3(76, 274.4, -221.5)], ["40_20", Vector2i(40, 20), Vector3(33, 380.6, -294)]]:
		for yaw in 2:
			g.jump_to({"name": "there", "tile": w[1], "p": w[2], "yaw": yaw * PI})
			await g.ready_to_drive
			await wait(5.0)
			await _still()
			for h: int in hours:
				Graphics.set_option("time", h, false)
				await wait(4.0)
				await _look_at_it("%s_%d h%d" % [w[0], yaw, h], 8.0)
				await shot("%s_%s_%d_h%d" % [tag, w[0], yaw, h])
			if w[0] == "36_16" and yaw == 0:
				# the palace across the road, nearer: from the height of a driver's eyes
				var d := -g.car.global_basis.z
				for h: int in hours:
					Graphics.set_option("time", h, false)
					await wait(4.0)
					for k in 2:
						cam.global_position = g.car.global_position + d * [14.0, 30.0][k] + Vector3.UP * 1.4
						cam.look_at(cam.global_position + d * 10.0 + Vector3.UP * 0.8)
						cam.make_current()
						await wait(2.0)
						await shot("%s_palace%d_h%d" % [tag, k, h])
					# the street beside the palace, and its front at an angle from the kerb, both from driving height and with fps
					var right := d.cross(Vector3.UP)
					for k in 2:
						var at: Vector3 = g.car.global_position + (d * 56.0 + right * 1.5 if k == 0 else d * 38.0 - right * 6.0)
						var ray := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 6.0, at - Vector3.UP * 6.0)
						var hit := g.get_world_3d().direct_space_state.intersect_ray(ray)
						cam.global_position = (hit.position if hit else at) + Vector3.UP * 1.3
						cam.look_at(cam.global_position + (d if k == 0 else d - right * 1.2) * 10.0 + Vector3.UP * 0.6)
						cam.make_current()
						await wait(2.0)
						await _look_at_it("shops%d h%d" % [k, h], 8.0)
						await shot("%s_shops%d_h%d" % [tag, k, h])
					# the edge of the windows' light at the kerb, from above the road and from the pavement
					for k in 2:
						var at: Vector3 = g.car.global_position + d * (33.0 if k == 0 else 38.5) - right * (12.0 if k == 0 else 8.0)
						var ray := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 6.0, at - Vector3.UP * 6.0)
						var hit := g.get_world_3d().direct_space_state.intersect_ray(ray)
						cam.global_position = (hit.position if hit else at) + Vector3.UP * (2.6 if k == 0 else 1.7)
						cam.look_at(cam.global_position + (d * 6.0 - Vector3.UP * 2.6 if k == 0 else d * 2.5 - right * 9.0 - Vector3.UP * 2.0))
						await wait(2.0)
						await shot("%s_edge%d_h%d" % [tag, k, h])
				cam.clear_current()
				g.camera.make_current()
	say("shop views %s" % [views])
	for i in views.size():
		var v: Array = views[i]
		var eye := Vector3(v[0], v[1], v[2])
		var to := Vector3(v[3], v[4], v[5])
		var t := Vector2i(floori(eye.x / 384.0), floori(-eye.z / 384.0))
		g.jump_to({"name": "shops", "tile": t, "p": Vector3(eye.x - t.x * 384.0, eye.y + 0.5, eye.z + t.y * 384.0), "yaw": atan2(eye.x - to.x, eye.z - to.z)})
		await g.ready_to_drive
		await wait(5.0)
		await _still()
		g.car.global_position += Vector3.UP * 0.0
		cam.global_position = WorldOrigin.to_scene(Vector2i(0, 0), eye)
		cam.look_at(WorldOrigin.to_scene(Vector2i(0, 0), to))
		g.car.visible = false
		cam.make_current()
		for h: int in hours:
			Graphics.set_option("time", h, false)
			await wait(4.0)
			await _look_at_it("shops%d h%d" % [i, h], 8.0)
			await shot("%s_shops%d_h%d" % [tag, i, h])
		g.car.visible = true
		cam.clear_current()
		g.camera.make_current()
	cam.queue_free()


## Three eyes at 1.4 m over the street before the places with the most windows, looking along them. Metres from the corner of tile 0_0.
func _shop_views() -> Array:
	var found := []
	var names := {}
	for n: Node in g.world.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh == null:
			continue
		for s in mi.mesh.get_surface_count():
			var m := mi.get_active_material(s)
			var id: String = (mi.mesh.surface_get_name(s) if mi.mesh is ArrayMesh else "") + " " + (m.resource_name + " " + m.resource_path if m else "")
			if not "shop" in id:
				continue
			names[id] = names.get(id, 0) + 1
			if not "shop_scene" in id:
				continue
			var a := mi.mesh.surface_get_arrays(s)
			var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
			var o: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
			for i in range(0, v.size(), 4):
				var p := mi.global_transform * v[i]
				found.append([p, (mi.global_basis * o[i]).normalized() if o else Vector3.ZERO])
	say("shop materials %s; windows %d" % [names, found.size()])
	var eyes := []
	var origin := Vector3(WorldOrigin.tile.x * 384.0, 0, -WorldOrigin.tile.y * 384.0)
	var left := found.duplicate()
	while eyes.size() < 3 and left:
		var best := -1
		var b := []
		for a: Array in left.slice(0, 1500):
			var n := 0
			for c: Array in left:
				if a[0].distance_to(c[0]) < 30.0:
					n += 1
			if n > best:
				best = n
				b = a
		var out_ := Vector3(b[1].x, 0, b[1].z).normalized()
		var along := out_.cross(Vector3.UP)
		var ray := PhysicsRayQueryParameters3D.create(b[0] + out_ * 6.0 + Vector3.UP * 3.0, b[0] + out_ * 6.0 - Vector3.UP * 6.0)
		var hit := g.get_world_3d().direct_space_state.intersect_ray(ray)
		var eye: Vector3 = (hit.position if hit else b[0] + out_ * 6.0) + Vector3.UP * 1.4
		var to: Vector3 = b[0] + along * 9.0
		to.y = eye.y + 0.2
		say("shops: %d windows round %s" % [best, b[0] + origin])
		eye += origin
		to += origin
		eyes.append([eye.x, eye.y, eye.z, to.x, to.y, to.z])
		left = left.filter(func(c: Array) -> bool: return c[0].distance_to(b[0]) > 120.0)
	return eyes


## An unlit road at night: two straight pieces of lane without a lamp within 200 m. Brightness (0 to 255) of the asphalt every few metres
## ahead of the car, pictures and fps, standing and driving, from the normal camera and the driver's seat, with mist 0 and 2.
func _dark() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	Graphics.set_option("time", 6, false)
	var net: RefCounted = load("res://traffic/traffic_net.gd").new()
	say("net read: %s, %s links" % [net.load_file(), net.count])
	var found := []
	if Game.option("roads", "") != "":
		for s in Game.option("roads", "").split(","):
			found.append(int(s))
	else:
		var list := []
		var long := 0
		var top := 0.0
		for l: int in net.count:
			top = maxf(top, net.length(l))
			long += int(net.length(l) >= 350.0)
		say("links %d, over 350 m %d, longest %.0f m, limits %s" % [net.count, long, top, Array(net.limit.slice(0, 12))])
		for l: int in net.count:
			if net.road[l] < 0 or net.length(l) < 260.0 or net.limit[l] > 90:
				continue
			var a: Vector3 = net.place(l, 20.0, 0, 0)
			var b: Vector3 = net.place(l, 120.0, 0, 0)
			var c: Vector3 = net.place(l, 220.0, 0, 0)
			var d: Vector3 = net.place(l, 240.0, 0, 0)
			if a.distance_to(d) < 205.0 or absf(a.y - b.y) > 4.0 or absf(b.y - c.y) > 4.0:
				continue
			if absf((b.y - a.y) - (c.y - b.y)) > 1.2:
				continue
			if not g.world.index.radii.has(Vector2i(floori(a.x / 384.0), floori(-a.z / 384.0))):
				continue
			list.append([Vector2(a.x, a.z).distance_to(Vector2(10300, -5400)), l])
		list.sort_custom(func(x: Array, y: Array) -> bool: return x[0] < y[0])
		say("straight pieces %d" % list.size())
		var last := Vector3.INF
		for e: Array in list:
			var p: Vector3 = net.place(e[1], 20.0, 0, 0)
			if last != Vector3.INF and p.distance_to(last) < 500.0:
				continue
			last = p
			await _dark_at(net, e[1])
			var lamps := _lamps_near(200.0)
			var up := PhysicsRayQueryParameters3D.create(g.car.global_position + Vector3.UP * 3.0, g.car.global_position + Vector3.UP * 60.0)
			var roof := not g.get_world_3d().direct_space_state.intersect_ray(up).is_empty()
			say("lane %d at %s, limit %d, %.0f m: lamps within 200 m %d, roof %s" % [e[1], p, net.limit[e[1]], net.length(e[1]), lamps, roof])
			if lamps == 0 and not roof:
				found.append(e[1])
			if found.size() == 2:
				break
	say("DARK roads %s" % [found])
	for i in found.size():
		for m: int in [0, 2]:
			Graphics.set_option("mist", m, false)
			for v: int in [0, 2]:
				await _dark_at(net, found[i])
				g.camera.mode = v
				await wait(3.0)
				var what := "%d mist %d %s" % [i, m, ["behind", "", "inside"][v]]
				await _look_at_it("dark%s" % what, 5.0)
				say("ROAD %s standing: %s" % [what, await _road_light(net, found[i])])
				await shot("%s_dark%d_m%d_v%d" % [tag, i, m, v])
				var r: Array = await _along(7.0, 70.0)
				await RenderingServer.frame_post_draw
				var p := get_viewport().get_texture().get_image()
				p.save_jpg("TD_ROOT/prova/out/%s_dark%d_m%d_v%d_drive.jpg" % [tag, i, m, v], 0.93)
				say("DROVE %s: %.0f m, hits %d, %.0f km/h at the end" % [what, r[0], r[1], g.car.linear_velocity.length() * 3.6])
			g.camera.mode = 0


func _lamps_near(most: float) -> int:
	var n := 0
	for k: String in g.world.loaded:
		var t: Node3D = g.world.loaded[k]
		if not t.has_meta("lights"):
			continue
		var a: PackedFloat32Array = t.get_meta("lights")
		for i in range(0, a.size(), 7):
			if (t.position + Vector3(a[i], a[i + 1], a[i + 2])).distance_to(g.car.global_position) < most:
				n += 1
	return n


func _dark_at(net: RefCounted, l: int) -> void:
	var p: Vector3 = net.place(l, 20.0, 0, 0)
	var q: Vector3 = net.place(l, 40.0, 0, 0)
	var t := Vector2i(floori(p.x / 384.0), floori(-p.z / 384.0))
	g.jump_to({"name": "dark", "tile": t, "p": Vector3(p.x - t.x * 384.0, p.y + 0.6, p.z + t.y * 384.0), "yaw": atan2(p.x - q.x, p.z - q.z)})
	await g.ready_to_drive
	await wait(4.0)
	await _still()


func _road_light(net: RefCounted, l: int) -> String:
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	var cam := get_viewport().get_camera_3d()
	var out := []
	for m: int in [5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100, 120, 150, 170]:
		var p := WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, 22.0 + m, 0, 0))
		var q := WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, 23.0 + m, 0, 0))
		var side := (q - p).normalized().cross(Vector3.UP)
		var best := -1.0
		for s: float in [-1.3, 0.0, 1.3]:
			var at := p + side * s
			var ray := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 3.0, at - Vector3.UP * 3.0, 0xffffffff, [g.car.get_rid()])
			var hit := g.get_world_3d().direct_space_state.intersect_ray(ray)
			if hit:
				at = hit.position
			var px := cam.unproject_position(at) * Vector2(img.get_size()) / get_viewport().get_visible_rect().size
			if cam.is_position_behind(at) or px.x < 8 or px.y < 4 or px.x > img.get_width() - 9 or px.y > img.get_height() - 5:
				continue
			var sum := 0.0
			for y in range(-1, 2):
				for x in range(-6, 7):
					sum += img.get_pixel(int(px.x) + x, int(px.y) + y).get_luminance()
			best = maxf(best, sum / 39.0 * 255.0)
		out.append("%d m %.0f" % [m, best])
	return ", ".join(out)


## Jumps from places with packs of version 14 to Lugano and back, each with a clock: does one hang?
func _hops() -> void:
	await wait(1.0)
	g.menu.close()
	var out := [["locarno", Vector3(2020, 228.5, -24930)], ["mendrisio", Vector3(16010, 329.5, 8745)], ["bellinzona", Vector3(19555, 230.5, -28400)]]
	var lugano := [["36_16", Vector3(36 * 384.0 + 76, 274.8, -16 * 384.0 - 221.5)], ["40_20", Vector3(40 * 384.0 + 33, 381.0, -20 * 384.0 - 294)]]
	for n in int(Game.option("rounds", "6")):
		for w: Array in [out[n % 3], lugano[n % 2]]:
			var p: Vector3 = w[1]
			var t := Vector2i(floori(p.x / 384.0), floori(-p.z / 384.0))
			var done := [false]
			var yes := func(_a = null, _b = null) -> void: done[0] = true
			g.ready_to_drive.connect(yes, CONNECT_ONE_SHOT)
			var t0 := Time.get_ticks_msec()
			g.jump_to({"name": w[0], "tile": t, "p": Vector3(p.x - t.x * 384.0, p.y, p.z + t.y * 384.0), "yaw": 0.0})
			while not done[0] and Time.get_ticks_msec() - t0 < 90000:
				await get_tree().process_frame
			say("HOP %d %s: %s after %.1f s, tiles loaded %d" % [n, w[0], "there" if done[0] else "HANGS", (Time.get_ticks_msec() - t0) / 1000.0, g.world.loaded.size()])
			if not done[0]:
				await shot("%s_hang" % tag)
				return
			await wait(3.0 if n % 2 == 0 else 0.5)
			if n < 2:
				await shot("%s_hop%d_%s" % [tag, n, w[0]])


## The gutter in front of the yellow palace, close, with options switched off one by one.
func _edge() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var cam := Camera3D.new()
	add_child(cam)
	cam.far = 20000.0
	g.jump_to({"name": "there", "tile": Vector2i(36, 16), "p": Vector3(76, 274.4, -221.5), "yaw": 0.0})
	await g.ready_to_drive
	await wait(5.0)
	await _still()
	var d: Vector3 = -g.car.global_basis.z
	var right := d.cross(Vector3.UP)
	var at: Vector3 = g.car.global_position + d * 38.5 - right * 8.0
	var ray := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 6.0, at - Vector3.UP * 6.0)
	var hit := g.get_world_3d().direct_space_state.intersect_ray(ray)
	cam.global_position = (hit.position if hit else at) + Vector3.UP * 1.7
	cam.look_at(cam.global_position + (d * 2.5 - right * 9.0 - Vector3.UP * 2.0))
	cam.fov = 70.0
	cam.make_current()
	await wait(1.0)
	var size := get_viewport().get_visible_rect().size
	var px := Vector2(size.x * 0.355, size.y * 0.90)
	var from := cam.project_ray_origin(px)
	var spot := g.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + cam.project_ray_normal(px) * 60.0))
	if spot:
		var s: Vector3 = spot.position
		say("EDGE spot tile %s place %s normal %s" % [WorldOrigin.tile_at(s), WorldOrigin.local_at(s), spot.normal])
	for h: int in [2, 6]:
		Graphics.set_option("time", h, false)
		await wait(4.0)
		cam.fov = 70.0
		await wait(1.0)
		await shot("%s_h%d" % [tag, h])
		if spot:
			var keep := cam.global_transform
			cam.look_at(spot.position)
			cam.fov = 28.0
			await wait(1.0)
			await shot("%s_near_h%d" % [tag, h])
			if h == 2:
				for o: String in ["grass", "relief", "detail", "ao"]:
					var was: int = Graphics.get_option(o)
					Graphics.set_option(o, 0, false)
					await wait(4.0)
					await shot("%s_near_no_%s" % [tag, o])
					Graphics.set_option(o, was, false)
					await wait(2.0)
			cam.global_transform = keep
	say("EDGE done")


func _flick(pad := -1) -> void:
	if pad < 0:
		for down: bool in [true, false]:
			var k := InputEventKey.new()
			k.keycode = KEY_L
			k.physical_keycode = KEY_L
			k.pressed = down
			Input.parse_input_event(k)
			await wait(0.1)
	else:
		for v: float in [-1.0, 0.0]:
			var m := InputEventJoypadMotion.new()
			m.device = pad
			m.axis = JOY_AXIS_RIGHT_Y
			m.axis_value = v
			Input.parse_input_event(m)
			await wait(0.15)


func _is_high() -> bool:
	return "high" in g.night_lights and bool(g.night_lights.high)


func _set_high(v: bool) -> void:
	if _is_high() != v:
		await _flick()
	await wait(1.5)
	if _is_high() != v:
		say("BEAM: the key L did not switch it to %s" % v)


## How much of a part of the picture is burnt out, and how bright it is.
func _white(img: Image, part: Rect2) -> String:
	var n := 0
	var full := 0
	var sum := 0.0
	var top := 0.0
	var r := Rect2i(Vector2i(part.position * Vector2(img.get_size())), Vector2i(part.size * Vector2(img.get_size())))
	for y in range(r.position.y, r.end.y, 3):
		for x in range(r.position.x, r.end.x, 3):
			var c := img.get_pixel(x, y).get_luminance() * 255.0
			n += 1
			sum += c
			top = maxf(top, c)
			full += int(c > 245.0)
	return "mean %.0f, most %.0f, white %.1f %%" % [sum / n, top, 100.0 * full / n]


## The high beam: switched with L and with the stick, its reach on the unlit roads, what it costs, and a pale house 50 m ahead.
func _beam() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	Graphics.set_option("time", 6, false)
	Graphics.set_option("mist", 0, false)
	var net: RefCounted = load("res://traffic/traffic_net.gd").new()
	net.load_file()
	var pads := Input.get_connected_joypads()
	say("BEAM pads %s %s" % [pads, pads.map(func(i: int) -> String: return Input.get_joy_name(i))])
	var first := true
	for l: String in Game.option("roads", "156,2379").split(","):
		await _dark_at(net, int(l))
		if first:
			first = false
			var was := _is_high()
			await _flick()
			say("BEAM key L: %s -> %s" % [was, _is_high()])
			await _flick()
			say("BEAM key L again: %s" % _is_high())
			if pads:
				await _flick(pads[0])
				say("BEAM right stick up: %s" % _is_high())
				await _flick(pads[0])
				say("BEAM right stick up again: %s" % _is_high())
		for v: int in [0, 2]:
			for h: bool in [false, true, false, true]:
				g.camera.mode = v
				await _set_high(h)
				await _look_at_it("road %s view %d high %s" % [l, v, h], 5.0)
				if not has_meta("seen%s%d%s" % [l, v, h]):
					set_meta("seen%s%d%s" % [l, v, h], true)
					say("ROAD %s view %d high %s: %s" % [l, v, h, await _road_light(net, int(l))])
					await shot("%s_r%s_v%d_%s" % [tag, l, v, "high" if h else "low"])
		g.camera.mode = 0
		var r: Array = await _along(7.0, 80.0)
		await shot("%s_r%s_drive_high" % [tag, l])
		say("DROVE with the high beam: %.0f m, hits %d" % r)
	# the two palaces at the crossing in Lugano, and the same with the car farther back
	g.jump_to({"name": "there", "tile": Vector2i(36, 16), "p": Vector3(76, 274.4, -221.5), "yaw": 0.0})
	await g.ready_to_drive
	await wait(5.0)
	await _still()
	var start: Transform3D = g.car.global_transform
	for back: float in [0.0, 20.0]:
		if back > 0.0:
			g.car.place(start.origin - (-start.basis.z) * back + Vector3.UP * 0.5, start.basis.get_euler().y)
			await wait(4.0)
			await _still()
		for side: float in [-0.35, 0.0, 0.35]:
			var from: Vector3 = g.car.global_position + Vector3.UP * 3.0
			var to: Vector3 = from + (-g.car.global_basis.z + g.car.global_basis.x * side).normalized() * 120.0
			var hit := g.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(from, to, 0xffffffff, [g.car.get_rid()]))
			say("HOUSE back %.0f side %.2f: %s" % [back, side, "%.0f m" % from.distance_to(hit.position) if hit else "nothing"])
		for h: bool in [false, true]:
			await _set_high(h)
			await _look_at_it("palace back %.0f high %s" % [back, h], 5.0)
			await RenderingServer.frame_post_draw
			var img := get_viewport().get_texture().get_image()
			say("HOUSE back %.0f high %s: left %s | right %s" % [back, h, _white(img, Rect2(0.25, 0.1, 0.2, 0.25)), _white(img, Rect2(0.58, 0.1, 0.2, 0.25))])
			await shot("%s_house%.0f_%s" % [tag, back, "high" if h else "low"])
	await _set_high(false)
	# a house on a dark road: the first wall 40 to 60 m ahead on the lanes round Magliaso
	var found := 0
	var tried := 0
	var list := []
	for l: int in net.count:
		if net.length(l) > 45.0 and net.limit[l] <= 60:
			var a: Vector3 = net.place(l, 20.0, 0, 0)
			if Vector2(a.x, a.z).distance_to(Vector2(10300, -5400)) < 2500.0:
				list.append(l)
	list.shuffle()
	say("lanes to try %d" % list.size())
	while found < 2 and tried < 400 and tried < list.size():
		var l: int = list[tried]
		tried += 1
		var a: Vector3 = WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, 20.0, 0, 0))
		var b: Vector3 = WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, 30.0, 0, 0))
		if tried % 80 == 1:
			await _dark_at(net, l)
			a = WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, 20.0, 0, 0))
			b = WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, 30.0, 0, 0))
		var d := (b - a).normalized()
		var hits := 0
		for s: float in [-2.0, 0.0, 2.0]:
			var from := a + Vector3.UP * 2.5 + d.cross(Vector3.UP) * s
			var hit := g.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + d * 80.0))
			if hit and absf(hit.normal.y) < 0.1 and from.distance_to(hit.position) > 42.0 and from.distance_to(hit.position) < 60.0 and hit.normal.dot(-d) > 0.6:
				hits += 1
		if hits < 3:
			continue
		found += 1
		await _dark_at(net, l)
		for h: bool in [false, true]:
			await _set_high(h)
			await RenderingServer.frame_post_draw
			say("WALL lane %d high %s: ahead %s, lamps near %d" % [l, h, _white(get_viewport().get_texture().get_image(), Rect2(0.40, 0.28, 0.2, 0.2)), _lamps_near(60.0)])
			await shot("%s_wall%d_%s" % [tag, found, "high" if h else "low"])
		await _set_high(false)
	say("WALL found %d after %d" % [found, tried])


## From the seat of every car at night, standing and at speed; then the tyres spin: the rear window from behind, and is there smoke inside?
func _seats() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	Graphics.set_option("smoke", 3, false)
	for i in 3:
		var s: CarSpec = CarSpec.all()[i]
		for h: int in [6, 2]:
			Graphics.set_option("time", h, false)
			await _start_on("mag")
			g.use_car(s, s.paint)
			g.camera.mode = 2
			await wait(4.0)
			await _still()
			await _look_at_it("seat %d h%d" % [i, h], 4.0)
			await shot("%s_c%d_h%d_still" % [tag, i, h])
			await _along(7.0, 80.0)
			say("SEAT %d h%d: %.0f km/h, %.0f rpm" % [i, h, g.car.speed * 3.6, g.car.engine.rpm])
			await shot("%s_c%d_h%d_drive" % [tag, i, h])
			await _start_on("mag")
			await wait(3.0)
			await _still()
			for v: int in [0, 2]:
				g.camera.mode = v
				_times.clear()
				_keep = true
				var t0 := Time.get_ticks_msec()
				while Time.get_ticks_msec() - t0 < 5000:
					g.car.linear_velocity = Vector3(0, g.car.linear_velocity.y, 0)
					g.car.angular_velocity = Vector3.ZERO
					for k in 4:
						if k > 1 or s.front_drive > 0.0:
							g.car.wheels[k].spin = 22.0 / g.car.wheels[k].radius
					await get_tree().process_frame
				_keep = false
				say("SMOKE car %d h%d view %d: %s" % [i, h, v, _stats(_times)])
				await shot("%s_c%d_h%d_smoke_v%d" % [tag, i, h, v])
			g.camera.mode = 0


## The view of Cappella Agnuzzo that had the red band, every 6 s for a minute, so that every phase of the lights is there.
func _band() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	Graphics.set_option("time", 6, false)
	var c0 := Vector3(10768.56, 281.0181, -5437.867)
	var d := Vector3(-0.625638, 0.0, 0.780113)
	var t := Vector2i(floori(c0.x / 384.0), floori(-c0.z / 384.0))
	g.jump_to({"name": "there", "tile": t, "p": Vector3(c0.x - t.x * 384.0, c0.y + 1.0, c0.z + t.y * 384.0) + d * 22.0, "yaw": 0.0})
	await g.ready_to_drive
	await wait(5.0)
	await _still()
	var c := WorldOrigin.to_scene(Vector2i(0, 0), c0)
	var cam := Camera3D.new()
	add_child(cam)
	cam.fov = 65.0
	cam.far = 20000.0
	cam.global_position = c - d * 20.0 + Vector3.UP * 2.2
	cam.look_at(c + Vector3.UP * 3.0)
	cam.make_current()
	for k in 10:
		await wait(6.0)
		await shot("%s_%d" % [tag, k])


## The seat of every car at night, at places where nothing is in the way: a dark straight road, standing and at 60 km/h, and 8 m before a
## house; there with the lamps of the own car switched off one by one, to see which one shines on the dials.
func _seats2() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	Graphics.set_option("time", 6, false)
	Graphics.set_option("mist", 0, false)
	var net: RefCounted = load("res://traffic/traffic_net.gd").new()
	net.load_file()
	for i in 3:
		var s: CarSpec = CarSpec.all()[i]
		g.use_car(s, s.paint)
		g.camera.mode = 2
		await _dark_at(net, 156)
		g.camera.mode = 2
		await wait(2.0)
		await shot("%s_c%d_still" % [tag, i])
		var r: Array = await _along(5.0, 60.0)
		say("SEAT %d: %.0f km/h, %.0f rpm, hits %d" % [i, g.car.speed * 3.6, g.car.engine.rpm, r[1]])
		await shot("%s_c%d_drive" % [tag, i])
		for w: Array in [["house", Vector2i(40, 20), Vector3(33, 380.6, -294), PI], ["lugano", Vector2i(36, 16), Vector3(76, 274.4, -221.5), 0.0]]:
			g.jump_to({"name": "there", "tile": w[1], "p": w[2], "yaw": w[3]})
			await g.ready_to_drive
			await wait(4.0)
			await _still()
			g.camera.mode = 2
			await wait(2.0)
			await shot("%s_c%d_%s" % [tag, i, w[0]])
			for f: String in ["_back", "_head"]:
				if not f in g.night_lights or g.night_lights.get(f) == null:
					continue
				var lamp: Light3D = g.night_lights.get(f)
				lamp.visible = false
				await wait(1.5)
				await shot("%s_c%d_%s_no%s" % [tag, i, w[0], f])
				lamp.visible = true
				await wait(0.5)


## The pale houses ahead of the start in Magliaso and 30 m nearer: every point of the picture that lies on a wall 40 to 62 m away.
func _pale() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	Graphics.set_option("time", 6, false)
	Graphics.set_option("mist", 0, false)
	await _start_on("mag")
	await wait(4.0)
	await _still()
	var start: Transform3D = g.car.global_transform
	for k in 3:
		if k > 0:
			g.car.place(start.origin - start.basis.z * 15.0 * k + Vector3.UP * 0.6, start.basis.get_euler().y)
			await wait(4.0)
			await _still()
		await _pale_at(k)
	# the white house on the unlit road that burnt out while driving
	var net: RefCounted = load("res://traffic/traffic_net.gd").new()
	net.load_file()
	for m: float in [70.0, 100.0, 130.0]:
		await _dark_at(net, 156)
		var p := WorldOrigin.to_scene(Vector2i(0, 0), net.place(156, m, 0, 0))
		var q := WorldOrigin.to_scene(Vector2i(0, 0), net.place(156, m + 10.0, 0, 0))
		g.car.place(p + Vector3.UP * 0.5, atan2(p.x - q.x, p.z - q.z))
		await wait(4.0)
		await _still()
		say("PALE %d is %.0f m along lane 156, at %s in tile %s" % [int(m), m, WorldOrigin.local_at(g.car.global_position), WorldOrigin.tile_at(g.car.global_position)])
		await _pale_at(int(m))
	await _set_high(false)


func _pale_at(k: int) -> void:
	for v: int in [0, 2]:
		g.camera.mode = v
		await wait(1.5)
		for h: bool in [false, true]:
			await _set_high(h)
			await wait(2.0)
			await RenderingServer.frame_post_draw
			var img := get_viewport().get_texture().get_image()
			var cam := get_viewport().get_camera_3d()
			var size := get_viewport().get_visible_rect().size
			var all := {20: [], 30: [], 40: [], 50: [], 60: [], 80: []}
			for y in range(10, int(size.y) - 10, 12):
				for x in range(10, int(size.x) - 10, 12):
					var from := cam.project_ray_origin(Vector2(x, y))
					var hit := g.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(from, from + cam.project_ray_normal(Vector2(x, y)) * 120.0, 0xffffffff, [g.car.get_rid()]))
					if hit and absf(hit.normal.y) < 0.2:
						var far: float = g.car.global_position.distance_to(hit.position)
						for b: int in all:
							if absf(far - b) < 5.0:
								all[b].append(img.get_pixelv(Vector2i(Vector2(x, y) * Vector2(img.get_size()) / size)).get_luminance() * 255.0)
			var out := []
			for b: int in all:
				var a: Array = all[b]
				if a.size() > 20:
					a.sort()
					out.append("%d m: middle %.0f, brightest tenth %.0f, white %.1f %% of %d" % [b, a[a.size() / 2], a[a.size() * 9 / 10], 100.0 * a.filter(func(q: float) -> bool: return q > 245.0).size() / a.size(), a.size()])
			say("PALE place %d view %d high %s: %s" % [k, v, h, " | ".join(out)])
			await shot("%s_%d_v%d_%s" % [tag, k, v, "high" if h else "low"])


# ------------------------------------------------------------------------------------------------ the 87 packs
func _net() -> RefCounted:
	var net: RefCounted = load("res://traffic/traffic_net.gd").new()
	net.load_file()
	return net


func _zone_at(p: Vector3) -> String:
	return str(g.world.index.tiles.get(Vector2i(floori(p.x / 384.0), floori(-p.z / 384.0)), ""))


## Jump to a point given in metres from the corner of tile 0_0, looking along d. Gives the seconds until the page goes and until all is there.
func _to(name_: String, p: Vector3, d: Vector3) -> Array:
	var t := Vector2i(floori(p.x / 384.0), floori(-p.z / 384.0))
	return await _to_tile(name_, t, Vector3(p.x - t.x * 384.0, p.y + 0.5, p.z + t.y * 384.0), atan2(-d.x, -d.z))


func _to_tile(name_: String, t: Vector2i, p: Vector3, yaw: float) -> Array:
	var done := [false]
	var yes := func(_a = null, _b = null) -> void: done[0] = true
	g.ready_to_drive.connect(yes, CONNECT_ONE_SHOT)
	var t0 := Time.get_ticks_msec()
	g.jump_to({"name": name_, "tile": t, "p": p, "yaw": yaw})
	while not done[0] and Time.get_ticks_msec() - t0 < 300000:
		await get_tree().process_frame
	if not done[0]:
		say("HANGS %s" % name_)
		return [-1.0, -1.0]
	var a := (Time.get_ticks_msec() - t0) / 1000.0
	await _still(40.0)
	return [a, (Time.get_ticks_msec() - t0) / 1000.0]


func _mb() -> String:
	return "card %d MB (pictures %d, buffers %d), memory %d MB" % [Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0, Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED) / 1048576.0,
			Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED) / 1048576.0, Performance.get_monitor(Performance.MEMORY_STATIC) / 1048576.0]


func _down(at: Vector3, up := 60.0, low := 60.0) -> Dictionary:
	return g.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(at + Vector3.UP * up, at - Vector3.UP * low, 0xffffffff, [g.car.get_rid()]))


## Points round the car (every 5 m, to 90 m) with no ground under them.
func _holes() -> String:
	var c := g.car.global_position
	var none := 0
	var n := 0
	for x in range(-90, 91, 5):
		for z in range(-90, 91, 5):
			n += 1
			if _down(c + Vector3(x, 0, z), 250.0, 250.0).is_empty():
				none += 1
	return "no ground at %d of %d points" % [none, n]


func _bad_materials() -> String:
	var no := 0
	var all := 0
	for n: Node in g.world.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi.mesh == null:
			continue
		for s in mi.mesh.get_surface_count():
			all += 1
			var m := mi.get_active_material(s)
			if m == null and mi.material_override == null:
				no += 1
			elif m is BaseMaterial3D and m.albedo_texture is Texture2D and m.albedo_texture.get_width() < 2:
				no += 1
	return "surfaces without material or picture %d of %d" % [no, all]


func _two(name_: String) -> void:
	g.camera.mode = 0
	await wait(0.6)
	await shot("%s_%s_a" % [tag, name_])
	g.set_process(false)
	g.hud.visible = false
	var p := g.car.global_position
	var f := -g.car.global_basis.z
	_eye_at(p - f * 45.0 + Vector3.UP * 38.0, p + f * 45.0, 70.0)
	await wait(0.8)
	await shot("%s_%s_b" % [tag, name_])
	_eye_at(p + f * 45.0 + Vector3.UP * 38.0, p - f * 45.0, 70.0)
	await wait(0.8)
	await shot("%s_%s_c" % [tag, name_])
	g.set_process(true)
	g.hud.visible = true


## The ten places, in an order that crosses the whole map, twice; pictures the first time, by day, Lugano and Magliaso also at night.
func _ten() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var net := _net()
	var busy := _busy(net)
	var list := [["lugano", "spot_lugano_lungolago"], ["airolo", "spot_airolo"], ["agno", "ti_0_0_spawn_agno"], ["biasca", "spot_biasca"], ["magliaso", "ti_0_0_spawn_magliaso_paese"], ["locarno", "spot_locarno"],
			["tresa", ""], ["bellinzona", "spot_bellinzona_collegiata"], ["mendrisio", "spot_mendrisio"], ["ti_m1_8", ""]]
	for k in 2:
		for w: Array in list:
			var r: Array
			var s := {}
			for q: Dictionary in g.world.index.spawns:
				if q.name == w[1]:
					s = q
			if not s.is_empty():
				r = await _to_tile(w[0], s.tile, s.p, s.yaw)
			elif w[0] == "tresa":
				r = await _tresa(net)
			else:
				if w[1] != "":
					say("no start place %s" % w[1])
				if not busy.has(w[0]):
					say("no lane in %s" % w[0])
					continue
				var b: Array = busy[w[0]]
				r = await _to(w[0], b[0], b[1])
			say("TEN %d %-10s page %.1f s, all there %.1f s, zone %s, tiles %d, %s" % [k, w[0], r[0], r[1], _zone_at(WorldOrigin.local_at(g.car.global_position) + Vector3(WorldOrigin.tile_at(g.car.global_position).x * 384.0, 0, -WorldOrigin.tile_at(g.car.global_position).y * 384.0)), g.world.loaded.size(), _mb()])
			if k == 0:
				await _still(60.0)
				say("  %s; %s" % [_holes(), _bad_materials()])
				await _two(w[0])
				await _look_at_it(w[0] + " h2", 5.0)
				if w[0] in ["lugano", "magliaso"]:
					Graphics.set_option("time", 6, false)
					await wait(4.0)
					await _two(w[0] + "_night")
					await _look_at_it(w[0] + " h6", 5.0)
					Graphics.set_option("time", 2, false)
					await wait(3.0)


func _tresa(net: RefCounted) -> Array:
	var i := 0
	for k in net.post_names.size():
		if "tresa" in str(net.post_names[k]).to_lower():
			i = k
	var l := int(net.posts[i * 5])
	var long: float = net.length(l)
	var p: Vector3 = net.place(l, maxf(long - 60.0, 0.0), 0, 0)
	return await _to("tresa", p, net.place(l, maxf(long - 55.0, 2.0), 0, 0) - p)


## For every zone the lane with the most lanes near it: zone -> [point, direction].
func _busy(net: RefCounted) -> Dictionary:
	var many := {}
	var mids := []
	for l in net.count:
		if net.flags[l] & (net.TUNNEL | net.OUTSIDE | net.ACROSS) or net.length(l) < 30.0:
			continue
		var p: Vector3 = net.place(l, 15.0, 0, 0)
		var c := Vector2i(floori(p.x / 200.0), floori(p.z / 200.0))
		many[c] = many.get(c, 0) + 1
		mids.append([l, p, c])
	var best := {}
	for m: Array in mids:
		var z := _zone_at(m[1])
		if z != "" and (not best.has(z) or many[m[2]] > best[z][2]):
			best[z] = [m[1], (net.place(m[0], 20.0, 0, 0) - m[1]), many[m[2]]]
	return best


func _tour() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var busy := _busy(_net())
	var names: Array = g.world.index.zones.keys()
	names.erase("far")
	_snake(names)
	say("zones without a lane %s" % [names.filter(func(z: String) -> bool: return not busy.has(z))])
	for z: String in names:
		if not busy.has(z):
			continue
		var r := await _to(z, busy[z][0], busy[z][1])
		say("TOUR %-8s page %.1f s, all there %.1f s, tiles %d, %s; %s; %s" % [z, r[0], r[1], g.world.loaded.size(), _mb(), _holes(), _bad_materials()])
		await _two(z)


## Where a lane passes from one zone to the next: steps in the ground 40 m before and after, height against the lane, pictures.
func _joins() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var net := _net()
	var best := {}
	for l in net.count:
		if net.flags[l] & (net.TUNNEL | net.OUTSIDE | net.ACROSS) or net.length(l) < 30.0:
			continue
		var long: float = net.length(l)
		var a := _zone_at(net.place(l, 0.0, 0, 0))
		var b := _zone_at(net.place(l, long, 0, 0))
		if a == b or a == "" or b == "":
			continue
		var k := a + " " + b if a < b else b + " " + a
		var s := 0.0
		while s < long and _zone_at(net.place(l, s, 0, 0)) == a:
			s += 1.0
		var inside := minf(minf(s, long - s), 40.0)
		if not best.has(k) or inside > best[k][2] + 2.0:
			best[k] = [l, s, inside]
	var keys: Array = best.keys()
	_snake(keys)
	say("JOINS %d pairs of zones have a road between them" % keys.size())
	for k: String in keys:
		var l: int = best[k][0]
		var s: float = best[k][1]
		var long: float = net.length(l)
		var from := maxf(s - 25.0, 0.0)
		var p: Vector3 = net.place(l, from, 0, 0)
		var r := await _to(k, p, net.place(l, from + 5.0, 0, 0) - p)
		var out := []
		for side: float in [-1.2, 0.0, 1.2]:
			var was := INF
			var step := 0.0
			var at_ := 0.0
			var none := 0
			var off := 0.0
			var x := maxf(s - 40.0, 0.0)
			while x < minf(s + 40.0, long - 1.0):
				var c := WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, x, 0, 0))
				var e := WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, x + 1.0, 0, 0))
				var d := (e - c).normalized()
				var hit := _down(c + d.cross(Vector3.UP) * side, 2.5, 6.0)
				if hit.is_empty():
					none += 1
					was = INF
				else:
					off = maxf(off, absf(hit.position.y - c.y))
					if was < INF:
						var j := absf(hit.position.y - c.y - was)
						if j > step:
							step = j
							at_ = x - s
					was = hit.position.y - c.y
				x += 0.25
			out.append("step %.2f m at %+.1f m, off %.2f, none %d" % [step, at_, off, none])
		say("JOIN %-18s page %.1f s | %s" % [k, r[0], " | ".join(out)])
		await _join_shot(k, net, l, s)


func _join_shot(k: String, net: RefCounted, l: int, s: float) -> void:
	g.set_process(false)
	g.hud.visible = false
	var c := WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, s, 0, 0))
	var e := WorldOrigin.to_scene(Vector2i(0, 0), net.place(l, maxf(s - 6.0, 0.0), 0, 0))
	var d := (c - e).normalized()
	_eye_at(c - d * 22.0 + Vector3.UP * 11.0, c + d * 4.0, 75.0)
	await wait(0.8)
	await shot("%s_%s" % [tag, k.replace(" ", "__")])
	g.set_process(true)
	g.hud.visible = true


## The recorded motorway a2 (--line=a2) with traffic, from metre --begin for --km kilometres, by the race driver; zones as they pass.
func _cross() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	var line: RaceLine
	if Game.option("line") == "town":
		line = await _town_line()
	else:
		line = await _start_on(Game.option("line", "a2"))
	await _still()
	var way: RefCounted = Racer.new(line, float(Game.option("kmh", "80")) / 3.6, 6.0)
	_times.clear()
	_keep = true
	g.car.handbrake = 0.0
	var far := 0.0
	var hits := 0
	var slow := []
	var zone := ""
	var seen := 0
	var till := float(Game.option("seconds", "300"))
	var t := 0.0
	var stuck := 0.0
	var near := 0
	while t < till and stuck < 15.0:
		way.drive(g.car)
		await get_tree().physics_frame
		t += 1.0 / Engine.physics_ticks_per_second
		far += g.car.linear_velocity.length() / Engine.physics_ticks_per_second
		stuck = stuck + 1.0 / Engine.physics_ticks_per_second if g.car.speed < 1.0 else 0.0
		near = maxi(near, g.traffic.near.size())
		if g.car.hit > 0.3:
			hits += 1
		while seen < _times.size():
			if _times[seen] > 33.0 and slow.size() < 30:
				slow.append("%.0f ms at %.0f m" % [_times[seen], far])
			seen += 1
		var o := WorldOrigin.tile_at(g.car.global_position)
		var z := str(g.world.index.tiles.get(o, ""))
		if z != zone:
			_keep = false
			say("CROSS %.0f m: %s, %.0f km/h, height %.1f, cars near %d, %s" % [far, z, g.car.speed * 3.6, g.car.global_position.y, g.traffic.near.size(), _mb()])
			zone = z
			await shot("%s_%05d_%s" % [tag, int(far), z])
			_keep = true
	_keep = false
	var a := _times.duplicate()
	a.sort()
	var sum := 0.0
	for x in a:
		sum += x
	say("CROSS end: %.0f m in %.0f s, stuck %.0f s, hits %d, most cars near %d; fps %.1f, 1 %% worst %.1f, longest %.0f ms, over 25 ms %d, over 50 ms %d of %d; slow %s; %s" % [far, t, stuck, hits, near, 1000.0 * a.size() / sum, 1000.0 / a[int(a.size() * 0.99)], a[-1],
			Array(a).filter(func(x: float) -> bool: return x > 25.0).size(), Array(a).filter(func(x: float) -> bool: return x > 50.0).size(), a.size(), slow, _mb()])
	await shot(tag + "_end")


## The way over the lanes from Agno to Magliaso (shortest), as a line to drive.
func _town_line() -> RaceLine:
	var net := _net()
	var ends := []
	for n: String in ["ti_0_0_spawn_agno", "ti_0_0_spawn_magliaso_paese"]:
		for q: Dictionary in g.world.index.spawns:
			if q.name == n:
				var p := Vector3(q.tile.x * 384.0 + q.p.x, q.p.y, -q.tile.y * 384.0 + q.p.z)
				var best := -1
				var least := 1e9
				for l in net.count:
					if net.flags[l] & (net.ACROSS | net.TUNNEL | net.OUTSIDE):
						continue
					var d: float = net.place(l, 0.0, 0, 0).distance_to(p)
					if d < least:
						least = d
						best = l
				ends.append(best)
	var cost := {ends[0]: 0.0}
	var by := {}
	var open_ := {ends[0]: 0.0}
	while not open_.is_empty() and cost.size() < 40000:
		var l := -1
		var c := INF
		for q: int in open_:
			if open_[q] < c:
				c = open_[q]
				l = q
		open_.erase(l)
		if l == ends[1]:
			break
		for i in range(net.first_next[l], net.first_next[l + 1]):
			var q: int = net.next[i]
			var x: float = c + net.length(l)
			if x < cost.get(q, INF):
				cost[q] = x
				by[q] = l
				open_[q] = x
	var way := [ends[1]]
	while by.has(way[0]):
		way.push_front(by[way[0]])
	var flat := []
	var h := []
	for l: int in way:
		var s := 0.0
		while s < net.length(l) - 1.0:
			var p: Vector3 = net.place(l, s, 0, 0)
			flat.append_array([p.x, p.z])
			h.append(p.y)
			s += 3.0
	say("TOWN %d lanes, %.0f m, from %d to %d, arrives %s" % [way.size(), cost.get(ends[1], -1.0), ends[0], ends[1], way[0] == ends[0]])
	var a: Vector3 = net.place(ends[0], 2.0, 0, 0)
	await _to("town", a, net.place(ends[0], 6.0, 0, 0) - a)
	return RaceLine.new({"line": flat, "gates": [{"s": h.size() * 1.5}], "heights": [h[0], h[-1]]})


func _start() -> void:
	await wait(3.0)
	var n: Array = g.world.index.zones.keys()
	var t := 0
	for f: String in g.world.index.files:
		t += 1
	say("START zones %d, packs open %d, tiles %d, start places %d, %s" % [n.size(), t, g.world.index.tiles.size(), g.world.index.spawns.size(), _mb()])
	await shot(tag + "_menu")
	g.menu.close()
	await _still()
	await shot(tag + "_first")


## Zones row by row, to and fro, so that neighbours follow each other and the disk reads each pack once.
func _snake(names: Array) -> void:
	names.sort_custom(func(a: String, b: String) -> bool:
		var p := a.get_slice(" ", 0).trim_prefix("ti_").replace("m", "-").split("_")
		var q := b.get_slice(" ", 0).trim_prefix("ti_").replace("m", "-").split("_")
		if p[1] != q[1]:
			return int(p[1]) < int(q[1])
		if p[0] == q[0]:
			return a < b
		return (int(p[0]) < int(q[0])) == (absi(int(p[1])) % 2 == 0))


## The zones the tour leaves out because no lane starts in them: their own start place, where they have one.
func _left() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	for w: Array in [["ti_2_m1", Vector2i(55, -8), Vector3(90.82, 728.572, -64.524), -1.65957], ["ti_3_2", Vector2i(70, 62), Vector3(267.95, 1560.599, -256.857), 2.08202],
			["ti_0_4", Vector2i(13, 90), Vector3(58.39, 663.812, -313.095), -1.44335], ["ti_m4_3", Vector2i(-52, 83), Vector3(67.787, 1310.245, -34.928), -1.86768],
			["ti_m4_5", Vector2i(-51, 128), Vector3(249.308, 816.782, -216.256), 0.61602], ["ti_2_6", Vector2i(52, 139), Vector3(86.68, 1067.769, -375.335), -1.76176],
			["ti_2_9", Vector2i(55, 200), Vector3(200.868, 1667.806, -222.038), -1.4907], ["ti_0_9", Vector2i(11, 198), Vector3(8.305, 1480.725, -110.773), 2.42923],
			["ti_m5_9", Vector2i(-89, 196), Vector3(124.701, 2518.291, -218.18), -1.60028]]:
		var r := await _to_tile(w[0], w[1], w[2], w[3])
		say("TOUR %-8s page %.1f s, all there %.1f s, tiles %d, %s; %s; %s" % [w[0], r[0], r[1], g.world.loaded.size(), _mb(), _holes(), _bad_materials()])
		await _two(w[0])


## Four far places, twice, times only.
func _few() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await wait(1.0)
	g.menu.close()
	for k in 2:
		for w: Array in [["lugano", "spot_lugano_lungolago"], ["bellinzona", "spot_bellinzona_collegiata"], ["airolo", "spot_airolo"], ["mendrisio", "spot_mendrisio"]]:
			for q: Dictionary in g.world.index.spawns:
				if q.name == w[1]:
					var r := await _to_tile(w[0], q.tile, q.p, q.yaw)
					say("TEN %d %-10s page %.1f s, all there %.1f s, %s; %s" % [k, w[0], r[0], r[1], _mb(), _bad_materials()])
					break
