class_name CreditsText
## What the credits page says. The sources are the ones of docs/sources_and_licences.md and godot/CREDITS.md.

const TEXT := """[font_size=24][b]Ticino Drive[/b][/font_size]
Dalla mappa MagliasinaNG di [b]wintrymichi[/b], con i contributi di LoJaeggli09 (Elia Jaeggli) e ginobaby.
La mappa è libera per uso non commerciale, con licenza CC BY-NC 4.0.
Nel gioco non c'è nessun file di BeamNG.drive.

[font_size=20][b]Dati della mappa[/b][/font_size]
© swisstopo: swissALTI3D, swissSURFACE3D, SWISSIMAGE, swissBUILDINGS3D 3.0, swissTLM3D, swissNAMES3D, Carta nazionale, elenco ufficiale degli indirizzi degli edifici
Misurazione ufficiale: Ufficio del catasto e dei riordini fondiari, Cantone Ticino (geodienste.ch)
Registro federale degli edifici e delle abitazioni (Ufficio federale di statistica)
© OpenStreetMap contributors, ODbL 1.0
Copernicus DEM GLO-30, © DLR e.V. / Airbus, fornito nell'ambito di COPERNICUS da UE ed ESA

[font_size=20][b]Texture[/b][/font_size]
ambientCG (Lennart Demes) e Poly Haven (Rob Tuytel, Rico Cilliers, Charlotte Baglioni, Dimitrios Savva, Dario Barresi, Amal Kumar), CC0 1.0

[font_size=20][b]Suoni[/b][/font_size]
Motori: simulati con firing-order di Meenic (github.com/Meenic/firing-order), licenza MIT
Caccia: registrazioni di un Saab J 35 Draken di Work With Sounds / Torsten Nilsson (workwithsounds.eu), CC BY 4.0, tagliate e rielaborate
Scoppi dello scarico: da una registrazione di ARMYTRIX OFFICIAL SECOND CHANNEL (YouTube, su Wikimedia Commons), CC BY 3.0, tagliata e rielaborata
Tutto il resto: Joseph Sardin, BigSoundBank.com
Radio: Kevin MacLeod (incompetech.com), CC BY 4.0; noaccordion, Pascal Regnaudin, DeNagua, Mark Bodino, CC BY 3.0; Lucas Gonze, CC0; Pracchia-78 e dischi dal 1911 al 1922, pubblico dominio
L'elenco completo, con i link, è più sotto.

[font_size=20][b]Caratteri[/b][/font_size]
Archivo, © 2020 The Archivo Project Authors, SIL Open Font License 1.1

[font_size=20][b]Motore[/b][/font_size]
Questo gioco usa Godot Engine, disponibile con la licenza seguente:

"""


## All of it, with the licences in full (they must come with the game).
static func full() -> String:
	var t := TEXT + _plain(Engine.get_license_text())
	t += "\n\n[font_size=20][b]Archivo: SIL Open Font License[/b][/font_size]\n"
	t += _plain(FileAccess.get_file_as_string("res://ui/fonts/OFL.txt"))
	t += "\n\n[font_size=20][b]Suoni: tutte le fonti[/b][/font_size]\n"
	t += _plain(FileAccess.get_file_as_string("res://audio/CREDITS.md"))
	t += "\n"
	t += _plain(FileAccess.get_file_as_string("res://ui/brand/INTRO_SOURCES.md"))
	t += "\n\n[font_size=20][b]Componenti usati da Godot Engine[/b][/font_size]\n"
	for c: Dictionary in Engine.get_copyright_info():
		for p: Dictionary in c.parts:
			t += _plain("%s: %s (%s)\n" % [c.name, ", ".join(PackedStringArray(p.copyright)), p.license])
	var l := Engine.get_license_info()
	for k: String in l:
		t += "\n[b]%s[/b]\n%s\n" % [k, _plain(l[k])]
	return t


static func _plain(s: String) -> String:
	return s.replace("[", "[lb]")
