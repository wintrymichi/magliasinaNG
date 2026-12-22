# Prova in gioco di tutte le case fatte a mano (2026-12-18)

- Overlay: `zz_mng_case_mano.zip` sulla release DRAFT `case-mano-test` (285.8 MB, md5 2070511e405c7be7487ac3dad298a714),
  fatto da case_mano_overlay.yml (run 50313127726): v3.1.2 + step v3.2 + i 22 step delle case, shape compilate (.cdae),
  solo i 428 file diversi dalla v3.2. Un solo `main/MissionGroup/props/items.level.json` con tutti i gruppi.
- Vale sopra la v3.2 e sopra la nightly v3.2 di oggi (la nightly cambia solo city.sites.json, AIRoads e
  PlayerDropPoints, che l'overlay non tocca). Va in `mods/` (nome zz_ = montato per ultimo), non insieme agli overlay
  dei singoli thread.
- `mngcase.lua` in `lua/ge/extensions/`, avvio: `Bin64\BeamNG.drive.x64.exe -level magliaso_pura/main.level.json
  -onLevelLoad_ext mngcase`. 27 posti: fino a 2 viste da nodi della strada IA (12-60 m, occhio a 1.6 m) + una dall'alto;
  prima un giro "warm" su tutte le viste (texture caricate), poi gli scatti in screenshots/mngcase/, report.txt con i
  TSStatic per step. Audio 0 e 30 fps durante la prova, rimessi alla fine.
- Alla fine: togliere overlay, mngcase.lua e screenshots/mngcase dal PC, ripristinare db.json, lasciare la nightly.
