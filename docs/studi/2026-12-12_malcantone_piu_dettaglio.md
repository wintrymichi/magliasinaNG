# Malcantone: piano per molto più dettaglio

*Studio del 2026-12-12, copiato dal documento di progetto.*
## Dove la mappa resta indietro rispetto al riferimento

Il salto più grande non è nelle case ma nel terreno vicino alla strada e nella luce: nel riferimento l'erba alta e i fiori arrivano fino al guard rail, da noi a 1-3 m dalla strada c'è terreno nudo. Confronto fatto sugli screenshot in gioco della v3.1.1 (Magliaso, Pura, Alto Malcantone).

| Elemento | Riferimento | Malcantone v3.1.1 | Perché da noi è così |
| --- | --- | --- | --- |
| Erba e fiori | Erba alta 0,5-1 m, fiori di 5-6 colori, fitta fino al bordo strada | Erba corta 15-40 cm, pochi fiori, nessuna erba nella fascia accanto all'asfalto | I layer "Verge" lungo le strade non hanno GroundCover (dalla v2.4); i fiori sono la metà di Italy (prato d'autunno) |
| Bordo strada | Banchina di ghiaia, erba che ci cresce sopra | Asfalto che finisce netto su terreno o skin | Nessuna striscia di banchina tra asfalto e terreno |
| Muri in pietra | Pietra scura, irregolare, sporca alla base | Pietra quasi bianca, stessa trama ripetuta, nessuna sporcizia | Una sola texture chiara per tutti i muri, nessun colore per vertice |
| Case | Legno con trama, finestre con cornici in rilievo, balconi | Facciate piatte con finestre dipinte nella texture | Le aperture sono texture, non geometria |
| Luce e cielo | Sole estivo, ombre nette, colori saturi | Cielo coperto d'ottobre (scelto per combaciare con le foto stradali) | `stage_sky`: nuvole coverage 1.1, ora 0.07 |
| Montagne lontane | Roccia con rilievo, erba e roccia mescolate | Pendii lisci e sfocati | Terreno lontano senza dettaglio di roccia |
| Alberi | Abeti e latifoglie, ben fatti | Buoni già oggi | Nessun intervento grosso |

## Cosa fa Beamtal per girare bene

Beamtal (SkyFall, v0.14, 218 km²) spende la memoria e la GPU nel terreno, nelle texture e nell'erba vicina, non in mesh enormi: è 2,3 GB scompattato contro i nostri 5,5 GB per 59 km². Letto dalla cartella `Downloads\beamtal-v014` sul PC di michi il 12.12.

| Tecnica | Beamtal | Malcantone v3.1.2 | Cosa ne prendiamo |
| --- | --- | --- | --- |
| Terreno | Un TerrainBlock 16384² a 0,9 m (769 MB), si guida sul terreno | 8192² a 1,5 m, e sopra una "pelle" di mesh per le scarpate: 25 M triangoli, 3,9 GB di DAE, collisione sulla mesh visibile | Terreno più fine (0,75-1 m): la pelle serve solo dove il taglio è quasi verticale. È la voce che libera più prestazioni |
| Strade | 6.037 DecalRoad dipinte sul terreno, nessuna mesh | 2,0 GB di mesh di strada con collisione | Le strade restano mesh (bordi, cordoli, ponti), ma con collisione semplificata e LOD |
| Edifici | 1.835 TSStatic, modelli fatti a mano e riusati in gruppi, 3 LOD (a250, a80, a5) e una mesh di collisione semplice separata | 871 DAE a un solo LOD, collisione sulla mesh visibile | LOD lontani e mesh di collisione a scatola per case e muri |
| Oggetti | 4.076 TSStatic, quasi tutti senza collisione; 337.000 oggetti Forest (alberi e 25.000 rocce) | 20.700 TSStatic (12.600 di street\_life uno per uno) | street\_life e paletti come Forest item, collisione solo dove serve |
| Erba | 16 GroundCover, raggio 34-58 m, 9-31k elementi ciascuno, 8 tipi ognuno; distanza regolabile dal giocatore (preset 0,5x-2,5x) | 4 GroundCover d'erba con raggio fino a 120 m e 150-200k elementi | Più varietà vicino, raggio più corto; un'impostazione "distanza erba" nel gioco come la loro |
| Texture del terreno | Base 4096 px, dettaglio fino a 240 m, macro fino a 990 m, height blending forte tra i materiali | Base 1024 px, dettaglio fino a 160 m, nessun height blending | Base 4096, distanze e height blending come loro: zero mesh, molto meno "impastato" |
| Pendii ripidi | Materiali di terreno `steep_rock` e `steep_dirt` con macro di roccia | Mesh della pelle con texture proprie (le "macchie" che hai visto) | Materiali di terreno ripidi al posto della pelle dove il terreno fine basta |
| Rocce | 25.000 sassi e massi Forest con licheni e scisto | Pochi sassi nel bosco | Sassi e massi lungo le scarpate e nei prati alti |
| Lontano | Mesh di sfondo per le montagne (142 MB) | Sfondo (92 MB) | Già simile |

In breve: il loro dettaglio vicino costa poco perché il lontano è leggero (LOD, niente collisione inutile, erba a raggio corto). Noi oggi paghiamo la collisione e il disegno di 46 M triangoli anche dove non servono.

## Interventi in ordine di priorità

Prima le cose che cambiano di più quello che si vede dal posto di guida a costo quasi zero (erba, luce, texture del terreno), poi il recupero di prestazioni alla Beamtal, che paga il dettaglio di muri e case. Obiettivo prestazioni: restare sopra 60 fps a 2560x1440 Ultra su il PC principale (v3.1.1: 61-89 fps, caricamento 152 s).

| # | Intervento | Cosa cambia | Effetto su prestazioni | Come si prova |
| --- | --- | --- | --- | --- |
| 1 | Prati estivi | Erba alta 0,6-1 m a ciuffi (seeded grass di ECA), ranuncoli, margherite e fiori viola, fiori Italy a densità piena, erba anche nella fascia accanto alla strada dove non c'è asfalto sopra | Raggio 35-60 m come Beamtal, meno elementi lontani: costo GPU simile a oggi | In gioco, dal vivo, senza build (script pronto) |
| 2 | Luce estiva | Giorno d'estate, meno nuvole, meno foschia; ottobre resta come preset | Zero | In gioco, dal vivo |
| 3 | Texture del terreno come Beamtal | Base 4096 px, dettaglio fino a 240 m, height blending, macro più forti; materiali ripidi di roccia e terra | Più VRAM (circa +200 MB), nessun triangolo | In gioco, file json + texture sostituiti |
| 4 | Prestazioni da recuperare | LOD (vicino/medio/lontano) e mesh di collisione semplici per case, muri e strade; street\_life e paletti come Forest item; impostazione "distanza erba" | Più FPS e caricamento più corto: è il budget per il resto | Passo di finitura sullo zip, poi misura in gioco |
| 5 | Terreno a 0,75-1 m | Il terreno segue da solo tagli e scarpate; la pelle resta solo sui tagli quasi verticali | Meno 50-80 % della pelle (oggi 57 % della collisione), +600 MB di .ter | Build completa sul PC Linux |
| 6 | Muri in pietra veri | Pietra più scura e varia per zona, sporco e muschio alla base, erba al piede | Quasi zero | Render nel cloud |
| 7 | Case con rilievo | Cornici, davanzali, persiane, gronde, balconi; il dettaglio solo nel LOD vicino | Pagato dai LOD del punto 4 | Render nel cloud, poi nightly |
| 8 | Sassi, massi, props | Sassi e massi Forest sulle scarpate e nei prati alti, staccionate, legnaie, fontane | Forest item, poco | Render nel cloud |

I punti 1 e 2 si provano sul PC cambiando gli oggetti del livello mentre il gioco gira, senza build; il 3 sostituendo solo i materiali del terreno. Il 4 è un passo di finitura sullo zip v3.1.2; il 5 richiede una build completa.

## Come si prova prima delle build

Ogni intervento si vede prima/dopo nello stesso punto e con la stessa luce, e passa alla build solo dopo il tuo ok.

1. Prova dal vivo sul PC (punti 1 e 2): un'estensione Lua nella cartella utente sostituisce i GroundCover e il cielo del livello v3.1.2 già installato, scatta screenshot prima/dopo in 6 punti fissi (Magliaso, tornanti Magliaso-Pura, Pura, Alto Malcantone, bosco, ponte di Ponte Tresa) e misura gli FPS con e senza. Audio a 0, vibrazione off, 30 fps tranne nella misura FPS, screenshot solo a texture caricate; alla fine tutto rimesso com'era.
2. Render nel cloud (punti 3-7): il passo nuovo gira su una copia `cp -al` dello zip v3.1.2 e render3d mostra prima/dopo dalla pose del guidatore.
3. Patch della nightly: i passi approvati diventano passi di finitura, applicati allo zip con `nightly_patch.yml`; tu lo provi in gioco.
4. Build completa (nightly v3.2) solo quando tutti i punti sono dentro, sul PC Linux o con `nightly_build.yml`.

## Decisioni aperte

- [ ] Stagione: la mappa resta in ottobre (com'è oggi, combacia con le foto) o diventa estate, con prati verdi e fioriti come nel riferimento? Deciso da michi il 12.12: estate di default, ottobre come preset.
- [ ] Posso usare adesso il PC principale per la prova dal vivo dei punti 1 e 2 (il gioco va aperto, niente build)?
- [ ] Limite di prestazioni: va bene scendere fino a circa 55 fps a 1440p Ultra in cambio del dettaglio, o deve restare sopra 60?
