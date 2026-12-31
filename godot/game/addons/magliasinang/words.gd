@tool
class_name MngWords
## The reports of sync.py in the panel's Italian.


static func short(asset: String) -> String:
	if asset.begins_with("model:"):
		return asset.trim_prefix("model:").get_basename().rsplit("-", true, 1)[0]
	return asset.get_file().get_basename() if "/" in asset else asset


static func edit(e: Dictionary) -> String:
	var at := "%d_%d" % [e.tile[0], e.tile[1]]
	match e.type:
		"terrain":
			var m: Array = e.get("metres", [0, 0])
			return "terreno, %d punti, da %+.2f a %+.2f m  (%s)" % [e.samples, m[0], m[1], at]
		"note":
			return "nota: %s  (%s)" % [e.text, at]
		"data":
			return "dato  (%s)" % at
	var n := short(e.asset)
	var s := ""
	match e.op:
		"add":
			s = "aggiunto " + n
		"delete":
			s = "tolto " + n
		"replace":
			s = "%s sostituito con %s" % [short(e.old), n]
		_:
			var d := Vector3(e.move[0], e.move[1], e.move[2])
			s = "%s spostato di %.2f m" % [n, d.length()] if d.length() > 0.002 else n + " girato o scalato"
	return s + (", con la sua luce" if e.get("light", false) else "") + "  (%s)" % at


static func edits(list: Array, status: Array) -> PackedStringArray:
	var out := PackedStringArray()
	for e: Dictionary in list:
		if e.status in status:
			out.append("• " + edit(e))
	return out


static func reason(c: Dictionary) -> String:
	var r: String = c.reason
	if "ground meanwhile" in r:
		return "nel frattempo la mappa ha cambiato lo stesso terreno"
	if "meanwhile" in r:
		return "nel frattempo la mappa ha cambiato la stessa cosa"
	if "two edits" in r:
		return "due modifiche partono da versioni diverse"
	if "already" in r:
		return "nella mappa c'è già una cosa uguale in quel posto"
	return "nella mappa non è più al suo posto (mostro la più vicina uguale)" if c.get("map") is Dictionary else "nella mappa non c'è più"


static func conflicts(list: Array) -> PackedStringArray:
	var out := PackedStringArray()
	for c: Dictionary in list:
		out.append("• %s: %s. Nessuna delle due versioni è andata persa." % [
				short(c.before.asset) if c.before is Dictionary else str(c.target).replace("terrain.height", "terreno"), reason(c)])
	return out


static func error(r: Dictionary) -> String:
	var e := str(r.get("error", ""))
	if "update the Godot map first" in e:
		return "La mappa è cambiata da quando hai aperto questo riquadro. Premi prima Aggiorna.\n" + e
	return "Non ha funzionato: " + (e if e != "" else str(r.get("log", "")).right(600))
