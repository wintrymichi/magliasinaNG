
Studio · 29 ottobre 2026 · branch claude/project-thread-usen1q

# Tutta la mod nel server, il gioco riceve solo il vicino

Domanda di michi: si può tenere tutto il Ticino nello script che fa da server e passarlo al gioco man mano? Risposta corta: sì per il 99,5 % dei dati, e conviene.

**Raccomandazione:** nel gioco resta solo il pacchetto base (270 MB: livello, materiali, texture, Lua). I 87 pacchetti zona (51,6 GB) restano nella cartella del server, anche su un altro disco. Il server mette nella cartella utente solo le tile intorno all'auto, già convertite nel formato binario del gioco (.cdae). Senza server tutto funziona come oggi, con gli zip in mods.

Perché

## Quello che costa oggi, misurato sul PC di michi

| Cosa                                        | Oggi (88 zip in mods)   | Con il server                              |
|---------------------------------------------|-------------------------|--------------------------------------------|
| Avvio del gioco, prima del menu             | 75–81 s a ogni avvio    | pochi s (1 zip)                            |
| File montati dal gioco                      | 596 326                 | 3 459                                      |
| Forme da convertire nel gioco (XML Collada) | 182 000 file, 195 GB    | 0, arrivano già .cdae                      |
| Cache del gioco su C:                       | 12 GB dopo 4 zone su 87 | nessuna, cache del server con tetto (8 GB) |

Fonte: beamng.log, beamng.1–3.log (l'ultimo “mountEntry” a 5 s, “reorganise 596326 files” a 80–86 s) e la cartella temp/levels/ticino.

Come funziona

## Due corsie

### Nel gioco (mods)

ticino_base_1.zip · 270 MB

- scena del livello, materiali, texture
- codice Lua dello streaming
- mette in scena oggetti, alberi, collisioni (questo resta sempre nel gioco)

### Nel server

ticino\_\<zona\>\_1.zip × 87 · 51,6 GB

- legge la posizione e la velocità dell'auto
- prepara le tile in arrivo: file, collisioni, terreno lontano, forme in .cdae
- prepara le finestre del terreno (l'helper di oggi)
- cancella le tile lontane oltre il tetto della cache

gioco ── req.json (posizione, ogni 250 ms) ──▶ server server ── temp/ticino/srv/… (file delle tile, .cdae) ──▶ gioco server ── ready.json (tile pronte) ──▶ gioco carica solo quelle, le altre arrivano a onda

Una tile non ancora pronta viene saltata e ripresa appena il server la finisce. Al salto (spawn, teletrasporto) il gioco aspetta, in pausa, le tile intorno all'auto.

Cosa non si può fare

## I limiti di BeamNG

- Il gioco carica forme e texture solo da file del suo file system: non accetta dati passati in memoria o via socket. Il server quindi scrive file, non “streamma byte”.
- Montare uno zip mentre si guida esiste (`FS:mount`), ma costa circa 1 s sul thread del gioco per zona: scatto visibile. Per questo il server scrive file sciolti.
- Livello, materiali e codice Lua devono esserci al caricamento: il pacchetto base resta in mods.
- Un .exe non può stare nel mod del repository BeamNG: il server si scarica a parte da GitHub, come già si fa con gli zip del Ticino.

Prove nel cloud

## Cosa ho verificato

| Prova                                                              | Risultato                                                                            |
|--------------------------------------------------------------------|--------------------------------------------------------------------------------------|
| Convertitore DAE → .cdae contro 7 forme compilate dal gioco sul PC | stessa geometria, normali, colori, materiali e livelli di dettaglio                  |
| Server, 225 tile (15 × 15 intorno all'auto), 4 core                | 80 s con conversione, 33 s senza                                                     |
| Simulatore, 100 s a 120 km/h, server acceso accanto                | scena finale identica agli zip: 5 175 oggetti, 1 155 tile lontane, stesse collisioni |
| Stesso giro con gli zip in mods e il nuovo codice                  | identico al codice di prima                                                          |
| Download dal rilascio (ripresa, controllo sha256)                  | funziona                                                                             |

Prossimi passi

## Per arrivare al prodotto

1.  Prova in gioco sul PC (30 min): solo il base in mods, server acceso; misurare avvio, scatti, aspetto delle forme .cdae.
2.  Convertire le forme in .cdae già nel build su GitHub: il server allora copia soltanto (avvio a freddo in pochi secondi).
3.  Unire i 307 000 file di collisione in un file per blocco: meno file da scrivere e da cercare.
4.  Un .exe unico (`ticino_server.exe`) con `download`, avvio e impostazioni in `ticino_server.json`; README di installazione.

Codice: `beamng/ticino/server/ticino_server.py`, `beamng/ticino/dae2cdae.py`, `mod/lua/ge/extensions/ticino/files.lua`. Passato al thread “Rendere il Ticino un prodotto finito”.
