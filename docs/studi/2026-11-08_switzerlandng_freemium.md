# switzerlandNG freemium: piano dettagliato

Stato: bozza del 2026-11-08, solo piano (niente codice, niente pubblicato). Base: il branch `switzerland-builder`
di wintrymichi/magliasinaNG (app 1.0.0, ultimo commit 4dc75e5).

## 0. In breve

- **Gratis**: l'app completa, con la stessa qualità di oggi, ma per aree fino a **3 × 3 km**. Deve fare bella figura,
  perché è lei a fare pubblicità.
- **Pro** (CHF 29 una volta, aggiornamenti per 12 mesi inclusi, poi CHF 15 all'anno per altri aggiornamenti):
  aree fino a 8,4 × 8,4 km (più avanti regioni a blocchi), export HQ, aggiornamenti automatici.
- **Pagamenti con Lemon Squeezy** come *merchant of record*: incassa lui e versa lui l'IVA svizzera, UE e del resto del
  mondo. Ha già le chiavi di licenza. Piano B: Paddle con Keygen.
- **Protezione ragionevole**: il controllo della licenza avviene quando parte una build, che ha comunque bisogno di
  internet. Il codice Pro si scarica solo dopo l'attivazione ed è compilato, e gli aggiornamenti passano dal server.
  Non esiste una protezione perfetta di un'app Python in localhost, quindi conviene puntare sugli aggiornamenti, che una
  copia piratata non riceve.
- **Prima di vendere servono tre cose scritte**: l'ok di Elia e di ginobaby, una risposta di BeamNG sull'uso
  commerciale e il controllo delle condizioni dei dati cantonali.
- **Tempi**: circa 10-14 settimane dalla decisione al lancio, in 6 fasi (sezione 9).

---

## 1. Cosa c'è oggi (punto di partenza)

- App web in localhost (`beamng/builder`): server Python su `127.0.0.1:8765` con un token anti-CSRF nella pagina,
  mappa Leaflet + swisstopo, coda di build, ripresa dallo step fallito, installazione nella cartella mods.
- Il launcher (`.bat` / `.command` / `.sh`) scarica micromamba e si crea l'ambiente conda-forge (circa 2 GB) al primo
  avvio. Non c'è un installer e non c'è firma.
- Una build esegue la pipeline completa del Malcantone (`beamng/pipeline`, 223 file): download, stage e 49 step di
  finitura, poi `recenter`, zip e mods. I dati vengono scaricati **sul PC dell'utente** dai servizi pubblici
  (swisstopo, geodienste.ch, BFS, ESA WorldCover, Geofabrik).
- Limiti attuali in `zone.py`: lato da 0,5 a 8,4 km (`MAX_SIDE`), almeno il 50 % in Svizzera. Tempi misurati: Montreux
  8,7 km² 31 min, Vitznau 17 km² 39 min, Sisikon 32,8 km² 38 min, la zona di Lugano 64 km² circa 5 h. Disco: 15-50 GB.
- Il branch è **pubblico** sotto CC BY-NC 4.0, e il README pubblico ha già il link per scaricarlo. Chi l'ha scaricato
  potrà sempre usarlo in modo non commerciale (sezione 6.6).
- Cose non ancora fatte e da fare prima di vendere: nessuna guida in gioco di un livello del builder, macOS non
  testato, un solo lago per livello, traffico IA ancora rotto (#83).

## 2. Funzioni gratis e a pagamento

Principio: la versione gratis non deve essere "rotta" ma **piccola**. Chi costruisce il proprio paese in 3 × 3 km e ci
guida, poi vuole la strada intera fino al passo.

| | **Free** | **Pro** | **Business** (dopo) |
|---|---|---|---|
| Area massima | 3 × 3 km (9 km², quanto Montreux) | 8,4 × 8,4 km (70 km²) | come Pro + regioni grandi |
| Regioni a blocchi (streaming, tecnica del Ticino) | no | sì, quando sarà pronta (fase 6) | sì |
| Qualità della pipeline (strade, muri, ponti, gallerie, edifici) | completa, come oggi | completa | completa |
| **Export HQ** | no | sì | sì |
| Aggiornamenti | a mano (avviso + link) | automatici per 12 mesi | automatici |
| Build in coda | 1 | illimitate | illimitate |
| PC attivabili | - | 3 | 5 |
| Supporto | Discord della community | Discord + email | email con priorità |
| Uso commerciale dei livelli (video sponsorizzati ok in tutti) | no | no | sì, entro i limiti di BeamNG e dei dati |

**Cosa vuol dire "export HQ"** (tutto già sviluppato o in sviluppo nei thread del Ticino, quindi si tratta di
spostarlo, non di inventarlo):
- vista lontana fino all'orizzonte, con case e boschi lontani (LOD fino alla distanza di vista);
- imposter degli alberi già pronti (niente quadrati bianchi) e shape `.cdae` già convertite (caricamento più veloce,
  PR #103);
- mappa IA già calcolata (PR #105) e, quando ci saranno, i semafori collegati all'IA;
- gare a tempo generate sulla strada principale (races.py), spawn con i nomi veri, mappa M;
- luci notturne calibrate e opzioni di risoluzione più alte (terreno, texture) per PC potenti.

**Cosa resta sempre gratis**: costruire, aprire e guidare. Le build già fatte non si "spengono" mai, nemmeno quando una
licenza scade.

**Cosa non fare**: niente filigrane in gioco, niente pubblicità nell'app, niente limiti di tempo sulle build. Nella
community di BeamNG sarebbero visti male.

## 3. Prezzi

Riferimenti: BeamNG.drive costa circa 25 €. Le mod a pagamento che girano su Patreon o Ko-fi costano 3-10 € al mese o
5-20 € una volta, e la community è giovane e attenta al prezzo.

| Offerta | Prezzo (IVA inclusa, mostrato in CHF/EUR/USD) | Note |
|---|---|---|
| **Pro, licenza perpetua** | **CHF 29** | 12 mesi di aggiornamenti inclusi; la versione che hai resta tua per sempre |
| Rinnovo aggiornamenti | CHF 15 / anno | facoltativo; senza rinnovo l'app funziona, ma senza versioni nuove |
| Prezzo "Founder" al lancio | CHF 19 | primi 500 o primo mese; crea urgenza e ricompensa chi arriva prima |
| Pro mensile (opzione) | CHF 3.90 / mese | solo se in beta molti chiedono un ingresso più basso; si può aggiungere dopo |
| **Business** | CHF 290 / anno | scuole guida, simulatori, studi: si collega all'opzione 3 (commesse) |
| Chiavi gratis | - | beta tester, Elia, ginobaby, YouTuber, chi segnala bug gravi |

Perché "perpetua + aggiornamenti" e non un abbonamento: chi gioca odia gli abbonamenti, ma il modello premia comunque
il lavoro continuo, perché ogni aggiornamento di BeamNG rompe qualcosa (la 0.40 ha spostato 73 file usati dal livello)
e chi vuole restare aggiornato rinnova.

**Stima onesta** (senza dati di mercato veri): il post della v2.8 ha avuto circa 55K visualizzazioni. Se l'1-2 % prova
la versione gratis (500-1.000 persone) e il 5-10 % passa a Pro, si arriva a 25-100 vendite al lancio. Nel primo anno,
50-300 vendite fanno **CHF 1.000-8.000 netti**. È un'entrata extra, non uno stipendio. Il margine alto sta nel
Business (opzione 3).

## 4. Licenze e attivazione

### 4.1 Il problema
Un'app Python in localhost è codice leggibile: un limite come `MAX_SIDE = 3000` si cambia in 10 secondi. Una
protezione "perfetta" non esiste, e provarci con DRM pesante fa solo arrabbiare i clienti onesti. L'obiettivo è che
**pagare sia più comodo che craccare**, e che una copia craccata invecchi in fretta.

### 4.2 Architettura proposta

```
 App (PC dell'utente)                   license.wintrymichi.ch            Lemon Squeezy
 ─────────────────────                  (Cloudflare Worker, ~0 CHF)       (licenze, pagamenti)
 1. inserisci chiave  ───────────────▶  activate(key, id PC)  ─────────▶  License API: activate
                       ◀───────────────  token firmato Ed25519 ◀─────────  ok, 1 di 3 PC
 2. avvio build > 3 km ──────────────▶  ticket(token, bbox, build_id)
                       ◀───────────────  ticket firmato (bbox + scadenza)
 3. aggiornamenti  ──────────────────▶  manifest firmato + URL temporanei (R2)
```

1. **Attivazione**: la chiave Lemon Squeezy (che arriva con l'email di acquisto) viene attivata dal worker per
   un'"istanza" (un hash della macchina, senza dati personali). Ci sono 3 PC per licenza e si può disattivarne uno
   dall'app. Il worker risponde con un **token firmato Ed25519** (livello, scadenza degli aggiornamenti, hash del PC,
   validità di 30 giorni). La chiave pubblica sta nell'app, la privata solo nel worker.
2. **Ticket di build**: una build oltre il limite gratis chiede al worker un ticket firmato per **quella** area e quella
   build. La build ha comunque bisogno di internet per scaricare i dati, quindi per l'utente non cambia niente. Il
   worker limita le build grandi (per esempio 30 al giorno per licenza): così una chiave condivisa su Discord si vede
   subito e si può revocare.
3. **Codice Pro separato**: gli step HQ e lo streaming a regioni non sono nel download gratis. Si scaricano dopo
   l'attivazione, compilati in moduli nativi (Nuitka o Cython, `.pyd`/`.so`), e controllano il ticket.
4. **Aggiornamenti dal server**: il manifest degli aggiornamenti è firmato e i file stanno dietro URL temporanei che
   rilascia solo il worker a chi ha un token valido. **Questa è la protezione vera**: una copia craccata resta ferma a
   una versione, e alla prossima versione di BeamNG o al prossimo cambio dei servizi swisstopo smette di funzionare
   bene.
5. **Offline**: il token vale 30 giorni senza rete. Le build già fatte funzionano per sempre, perché il livello nella
   cartella mods non contiene nessun controllo di licenza.

### 4.3 Sicurezza del localhost (già in parte fatta)
- Il server ascolta solo su `127.0.0.1` e l'API richiede il token della pagina: già così oggi. Va aggiunto un controllo
  dell'header `Host` (contro il DNS rebinding).
- Nessun segreto nel client: niente chiavi API di Lemon Squeezy nell'app, solo la chiave pubblica di verifica.
- Il token di licenza va in `settings.json` nella cartella dati, senza password e senza dati di pagamento.

### 4.4 Privacy (nLPD svizzera, GDPR)
Si raccolgono solo la chiave di licenza, l'hash del PC, la versione dell'app e l'IP nei log del worker (cancellati dopo
30 giorni). Niente telemetria, salvo i crash report solo se l'utente acconsente. Serve una privacy policy breve sul sito.

## 5. Pagamenti e IVA

### 5.1 Perché un *merchant of record* (MoR)
Se michi vendesse da solo con Stripe "normale", sarebbe lui il venditore verso ogni cliente. Per l'UE dovrebbe
registrarsi all'OSS per i non UE e versare l'IVA dal primo euro (17-27 % a seconda del paese), e lo stesso vale per il
Regno Unito, la Norvegia e altri paesi. Con un MoR il venditore legale è la piattaforma, che calcola, incassa e versa
l'IVA in tutto il mondo (anche l'8,1 % svizzero) e gestisce rimborsi, chargeback e diritto di recesso. michi riceve i
pagamenti come un solo cliente estero.

### 5.2 Confronto

| | **Lemon Squeezy** | **Paddle** | **Stripe** |
|---|---|---|---|
| MoR (IVA globale) | sì | sì | solo con "Managed Payments" (nuovo, da verificare per account svizzeri) |
| Commissione* | 5 % + 0,50 $ (+1,5 % carte estere, +1 % payout fuori USA) | 5 % + 0,50 $ (sotto 10 $ prezzo su misura) | 2,9 % + 0,30 $ + 3,5 % MoR (+1,5 % estere) |
| Chiavi di licenza integrate | **sì** (API activate/validate/deactivate, limite di PC) | no: serve Keygen.sh o simile | no |
| PayPal al checkout | sì | sì | limitato |
| Approvazione | veloce | revisione del sito e del prodotto, più lenta | veloce |
| Rischio | comprato da Stripe nel 2024, sviluppo più lento | stabile, pensato per il software | il più solido |

\* cifre di un articolo del 2026 (fonte in fondo): **controllare sulle pagine prezzi ufficiali** prima di scegliere.

**Scelta: Lemon Squeezy**, perché ha le licenze già incluse e risparmia il lavoro di costruire un sistema proprio. Il
worker della sezione 4 non dipende troppo dal fornitore: se Lemon Squeezy peggiora, si passa a Paddle con Keygen
cambiando solo il worker. Su CHF 29 restano circa CHF 25-26.

### 5.3 Cosa resta da fare a michi (fisco svizzero, da confermare con un fiduciario)
- **IVA svizzera**: l'iscrizione è obbligatoria solo sopra CHF 100.000 di cifra d'affari annua, e vendere a un MoR
  estero è un'esportazione di servizi. Sotto quella soglia non c'è nessuna IVA da versare.
- **Imposte sul reddito**: i pagamenti ricevuti sono reddito da attività indipendente (accessoria), da dichiarare in
  Ticino.
- **AVS**: con un'attività indipendente accessoria sotto circa CHF 2.300 all'anno i contributi sono su richiesta, sopra
  bisogna annunciarsi alla cassa di compensazione. Va verificato con la cassa.
- Conto: payout su conto bancario svizzero o PayPal (Lemon Squeezy permette entrambi, da verificare per la Svizzera).
  Le piattaforme chiedono un titolare **maggiorenne** con documento d'identità.

## 6. Aspetti legali

> Non è una consulenza legale. Prima del lancio conviene un'ora con un avvocato o un fiduciario (CHF 300-800) su
> EULA, contratti con i collaboratori e fisco.

### 6.1 swisstopo (open data della Confederazione)
- Dal 2021 i geodati di swisstopo sono gratuiti e usabili anche a scopo commerciale, **con l'indicazione della fonte**
  ("© swisstopo").
- L'app non ridistribuisce i dati: li scarica il PC dell'utente direttamente da swisstopo. michi vende uno strumento,
  non i dati. Va bene, ma i livelli costruiti devono riportare le fonti (`info.json`, schermata dei crediti) e l'app le
  deve mostrare.
- Niente loghi di swisstopo né frasi come "ufficiale" o "in collaborazione con swisstopo".

### 6.2 Misurazione ufficiale (geodienste.ch) e altri dati
- Le condizioni d'uso **cambiano da cantone a cantone**: alcuni hanno open data, altri chiedono una registrazione o
  limitano l'uso commerciale. L'app esclude già i 7 cantoni chiusi (JU, LU, NE, NW, OW, VD, VS). Per gli altri va letta
  una volta la pagina delle condizioni di ogni cantone, guardando in particolare se un'applicazione commerciale può
  scaricare in automatico per conto dell'utente. Il risultato va in una tabella nel repo privato.
- Nell'app serve una schermata da accettare al primo avvio: "I dati li scarichi tu dai servizi pubblici, alle loro
  condizioni".
- Gli altri dati: BFS RegBL (open), ESA WorldCover (CC BY 4.0: citare), Copernicus DEM (gratis anche commerciale, con
  citazione). Le foto **Mapillary** sono CC BY-SA: nessun dato derivato da quelle foto (per esempio i file delle
  verifiche del Malcantone) deve entrare nel prodotto a pagamento.

### 6.3 OpenStreetMap (ODbL)
- Un livello costruito è un "Produced Work": si può vendere o distribuire con l'attribuzione "© OpenStreetMap
  contributors", che va nell'app e in ogni livello.
- Il vincolo dell'ODbL scatta se si **distribuisce un database derivato** da OSM. Finché l'app scarica OSM da Geofabrik
  e lo elabora sul PC dell'utente, michi non distribuisce nessun database.
- Se un giorno la versione Pro scaricasse pacchetti già elaborati (per esempio una mappa IA del Ticino derivata da OSM),
  quei pacchetti dovrebbero restare sotto ODbL e disponibili. Da tenere a mente per l'export HQ.
- Gli estratti OSM fissati nel repo di oggi (`osm_area.json.gz` e simili) non vanno nel prodotto.

### 6.4 EULA di BeamNG (il punto più delicato)
Cosa dice l'EULA (letta oggi; le *modding guidelines* a cui rimanda non sono riuscito a leggerle):
- **§4.2**: è vietato sfruttare il Software a scopo commerciale senza un'approvazione di BeamNG "espressa e separata,
  per iscritto".
- **§11.4**: per i contenuti distribuiti o pubblicizzati su beamng.com non si devono imporre condizioni d'uso speciali o
  licenze a pagamento.
- **§4.2**: modificare i file di contenuto del gioco non è reverse engineering, quindi il modding in sé è permesso.

Cosa significa per noi:
- switzerlandNG è un programma esterno che non contiene e non modifica codice di BeamNG: è la strada più sicura (lo
  diceva già la risposta precedente). I livelli però usano asset del gioco (texture di Italy, felci di East Coast,
  `game_paths`): non si deve **mai** includere un file del gioco nell'app o nei livelli, solo riferimenti, come oggi.
- Resta il dubbio che vendere uno strumento fatto solo per creare contenuti per BeamNG possa contare come "sfruttamento
  commerciale". **Prima del lancio va scritta un'email a BeamNG** (contatto business/licensing) che spieghi il modello
  (app esterna, livelli gratis da guidare, nessun file del gioco, Pro per aree grandi), con la richiesta di un ok per
  iscritto. Senza risposta positiva, il lancio a pagamento non parte. In quel caso il piano B sono donazioni e Patreon
  con accesso anticipato (opzioni 1 e 4).
- Su beamng.com (forum, repository) si pubblicizza solo la versione gratis, per rispettare il §11.4.
- Per il livello Business (scuole guida, simulatori) il cliente avrà probabilmente bisogno di una licenza
  **BeamNG.tech** sua, perché la versione consumer non copre l'uso professionale. Va scritto chiaro nell'offerta.

### 6.5 Contributi di Elia (LoJaeggli09) e ginobaby (popularcat)
Cosa hanno fatto (dai crediti del README di main):
- **Elia**: le aggiunte della v2.8 (PR #34-#48), cioè lampioni, catenaria, pontili e barche, dettagli delle case,
  arredo stradale e workflow di release;
- **ginobaby**: la prima v3 (16.10.2026), cioè strade e muri curvi lisci e la rifinitura v3. È il **cuore** della
  pipeline di oggi.

Hanno contribuito sotto CC BY-NC, senza nessun accordo che permetta a michi di rilicenziare. Per usare il loro lavoro in
un prodotto a pagamento servono:
1. **(Consigliato) un accordo scritto** con ciascuno: una licenza non esclusiva, perpetua, mondiale, irrevocabile e
   sublicenziabile (oppure una cessione) dei loro contributi, con il diritto di usarli in software commerciale. Basta
   un PDF o un'email firmata in cui si elencano i PR e le date. In cambio, per esempio: Pro a vita, crediti nell'app ed
   eventualmente una piccola quota (per esempio il 5-10 % dei ricavi del primo anno, o una cifra fissa).
2. **In alternativa, riscrivere** le parti loro da zero. Per Elia è possibile, perché i suoi pezzi sono moduli separati
   (lampioni, catenaria, pontili). Per ginobaby è irrealistico, perché strade e muri sono stati riscritti e ampliati
   molte volte sopra il suo lavoro.

Come trovare le loro parti: i commit hanno tutti l'autore "Claude", quindi `git blame` non serve. Si parte dai PR
#34-#48 e dal push della v3 del 16.10, e si seguono i file toccati fino a oggi. L'accordo va chiuso **prima** di creare
il repo privato con quel codice.

### 6.6 Altre questioni di licenza
- **Copie pubbliche già uscite**: il branch `switzerland-builder` e la pipeline sono pubblici sotto CC BY-NC.
  Quella licenza non si può revocare: chiunque abbia una copia può continuare a usarla gratis, in modo non commerciale.
  Va bene così, perché il valore del prodotto sta nelle versioni nuove e negli aggiornamenti. Dopo la migrazione il
  branch pubblico si toglie oppure resta congelato con l'avviso "lo sviluppo continua in switzerlandNG".
- **Codice scritto dall'IA**: quasi tutto il codice è stato scritto da sessioni Claude. Le condizioni di Anthropic
  danno gli output all'utente, quindi l'uso commerciale va bene. Ma in molti paesi il codice generato dall'IA senza un
  contributo creativo umano sufficiente potrebbe **non** essere protetto dal diritto d'autore. Per questo la protezione
  si regge sul repo privato, sull'EULA (un contratto) e sul server degli aggiornamenti, più che sul copyright.
- **Licenze di terzi da elencare** (`THIRD_PARTY_NOTICES`): Leaflet (BSD-2), micromamba (BSD-3), GDAL/rasterio/
  shapely/numpy/scipy/scikit-image (MIT/BSD), OpenCV (Apache-2.0) e **osmium-tool (GPL-3.0)**. Quest'ultimo si può
  usare perché è un programma separato che l'app avvia, ma se finisce nell'installer bisogna indicarne la licenza e il
  link al sorgente.
- **Nome e icona**: la croce svizzera sui prodotti è regolata dalla legge sulla protezione degli stemmi (LPSt,
  SR 232.21). Per un servizio svizzero (michi è in Ticino) l'uso della croce è ammesso, lo stemma con lo scudo no:
  l'icona attuale va già bene. Prima del lancio conviene una ricerca del nome "switzerlandNG" su Swissreg. La
  registrazione del marchio (circa CHF 550 all'IPI) è facoltativa e si può fare in seguito. Il logo di BeamNG non va
  mai usato. Si scrive "for BeamNG.drive", mai "official".
- **Documenti da scrivere**: EULA dell'app (licenza d'uso, niente garanzia che ogni area si costruisca, responsabilità
  limitata), condizioni di vendita del MoR, privacy policy e rimborso entro 14 giorni senza domande (riduce i
  chargeback e la paura di comprare un programma da 5 ore di build).

## 7. Migrazione al repo privato e build firmate

### 7.1 Il nuovo repo `wintrymichi/switzerlandNG` (privato)
Lo crea michi su GitHub: le sessioni cloud non possono creare repo né release.

Contenuto (solo quello che serve, con la storia dei file tenuta come prova di cosa è di chi):

| Da magliasinaNG | Nel nuovo repo |
|---|---|
| `beamng/builder/app`, `web`, `launch`, `tests`, `tools` | `app/`, `web/`, `launch/`, `tests/` |
| `beamng/pipeline` (223 file) | `pipeline/` |
| i file di `beamng/dati` letti dalla pipeline di zona (game_paths, materiali, far_imposters...) | `pipeline/dati/` |
| il codice di zona/streaming di `beamng/ticino` che la build usa | `pipeline/zone/` |
| `builder_test.yml`, `builder_probe.yml` | `.github/workflows/` |

Si lasciano fuori le verifiche del Malcantone, le foto e i dati CC BY-SA, gli estratti OSM, il trailer e i report.

Passi:
1. Clonare magliasinaNG ed estrarre le cartelle con `git filter-repo --path ...` (mantiene la storia di quei soli
   file).
2. Nuovi `LICENSE` (proprietaria: "All rights reserved", uso secondo l'EULA), `THIRD_PARTY_NOTICES`, `CLAUDE.md`
   (riprendendo le lezioni della sezione builder) e un README interno.
3. Separare le cartelle `free/` e `pro/` (step HQ, streaming), così che la build gratis non contenga il codice Pro.
4. Nel repo pubblico: togliere il link di download dal README, poi togliere o congelare il branch, **dopo** che la
   versione nuova è scaricabile. main (Malcantone) resta com'è, pubblico e CC BY-NC.

### 7.2 CI in un repo privato
- In un repo privato GitHub dà **2.000 minuti al mese** gratis (piano Free) sui runner standard, che lì hanno 2 core
  (contro i 4 dei repo pubblici). Una build di prova di 40 minuti diventa 60-80, e i minuti Windows contano doppio.
  Bastano per i test veloci, non per le build di prova.
- Soluzione: un **runner self-hosted sul server di build** (gratis, con tanta RAM e disco) per le build di prova e per
  `builder_test`. Su GitHub restano solo test unitari e packaging. Il runner non deve tenere chiavi di firma.

### 7.3 Pacchetti e firme

| Sistema | Pacchetto | Firma | Costo |
|---|---|---|---|
| Windows 10/11 | installer Inno Setup (o MSIX) con il server compilato (Nuitka) e un ambiente pronto (conda-pack) al posto del download al primo avvio | certificato di firma del codice in cloud: **Azure Trusted Signing** (verificare se lo danno a privati in Svizzera) oppure **Certum** o SSL.com (privati ok) | ~USD 10/mese (Azure) o €100-250/anno |
| macOS | `.dmg` notarizzato | Apple Developer ID + notarizzazione | USD 99/anno (rimandabile: macOS non è ancora testato) |
| Linux | AppImage | firma minisign/GPG | 0 |

- SmartScreen di Windows mostra un avviso alle prime versioni anche se l'app è firmata: la reputazione si costruisce
  con i download, e oggi un certificato EV non la salta più. Nella pagina di download va spiegato.
- Gli **aggiornamenti** hanno un manifest firmato Ed25519 con una chiave tenuta offline (non in CI). L'app verifica la
  firma prima di installare. Ci sono due canali, stabile e beta, e un aggiornamento della pipeline è un pacchetto
  piccolo (Python), mentre l'ambiente si aggiorna raramente.
- L'installer gratis è lo stesso per tutti: il Pro si sblocca con la chiave (sezione 4).

## 8. Marketing (r/BeamNG e wintrymichi.ch)

### 8.1 Prima del lancio
- **Pagina sul sito** `wintrymichi.ch/switzerlandng` (cartella `web/`): video di 60-90 s ("scegli l'area sulla mappa →
  Build → guidi"), galleria di screenshot **in gioco** di cantoni diversi, confronto Free/Pro, FAQ (requisiti: RAM,
  disco 15-50 GB, ore di build), crediti dei dati, iscrizione alla lista d'attesa. Ricorda: il workflow `pages.yml` non
  funziona finché michi non imposta la sorgente di Pages su "GitHub Actions".
- **Strade famose come vetrina**: Tremola del Gottardo (il pavé), Furka, Grimsel, Klausen, Axenstrasse (già
  costruita), Lavaux sopra Montreux, il Malcantone. Il pubblico di BeamNG le conosce e le cerca.
- **Server Discord** per gli utenti: bug, richieste di zone, voti sulle funzioni, canale beta.

### 8.2 r/BeamNG
- Account: u/Worldly_Chemistry_81 (quello del post della v2.8 da circa 55K visualizzazioni, ha già credito).
- Prima vanno lette le regole del subreddit sull'autopromozione e sui contenuti a pagamento.
- **Il post di lancio parla della versione gratis**: "I made a free app that turns any part of Switzerland into a
  BeamNG map", con il video e il link alla pagina. Pro si cita solo nei commenti o nella pagina, mai nel titolo.
- Orario: in settimana verso le 15-17 UTC, quando Europa e America sono sveglie. michi deve rispondere ai commenti per
  le prime 2-3 ore.
- Poi un post ogni 2-3 settimane, mai identico: "Avete scelto voi: la Tremola", "Prima/dopo: la stessa strada in v1 e
  v1.2", "Guido le strade del mio paese".
- Su beamng.com (forum e Discord ufficiale) solo la versione gratis, per rispettare il §11.4 dell'EULA.

### 8.3 Altri canali
- YouTube e TikTok: shorts di 20-40 s sui passi svizzeri. Si mandano chiavi Pro gratis a 5-10 YouTuber di BeamNG
  (video su mappe e mod).
- Newsletter dalla lista d'attesa: Lemon Squeezy ha l'email marketing, oppure Buttondown gratis fino a 100 iscritti.
- Prezzo Founder (CHF 19) per il primo mese o i primi 500.

### 8.4 Cosa misurare
Download, attivazioni gratis → Pro (conversione), build riuscite/fallite per area e per PC, rimborsi e motivi, domande
ricorrenti su Discord (diventano FAQ).

## 9. Roadmap a fasi

| Fase | Durata | Cosa | Si passa alla fase dopo quando |
|---|---|---|---|
| **0. Decisioni e permessi** | 1-2 sett. | accordi scritti con Elia e ginobaby; email a BeamNG; tabella delle condizioni cantonali; ricerca del nome su Swissreg; prezzi decisi | entrambi i collaboratori hanno firmato e BeamNG non dice di no |
| **1. Repo privato** | 1-2 sett. | `switzerlandNG` privato con filter-repo, separazione free/pro, LICENSE/EULA/notices, runner sul server di build, CI verde | una build di prova parte dal repo nuovo |
| **2. Prodotto installabile** | 2-4 sett. | installer Windows firmato, AppImage, aggiornamenti firmati, **prova in gioco di almeno 5 livelli del builder** (non è ancora mai stata fatta), errori chiari per poca RAM o disco | un utente senza conoscenze installa, costruisce e guida senza aiuto |
| **3. Licenze e pagamenti** | 2-3 sett. | negozio Lemon Squeezy in test mode, worker su Cloudflare, attivazione nell'app, ticket di build, download dei moduli Pro, pagina prezzi, privacy policy | un acquisto di prova, l'attivazione, la disattivazione e un rimborso funzionano dall'inizio alla fine |
| **4. Beta chiusa** | 2-3 sett. | 20-50 tester con chiavi gratis (Discord, Elia, ginobaby, community), PC e aree diversi | almeno il 90 % delle build riesce e non restano bug bloccanti |
| **5. Lancio** | 1 sett. | pagina sul sito, video, post su r/BeamNG, prezzo Founder, chiavi agli YouTuber | - |
| **6. Dopo il lancio** | continuo | una versione al mese; Pro: regioni a blocchi (Ticino), semafori, traffico IA (#83), gare; offerta Business; macOS; interfaccia in it/de/fr | - |

Totale fino al lancio: **circa 10-14 settimane**, a seconda delle risposte della fase 0.

### Costi previsti (primo anno)

| Voce | Costo |
|---|---|
| Lemon Squeezy | ~5 % + 0,50 $ a vendita (più le carte estere) |
| Firma del codice Windows | CHF 100-250 |
| Apple Developer (se si fa macOS) | USD 99 |
| Cloudflare Worker + R2 | 0-5 CHF/mese |
| Avvocato/fiduciario (una volta) | CHF 300-800 |
| Marchio (facoltativo) | ~CHF 550 |

## 10. Rischi principali

1. **BeamNG non autorizza la vendita.** Piano B: l'app resta gratis, con donazioni o Patreon con accesso anticipato
   alle novità (opzioni 1 e 4), e il Business passa per BeamNG.tech.
2. **Un collaboratore non firma.** Si riscrivono le sue parti (fattibile per Elia, difficile per ginobaby) o si
   rimanda.
3. **Supporto pesante**: build di ore, PC con 16 GB che vanno in OOM, dischi pieni. Servono requisiti chiari, controlli
   prima della build (già in parte in `system.py`), FAQ e Discord.
4. **Servizi dei dati che cambiano** (URL, formati, cantoni che chiudono). È anche il motivo per cui la gente rinnova:
   il probe delle sorgenti (`builder_probe.yml`) va fatto girare ogni settimana.
5. **Pirateria**: si accetta, prezzo basso, aggiornamenti dal server, revoca delle chiavi condivise.

## 11. Decisioni per michi

1. Limite gratis: 3 × 3 km (proposta) o 2 × 2 km?
2. Prezzo: CHF 29 perpetua + CHF 15 all'anno (proposta), o un abbonamento mensile?
3. Va bene scrivere a Elia e ginobaby e proporre Pro a vita + crediti (+ eventuale quota)?
4. Va bene scrivere a BeamNG prima di tutto il resto?
5. Il branch pubblico `switzerland-builder`: toglierlo o congelarlo dopo la migrazione?

## Fonti consultate (2026-11-08)

- EULA di BeamNG: https://beamng.com/game/support/policies/eula/
- Discussione sulla monetizzazione delle mod (forum BeamNG, non è una regola ufficiale):
  https://www.beamng.com/goto/post?id=1780892
- Lemon Squeezy e alternative dopo l'acquisto da parte di Stripe, con le commissioni (articolo di un concorrente,
  cifre da verificare): https://www.creem.io/blog/lemonsqueezy-alternatives-after-stripe-acquisition
- Recensione di Lemon Squeezy 2026: https://dodopayments.com/blogs/lemonsqueezy-review
- Esempio di condizioni cantonali per la misurazione ufficiale (Svitto):
  https://www.sz.ch/public/upload/assets/8203/Nutzungsbestimmungen_von_Geodaten_der_Abteilung_amtliche_Vermessung_des_Kantons_Schwyz.pdf?fp=12
- Codice: branch `switzerland-builder` (`beamng/builder/app/zone.py`, `jobs.py`, `server.py`, `environment.yml`,
  README, LICENSE) e crediti nel README di main (commit ad60089, 6a6eecd).
