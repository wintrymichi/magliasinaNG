# Come misurare le ottimizzazioni in gioco

Tre versioni da confrontare, sempre con le stesse impostazioni:

| Zip | Cosa contiene |
|---|---|
| **v3.1.2** (release attuale) | il riferimento |
| **magliaso_pura_opt_A.zip** | ottimizzazioni 1-6 + 8 (forme ancora in .dae) |
| **magliaso_pura_opt_B.zip** (+ `magliaso_pura_opt_B_skin.zip` se c'è) | A + forme precompilate .cdae (ottimizzazione 7) |

Download: pre-release **optimization-test** su GitHub (non è una release pubblica).

## Prima di ogni prova
1. Nel Mod Manager **una sola** mappa Magliaso attiva (disattiva v3.1.2 e le altre zip opt). Per B servono attive **entrambe** le sue zip se sono due.
2. Grafica: preset **Normale (medio)**, **1920x1080**, **vsync off**, limite fps off. Audio a 0.
3. Copia `mngbench.lua` in `%LOCALAPPDATA%\BeamNG\BeamNG.drive\current\lua\ge\extensions\` (una volta sola).
4. Chiudi il gioco del tutto (il gioco 0.40 svuota comunque la cache della mappa a ogni avvio: ogni caricamento è "a freddo").

## La misura
1. Avvia il gioco e carica Magliaso–Pura in Freeroam. **Cronometra il caricamento** (dal click su "Spawn" alla macchina visibile).
2. Apri la console (tasto `~`) e scrivi: `extensions.load("mngbench")` — la telecamera fa un giro di 9 punti, due volte (~4 minuti). Non toccare nulla.
3. Alla fine, **subito**, apri il Task Manager:
   - **Dettagli** → tra i processi `BeamNG.drive.x64.exe` quello con più memoria → colonna **"Memoria (working set privato)"** → annota;
   - **Prestazioni** → **GPU** → **"Memoria GPU dedicata"** → annota.
4. Il report è in `%LOCALAPPDATA%\BeamNG\BeamNG.drive\current\screenshots\mngbench\report_<ora>.txt` (fps medi, 1 % low, frame peggiore per punto, più gli screenshot di ogni punto).

## Cosa guardare anche a occhio (nessuna perdita visibile)
- Scarpate: guidando a bordo strada la macchina non deve "affondare" né rimbalzare sulle scarpate (collisione semplificata a 2 m lontano dalla strada).
- Bidoni, pallet, panchine, lampioni, pali in legno: devono esserci e si devono poter urtare (ora sono oggetti "Forest").
- Erba a bordo strada: uguale a prima (ora a gruppi di 4 ciuffi).
- Solo B: nessuna texture arancione "NO MATERIAL", nessun oggetto mancante; se qualcosa manca guarda `beamng.log` (stessa cartella `current`) e mandamelo.

Mandami per ogni zip: tempo di caricamento, RAM, VRAM e il file report_*.txt.
