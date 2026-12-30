@tool
extends VBoxContainer
## The panel "MagliasinaNG": opens a tile, tells what may be edited, and the three buttons Aggiorna, Invia modifiche, Controlla.
## Each one first says what it would do; only "Procedi" does it.

var plugin: EditorPlugin
var job := MngSync.new()
var tiles := OptionButton.new()
var types := OptionButton.new()
var said := RichTextLabel.new()
var about := RichTextLabel.new()
var go := Button.new()
var no := Button.new()
var shape := CheckButton.new()
var mode := OptionButton.new()
var radius := SpinBox.new()
var metres := SpinBox.new()
var fields := {}
var buttons: Array[Button] = []
var type_mesh := {}
var _next := Callable()
var _conflicts: Array = []
var _versions: HBoxContainer


func _ready() -> void:
	name = "MagliasinaNG"
	add_theme_constant_override("separation", 6)
	_title("Riquadro della mappa")
	var row := _row()
	tiles.size_flags_horizontal = SIZE_EXPAND_FILL
	row.add_child(tiles)
	_button(row, "Apri", open_tile, "Apre il riquadro come una scena: ogni albero e lampione si può spostare con gli attrezzi di Godot")

	_title("Mappa di BeamNG e di Godot")
	row = _row()
	_button(row, "Aggiorna", update_map, "Porta in Godot le novità della mappa di BeamNG")
	_button(row, "Invia modifiche", send, "Salva quello che hai cambiato qui e lo porta nei file per BeamNG")
	_button(row, "Controlla", check, "Confronta le due mappe. Non cambia niente")
	said.bbcode_enabled = false
	said.fit_content = true
	said.selection_enabled = true
	said.custom_minimum_size.y = 90
	said.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(said)
	row = _row()
	go.text = "Procedi"
	go.pressed.connect(func() -> void:
			var f := _next
			_ask(Callable())
			if f.is_valid():
				f.call())
	no.text = "Annulla"
	no.pressed.connect(func() -> void:
			_ask(Callable())
			say("Annullato, non è cambiato niente."))
	row.add_child(go)
	row.add_child(no)
	_versions = _row()
	_button(_versions, "Mostra le due versioni", show_versions, "Arancione: la tua modifica. Azzurro: com'è adesso nella mappa")
	_button(_versions, "Tieni la mia", resolve.bind("mine"), "La tua modifica vale anche sulla mappa nuova")
	_button(_versions, "Tieni la mappa", resolve.bind("map"), "La tua modifica va in shared/edits/archive, non si perde")
	_ask(Callable())

	_title("Cosa selezionata")
	about.fit_content = true
	about.custom_minimum_size.y = 50
	about.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(about)
	row = _row()
	_button(row, "Appoggia a terra", to_ground, "Mette le cose selezionate sul terreno")
	_button(row, "Lascia una nota", leave_note, "Un appunto per la pipeline, nel punto selezionato")

	_title("Aggiungi o sostituisci")
	types.size_flags_horizontal = SIZE_EXPAND_FILL
	types.clip_text = true
	add_child(types)
	row = _row()
	_button(row, "Aggiungi", add_thing, "Mette la cosa scelta al centro della vista")
	_button(row, "Sostituisci", replace_thing, "Le cose selezionate diventano quella scelta")
	_button(row, "Aggiungi casa…", add_house, "Una casa da un file .glb (Blender)")

	_title("Terreno")
	shape.text = "Modella con il mouse nella vista 3D"
	add_child(shape)
	row = _row()
	for m in ["Alza", "Abbassa", "Spiana", "Ammorbidisci"]:
		mode.add_item(m)
	row.add_child(mode)
	_spin(row, radius, 2, 80, 0.5, 10, "raggio m")
	_spin(row, metres, 0.05, 10, 0.05, 0.5, "altezza m")

	_title("Impostazioni")
	for f: Array in [["maps", "Cartelle della mappa (quelle con levels/ticino, separate da ;)"], ["package", "Cartella del pacchetto Godot"],
			["overlay", "Dove mettere i file per BeamNG"], ["assets", "Cartella dei materiali liberi"],
			["python", "Python"], ["author", "Il tuo nome nelle modifiche"]]:
		var l := Label.new()
		l.text = f[1]
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.add_theme_font_size_override("font_size", 12)
		add_child(l)
		var e := LineEdit.new()
		e.text = job.set_[f[0]]
		e.text_changed.connect(func(t: String) -> void:
				job.set_[f[0]] = t.strip_edges().replace("\\", "/")
				job.save_settings())
		e.focus_exited.connect(fill)
		fields[f[0]] = e
		add_child(e)
	fill()
	selected([])


func _title(t: String) -> void:
	add_child(HSeparator.new())
	var l := Label.new()
	l.text = t
	l.add_theme_font_size_override("font_size", 15)
	add_child(l)


func _row() -> HBoxContainer:
	var r := HBoxContainer.new()
	add_child(r)
	return r


func _button(row: Control, text: String, f: Callable, tip: String) -> void:
	var b := Button.new()
	b.text = text
	b.tooltip_text = tip
	b.size_flags_horizontal = SIZE_EXPAND_FILL
	b.pressed.connect(func() -> void:
			if not job.busy:
				f.call())
	row.add_child(b)
	buttons.append(b)


func _spin(row: Control, s: SpinBox, lo: float, hi: float, step: float, v: float, what: String) -> void:
	s.min_value = lo
	s.max_value = hi
	s.step = step
	s.value = v
	s.tooltip_text = what
	s.suffix = "m"
	row.add_child(s)


func say(t: String) -> void:
	said.text = t


func _ask(f: Callable) -> void:
	_next = f
	go.visible = f.is_valid()
	no.visible = f.is_valid()
	if _versions:
		_versions.visible = false


## The list of tiles and of things that can be added, from the package.
func fill() -> void:
	tiles.clear()
	types.clear()
	var man := MngTile.json(job.set_.package + "/manifest.json")
	var names := {}
	for s: Dictionary in man.get("spawns", []):
		names["%d_%d" % [s.tile[0], s.tile[1]]] = s.name
	for k: String in man.get("tiles", {}):
		tiles.add_item(k + ("  " + str(names[k]) if names.has(k) else ""))
		tiles.set_item_metadata(-1, k)
	type_mesh = MngTile.types(job.set_.package) if not man.is_empty() else {}
	var list := type_mesh.keys()
	list.sort()
	for t: String in list:
		types.add_item(t)
	say(job.missing() if job.missing() != "" else "Pronto. Apri un riquadro, oppure premi Aggiorna.")


# ---------------------------------------------------------------- tiles
func tile_root() -> Node3D:
	var r := EditorInterface.get_edited_scene_root()
	return r as Node3D if r is Node3D and r.has_meta("mng") else null


func scene_file(key: String) -> String:
	return "%s/edit/%s.scn" % [job.zone_dir(), key]


func open_tile() -> void:
	if tiles.selected < 0:
		say(job.missing())
		return
	var key: String = tiles.get_selected_metadata()
	var file := scene_file(key)
	# a tile with changes not sent yet is opened as it was left
	if ResourceLoader.exists(file):
		var old: Node3D = (ResourceLoader.load(file, "", ResourceLoader.CACHE_MODE_REPLACE) as PackedScene).instantiate()
		var n := MngTile.count(MngTile.draft(old))
		old.free()
		if n > 0:
			EditorInterface.open_scene_from_path(file)
			say("Riquadro %s, con le tue %d modifiche non ancora inviate." % [key, n])
			return
	if make_scene(key):
		EditorInterface.open_scene_from_path(file)
		EditorInterface.set_main_screen_editor("3D")
		say("Riquadro %s aperto. Quello che cambi resta qui finché non premi Invia modifiche." % key)
	else:
		say("Il riquadro %s non è nel pacchetto preparato: premi Aggiorna." % key)


func make_scene(key: String) -> bool:
	if not ResourceLoader.exists("%s/terrain/%s.res" % [job.zone_dir(), key]):
		return false
	var root := MngTile.build(job.set_.package, job.zone_dir(), key)
	if root == null:
		return false
	var ps := PackedScene.new()
	ps.pack(root)
	root.free()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(job.zone_dir() + "/edit"))
	return ResourceSaver.save(ps, scene_file(key), ResourceSaver.FLAG_COMPRESS) == OK


# ---------------------------------------------------------------- the three buttons
func _start(what: String) -> bool:
	_ask(Callable())
	var m := job.missing()
	if m != "":
		say(m)
		return false
	say(what)
	for b in buttons:
		b.disabled = true
	return true


func _done(text: String, next := Callable(), conflicts: Array = []) -> void:
	for b in buttons:
		b.disabled = false
	say(text)
	_ask(next)
	_conflicts = conflicts
	_versions.visible = not conflicts.is_empty()


func _tile_list(r: Dictionary) -> String:
	if r.get("tiles") == null:
		return "Il pacchetto è nuovo: guardo tutti i riquadri."
	if r.tiles.is_empty():
		return "In Godot non c'è niente da aggiornare."
	return "Riquadri da rifare in Godot: %d (%s)." % [r.tiles.size(), ", ".join(r.tiles.keys().slice(0, 12))]


func _conflict_text(r: Dictionary) -> String:
	var c: Array = r.get("conflicts", [])
	return "" if c.is_empty() else "\n\nIN CONFLITTO, da decidere:\n" + "\n".join(MngWords.conflicts(c))


func update_map() -> void:
	var d := _unsent()
	if d > 0:
		say("Nel riquadro aperto ci sono %d modifiche non ancora inviate. Premi prima Invia modifiche." % d)
		return
	if not _start("Guardo che cosa è cambiato nella mappa…"):
		return
	var r: Dictionary = await job.sync("to-godot", ["--dry-run"])
	if r.code == 2:
		_done(MngWords.error(r))
		return
	var todo: bool = r.get("tiles") == null or not r.tiles.is_empty()
	_done(_tile_list(r) + _conflict_text(r), _update_now if todo else Callable(), r.get("conflicts", []))


func _update_now() -> void:
	if not _start("Aggiorno la mappa di Godot…"):
		return
	var t0 := Time.get_ticks_msec()
	var r: Dictionary = await job.sync("to-godot")
	if r.code != 2:
		var p: Dictionary = await job.pack()
		if p.code != 0:
			r = {"code": 2, "error": "build_pack.gd: " + p.out.right(500)}
	if r.code == 2:
		_done(MngWords.error(r))
		return
	_reload()
	_done("Mappa di Godot aggiornata in %.0f secondi." % ((Time.get_ticks_msec() - t0) / 1000.0) + _conflict_text(r), Callable(), r.get("conflicts", []))


func _unsent() -> int:
	var root := tile_root()
	return MngTile.count(MngTile.draft(root)) if root else 0


func _write_draft() -> String:
	var p := ProjectSettings.globalize_path("user://mng_draft.json")
	var f := FileAccess.open(p, FileAccess.WRITE)
	f.store_string(JSON.stringify(MngTile.draft(tile_root()), "", true, true))
	f.close()
	return p


func send() -> void:
	if tile_root() == null:
		say("Apri prima un riquadro: le modifiche da inviare sono quelle fatte lì.")
		return
	if _unsent() == 0:
		say("In questo riquadro non è cambiato niente.")
		return
	if not _start("Guardo che cosa hai cambiato…"):
		return
	var r: Dictionary = await job.sync("from-godot", [_write_draft(), "--dry-run"])
	if r.code == 2:
		_done(MngWords.error(r))
		return
	var t := "Verrà inviato:\n" + "\n".join(MngWords.edits(r.edits, ["new"]))
	for n: Array in r.get("told", []):
		if n[0] == "fixed":
			t += "\nNon si può cambiare, torna com'era: " + MngTile.asset_name(n[1])
		else:
			t += "\nMateriale della casa: %s diventa %s" % Array(str(n[1]).split("="))
	for h in MngTile.houses(tile_root()):
		t += "\nAttenzione: " + h
	_done(t, _send_now if not r.edits.is_empty() else Callable())


func _send_now() -> void:
	if not _start("Invio le modifiche…"):
		return
	var root := tile_root()
	if root == null:
		_done("Il riquadro è stato chiuso: aprilo di nuovo.")
		return
	var r: Dictionary = await job.sync("from-godot", [_write_draft()])
	if r.code != 2:
		# from here on the edits are safe in shared/edits; the scene is made again with them
		_make_quiet(root)
		r = await job.sync("to-beamng")
	var files: Array = r.get("files", [])
	if r.code != 2:
		r = await job.sync("to-godot")
	if r.code != 2:
		var p: Dictionary = await job.pack()
		if p.code != 0:
			r = {"code": 2, "error": "build_pack.gd: " + p.out.right(500)}
	if r.code == 2:
		_done(MngWords.error(r) + "\nLe modifiche salvate in shared/edits restano.")
		return
	_reload()
	_done("Inviato. %d file pronti per BeamNG in %s; anche la mappa di Godot è aggiornata." % [files.size(), job.set_.overlay]
			+ _conflict_text(r), Callable(), r.get("conflicts", []))


## The changes of the scene count as sent.
func _make_quiet(root: Node3D) -> void:
	var m: Dictionary = root.get_meta("mng")
	DirAccess.remove_absolute(ProjectSettings.globalize_path(scene_file(m.tile)))
	root.set_meta("mng_sent", true)


## The open tile again, from the new package.
func _reload() -> void:
	var root := tile_root()
	if root == null:
		return
	var key: String = root.get_meta("mng").tile
	var dir := job.zone_dir()
	# what the other process wrote again must not come from this one's memory
	for d in ["mesh", "materials", "terrain"]:
		for f in DirAccess.get_files_at("%s/%s" % [dir, d]):
			var p := "%s/%s/%s" % [dir, d, f]
			if ResourceLoader.has_cached(p):
				ResourceLoader.load(p, "", ResourceLoader.CACHE_MODE_REPLACE)
	if make_scene(key):
		EditorInterface.reload_scene_from_path(scene_file(key))


func check() -> void:
	if not _start("Confronto le due mappe…"):
		return
	var r: Dictionary = await job.sync("check")
	if r.code == 2:
		_done(MngWords.error(r))
		return
	var c: Dictionary = r.get("compared", {})
	var t := "Confrontati %d riquadri, %d cose e %d altezze." % [c.get("tiles", 0), c.get("things", 0), c.get("heights", 0)]
	var bad: Array = r.get("different", [])
	t += "\nLe due mappe sono uguali." if bad.is_empty() else "\n%d differenze:\n%s" % [bad.size(), "\n".join(bad.slice(0, 15))]
	if c.get("not_exported", 0) > 0:
		t += "\n%d cose di BeamNG non ci sono in Godot, perché manca un modello libero." % c.not_exported
	var pend := MngWords.edits(r.edits, ["pending"])
	if not pend.is_empty():
		t += "\n\nModifiche salvate che la mappa pubblicata non ha ancora:\n" + "\n".join(pend)
	_done(t + _conflict_text(r), Callable(), r.get("conflicts", []))


# ---------------------------------------------------------------- conflicts
func show_versions() -> void:
	var root := tile_root()
	if root == null:
		say("Apri il riquadro del conflitto per vedere le due versioni.")
		return
	var t := MngVersions.show(root, _conflicts, type_mesh)
	var first := root.get_node(MngVersions.NODE).get_child(0) if root.get_node(MngVersions.NODE).get_child_count() > 0 else null
	if first:
		var sel := EditorInterface.get_selection()
		sel.clear()
		sel.add_node(first)
		t += "\nCon il mouse sulla vista 3D, F le inquadra."
	say(t)
	_versions.visible = true


func resolve(keep: String) -> void:
	var list := _conflicts
	if not _start("Segno la scelta…"):
		return
	for c: Dictionary in list:
		var r: Dictionary = await job.sync("resolve", [c.edit, "--keep", keep])
		if r.code == 2:
			_done(MngWords.error(r))
			return
	var root := tile_root()
	if root:
		MngVersions.clear(root)
	_done("Scelta fatta. Premi Procedi per portarla nelle due mappe.", _after_choice)


func _after_choice() -> void:
	if not _start("Porto la scelta nei file per BeamNG…"):
		return
	var r: Dictionary = await job.sync("to-beamng")
	if r.code == 2:
		_done(MngWords.error(r))
		return
	await _update_now()


# ---------------------------------------------------------------- tools
func picked() -> Array[Node3D]:
	var out: Array[Node3D] = []
	for n in EditorInterface.get_selection().get_selected_nodes():
		if n is Node3D:
			out.append(n)
	return out


func selected(nodes: Array) -> void:
	if nodes.is_empty():
		about.text = "Niente di selezionato."
		return
	var n: Node = nodes[0]
	if n.has_meta("mng_id"):
		var id: String = n.get_meta("mng_id")
		if n.get_meta("mng_can"):
			about.text = "%s: si può spostare, girare, scalare, togliere (Canc) e copiare (Ctrl+D)." % MngTile.asset_name(id, n.get_meta("mng_mesh"))
			if MngTile.asset_name(id) == "prop_italy_light_single":
				about.text += " La sua luce la segue."
		else:
			about.text = MngTile.why_not(id)
	elif n is MngGround:
		about.text = "Il terreno: si cambia con Modella con il mouse, qui sotto."
	elif n.has_meta("mng_model") and tile_root():
		about.text = "Casa nuova: si può spostare, girare e togliere. " + MngTile.house_stands(tile_root(), n)
	else:
		about.text = str(n.name)


func _center() -> Variant:
	var root := tile_root()
	if root == null:
		say("Apri prima un riquadro.")
		return null
	var cam := EditorInterface.get_editor_viewport_3d(0).get_camera_3d()
	var p: Variant = root.get_node("Terreno").hit(cam.global_position, -cam.global_basis.z)
	if p == null:
		say("Guarda il terreno del riquadro: la cosa nuova va al centro della vista.")
	return p


func _add_undo(n: Node3D, what: String) -> void:
	var u := plugin.get_undo_redo()
	var parent := n.get_parent()
	u.create_action(what)
	u.add_do_method(parent, "add_child", n)
	u.add_do_method(n, "set_owner", tile_root())
	u.add_do_reference(n)
	u.add_undo_method(parent, "remove_child", n)
	u.commit_action(false)
	EditorInterface.get_selection().clear()
	EditorInterface.get_selection().add_node(n)
	EditorInterface.mark_scene_as_unsaved()


func add_thing() -> void:
	var p: Variant = _center()
	if p != null and types.selected >= 0:
		var t := types.get_item_text(types.selected)
		_add_undo(MngTile.add_type(tile_root(), t, type_mesh[t], p), "Aggiungi " + t)


func add_house() -> void:
	var p: Variant = _center()
	if p == null:
		return
	var d := EditorFileDialog.new()
	d.access = EditorFileDialog.ACCESS_FILESYSTEM
	d.file_mode = EditorFileDialog.FILE_MODE_OPEN_FILE
	d.add_filter("*.glb", "Casa di Blender")
	d.file_selected.connect(func(f: String) -> void:
			var n := MngTile.add_house(tile_root(), f, p)
			if n:
				_add_undo(n, "Aggiungi casa")
			else:
				say("Non riesco a leggere " + f))
	d.visibility_changed.connect(func() -> void:
			if not d.visible:
				d.queue_free())
	add_child(d)
	d.popup_file_dialog()


func replace_thing() -> void:
	if types.selected < 0:
		return
	var t := types.get_item_text(types.selected)
	var u := plugin.get_undo_redo()
	u.create_action("Sostituisci con " + t)
	for n in picked():
		if n.get_meta("mng_can", false) and n.get_parent().name == "Alberi_e_arredo":
			u.add_do_method(n, "set_meta", "mng_asset", t)
			u.add_do_property(n, "mesh", MngTile._mesh(job.zone_dir(), type_mesh[t]))
			if n.has_meta("mng_asset"):
				u.add_undo_method(n, "set_meta", "mng_asset", n.get_meta("mng_asset"))
			else:
				u.add_undo_method(n, "remove_meta", "mng_asset")
			u.add_undo_property(n, "mesh", (n as MeshInstance3D).mesh)
	u.commit_action()


func to_ground() -> void:
	var root := tile_root()
	if root == null:
		return
	var u := plugin.get_undo_redo()
	u.create_action("Appoggia a terra")
	for n in picked():
		var h: float = root.get_node("Terreno").height_at(n.global_position.x, -n.global_position.z)
		if n.get_meta("mng_can", true) and n is not MngGround and not is_nan(h):
			u.add_do_property(n, "global_position", Vector3(n.global_position.x, h, n.global_position.z))
			u.add_undo_property(n, "global_position", n.global_position)
	u.commit_action()


func leave_note() -> void:
	var root := tile_root()
	if root == null:
		say("Apri prima un riquadro.")
		return
	var sel := picked()
	var id := ""
	var p: Variant = null
	if not sel.is_empty() and sel[0] != root and sel[0] is not MngGround:
		id = sel[0].get_meta("mng_id", "")
		var b: AABB = (sel[0] as MeshInstance3D).global_transform * (sel[0] as MeshInstance3D).get_aabb() if sel[0] is MeshInstance3D else AABB(sel[0].global_position, Vector3.ZERO)
		p = b.get_center()
	else:
		p = _center()
	if p == null:
		return
	var d := ConfirmationDialog.new()
	var e := LineEdit.new()
	e.custom_minimum_size.x = 420
	e.placeholder_text = "Che cosa va cambiato qui?"
	d.title = "Nota per la pipeline"
	d.add_child(e)
	d.confirmed.connect(func() -> void:
			if e.text.strip_edges() != "":
				_add_undo(MngTile.add_note(root, e.text.strip_edges(), p, id), "Nota")
			d.queue_free())
	d.canceled.connect(d.queue_free)
	add_child(d)
	d.popup_centered()
	e.grab_focus()
