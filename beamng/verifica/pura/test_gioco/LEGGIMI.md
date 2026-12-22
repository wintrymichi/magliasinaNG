# Prova in gioco delle case di Pura (step pura_cantonale)

- `pura_overlay.zip`: i file da mettere sopra la variante B (.cdae). Sono compilati con compile_shapes da opt_A + pura_cantonale.
  I 6 shape tagliati sono identici byte per byte a quelli di opt_B e della v3.2 prima dello step, quindi l'overlay vale
  per tutte e due le basi.
- Va estratto in `mods/unpacked/<nome>/` (vince sugli zip), come gli overlay dei negozi e del ponte.
- `main/MissionGroup/props/items.level.json` è quello della v3.2 con in più la riga del SimGroup `pura_cantonale`.
  Se più overlay delle case vengono provati insieme, questo file va unito: tenere tutte le righe SimGroup.
- `mngpura.lua`: giro di telecamere alle stesse pose dei render (in lua/ge/extensions, avvio con `-onLevelLoad_ext mngpura`).
