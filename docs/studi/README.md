# Studi e piani

Gli studi, i piani e le analisi fatti per MagliasinaNG, il Ticino e switzerlandNG. Sono documenti, non codice: dicono
cosa si era misurato, cosa si proponeva e perché. Ogni file è la copia del documento com'era alla data nel nome;
la colonna "Com'è andata" dice in breve cosa ne è venuto. Per lo stato attuale contano il codice, il CHANGELOG e
`docs/problemi_noti.md`.

Nomi dei PC e percorsi personali sono stati tolti (CLAUDE.md): "il PC principale", "il portatile", "il server di build".

## Malcantone (MagliasinaNG)

| Data | Studio | Com'è andata |
|---|---|---|
| 2026-10-13 | [Proposta v3 dal feedback di r/BeamNG](2026-10-13_proposta_v3_feedback_reddit.md) | Base della v3.0 (rilasciata il 2026-10-17) |
| 2026-10-16 | [Perché le gomme si bucano](2026-10-16_gomme_bucate_analisi.md) | Issue #15; correzioni nello step road_seams (v3.1.1) |
| 2026-10-26 | [Caricamento più veloce e prestazioni migliori](2026-10-26_caricamento_e_prestazioni.md) | Solo piano; ripreso dall'ottimizzazione di dicembre |
| 2026-10-26 | [Mappa attuale a chunk](2026-10-26_mappa_attuale_a_chunk.md) | Solo piano, non fatto |
| 2026-12-12 | [Molto più dettaglio nel Malcantone](2026-12-12_malcantone_piu_dettaglio.md) | Prove dal vivo in gioco; lavori di dettaglio della v3.2 |
| 2026-12-14 | [Dove sta il peso e piano di ottimizzazione](2026-12-14_ottimizzazione_analisi_e_piano.md) | Fatto nella v3.2: caricamento da 611 a 135 s |
| 2026-12-14 | [Come misurare le ottimizzazioni in gioco](2026-12-14_ottimizzazione_come_misurare.md) | Procedura usata per i test A/B della v3.2 |
| 2026-12-18 | [Prompt per il porting su Unreal Engine 5](2026-12-18_porting_ue5_prompt.md) | Solo prompt, nessun porting iniziato |
| 2026-12-19 | [Malcantone su 16 GB di RAM](2026-12-19_malcantone_16gb_ram.md) | Ne è nata la versione Lite della v3.4 |

## Ticino

| Data | Studio | Com'è andata |
|---|---|---|
| 2026-10-23 | [Tutto il Ticino in BeamNG: streaming a chunk](2026-10-23_ticino_streaming_a_chunk.md) | michi ha scelto l'opzione A (un TerrainBlock che segue l'auto) |
| 2026-10-26 | [Ticino a blocchi di terreno da 4 km²](2026-10-26_ticino_blocchi_di_terreno.md) | Codice in `beamng/ticino` (PR #101, branch `ticino`) |
| 2026-10-27 | [Report dei test a blocchi e del modulo gallerie](2026-10-27_ticino_blocchi_report_test_gallerie.md) | Risultati dei test sul portatile |
| 2026-10-29 | [Caricamento dei chunk a onda](2026-10-29_ticino_caricamento_a_onda.md) | Approvato e fatto nello streamer |
| 2026-10-29 | [Streaming con un processo esterno](2026-10-29_ticino_processo_esterno.md) | Diventato l'helper e poi il server del Ticino |
| 2026-10-29 | [Tutta la mod nel server](2026-10-29_ticino_dal_server.md) | PR #104 nel branch `ticino`: avvio da 85 a 4 s |
| 2026-12-21 | [Patch dell'eseguibile e alternative](2026-12-21_ticino_patch_eseguibile.md) | Fase 0 misurata, poi fermato: nessuna patch |

## switzerlandNG

| Data | Studio | Com'è andata |
|---|---|---|
| 2026-11 | [Blocchi del builder, revisione 1](2026-11_switzerland_builder_blocchi_revisione_1.md) | Correzioni nel branch `switzerland-builder` (5fb4edf) |
| 2026-11 | [Blocchi del builder, revisione 2](2026-11_switzerland_builder_blocchi_revisione_2.md) | Seconda correzione (5540174) |
| 2026-11-08 | [Piano freemium](2026-11-08_switzerlandng_freemium.md) | Solo piano, niente pubblicato |
| 2026-11-09 | [Build più veloci](2026-11-09_switzerlandng_build_veloci.md) | Piano; il lavoro continua nel repo switzerlandNG |

## Aggiungere uno studio

Un documento di progetto di claude.ai si esporta in Markdown con l'export dei Claude Docs (formato `markdown`); una
pagina HTML si converte con `pandoc -f html -t gfm-raw_html --wrap=none`. Nome del file `AAAA-MM-GG_argomento.md`,
una riga nella tabella giusta, e prima del commit togliere nomi dei PC, percorsi personali e token.
