extends Node
## The radio without the game: switching, songs, talk with and without recordings, subtitles, hours. About 40 s.
##   godot --headless --path godot/game res://tests/radio_test.tscn -- [--out=<wav>]      # --out: what one hears
##   xvfb-run godot --rendering-method gl_compatibility --path godot/game res://tests/radio_test.tscn -- --shots=<folder>   # pictures too

var bad := 0
var rec := AudioEffectRecord.new()
var shots := Game.option("shots")


func _ok(what: String, ok: bool) -> void:
	print(("ok   " if ok else "FAIL ") + what)
	bad += 0 if ok else 1


func _until(what: Callable, most := 8.0) -> bool:
	var t := Time.get_ticks_msec()
	while not what.call():
		if Time.get_ticks_msec() - t > most * 1000.0:
			return false
		await get_tree().process_frame
	return true


func _shot(n: String) -> void:
	if shots:
		await get_tree().create_timer(0.4).timeout
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [shots, n])


func _ready() -> void:
	Engine.max_fps = 60
	AudioServer.add_bus_effect(0, rec)
	rec.set_recording_active(true)
	# every file is there and opens, every song of a station is known
	for st: Dictionary in Radio.stations:
		for id: String in st.songs + [st.bed]:
			var s := Voices.open(Radio.DIR + "music/" + Radio.songs[id].file)
			if s == null or s.get_length() < 30.0:
				_ok("song " + id, false)
			for k: String in ["title", "artist", "licence", "source"]:
				if str(Radio.songs[id].get(k, "")) == "":
					_ok("%s says its %s" % [id, k], false)
	_ok("%d songs" % Radio.songs.size(), Radio.songs.size() > 0)
	var ids := {}
	for kind: String in Radio._pieces:
		for p: Dictionary in Radio._pieces[kind]:
			ids[p.key] = true
			for l: Array in p.lines:
				if l[0] not in Radio.speakers or Voices.plain(l[1]) == "" or "[" in Voices.plain(l[1]):
					_ok("line of " + p.key, false)
	for s: String in Radio._intro:
		_ok("introduced song %s exists" % s, s in Radio.songs)
	_ok("%d pieces" % ids.size(), ids.size() > 40)
	for i in Radio.stations.size():
		Radio.station = i
		for kind: String in ["ident", "ad", "news", "talk", "traffic"]:
			for h in 24:
				Sound.hour = h
				if Radio._piece(kind).is_empty():
					_ok("%s at %d o'clock on %s" % [kind, h, Radio.stations[i].name], false)
	Sound.hour = 14.0
	var long := "Una frase lunga, che non finisce mai, perché chi parla alla radio non guarda l'orologio e va avanti. Poi un'altra. E una terza, tanto per dire."
	var parts := Voices.in_pieces("[laughs] " + long, 60)
	_ok("long lines are cut, nothing lost", parts.size() > 2 and " ".join(parts) == long)

	Radio.station = 0
	await get_tree().create_timer(0.3).timeout
	_ok("silent until the game runs it", Radio.playing == "" and not Radio._layer.visible)
	Radio.run(true)
	_ok("a song plays", await _until(func() -> bool: return Radio.playing != "" and Radio._song.playing))
	_ok("from its middle", Radio._song.get_playback_position() > 1.0)
	await _shot("canzone")
	var was: String = Radio.playing
	Radio.next_song()
	_ok("the next song is another one", await _until(func() -> bool: return Radio.playing != "" and Radio.playing != was))
	_ok("from its beginning", Radio._song.get_playback_position() < 1.0)
	await get_tree().create_timer(1.0).timeout
	var at := Radio._song.get_playback_position()
	Radio.run(false)
	await get_tree().create_timer(1.0).timeout
	var held := Radio._song.get_playback_position()
	await get_tree().create_timer(0.5).timeout
	_ok("the menu holds it", absf(Radio._song.get_playback_position() - held) < 0.05 and held < at + 0.6)
	Radio.run(true)
	await get_tree().create_timer(0.5).timeout
	_ok("and it goes on", Radio._song.get_playback_position() > held)
	var full := Radio._song.volume_db
	Radio.duck(true)
	await get_tree().create_timer(0.5).timeout
	_ok("quieter while somebody speaks", Radio._song.volume_db < full - 10.0)
	Radio.duck(false)
	Radio._song.seek(Radio._song.stream.get_length() - 0.3)
	_ok("then somebody talks", await _until(func() -> bool: return Radio._sub.visible))
	_ok("with music under it", Radio._bed.playing and Radio.playing == "")
	await _shot("sottotitolo")
	print("     ", Radio._who.text, ": ", Radio._said.text)
	var said := Radio._next
	_ok("and the next song comes", await _until(func() -> bool: return Radio.playing != "", 60.0) and Radio.playing == said)

	# a recording in the folder of the voices
	var id := "radio_%s_1" % Radio._pieces.ident[0].key
	DirAccess.make_dir_recursive_absolute("user://voci")
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = 22050
	var b := PackedByteArray()
	b.resize(22050 * 4)
	w.data = b
	var file := "user://voci/%s take 2.wav" % id
	w.save_to_wav(file)
	Voices.look()
	_ok("a recording is found", Voices.has(id))
	Radio._silence()
	Radio._next = was
	Radio._queue = [[id, "delio", "Una riga con la sua registrazione."]]
	Radio._talking = true
	_ok("and played", await _until(func() -> bool: return Radio._voice.playing))
	_ok("for as long as it is", absf(Radio._long - 2.25) < 0.05)
	_ok("and the song follows", await _until(func() -> bool: return Radio.playing == was, 12.0))
	DirAccess.remove_absolute(ProjectSettings.globalize_path(file))
	Voices.look()
	var seen := 0
	for i in Radio.stations.size():
		Radio.turn()
		seen += 1 if Radio.station == Radio.OFF else 0
	_ok("the button ends at off", seen == 1 and not Radio._song.playing)
	await _shot("spenta")
	Radio.turn()
	if Game.option("out"):
		rec.get_recording().save_to_wav(Game.option("out"))
	print("FAILED %d" % bad if bad else "all good")
	get_tree().quit(1 if bad else 0)
