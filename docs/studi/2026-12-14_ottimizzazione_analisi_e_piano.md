# MagliasinaNG v3.1.2: dove sta il peso, e piano di ottimizzazione

Analisi del 14.12.2026 sullo zip rilasciato `magliaso_pura_v3.1.2.zip` (2.11 GB, 11.7 GB scompattato) e sul codice
del tag v3.1.2 (e5df656, branch claude/project-thread-xg1fkv). Nessuna modifica fatta.

## 1. Numeri attuali (contati nello zip)

| Voce | v3.1.2 | Di cui / note |
|---|---|---|
| Triangoli di COLLISIONE (shape del pipeline) | **40.7 M** | scarpate (skin) 21.0 M (52 %), strade 11.6, edifici 3.0, muri 2.9, rilievo facciate 0.84, ferrovia 0.56, marciapiedi 0.44, extras 0.22; in più 15'000 oggetti Italy con "Visible Mesh Final" |
| Forest items | **2.74 M** | erba bordo strada (verge_grass v3.1.2) **1.91 M**, alberi lontani (impostor) 0.60 M, alberi veri ~0.15 M, cespugli scarpate 80 k, guard rail 5 k |
| TSStatic | **21'016** | street_life 12'597 (oggetti Italy uno per uno), lampioni 2'106, skin 1'337, vigneti 759, pali 616, segnaletica 600, rilievo facciate 442, strade 434, edifici 367, muri 353 |
| File DAE (XML) | **5'503 file, 10.85 GB** | skin 5.4 GB, strade 2.6, edifici 1.7, muri 0.6; il gioco 0.40 li riconverte a ogni avvio (svuota temp/levels) |
| Triangoli disegnati (dettaglio massimo) | 59.3 M | skin 25.9, strade 11.6, usura asfalto 4.7, rilievo facciate 3.6 (senza LOD), muri 2.9, edifici 3.0, vigneti 2.5 |
| Parti per materiale (~draw call se tutto visibile) | 24'609 | + 15'000 oggetti street_life (instancing già attivo) |
| Materiali | 750 | 171 cartelli direzione, 336 props; edifici già in atlante (14) |
| GroundCover | 27 oggetti, ~1.05 M elementi max nei prati | grass_close 320k (r 50 m), grass_far 200k e grass_tall_mid 170k (r 120 m), grass_tall_close 150k, fiori 210k. Beamtal: 9-31k per GroundCover |
| Texture | 539 PNG = 250 Mpx (130 MB), 24 DDS | atlante finestre 5 x 4096x2048; 1 sola non potenza di due. Peso piccolo (~0.3 GB VRAM compresse) |
| Terreno | 8192 x 8192 a 1.5 m (151 km2 per 58.6 km2 di mappa), .ter 201 MB | base 1024 px, detail 1024 px, detail distance 160 m |
| Luci | 2'106 SpotLight | spente di giorno, senza ombre: peso solo di notte |
| Altro | 3'451 DecalRoad IA (invisibili), 174 SFXEmitter, shadowDistance 800, visibleDistance 12 km | nessun TSStatic "dynamic" (il problema del Ticino qui non c'è) |

Misure in gioco già note: v3.1.1 load 152 s (di cui 82.5 s fisica = collisione, 44.7 s oggetti), RAM picco 20 GB;
nightly v3.1.2 con lod: load a freddo 581 s, RAM 18.1 GB, VRAM 8.3 GB; l'erba di bordo strada v3 costava +1.5-3 GB di working set.

## 2. Colpevoli in ordine di impatto (stimato)

1. Collisione: 40.7 M triangoli, metà sono scarpate. Pesa su RAM (copia fisica) e caricamento. Lo step `lod` (celle da 1 m)
   le ha ridotte solo del 19 % (25.9 -> 21.0 M): le celle sono più piccole dei quadrati del terreno.
2. 10.85 GB di DAE convertiti a ogni avvio: caricamento lungo e picco di RAM durante la conversione.
3. 2.74 M forest items, di cui 1.91 M ciuffi d'erba di bordo strada (+1.5-3 GB misurati).
4. GroundCover dei prati troppo denso/lontano: costo GPU, il più sensibile su una scheda media.
5. 21'000 TSStatic, 15'000 dei quali piccoli oggetti uno per uno: costo CPU per frame (anche nelle passate d'ombra).
6. Shape senza LOD (rilievo facciate, usura asfalto): GPU a media distanza.
7. Texture: peso piccolo. 8. Terreno: peso piccolo, cambiarlo è rischioso.

## 3. Piano (ordine guadagno/sforzo)

| # | Ottimizzazione | Dove (script) | Guadagno stimato | Sforzo | Rischio visivo |
|---|---|---|---|---|---|
| 0 | Script di benchmark + misura di partenza a Medio | nuovo strumento di test (non nella mod) | serve per misurare tutto il resto | piccolo | nessuno |
| 1 | Collisione scarpate a celle di 3 m oltre 6 m da strade/piazzali (esatta vicino) | lod.py | -8..10 M tri collisione (~-22 %), RAM e load | piccolo | nessuno (solo fisica fuori strada) |
| 2 | Niente collisione per decorazioni irraggiungibili (rilievo facciate, extras, dettagli, fotovoltaico, insegne) | lod.py / bng.tsstatic | -1.1 M tri | piccolo | nessuno |
| 3 | Erba bordo strada a ciuffi raggruppati (stesso aspetto, 1 item = 4-5 ciuffi) | season.py / verge_grass | 1.91 M -> ~0.4 M items, RAM -1..2 GB | medio | basso |
| 4 | GroundCover più leggero: raggio 120 -> 80 m, elementi in proporzione, grass_close dimezzato | groundcover.py | GPU nei prati (fps su Medio) | piccolo | medio: da guardare in gioco |
| 5 | Oggetti di strada nel Forest (street_life, panchine, pali, corpi lampioni; luci restano) | street_life.py, lamps.py, poles.py, props_osm.py | -15'000 TSStatic, CPU/draw call | medio | nessuno |
| 6 | LOD lontano per rilievo facciate e usura asfalto, cull più corto per extras | lod.py | GPU a media distanza | piccolo-medio | basso |
| 7 | Shape precompilate .cdae (porto ticino/dae2cdae.py + livelli di collisione) | nuovo step finale | caricamento molto più corto, meno picco RAM | medio-alto | nessuno, ma lo zip supera 2 GB: due zip |
| 8 | Texture DDS già compresse con mipmap | nuovo step finale | caricamento -qualche s, VRAM poca | medio | nessuno |
| 9 | Collisione edifici low-poly (prismi dalle piante) | buildings_mesh.py | -2.5 M tri | alto | nessuno, ma cambia gli urti |

Non consigliati: risoluzione del terreno (griglia uniforme, rischio alto, guadagno piccolo), atlas di materiali (edifici
già in atlante), unire edifici (già in tile da 384 m), instancing (già attivo su tutti i TSStatic).

Lavoro: branch `optimization` dal tag v3.1.2 (e5df656), non da main (main non ha lod/season/verge_grass/facade_relief:
89 commit). Un commit per riga; dopo ogni commit uno zip di test (nightly_patch sullo zip v3.1.2) da misurare.
