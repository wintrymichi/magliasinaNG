extends Node
## Drives a fixed programme on a plane without a map, records what the player would hear and writes a line of measures
## for each part. Real time (about 40 s).
##   godot --headless --path godot/game res://tests/sound_test.tscn -- [--car=0] [--out=<wav>]

var car := Car.new()
var ground := "ASPHALT"
var marks := []
var rec := AudioEffectRecord.new()
var t0 := 0
var voices := 0


func _ready() -> void:
	Engine.max_fps = 60
	AudioServer.add_bus_effect(0, rec)
	AudioServer.set_bus_volume_db(0, 0.0)
	var b := StaticBody3D.new()
	var cs := CollisionShape3D.new()
	cs.shape = WorldBoundaryShape3D.new()
	b.add_child(cs)
	add_child(b)
	car.spec = CarSpec.all()[int(Game.option("car", "0"))]
	car.ground_of = func(_b: Object, _p: Vector3) -> String: return ground
	add_child(car)
	var s := CarSound.new(car)
	car.add_child(s)
	var body := CarBody.new()
	body.fit(car.spec)
	car.add_child(body)
	add_child(Exhaust.new(car, body, s))
	var cam := Camera3D.new()
	cam.position = Vector3(0, 2.2, 6.0)
	car.add_child(cam)
	cam.make_current()
	car.place(Vector3(0, 0.05, 0), 0.0)
	await _for(0.5)
	rec.set_recording_active(true)
	t0 = Time.get_ticks_msec()
	s.start()
	_mark("starter and idle")
	await _for(3.0)
	_mark("full throttle")
	car.gas = 1.0
	await _for(11.0)
	_mark("foot off")
	car.gas = 0.0
	await _for(2.5)
	_mark("hard braking")
	car.brake = 1.0
	await _for(2.0)
	car.brake = 0.0
	_mark("handbrake slide")
	car.assists = false
	car.gas = 0.7
	await _for(1.5)
	car.steer = 1.0
	car.handbrake = 1.0
	await _for(1.4)
	car.handbrake = 0.0
	car.steer = 0.0
	car.assists = true
	_mark("gravel")
	ground = "GRAVEL"
	await _for(3.0)
	_mark("cobbles")
	ground = "COBBLESTONE"
	car.gas = 0.3
	await _for(2.5)
	ground = "ASPHALT"
	_mark("into a wall, inside the car")
	Sound.place(1.0, 0.0, 1.0)
	var w := StaticBody3D.new()
	var ws := CollisionShape3D.new()
	ws.shape = BoxShape3D.new()
	ws.shape.size = Vector3(60, 6, 2)
	w.add_child(ws)
	w.transform = Transform3D(car.global_basis, car.global_position - car.global_basis.z * 22.0)
	add_child(w)
	car.gas = 0.6
	await _for(3.0)
	_mark("in a tunnel, horn")
	Sound.place(0.0, 1.0, 1.0)
	s.horn(true)
	await _for(0.8)
	s.horn(false)
	await _for(1.5)
	_mark("end")
	rec.set_recording_active(false)
	var wav := rec.get_recording()
	if Game.option("out"):
		wav.save_to_wav(Game.option("out"))
	_measure(wav)
	print("most sounds at once: %d; times the engine's thread was late: %d" % [voices, s._motor.get_stream_playback().get_skips()])
	get_tree().quit()


func _process(_dt: float) -> void:
	var n := 0
	for p in car.find_children("*", "AudioStreamPlayer3D", true, false):
		n += 1 if p.playing else 0
	voices = maxi(voices, n)


func _for(s: float) -> void:
	await get_tree().create_timer(s).timeout
	print("   %d km/h, gear %d, %d rpm" % [car.speed * 3.6, car.engine.gear, car.engine.rpm])


func _mark(what: String) -> void:
	marks.append([what, (Time.get_ticks_msec() - t0) / 1000.0])


func _measure(wav: AudioStreamWAV) -> void:
	var d := wav.data
	var rate := wav.mix_rate
	var bytes := 4 if wav.stereo else 2
	for i in marks.size() - 1:
		var a := int(marks[i][1] * rate)
		var b := mini(int(marks[i + 1][1] * rate), d.size() / bytes)
		var sum := 0.0
		var top := 0
		for k in range(a, b, 3):
			var v := d.decode_s16(k * bytes)
			sum += float(v) * v
			top = maxi(top, absi(v))
		print("%-30s %5.1f s  %6.1f dB rms  %6.1f dB peak" % [marks[i][0], marks[i][1], linear_to_db(sqrt(sum / maxi((b - a) / 3, 1)) / 32768.0 + 1e-6),
				linear_to_db(top / 32768.0 + 1e-6)])
