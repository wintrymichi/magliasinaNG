# Prova overObjects (18/12, giro 2)

Override temporaneo in `mods/unpacked/ponteprova/levels/magliaso_pura/main/MissionGroup/AIRoads/items.level.json`:
copia del file della nightly 13:08Z con `"overObjects": true` aggiunto solo alle DecalRoad `tlm_39`, `tlm_238`, `tlm_1093`, `tlm_42`.
`ponteprova.lua` legge `getNodePosition` delle due road del ponte e i nodi del navgraph dopo `map.reset()`.

| | tlm_39 z nodi | tlm_238 z nodi | navgraph tlm_2382 |
|---|---|---|---|
| nightly così com'è | 293,6 293,6 293,8 296,6 300,3 | 300,4 296,6 294,1 293,8 293,6 | 296,6 (tlm_391 293,6) |
| setField overObjects a runtime | invariato | invariato | invariato |
| overObjects true nel file | 300,6 300,6 300,6 300,5 300,5 | 300,6 300,6 300,6 300,6 300,6 | **300,6** |

Impalcato misurato con un raggio verticale a (790,-1090): 300,36.
Override rimosso dopo la prova (copia in Documents/beamng_backup/traffico_v2_20261218/prova_overobjects).
