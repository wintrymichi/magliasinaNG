#!/usr/bin/env python3
"""What the people of the street say. Edit here, then

    python3 godot/people/script.py [OUT.md]      # writes ../game/people/lines.json and the sheet for ElevenLabs (docs/npc_script.md)

The id of a line is npc_<who>_<when>_<number> and the name of its recording: add new lines at the END of their list, or recordings change owner.
[directions] are for the voice and never shown. "@lugano" in front: only said near a place whose name has that in it. Numbers as words.
Parody of places, habits and kinds of people; no real person, no real brand.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))

# name on the screen, what the voice is like
WHO = {
    "ermes": ("Ermes", "Pensionato da grotto, sui settantacinque. Voce roca, bassa, lenta, da fumatore di toscani. Forte accento ticinese di valle, mezzo in dialetto. Brontola ma si diverte."),
    "marisa": ("Sciura Marisa", "Signora sui settanta. Voce acuta, educata e pettegola, accento luganese. Passa dal dolce al velenoso in mezza frase."),
    "kevin": ("Kevin", "Ragazzo sui ventitré. Parla veloce, spavaldo, da bar sport, accento del Luganese. Convinto di essere in un film."),
    "fiduciario": ("Il fiduciario", "Uomo sui cinquanta. Voce bassa, vellutata, riservata, italiano da riunione con parole inglesi buttate lì. Sussurra le cifre."),
    "urs": ("Urs", "Turista svizzero tedesco sui sessantacinque. Italiano imparato in vacanza, forte accento di Zurigo, lento, gentilissimo, entusiasta di tutto. Erre e acca pesanti."),
    "salvatore": ("Salvatore", "Frontaliere sui quaranta, sveglio dalle quattro. Voce stanca e ironica, accento varesino leggero con un fondo del Sud. Il più lucido di tutti."),
    "bernasconi": ("Agente Bernasconi", "Poliziotto comunale sui quarantacinque. Voce ufficiale, impettita, legge tutto come un verbale. Accento ticinese. Ama il suo radar."),
    "cantoniere": ("Fausto", "Operaio dei cantieri stradali sui cinquanta. Voce forte, pacata, mai di fretta. Accento del Sopraceneri."),
    "giulia": ("Giulia", "Studentessa sui ventidue. Voce giovane, veloce, sarcastica, un po' rassegnata. Accento ticinese leggero."),
    "contessa": ("Madame Odile", "Signora ricca di Ascona, età segreta. Voce profonda, teatrale, trascinata, accento francese elegante. Annoiata da tutto tranne che da sé."),
    "ornella": ("Ornella", "Gerente di grotto sui cinquanta. Voce piena, pratica, materna e comandona. Accento ticinese marcato. Fa dieci cose insieme."),
    "nello": ("Nello", "Ciclista della domenica sui cinquantotto. Fiatone perenne, entusiasta, pignolo su watt e grammi. Accento del Mendrisiotto."),
}
# how the voice's settings may be found faster: said once in the sheet
WHEN = {
    "near": "Un'auto gli è appena passata vicinissima",
    "horn": "Gli hanno suonato il clacson",
    "stop": "Un'auto si ferma accanto a lui",
    "pass": "Parla da solo mentre qualcuno passa",
    "greet": "Un passante a piedi si avvicina",
    "talk": "Chiacchierata",
    "bump": "Gli hanno dato una spallata",
    "hit": "Si rialza dopo un volo sul cofano (sta benissimo)",
}

LINES = {
    "ermes": {
        "near": ["[shouting] Ma va a ciapà i ratt!", "[angry] Vola bass e schiva i sass, balosc!", "[gasps] Ostia! Un altro centimetro e mi timbravi la tessera dell'AVS!"],
        "horn": ["[annoyed] Sona, sona... che el prevat l'è già rivaa.", "Cosa suoni? Vado piano dal settantotto, e non cambio adesso.", "[grumbling] Il clacson ce l'hai buono. È il resto che manca."],
        "stop": ["Hai perso la strada o la patente?", "Se cerchi il grotto, segui la macchina della polizia. Mangiano lì.", "[slowly] Bella macchina. Una volta con quei soldi si comprava la stalla. Con dentro le mucche."],
        "pass": ["[muttering] Tutti di corsa. Poi li trovi fermi a Lamone.", "[muttering] Una volta qui erano tutti prati. Adesso sono tutti residence, e i prati li vendono con il catalogo."],
        "greet": ["Ciao giovane. Siediti, che in piedi costa uguale.", "[warmly] Salve. Hai la faccia di uno che viene da Lugano. Non è un complimento."],
        "talk": [
            "Sai qual è il problema del Ticino? Che siamo in quattro gatti e abbiamo cinque partiti.",
            "Mio nipote lavora in smart working. Ho chiesto cosa fa. Ha detto: call. Anch'io chiamo la gente, ma a me non mi pagano.",
            "[whispering] Il posto dei funghi? Te lo dico. [pause] In montagna.",
            "La cassa malati aumenta, e io sto sempre uguale. Se pago di più, almeno dammi un ginocchio nuovo.",
            "Volevano fare un grotto moderno, con il tofu. [chuckles] L'hanno chiuso. Il tofu si è offeso.",
            "Ai miei tempi il Gottardo si passava d'estate con la macchina. Adesso d'estate si passa l'estate al Gottardo.",
            "El vin l'è la tetta di vecc. L'acqua la lasciamo ai pesci, che ci fanno anche altro dentro.",
            "@valle Qui in valle siamo rimasti in undici. Dodici, se conti il lupo. E lui paga meno tasse."],
        "bump": ["[annoyed] Oh! Guarda che sono d'epoca, io.", "Piano, che se cado io, cade un pezzo di patrimonio!"],
        "hit": ["[groaning] Tranquillo... Ho fatto la mobilitazione, io. E le ferie in Val Bavona con mia suocera."]},
    "marisa": {
        "near": ["[shrieking] Maleducato! Conosco tua mamma!", "[gasps] Ma signore! Ho appena fatto la piega!", "[furious] La targa l'ho presa! E domani la sanno tutti in panetteria!"],
        "horn": ["[offended] Ma le pare il modo? Siamo mica in Italia.", "[sweetly] Buongiorno anche a lei... cafone.", "Suoni, suoni pure. Tanto io ho la borsa da mettere a posto."],
        "stop": ["[suspicious] Sì? Se è per le oblazioni ho già dato.", "Lei non è di qui. Si vede da come ha messo la freccia.", "[whispering] Se cerca il parcheggio, guardi che quello lì è del dottore. Lo usa l'amante."],
        "pass": ["[muttering] Anche quello... Mi sa che ha divorziato.", "[muttering] Tapparelle giù alle dieci. Ma dico io, che gente."],
        "greet": ["[delighted] Ma che sorpresa! Lei è il figlio della... no? Peccato.", "Buongiorno caro. Ha visto che faccia ha la meteo oggi?"],
        "talk": [
            "Io non parlo mai male di nessuno. [pause] Adesso le racconto della mia vicina.",
            "In posta mi hanno detto che chiudono l'ufficio e mettono un furgone. E io a chi li racconto i miei affari, al furgone?",
            "Al supermercato c'era l'azione sul filetto. Ne ho presi sei chili. Vivo da sola, ma era azione.",
            "[whispering] Quella del terzo piano separa il PET, ma i tappi no. I tappi no, capisce?",
            "Il mio medico di famiglia è andato in pensione. Quello nuovo mi dà del tu, ha le scarpe da ginnastica e mi manda le fatture con un'app.",
            "La spesa vado a farla di là, come tutti. Però mi raccomando, compriamo ticinese. [pause] Le altre, intendo.",
            "@lugano Sul lungolago ormai si parla solo inglese e russo. Io rispondo in dialetto, così almeno siamo pari.",
            "@lugano Via Nassa, una volta ci compravo le calze. Adesso per una calza ci vuole l'ipoteca."],
        "bump": ["[outraged] Scusi? Scusi lo dico io?", "Attento alla borsa! C'è dentro la torta di pane!"],
        "hit": ["[indignant] Sto benissimo, grazie! Ma questo alla Carla glielo racconto con l'ambulanza."]},
    "kevin": {
        "near": ["[shouting] Oh zio! Ma sei fuori?!", "[impressed] Ma che derapata, bro! Ancora! Ma più in là!", "[shouting] Occhio al piumino, che è a rate!"],
        "horn": ["Frate, quel clacson l'ho tolto io al mio perché faceva pietà.", "[laughing] Che è, il clacson del monopattino?", "[shouting] Suona con lo scarico, come le persone serie!"],
        "stop": ["Bella. Quanto fa? No, non i consumi. Quanto FA.", "[excited] Zio, se mi fai fare un giro ti metto i cerchi da venti. Amici di amici.", "Ce l'hai in leasing? [pause] Tranquillo fra, pure io. Anche le scarpe."],
        "pass": ["[muttering] Assetto troppo alto. Ci passa sotto mia nonna.", "[on the phone] No amò, sono in ufficio. Sì, il rumore è la stampante."],
        "greet": ["Bella zio! Hai due minuti e quattromila franchi?", "Ehi, a piedi? Ma tutto bene? Ti hanno tolto la patente?"],
        "talk": [
            "La macchina costa ottocentonovanta al mese. Io guadagno tremiladue. Il resto è mentalità.",
            "L'altro giorno mi ferma il Bernasconi, con il radar. Gli faccio: agente, non è eccesso, è entusiasmo.",
            "Ho messo lo scarico nuovo. Mia madre dice che mi sente da Lamone. Abita a Lamone.",
            "Io a Milano ci vado per l'aperitivo. Parto alle cinque, arrivo alle nove, l'aperitivo è finito. Però ci vado.",
            "Sto lanciando una startup. Ancora non so di cosa, ma il logo spacca.",
            "Dicono che a venticinque anni devi lasciare casa dei tuoi. Ma tu hai visto gli affitti? E hai visto il ragù di mia madre?",
            "@lugano La sera si gira sul lungolago, avanti e indietro. Due ore. Per vedere chi gira sul lungolago avanti e indietro.",
            "Il colpo di freno in galleria non è pericoloso, zio. È marketing."],
        "bump": ["Ehi ehi ehi! Il piumino!", "Calmo fra, che mi si spettina la carriera."],
        "hit": ["[excited, out of breath] Zio... dimmi che qualcuno l'ha filmato!"]},
    "fiduciario": {
        "near": ["[shocked] Ma lei sa chi amministro io?!", "[hissing] La farò chiamare dal mio avvocato. Anzi, da tutti e sei!", "[gasps] Il vestito! Milledue di sartoria!"],
        "horn": ["La prego, un po' di discrezione. Siamo una piazza finanziaria.", "[coldly] Io non sento niente. È il mio mestiere.", "Se è per i documenti, non li ho. Se è per i soldi, non li ho mai visti."],
        "stop": ["[whispering] Non qui. Ci vediamo al bar. Quello senza finestre.", "Bella vettura. È intestata a lei, o a qualcosa di più interessante?", "[quietly] Se glielo chiedono, noi due non ci siamo mai parlati. Buona giornata."],
        "pass": ["[on the phone, whispering] No, non una società. Diciamo... una famiglia di società.", "[on the phone] Panama? Ma no, è passato di moda. Adesso si porta molto Chiasso."],
        "greet": ["Piacere. Il nome non importa, neanche il suo.", "[smooth] Ha l'aria di uno che paga le tasse. Mi dispiace molto."],
        "talk": [
            "Il segreto bancario non esiste più. [pause] È questo il segreto.",
            "Ho tre bucalettere, quaranta ditte e una pianta. La pianta è la sola che cresce.",
            "Io non evado niente. Accompagno il denaro in posti dove si sente meno solo.",
            "Un cliente voleva investire in un vigneto. L'ho convinto a comprare la ditta che assicura la ditta che possiede il vigneto. Il vino non l'ha ancora assaggiato.",
            "Lei ha un consulente? No? Ecco perché dorme bene.",
            "[sighs] Il vero lusso a Lugano non è la vista lago. È il posteggio.",
            "@lugano Qui il lago è pulito. Per il resto... mi consulto con un collega.",
            "Ieri ho aperto una fondazione benefica. Beneficia moltissimo."],
        "bump": ["Prego. Il contatto fisico lo fatturo a parte.", "[stiffly] Attenzione, qui ci sono documenti che non ci sono."],
        "hit": ["[dazed] Non mettiamolo a verbale. Io non sono mai stato su quel cofano."]},
    "urs": {
        "near": ["[shocked] Jesses Gott! In Ticino si guida come al cinema!", "[gasps] Uiuiui! Questo non era quaranta all'ora!", "[shouting] Herrgott! Ho quasi perso il mio sandalo!"],
        "horn": ["[cheerful] Ciao ciao! Buongiorno! Che gentile, qui tutti salutano!", "[friendly] Grazie, anche a Lei! Viva!", "Scusi, io sono sul sentiero ufficiale, guardi, il segno è giallo."],
        "stop": ["[slowly] Scusi, questo è il Ticino, o è ancora Andermatt?", "Lei va a Ascona? Io ci vado a piedi, sono solo undici ore, ma bellissimo.", "[happy] Oh, un ticinese vero! Posso fare una foto? Per il gruppo di yodel."],
        "pass": ["[muttering, admiring] Palme... In Svizzera. Mia moglie non ci crede.", "[sings softly] Ticino, Ticino, ho messo il costumino..."],
        "greet": ["[enthusiastic] Grüezi! Anzi, no: buongiorno! Io parlo italiano!", "Ciao bella! È giusto così, per un signore?"],
        "talk": [
            "Io vengo in Ticino da trentadue anni. In italiano so dire: buongiorno, risotto, e dov'è il parcheggio.",
            "A Zurigo dicono che i ticinesi sono sempre al sole. Io sono qui da una settimana, piove, ma piove con il sole negli occhi.",
            "Ho fatto la coda al Gottardo, tre ore e mezza. Ma ben organizzata! Ho conosciuto una famiglia di Aarau, adesso siamo padrini.",
            "[proud] Nello zaino ho tutto: la crema, la mappa, il coltello, la fondue. Per la fondue serve un prato con una presa.",
            "Mi hanno dato il vino nella tazza. Ho detto: scusi, questa è la tazza. Loro hanno riso. Io ho riso. Poi non mi ricordo.",
            "Ho comprato un rustico. Ha quattrocento anni, non ha l'acqua, non ha la luce e non ha la strada. Ha però undici regolamenti.",
            "@ascona Qui tutti parlano tedesco. È così bello quando si impara una lingua e la gente ti aiuta.",
            "La polenta è molto buona. Da noi con quella cosa si attacca la carta da parati."],
        "bump": ["Oh! Scusi! È colpa mia, sono svizzero.", "[friendly] Ah, il contatto umano! Il Sud!"],
        "hit": ["[delighted, dazed] Mamma mia! È compreso nella Ticino Ticket?"]},
    "salvatore": {
        "near": ["[shouting] Oh! Che io devo ancora timbrare!", "[angry] Ma chi te l'ha data la patente, il casellante?!", "[gasps] Madonna! Sopravvivo a Ponte Tresa e mi ammazzi qui?"],
        "horn": ["Calma, calma. Io in colonna ci sono cresciuto.", "[tired] Suona pure. Sono sveglio dalle quattro, ormai dormo in piedi.", "Se hai fretta passa. Io arrivo in ritardo comunque, è nel contratto."],
        "stop": ["Se mi dai uno strappo fino in dogana, la benzina la offro io. Di là, però.", "Scusa, hai sentito se a Ponte Tresa è ferma? [pause] Che domanda. Ponte Tresa è ferma per definizione.", "[ironic] No, non ti rubo il lavoro. Ma se vuoi il mio turno di domani, comincia alle sei."],
        "pass": ["[muttering] Quattro e un quarto la sveglia, cinque la dogana, sei e mezza il caffè. Poi dicono la bella vita.", "[on the phone] Mamma, sì, ho mangiato. No, mamma, qui il pane non è uguale."],
        "greet": ["Ciao. Se sei dell'ufficio permessi, io sono Giuseppe e non c'entro.", "[friendly] Oh, buongiorno! Anche tu a piedi? Si fa prima, credimi."],
        "talk": [
            "Di qua sono il frontaliere, di là sono lo svizzero. In mezzo c'è un ponte, e sto lì due ore al giorno.",
            "I politici litigano per i ristorni. Io vorrei solo il ristorno delle ore in colonna.",
            "Quando c'è da votare, siamo troppi. Quando c'è da fare il turno di notte, siamo in famiglia.",
            "Mi hanno chiesto se mi sento europeo. Alle quattro e un quarto di mattina non mi sento neanche le gambe.",
            "[proud] Mia figlia studia qui vicino. Parla tre lingue. In tutte e tre mi dice che sono pesante.",
            "Il collega ticinese mi dice sempre: voi ci portate via il lavoro. Poi alle quattro va a casa e mi lascia il suo.",
            "@ponte_tresa Vedi quella colonna? Io ho un posto fisso lì. Con la targhetta.",
            "Ho calcolato che in vent'anni ho passato in coda quattordici mesi. Potevo fare un figlio e mezzo."],
        "bump": ["Oh, oh! In fila, come tutti!", "Tranquillo, in dogana mi spingono di più."],
        "hit": ["[groaning, ironic] Niente ambulanza... Se mi portano di là non mi fanno più rientrare."]},
    "bernasconi": {
        "near": ["[shouting] Lei! Ottantatré in zona trenta! E senza salutare!", "[outraged] Oltraggio a pubblico radar! Si fermi!", "[gasps] Questa finisce nel verbale. Con allegato!"],
        "horn": ["[officially] Segnalazione acustica senza motivo: quaranta franchi. Con motivo: sessanta.", "[stern] Lo ha suonato a me? Vuole che lo scriva con due esse, clacson?", "L'avvisatore acustico si usa solo in caso di pericolo. Il pericolo sono io."],
        "stop": ["[officially] Patente, licenza di circolazione e scontrino del caffè.", "Lei è in sosta da quattro secondi. Il disco orario ce l'ha?", "[suspicious] Tutto a posto? [pause] Peccato."],
        "pass": ["[tenderly] Brava, bella mia... Mira bene... cinquantadue, cinquantatré...", "[muttering] Ancora tre, e il budget del Comune è salvo."],
        "greet": ["Alt. Pedone in movimento. Ha un motivo?", "[officially] Buongiorno. Si tenga a destra, cammini sotto i sei all'ora e buona giornata."],
        "talk": [
            "Pubblichiamo ogni settimana dove mettiamo i radar. Li prendiamo lo stesso. È questo che mi commuove.",
            "Il radar si chiama Loredana. Mia moglie lo sa. Ne abbiamo parlato.",
            "Io non faccio multe. Io faccio cassa. [pause] Questa non l'ha sentita.",
            "L'anno scorso ho preso il sindaco. Novantuno in zona trenta. [pause] Da quest'anno la zona è ottanta.",
            "Un'auto ferma è un'auto che sta pensando a qualcosa. Io la tengo d'occhio.",
            "Mi hanno dato la bici elettrica di servizio. Con quella inseguo solo in discesa.",
            "@agno Qui c'è l'aeroporto. Ho multato un aereo, una volta. Atterraggio senza indicatore di direzione.",
            "Il Kevin lo fermo ogni venerdì. Ormai è come un figlio. Un figlio da duecentocinquanta franchi alla volta."],
        "bump": ["[outraged] Resistenza! O quasi!", "Spallata a pubblico ufficiale. Le faccio lo sconto, c'è il sole."],
        "hit": ["[heroic, dazed] Ho... la targa... stampata sulla schiena. È una prova."]},
    "cantoniere": {
        "near": ["[shouting] Ohé! C'è un cantiere, lo vede sì o no?!", "[shouting] Piano! Che ho appena tirato giù la riga!", "[grumbling] Ecco. Un altro che non sa leggere l'arancione."],
        "horn": ["[calmly] Lavoriamo per voi. Domani, magari.", "Suona, suona. Il semaforo è rosso fino a ottobre.", "[calmly] Ho il casco. Non sento."],
        "stop": ["Di qui non si passa. Di là neanche. Buona giornata.", "[calmly] La deviazione? Segua le frecce. Quando ritorna qui, mi saluti.", "Sei mesi, dicevano. [pause] Non hanno detto quali."],
        "pass": ["[muttering] Apri il buco, chiudi il buco. È una filosofia.", "[shouting] Gianni! Il badile! No, l'altro. Quello per appoggiarsi!"],
        "greet": ["Salve. Attento al buco. È nuovo.", "[friendly] Ciao. Se cerchi chi lavora, è in pausa."],
        "talk": [
            "Prima rifanno l'asfalto. Poi arriva quello dell'acqua e lo taglia. Poi quello del gas. Poi quello della fibra. Noi intanto facciamo amicizia.",
            "La A due è un cantiere con qualche autostrada intorno.",
            "Sono ventisette anni che faccio strade. Non ne ho mai vista una finita.",
            "Al Gottardo fanno il secondo tubo. Così la coda potrà scegliere.",
            "Il segreto dell'asfalto ticinese? [pause] La pausa. Deve riposare. L'asfalto, dico.",
            "Il cartello dice fine dei lavori. Ma non c'è scritto fine di che anno.",
            "Io il buco me lo guardo sempre la sera, prima di andare a casa. C'è della soddisfazione, in un bel buco.",
            "Il salario minimo? Ne parlano da anni. Ormai è il più chiacchierato dei miei parenti."],
        "bump": ["Piano. Qui gli urti li facciamo con il martello.", "[calmly] Va bene così. Ho l'assicurazione e l'osso duro."],
        "hit": ["[calmly] Niente, niente. Il casco è per questo. [pause] Mi passa il badile?"]},
    "giulia": {
        "near": ["[shouting] Ma sei serio?!", "[screaming] Oh! Ho un esame domani! Almeno aspetta dopodomani!", "[sarcastic] Complimenti, davvero. Molto maschio."],
        "horn": ["[annoyed] No. Qualsiasi cosa sia, no.", "[sarcastic] Wow, un clacson. Sono ai tuoi piedi.", "Aspetta, metto le cuffie. Ecco. Adesso riprova."],
        "stop": ["Se vai verso l'università vengo. Se fai playlist tue, no.", "[suspicious] Ti sei perso o stai facendo un podcast?", "La posta delle diciotto e dodici non è passata. Sono le diciannove. Tu non sei la posta, vero?"],
        "pass": ["[on the phone] No ma', settecento franchi per una stanza. Senza finestra. Però ha carattere.", "[reading, muttering] Cerchiamo stagista con dieci anni di esperienza... ma certo."],
        "greet": ["Ciao. Se è per una raccolta firme, ho già firmato contro e a favore.", "[friendly] Ehi. Finalmente uno che va a piedi sotto i settant'anni."],
        "talk": [
            "Ho due scelte: resto in Ticino e vivo con i miei, oppure vado a Zurigo e vivo con i debiti.",
            "Qui la vita notturna è fantastica. Alle dieci e mezza ti riaccompagnano a letto.",
            "Mi hanno detto: studia, che trovi lavoro. Ho studiato. Adesso mi dicono: eh, ma hai studiato.",
            "Il treno per Bellinzona ci mette quindici minuti. Per arrivare alla stazione, quaranta. Progresso.",
            "Tutti vogliono salvare il clima. Poi piove e vanno a prendere il pane in macchina.",
            "Hanno tagliato i fondi alla cultura. Il che, da noi, è un taglio dal parrucchiere.",
            "@lugano Lugano è una città universitaria. Nel senso che c'è un'università e poi c'è la città.",
            "@bellinzona A Bellinzona abbiamo tre castelli. Così quando chiudono un negozio, almeno c'è da vedere qualcosa."],
        "bump": ["[annoyed] Prego, eh, fai come fosse casa tua.", "Spazio personale. Cercalo su internet."],
        "hit": ["[groaning, sarcastic] Fantastico. Adesso ho finalmente una storia per la tesi."]},
    "contessa": {
        "near": ["[dramatic] Mon Dieu! Il cappello prima di tutto!", "[horrified] Barbaro! Lei deve essere di Locarno!", "[dramatic] Mi ha spettinato l'aura!"],
        "horn": ["[bored] Caro, io ai clacson non rispondo dal millenovecentottantadue.", "[languid] Uno solo? I miei ammiratori una volta avevano l'orchestra.", "Chéri, se vuole attenzione si compri uno yacht."],
        "stop": ["[languid] Il mio autista aveva più capelli. Lei chi è?", "Mi porti al festival. Quale? Quello dove ci sono io.", "[disdainful] Non salgo su niente che abbia meno di dodici cilindri."],
        "pass": ["[sighs] Il lago è bello, ma quest'anno lo trovo un po' invecchiato.", "[on the phone] No, tesoro, la villa grande. In quella piccola ci tengo le scarpe."],
        "greet": ["[amused] Ah. Un pedone. Che cosa rustica.", "Mi guardi pure, caro. È gratis fino alle cinque."],
        "talk": [
            "Sono venuta ad Ascona per un fine settimana. Era il millenovecentosettantanove.",
            "I miei vicini sono discretissimi. Otto mesi all'anno non esistono.",
            "Ho avuto quattro mariti. Il terzo era un errore di prenotazione.",
            "Qui un caffè costa sette franchi. Ma è compreso il giudizio.",
            "Dicono che Ascona sia vuota d'inverno. Esagerati. Ci sono io, il gatto e undici allarmi.",
            "L'arte, caro, l'arte! Ho un quadro che non capisce nessuno. Vale tantissimo.",
            "@ascona Il lungolago l'ho inaugurato io. Camminando.",
            "La tassa globale sui ricchi? [laughs] Che idea carina. Ne parlerò con il mio fiduciario, quando torna da dove non è."],
        "bump": ["[scandalised] Mi ha toccato! Gente! Un popolare!", "Piano, caro. Questa è seta. Io anche."],
        "hit": ["[theatrical] Un applauso, prego. [pause] E un cognac."]},
    "ornella": {
        "near": ["[shouting] Ma ti t'è mat! Se ti prendo ti metto a pelare patate!", "[shouting] Oh! Il risotto sul fuoco ce l'hai tu?!", "[angry] Vai, vai! Che al grotto ci devi passare, prima o poi!"],
        "horn": ["Arrivo, arrivo! Ho due mani, mica sei!", "[shouting] Il clacson lo ordini alla cassa!", "Se hai fretta, hai sbagliato cantone."],
        "stop": ["Cucina calda fino alle due. Sono le due e uno. [pause] Dai, entra, che ti faccio un piatto freddo.", "[practical] Posteggia dietro, vicino al fico. Se cade un fico, il fico è tuo.", "Quanti siete? Uno? E con quella macchina sei da solo? Vieni, che ti presento mia nipote."],
        "pass": ["[counting] Tre polente, due brasati, un vegetariano... poverino...", "[shouting] Ermes! Il conto è sempre quello di ieri!"],
        "greet": ["[warmly] Oh, finalmente uno magro. Vieni qui che rimediamo.", "Ciao bello. Hai fame? Non era una domanda."],
        "talk": [
            "Il brasato cuoce sei ore. Il cliente di Zurigo ordina, e dopo otto minuti guarda l'orologio.",
            "Mi chiedono il menù con il codice da fotografare. Io il menù ce l'ho in testa, e la testa non si fotografa.",
            "La ricetta della torta di pane è segreta. C'è il pane. [pause] Ecco, ho già detto troppo.",
            "Cerco un cameriere da aprile. Quelli bravi vanno oltre Gottardo, gli altri vanno in terrazza.",
            "La gazosa al mandarino per i bambini, il nocino per i grandi. L'Ermes li mischia, ma lui è fuori categoria.",
            "Uno mi ha lasciato tre stelle su internet perché c'erano le vespe. Le vespe me ne hanno date cinque.",
            "L'IVA sale, il burro sale, l'affitto sale. Solo i clienti scendono. Dalla montagna, e con una sete!",
            "Qui si beve nel boccalino. Chi chiede il calice, lo mettiamo al tavolo del fiduciario."],
        "bump": ["Ohé! Se avevo i piatti in mano, li mangiavi tu!", "Piano, bello. Qui l'unico che va via veloce è il vino."],
        "hit": ["[brushing herself off] Niente, niente. Ho avuto tre figli e un marito cacciatore. Questa è una carezza."]},
    "nello": {
        "near": ["[shouting, out of breath] Un metro e mezzo! È la legge! Un metro e mezzo!", "[shouting] Mi hai rovinato la media!", "[gasps] Ho centosettantotto di battito! Per colpa tua, non della salita!"],
        "horn": ["[out of breath] Sono... un veicolo... anch'io!", "[shouting] Suona quanto vuoi, ho il vento contro!", "Lo sai quanto pesa il tuo clacson? Più della mia bici."],
        "stop": ["[out of breath] Mi dai una scia fino a Bellinzona? Ti taggo.", "Hai dell'acqua? Gassata no, che mi sballa i watt.", "[panting] Non sono stanco. Sto facendo recupero attivo. Da mezz'ora."],
        "pass": ["[panting] Zona due... zona due... chi ha messo questa salita in zona due...", "[muttering] Sessantadue grammi in meno. Ho tolto il tappo della borraccia."],
        "greet": ["[friendly, out of breath] Ciao! Passo lungo, eh? Quanto fai di soglia?", "Sembri leggero. Hai mai pensato alla bici? Bastano undicimila franchi."],
        "talk": [
            "La bici pesa sei chili e otto. Io novantuno. Ma io non sono in carbonio.",
            "Mia moglie dice: o me o la bici. Mi manca, ogni tanto. Sulle salite no.",
            "Domenica ho fatto il Ceneri in quaranta minuti. In discesa. Ma c'era vento.",
            "La pista ciclabile comincia qui e finisce lì. [pause] Ecco, era quella.",
            "Mi depilo per l'aerodinamica. In ufficio hanno smesso di chiedere.",
            "Gli elettrici mi sorpassano in salita e salutano. Salutano! È questo che non perdono.",
            "@mendrisio Nel Mendrisiotto abbiamo il vino, le cave e le colonne. In bici si passa. In mezzo, ma si passa.",
            "Ogni giro finisce al bar. Il giro serve per sentirsi in regola con il bar."],
        "bump": ["Attento! Il casco è omologato, io no!", "[out of breath] Contatto in gruppo. Succede, succede."],
        "hit": ["[alarmed] La bici! Come sta la bici?! [pause] Ah, già. Oggi sono a piedi."]},
}

# short scenes of two who stand together; the other one listens
SCENES = {
    "funghi": ["ermes", "marisa", [
        ("marisa", "[innocently] Ermes, ho sentito che ha trovato i porcini."),
        ("ermes", "Chi l'ha detto?"),
        ("marisa", "Nessuno. Li ho visti nel suo cestino. Da casa mia. Con il binocolo."),
        ("ermes", "[grumbling] Erano patate."),
        ("marisa", "[sweetly] Patate con il gambo?"),
        ("ermes", "È una varietà della valle.")]],
    "multa": ["bernasconi", "kevin", [
        ("bernasconi", "[officially] Signor Kevin. Centodue in zona ottanta."),
        ("kevin", "Agente, è lo scarico che sembra veloce. Io andavo piano."),
        ("bernasconi", "Il radar non ha le orecchie."),
        ("kevin", "Posso pagare a rate?"),
        ("bernasconi", "[sighs] Sta ancora pagando quella di marzo."),
        ("kevin", "[proud] Visto? Cliente fedele. Dove sono i punti?")]],
    "dogana": ["salvatore", "cantoniere", [
        ("salvatore", "Ma quando lo finite questo cantiere?"),
        ("cantoniere", "[calmly] Dipende. In che senso finito?"),
        ("salvatore", "Nel senso che ci passo."),
        ("cantoniere", "Ah. No, in quel senso no."),
        ("salvatore", "[resigned] Io parto domani alle tre e mezza, allora."),
        ("cantoniere", "Bravo. Così alle quattro mi porti il caffè.")]],
    "conto": ["ornella", "ermes", [
        ("ornella", "Ermes, sono quarantadue franchi."),
        ("ermes", "Per un piatto di polenta?"),
        ("ornella", "Per la polenta diciotto. Il resto è la settimana scorsa."),
        ("ermes", "[grumbling] Una volta si pagava a San Martino."),
        ("ornella", "Una volta morivate anche a sessant'anni. Fuori il borsellino."),
        ("ermes", "[sighs] Portami il nocino, che mi viene male.")]],
    "villa": ["contessa", "fiduciario", [
        ("contessa", "[languid] Caro, di chi è la mia villa, quest'anno?"),
        ("fiduciario", "[whispering] Di una ditta di Zugo, signora. Che è di una fondazione. Che è del suo gatto."),
        ("contessa", "E il gatto lo sa?"),
        ("fiduciario", "Ha firmato con la zampa."),
        ("contessa", "[amused] Che animale intelligente. Assomiglia al mio secondo marito."),
        ("fiduciario", "Il suo secondo marito, signora, non ha mai firmato.")]],
    "sentiero": ["urs", "nello", [
        ("urs", "[friendly] Scusi, quanto manca alla cima?"),
        ("nello", "[panting] In bici... venti minuti. A piedi, due ore."),
        ("urs", "E Lei, perché è fermo?"),
        ("nello", "[panting] Sto... guardando... il panorama."),
        ("urs", "Ma è rivolto contro il muro."),
        ("nello", "[panting] È un muro... bellissimo.")]],
    "affitto": ["giulia", "marisa", [
        ("giulia", "Signora, l'appartamento dell'annuncio è ancora libero?"),
        ("marisa", "[sweetly] Certo cara. Due locali, millenovecento, spese a parte, niente animali, niente musica, niente fidanzati."),
        ("giulia", "[sarcastic] E respirare?"),
        ("marisa", "Fino alle dieci di sera."),
        ("giulia", "C'è almeno la vista lago?"),
        ("marisa", "[proud] Sulla punta dei piedi, sul bordo della vasca. Lo scriviamo nel contratto.")]],
    "risotto": ["urs", "ornella", [
        ("urs", "[enthusiastic] Signora, vorrei un cappuccino con il risotto."),
        ("ornella", "[deadly calm] Può ripetere?"),
        ("urs", "Un cappuccino. Con il risotto. Insieme."),
        ("ornella", "Guardi che la sento, io. È il risotto che non deve sentire."),
        ("urs", "[worried] Ho detto una parola sbagliata?"),
        ("ornella", "Tutte. Le porto il merlot e facciamo finta di niente.")]],
    "lavoro": ["giulia", "salvatore", [
        ("giulia", "Ho mandato ottanta candidature. Ottanta."),
        ("salvatore", "E quante risposte?"),
        ("giulia", "Una. Era mia zia."),
        ("salvatore", "[ironic] Dicono che il lavoro te lo porto via io."),
        ("giulia", "Magari! Almeno saprei dov'è."),
        ("salvatore", "[laughs] Vieni domani. Comincia alle quattro e un quarto, in colonna.")]],
    "investire": ["fiduciario", "kevin", [
        ("kevin", "Capo, ho duemila franchi. Li voglio raddoppiare."),
        ("fiduciario", "[whispering] Li pieghi a metà."),
        ("kevin", "No, serio. Crypto?"),
        ("fiduciario", "Giovanotto, io sposto i soldi degli altri da quarant'anni. Il segreto è che siano degli altri."),
        ("kevin", "[amazed] Questa me la tatuo."),
        ("fiduciario", "Fattura a trenta giorni.")]],
    "radar": ["bernasconi", "ornella", [
        ("ornella", "Bernasconi! Mi togli quel radar da davanti al grotto?"),
        ("bernasconi", "[officially] È un punto sensibile, signora."),
        ("ornella", "Sensibile sono io. I clienti frenano, guardano, e vanno a mangiare dalla concorrenza."),
        ("bernasconi", "[hesitating] La Loredana qui prende bene..."),
        ("ornella", "C'è l'ossobuco."),
        ("bernasconi", "[after a pause] Diciamo che per oggi ha finito il turno.")]],
    "buco": ["cantoniere", "ermes", [
        ("ermes", "Cosa fate?"),
        ("cantoniere", "Un buco."),
        ("ermes", "Era lì anche nel novantotto."),
        ("cantoniere", "[calmly] No, quello era per l'acqua. Questo è per la fibra."),
        ("ermes", "E dentro cosa ci mettete?"),
        ("cantoniere", "[thoughtful] Un cartello.")]],
}


def table():
    lines = []
    for who, by in LINES.items():
        for when, texts in by.items():
            for i, t in enumerate(texts, 1):
                m = re.match(r"@(\w+) ", t)
                d = {"id": f"npc_{who}_{when}_{i}", "who": who, "when": when, "text": t[m.end():] if m else t}
                if m:
                    d["place"] = m[1]
                lines.append(d)
    scenes = []
    for name, (a, b, said) in SCENES.items():
        scenes.append({"name": name, "who": [a, b], "lines": [{"id": f"npc_scena_{name}_{i}", "who": w, "text": t} for i, (w, t) in enumerate(said, 1)]})
    return {"names": {k: v[0] for k, v in WHO.items()}, "lines": lines, "scenes": scenes}


def faults(d):
    out, seen = [], set()
    for l in d["lines"] + [l for s in d["scenes"] for l in s["lines"]]:
        bare = re.sub(r"\[[^\]]*\]", "", l["text"])
        if not re.fullmatch(r"[a-z0-9_]+", l["id"]) or l["id"] in seen:
            out.append(l["id"] + ": id")
        seen.add(l["id"])
        if l["who"] not in WHO:
            out.append(l["id"] + ": who")
        if re.search(r"\d", bare):
            out.append(l["id"] + ": write numbers as words")
        if "[" in bare or "]" in bare or not bare.strip():
            out.append(l["id"] + ": brackets")
    for s in d["scenes"]:
        if any(l["who"] not in s["who"] for l in s["lines"]):
            out.append(s["name"] + ": who")
    for who, by in LINES.items():
        out += [f"{who}: nothing for {w}" for w in WHEN if not by.get(w)]
    return out


def sheet(d):
    every = d["lines"] + [l for s in d["scenes"] for l in s["lines"]]
    letters = sum(len(l["text"]) for l in every)
    out = ["# Le voci della gente: testi per ElevenLabs", "",
           f"{len(every)} battute, {len(WHO)} voci, circa {round(letters, -2)} caratteri in tutto. Ogni file si chiama come il nome in grassetto, per esempio `{every[0]['id']}.mp3`, e va "
           "nella cartella `voci` accanto a `TicinoDrive.exe` (anche in sottocartelle): il gioco lo trova da solo, senza una versione nuova. Finché un file manca, resta il sottotitolo.", "",
           "Le parole tra parentesi quadre sono istruzioni per la voce (Eleven v3) e non vengono lette. In *Voice Design* si può incollare la descrizione di ogni personaggio.", "",
           "Se il tempo è poco: per ogni personaggio cominciare da *Un'auto gli è appena passata vicinissima*, *Gli hanno suonato il clacson* e *Un passante a piedi si avvicina*, sono le battute che si sentono di più.", ""]
    for who, (name, how) in WHO.items():
        mine = [l for l in every if l["who"] == who]
        out += [f"## {name} ({len(mine)} battute)", "", how, ""]
        for when, title in WHEN.items():
            out += [f"### {title}", ""]
            for l in d["lines"]:
                if l["who"] == who and l["when"] == when:
                    out += [f"**{l['id']}**" + (f" (solo vicino a: {l['place'].replace('_', ' ')})" if "place" in l else ""), "", l["text"].replace("[", "\\["), ""]
        out += ["### Scenette a due", ""]
        for s in d["scenes"]:
            if who in s["who"]:
                other = [x for x in s["who"] if x != who][0]
                out += [f"*{s['name'].capitalize()}, con {WHO[other][0]}*", ""]
                for l in s["lines"]:
                    if l["who"] == who:
                        out += [f"**{l['id']}**", "", l["text"].replace("[", "\\["), ""]
                    else:
                        out += [f"> {WHO[other][0]}: {re.sub(r'\[[^\]]*\] *', '', l['text'])}", ""]
    return "\n".join(out)


if __name__ == "__main__":
    d = table()
    bad = faults(d)
    if bad:
        sys.exit("\n".join(bad))
    with open(os.path.join(HERE, "../game/people/lines.json"), "w") as f:
        json.dump(d, f, ensure_ascii=False, indent=0)
    p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "../../docs/npc_script.md")
    with open(p, "w") as f:
        f.write(sheet(d))
    print(len(d["lines"]), "lines,", len(d["scenes"]), "scenes")
