using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace MagliasinaLauncher.Core
{
    /// <summary>Every text of the launcher in the website's 9 languages: Italian and English here, the others in
    /// Lang/&lt;code>.txt (one "key=text" per line, checked by Lang/check.py; a missing text shows in English). The language
    /// is the one set in the settings, else the Windows display language, else English.</summary>
    public static class T
    {
        /// <summary>Code, name in the language itself, culture of the dates and numbers.</summary>
        public static readonly string[][] Languages =
        {
            new[] { "it", "Italiano", "it-CH" }, new[] { "en", "English", "en-GB" }, new[] { "de", "Deutsch", "de-CH" },
            new[] { "fr", "Français", "fr-CH" }, new[] { "es", "Español", "es-ES" }, new[] { "pt", "Português", "pt-BR" },
            new[] { "pl", "Polski", "pl-PL" }, new[] { "ru", "Русский", "ru-RU" }, new[] { "uk", "Українська", "uk-UA" },
        };

        public static string Lang { get; private set; } = "it";
        static Dictionary<string, string> other;      // the texts of Lang/<code>.txt, null for Italian and English

        /// <summary>The heading font (Archivo, Latin letters only) has no Polish or Cyrillic letters.</summary>
        public static bool OwnHeadingFont => Lang != "pl" && Lang != "ru" && Lang != "uk";

        public static void Use(string setting)
        {
            string l = setting;
            if (string.IsNullOrEmpty(l) || l == "auto")
                l = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName;
            var language = Languages.FirstOrDefault(x => x[0] == l) ?? Languages[1];
            other = language[0] == "it" || language[0] == "en" ? null : Load(language[0]);
            Lang = language[0];
            Culture = new CultureInfo(language[2]);
        }

        static Dictionary<string, string> Load(string lang)
        {
            var texts = new Dictionary<string, string>();
            using (var r = new StreamReader(typeof(T).Assembly.GetManifestResourceStream("MagliasinaLauncher.Lang." + lang + ".txt"), Encoding.UTF8))
                for (string line; (line = r.ReadLine()) != null;)
                {
                    int eq = line.IndexOf('=');
                    if (eq > 0) texts[line.Substring(0, eq)] = Regex.Replace(line.Substring(eq + 1), @"\\(.)", m => m.Groups[1].Value == "n" ? "\n" : m.Groups[1].Value);
                }
            return texts;
        }

        public static CultureInfo Culture { get; private set; } = new CultureInfo("it-CH");

        public static string Get(string key)
        {
            if (other != null && other.TryGetValue(key, out string text)) return text;
            if (Texts.TryGetValue(key, out var pair)) return Lang == "it" ? pair[0] : pair[1];
            return key;
        }

        public static string F(string key, params object[] args) => string.Format(Culture, Get(key), args);

        /// <summary>"2,1 GB" / "340 MB".</summary>
        public static string Size(long bytes)
        {
            if (bytes >= 1L << 30) return (bytes / (double)(1L << 30)).ToString("0.0", Culture) + Unit(" GB", " Go", " ГБ");
            if (bytes >= 1L << 20) return (bytes / (double)(1L << 20)).ToString("0", Culture) + Unit(" MB", " Mo", " МБ");
            return Math.Max(1, bytes / 1024).ToString(Culture) + Unit(" KB", " Ko", " КБ");
        }

        static string Unit(string usual, string french, string cyrillic) =>
            Lang == "fr" ? french : Lang == "ru" || Lang == "uk" ? cyrillic : usual;

        public static string Date(DateTime utc) =>
            utc.ToLocalTime().ToString("d MMMM yyyy", Culture);

        public static string Duration(TimeSpan t)
        {
            if (t.TotalSeconds < 60) return F("seconds", Math.Max(1, (int)t.TotalSeconds));
            if (t.TotalMinutes < 60) return F("minutes", (int)Math.Ceiling(t.TotalMinutes));
            return F("hours", (int)t.TotalHours, t.Minutes);
        }

        static readonly Dictionary<string, string[]> Texts = new Dictionary<string, string[]>
        {
            ["subtitle"] = new[] { "Mappa per BeamNG.drive", "A map for BeamNG.drive" },
            ["stable"] = new[] { "Stabile", "Stable" },
            ["nightly"] = new[] { "Nightly", "Nightly" },
            ["stable.hint"] = new[] { "La versione provata. Consigliata.", "The tested version. Recommended." },
            ["nightly.hint"] = new[] { "Le novità prima di tutti. Non ancora provata: può avere errori.",
                                        "The newest changes first. Not tested yet: it may have bugs." },
            ["crono"] = new[] { "Cronoscalate", "Hill climbs" },
            ["crono.title"] = new[] { "Cronoscalata Magliaso – Pura", "Hill climb Magliaso – Pura" },
            ["crono.race"] = new[] { "Gara", "Race" },
            ["crono.hint"] = new[] { "Ogni gara a tempo della mappa come livello a sé, solo con la sua strada: si carica in fretta e parti già sulla linea di partenza.",
                "Every time trial of the map as a level of its own, with only its road: it loads fast and you start on the start line." },
            ["crono.info"] = new[] { "Stessa strada e stessi checkpoint della mappa completa: i tempi vanno nelle stesse classifiche. Al via guida sul cerchio della gara (pochi metri davanti) per far partire il cronometro.",
                "Same road and checkpoints as the full map: your times go to the same leaderboards. At the start drive into the race marker (a few metres ahead) to start the clock." },
            ["crono.detail"] = new[] { "Versione del {0}  ·  {1}", "Version of {0}  ·  {1}" },
            ["crono.none"] = new[] { "Il livello della cronoscalata non è ancora pubblicato.", "The hill climb level is not published yet." },
            ["crono.bad"] = new[] { "Il file scaricato è danneggiato: riprova.", "The downloaded file is damaged: try again." },
            ["crono.btn.install"] = new[] { "Installa e gioca", "Install and play" },
            ["crono.weak"] = new[] { "La mappa principale non ti si carica o il gioco si chiude? Le cronoscalate sono molto più leggere: puoi sempre fare quelle.",
                                     "The main map does not load for you or the game closes? The hill climbs are much lighter: you can always drive those." },
            ["crono.done"] = new[] { "Livello installato.", "Level installed." },
            ["crono.remove"] = new[] { "Rimuovi questo livello", "Remove this level" },
            ["crono.remove.ask"] = new[] { "Rimuovere il livello di questa gara? La mappa completa e le altre gare restano.", "Remove the level of this race? The full map and the other races stay." },
            ["crono.removed"] = new[] { "Livello rimosso.", "Level removed." },
            ["crono.starting"] = new[] { "Il gioco parte sulla cronoscalata.", "The game starts on the hill climb." },
            ["crono.progress"] = new[] { "Download {0} di {1}", "Download {0} of {1}" },
            ["ticino"] = new[] { "Ticino (sperimentale)", "Ticino (experimental)" },
            ["ticino.hint"] = new[] { "Tutto il Canton Ticino in un livello. Sperimentale: lento da caricare, scatti, niente traffico.",
                                      "All of Canton Ticino in one level. Experimental: slow to load, stutters, no traffic." },
            ["ticino.warn"] = new[] { "Versione sperimentale. Servono circa 52 GB su disco e un PC potente. Il gioco può scattare quando carica le zone, le città si riempiono in 2-3 minuti, non c'è traffico IA e la minimappa è vuota. La mappa del Malcantone resta com'è: le due convivono.",
                                      "Experimental version. It needs about 52 GB of disk and a strong PC. The game can stutter while it loads zones, towns fill in over 2-3 minutes, there is no AI traffic and the minimap is empty. The Malcantone map stays as it is: both live side by side." },
            ["ticino.detail"] = new[] { "Nightly del {0}  ·  {1} zone  ·  {2}", "Nightly of {0}  ·  {1} zones  ·  {2}" },
            ["ticino.free"] = new[] { "{0} liberi sul disco", "{0} free on the disk" },
            ["ticino.none"] = new[] { "La nightly del Ticino non è ancora pubblicata.", "The Ticino nightly is not published yet." },
            ["ticino.page"] = new[] { "Pagina su GitHub", "Page on GitHub" },
            ["ticino.remove"] = new[] { "Rimuovi il Ticino", "Remove the Ticino" },
            ["ticino.remove.ask"] = new[] { "Rimuovere tutte le zone del Ticino e i suoi strumenti? La mappa del Malcantone resta.",
                                            "Remove every Ticino zone and its tools? The Malcantone map stays." },
            ["ticino.reinstall"] = new[] { "Controlla e ripara i file", "Check and repair the files" },
            ["ticino.folder"] = new[] { "Zone in: {0} (cambia)", "Zones in: {0} (change)" },
            ["ticino.folder.mods"] = new[] { "cartella mods del gioco", "the game's mods folder" },
            ["ticino.folder.pick"] = new[] { "Dove mettere le zone del Ticino (circa 52 GB)? Può essere un altro disco.",
                                             "Where to put the Ticino zones (about 52 GB)? It can be another disk." },
            ["ticino.install.ask"] = new[] { "Il Ticino scarica {0}. Puoi fermare il download e riprendere più tardi, riparte da dove era. Continuare?",
                                             "The Ticino downloads {0}. You can stop the download and go on later, it resumes where it stopped. Go on?" },
            ["ticino.dl.prepare"] = new[] { "Preparo il download…", "Getting the download ready…" },
            ["ticino.dl.check"] = new[] { "Controllo i file già presenti…", "Checking the files already there…" },
            ["ticino.dl.verify"] = new[] { "{0} di {1} · controllo il file", "{0} of {1} · checking the file" },
            ["ticino.dl.retry"] = new[] { "{0} di {1} · connessione interrotta, riprovo", "{0} of {1} · connection lost, trying again" },
            ["ticino.dl.finish"] = new[] { "Ultimi passaggi…", "Last steps…" },
            ["ticino.failed"] = new[] { "L'installazione del Ticino si è fermata: {0}", "The Ticino install stopped: {0}" },
            ["ticino.removing"] = new[] { "Tolgo le zone del Ticino…", "Removing the Ticino zones…" },
            ["ticino.removed"] = new[] { "Ticino rimosso.", "Ticino removed." },
            ["ticino.done"] = new[] { "Ticino installato. Premi Gioca.", "Ticino installed. Press Play." },
            ["ticino.notdone"] = new[] { "L'installazione non è finita. Premi di nuovo Installa per riprendere.",
                                         "The install did not finish. Press Install again to resume." },
            ["ticino.state.busy"] = new[] { "Installazione in corso", "Installing" },
            ["ticino.btn.busy"] = new[] { "In corso…", "Working…" },
            ["ticino.slow"] = new[] { "Il Ticino ci mette un po' a partire: 2-3 minuti dall'avvio al gioco, di più la prima volta.\n\nIn questo tempo la finestra del gioco può restare nera o ferma, e Windows può dire \"Non risponde\": è normale, non è un crash. Non chiuderla, aspetta.\n\nAnche dopo il caricamento il gioco si blocca per qualche secondo e le città si riempiono in 2-3 minuti.",
                                      "The Ticino takes a while to start: 2-3 minutes from launch to driving, longer the first time.\n\nMeanwhile the game window may stay black or frozen, and Windows may say \"Not responding\": that is normal, not a crash. Do not close it, just wait.\n\nRight after loading the game also freezes for a few seconds, and towns fill in over 2-3 minutes." },
            ["ticino.starting"] = new[] { "Il gioco parte nel Ticino (la prima volta ci mette un po'). Quando lo chiudi, le mod del Ticino si disattivano da sole.", "The game starts in the Ticino (the first time takes a while). When you close it, the Ticino mods turn off by themselves." },
            ["ticino.noinstaller"] = new[] { "Nella nightly del Ticino manca l'installatore.", "The Ticino nightly has no installer." },
            ["ticino.modsoff"] = new[] { "Non riesco ad attivare le mod del Ticino (mods\\db.json). Chiudi il gioco e riprova.", "The Ticino mods could not be turned on (mods\\db.json). Close the game and try again." },
            ["ticino.nozips"] = new[] { "I file del Ticino non sono più nella cartella mods. Rimettili (o rimetti i collegamenti alle loro cartelle), oppure premi «Controlla e ripara i file».", "The Ticino files are no longer in the mods folder. Put them back (or the links to their folders), or press «Check and repair the files»." },
            ["ticino.nostart"] = new[] { "Manca start_ticino.ps1: installa di nuovo il Ticino.", "start_ticino.ps1 is missing: install the Ticino again." },
            ["checking"] = new[] { "Cerco la versione più recente…", "Looking for the newest version…" },
            ["offline"] = new[] { "GitHub non risponde. Controlla la connessione a internet.",
                                  "GitHub does not answer. Check your internet connection." },
            ["retry"] = new[] { "Riprova", "Try again" },
            ["none.channel"] = new[] { "Al momento non c'è nessuna versione nightly.", "There is no nightly build right now." },

            ["state.none"] = new[] { "Non installata", "Not installed" },
            ["state.ok"] = new[] { "Installata e aggiornata", "Installed and up to date" },
            ["state.update"] = new[] { "C'è una versione nuova", "A new version is available" },
            ["state.other"] = new[] { "Installata: {0}", "Installed: {0}" },
            ["state.verifying"] = new[] { "Controllo i file già presenti…", "Checking the files already there…" },
            ["released"] = new[] { "Uscita il {0}", "Released {0}" },
            ["download.size"] = new[] { "Download: {0}", "Download: {0}" },
            ["download.left"] = new[] { "Download: ancora {0} di {1} (riprende da dove si era fermato)", "Download: {0} of {1} left (goes on where it stopped)" },
            ["zips"] = new[] { "{0} file", "{0} files" },

            ["btn.install"] = new[] { "Installa", "Install" },
            ["btn.update"] = new[] { "Aggiorna", "Update" },
            ["btn.switch"] = new[] { "Installa questa versione", "Install this version" },
            ["btn.play"] = new[] { "Gioca", "Play" },
            ["btn.cancel"] = new[] { "Annulla", "Cancel" },
            ["play.old"] = new[] { "Gioca con la versione installata ({0})", "Play the installed version ({0})" },

            ["dl.progress"] = new[] { "{0} di {1}", "{0} of {1}" },
            ["dl.speed"] = new[] { "{0}/s · ancora {1}", "{0}/s · {1} left" },
            ["dl.estimating"] = new[] { "calcolo il tempo rimanente…", "working out the time left…" },
            ["dl.file"] = new[] { "File {0} di {1}: {2}", "File {0} of {1}: {2}" },
            ["dl.verify"] = new[] { "Controllo che il file sia intero…", "Checking the file is complete…" },
            ["dl.finish"] = new[] { "Metto la mappa nella cartella mods…", "Putting the map into the mods folder…" },
            ["dl.done"] = new[] { "Fatto! La mappa è installata.", "Done! The map is installed." },
            ["dl.cancelled"] = new[] { "Download fermato. Riprende da dove era quando premi di nuovo.",
                                       "Download stopped. It goes on from where it was when you press again." },
            ["dl.failed"] = new[] { "Il download non è riuscito: {0}", "The download failed: {0}" },
            ["dl.space"] = new[] { "Non c'è abbastanza spazio sul disco: servono {0}, liberi {1}.",
                                   "Not enough disk space: {0} needed, {1} free." },
            ["dl.badhash"] = new[] { "Il file scaricato è rovinato. Riprova.", "The downloaded file is damaged. Try again." },

            ["game.running"] = new[] { "Chiudi BeamNG.drive prima di installare.", "Close BeamNG.drive before installing." },
            ["game.missing"] = new[] { "BeamNG.drive non trovato", "BeamNG.drive not found" },
            ["game.found"] = new[] { "BeamNG.drive", "BeamNG.drive" },
            ["nogame.title"] = new[] { "Ti serve BeamNG.drive", "You need BeamNG.drive" },
            ["nogame.text"] = new[] {
                "MagliasinaNG è una mappa per il gioco BeamNG.drive, non un gioco a sé. Su questo PC BeamNG.drive non c'è: per giocare devi prima comprarlo e installarlo da Steam.",
                "MagliasinaNG is a map for the game BeamNG.drive, not a game of its own. BeamNG.drive is not on this PC: to play you first have to buy it and install it from Steam." },
            ["nogame.text2"] = new[] {
                "Quando il gioco è installato, riapri il launcher e premi di nuovo: la mappa si installa e parte da sola.",
                "Once the game is installed, open the launcher again and press the button again: the map installs and starts by itself." },
            ["nogame.steam"] = new[] { "Compra BeamNG.drive su Steam", "Buy BeamNG.drive on Steam" },
            ["nogame.browse"] = new[] { "Ho già il gioco: scegli la cartella", "I have the game: choose its folder" },
            ["nogame.close"] = new[] { "Chiudi", "Close" },
            ["nogame.found"] = new[] { "BeamNG.drive trovato. Ora premi di nuovo il pulsante.", "BeamNG.drive found. Now press the button again." },
            ["game.starting"] = new[] { "BeamNG.drive si avvia… La prima volta dopo un aggiornamento la mappa ci mette circa 10 minuti a caricare.",
                                        "BeamNG.drive is starting… The first time after an update the map takes about 10 minutes to load." },
            ["game.start.failed"] = new[] { "Non riesco ad avviare il gioco: {0}", "The game could not be started: {0}" },
            ["mods.folder"] = new[] { "Cartella mods", "Mods folder" },

            ["news"] = new[] { "Novità", "What's new" },
            ["news.empty"] = new[] { "Nessuna nota per questa versione.", "No notes for this version." },
            ["news.english"] = new[] { "Le note delle versioni sono in inglese.", "" },

            ["settings"] = new[] { "Impostazioni", "Settings" },
            ["settings.close"] = new[] { "Chiudi", "Close" },
            ["settings.language"] = new[] { "Lingua", "Language" },
            ["settings.lang.auto"] = new[] { "Come Windows", "Same as Windows" },
            ["settings.game"] = new[] { "Cartella del gioco BeamNG.drive", "BeamNG.drive game folder" },
            ["settings.user"] = new[] { "Cartella utente di BeamNG (dove sta la cartella mods)",
                                        "BeamNG user folder (the one with the mods folder)" },
            ["settings.auto"] = new[] { "Trovata da sola", "Found automatically" },
            ["settings.browse"] = new[] { "Cambia…", "Change…" },
            ["settings.reset"] = new[] { "Automatica", "Automatic" },
            ["settings.openmap"] = new[] { "Con «Gioca» apri subito la mappa Malcantone", "«Play» opens the Malcantone map straight away" },
            ["settings.stats"] = new[] { "Invia statistiche anonime d'uso (Google Analytics)", "Send anonymous usage statistics (Google Analytics)" },
            ["stats.notice"] = new[] { "Il launcher conta in modo anonimo aperture, installazioni e avvii del gioco con Google Analytics, per sapere quante persone lo usano. Nessun dato personale. Puoi spegnerlo nelle Impostazioni.",
                                       "The launcher anonymously counts openings, installs and game starts with Google Analytics, to know how many people use it. No personal data. You can turn it off in Settings." },
            ["settings.perf"] = new[] { "Invia dati anonimi sulle prestazioni (FPS, memoria, crash)", "Send anonymous performance data (FPS, memory, crashes)" },
            ["perf.what"] = new[] { "Che cosa viene inviato", "What is sent" },
            ["perf.title"] = new[] { "Vuoi inviare dati anonimi sulle prestazioni?", "Send anonymous performance data?" },
            ["perf.text"] = new[] { "Servono a capire su quali computer la mappa va bene, dove rallenta e perché si chiude, così posso sistemarla. Vengono misurati solo sulle mappe MagliasinaNG e inviati quando chiudi il gioco.",
                                    "They show on which computers the map runs well, where it slows down and why it closes, so I can fix it. They are measured only on the MagliasinaNG maps and sent when you close the game." },
            ["perf.yes.list"] = new[] { "Si inviano: scheda video, processore, RAM e versione di Windows; impostazioni grafiche; FPS, scatti e memoria usata, anche per zona della mappa; tempo di caricamento; se il gioco è andato in crash e che tipo di errori ha scritto; versioni di gioco, mappa e launcher; quante mod sono installate.",
                                        "Sent: graphics card, processor, RAM and Windows version; graphics settings; FPS, stutters and memory used, also by area of the map; loading time; whether the game crashed and which kinds of errors it wrote; versions of the game, map and launcher; how many mods are installed." },
            ["perf.no.list"] = new[] { "Mai inviati: nome, account, cartelle, file, nomi delle mod, un codice del tuo PC. L'indirizzo IP non viene salvato.",
                                       "Never sent: your name, accounts, folders, files, names of mods, a code of your PC. Your IP address is not stored." },
            ["perf.change"] = new[] { "Puoi cambiare idea quando vuoi nelle Impostazioni.", "You can change your mind at any time in Settings." },
            ["perf.yes"] = new[] { "Sì, invia", "Yes, send" },
            ["perf.no"] = new[] { "No, grazie", "No, thanks" },
            ["perf.show"] = new[] { "Mostra i dati esatti", "Show the exact data" },
            ["perf.hide"] = new[] { "Nascondi i dati", "Hide the data" },
            ["perf.data.last"] = new[] { "L'ultimo invio, parola per parola:", "The last data sent, word for word:" },
            ["perf.data.example"] = new[] { "Esempio con i componenti del tuo PC (i numeri della partita sono inventati):", "Example with your PC's parts (the numbers of the game are made up):" },
            ["stats.ok"] = new[] { "Ok", "OK" },
            ["stats.off"] = new[] { "Spegni", "Turn off" },
            ["author"] = new[] { "Creato da wintrymichi (Michele Beccarini)", "Made by wintrymichi (Michele Beccarini)" },
            ["author.tip"] = new[] { "@beamng.ticino su Instagram", "@beamng.ticino on Instagram" },
            ["crash.title"] = new[] { "BeamNG.drive si è chiuso all'improvviso", "BeamNG.drive closed unexpectedly" },
            ["crash.text"] = new[] { "Succede spesso quando la scheda video non ha abbastanza memoria. Prova con la grafica al minimo: puoi tornare a quella di prima dalle Impostazioni.",
                                     "This often happens when the graphics card runs out of memory. Try the lowest graphics: you can go back to your settings in Settings." },
            ["crash.crono"] = new[] { "Se la mappa principale continua a non partire, prova la scheda Cronoscalate: sono molto più leggere.",
                                      "If the main map still does not start, try the Hill climbs tab: they are much lighter." },
            ["crash.lowest"] = new[] { "Grafica al minimo", "Lowest graphics" },
            ["crash.close"] = new[] { "Chiudi", "Close" },
            ["gfx.label"] = new[] { "Grafica di BeamNG.drive", "BeamNG.drive graphics" },
            ["gfx.hint"] = new[] { "Se il gioco si chiude da solo mentre carica o guida, metti la grafica al minimo. Le impostazioni di prima restano salvate.",
                                   "If the game closes by itself while loading or driving, set the lowest graphics. Your settings of before are kept." },
            ["gfx.lowest"] = new[] { "Metti la grafica al minimo", "Set the lowest graphics" },
            ["gfx.restore"] = new[] { "Torna alla grafica di prima", "Restore my graphics" },
            ["gfx.done"] = new[] { "Grafica al minimo impostata. Avvia il gioco: se va bene, puoi alzarla un po' alla volta nelle opzioni del gioco.",
                                   "Lowest graphics set. Start the game: if it runs fine, raise it a step at a time in the game's options." },
            ["gfx.restored"] = new[] { "Grafica di prima ripristinata.", "Your graphics settings are back." },
            ["gfx.failed"] = new[] { "Non riesco a cambiare la grafica: {0}", "The graphics could not be changed: {0}" },
            ["game.running.graphics"] = new[] { "Chiudi BeamNG.drive prima di cambiare la grafica.", "Close BeamNG.drive before changing the graphics." },
            ["settings.nightly"] = new[] { "Usa la nightly: le novità prima di tutti, non ancora provate (può avere errori)",
                                           "Use the nightly: the news first, not tested yet (it may have bugs)" },
            ["settings.autoupdate"] = new[] { "Scarica da solo le nuove versioni quando apro il launcher",
                                              "Download new versions by itself when I open the launcher" },
            ["settings.openmods"] = new[] { "Apri la cartella mods", "Open the mods folder" },
            ["settings.remove"] = new[] { "Togli la mappa dal PC", "Remove the map from this PC" },
            ["settings.remove.ask"] = new[] { "Tolgo la mappa Malcantone dalla cartella mods ({0})? La puoi scaricare di nuovo quando vuoi.",
                                              "Remove the Malcantone map from the mods folder ({0})? You can download it again at any time." },
            ["settings.removed"] = new[] { "Mappa tolta dal PC.", "Map removed from this PC." },
            ["settings.pick.game"] = new[] { "Scegli la cartella dove è installato BeamNG.drive (quella con Bin64).",
                                             "Choose the folder BeamNG.drive is installed in (the one with Bin64)." },
            ["settings.pick.user"] = new[] { "Scegli la cartella utente di BeamNG (quella con mods e settings).",
                                             "Choose the BeamNG user folder (the one with mods and settings)." },
            ["settings.bad.game"] = new[] { "In questa cartella non c'è BeamNG.drive (manca Bin64\\BeamNG.drive.x64.exe).",
                                            "BeamNG.drive is not in this folder (no Bin64\\BeamNG.drive.x64.exe)." },


            ["spawn.label"] = new[] { "Parti da", "Start at" },
            ["spawn.last"] = new[] { "Come l'ultima volta", "Same as last time" },
            ["spawn.mid"] = new[] { "A metà salita verso Pura", "Halfway up to Pura" },
            ["spawn.pura"] = new[] { "Pura (in cima alla Cantonale)", "Pura (top of the Cantonale)" },

            ["state.held"] = new[] { "Installata: {0} (scelta tua)", "Installed: {0} (your choice)" },
            ["prev.link"] = new[] { "Torna alla versione precedente ({0})", "Back to the previous version ({0})" },
            ["prev.ask"] = new[] { "Torno a {0}? La versione {1} resta sul PC: puoi tornarci da qui o dalle Impostazioni.",
                                   "Go back to {0}? Version {1} stays on this PC: you can switch back here or in Settings." },
            ["prev.done"] = new[] { "Sei tornato a {0}. Il launcher non la aggiorna da solo finché non installi tu un'altra versione.",
                                    "You are back on {0}. The launcher will not update it by itself until you install another version." },
            ["prev.none"] = new[] { "La versione precedente non è più sul PC.", "The previous version is no longer on this PC." },
            ["prev.failed"] = new[] { "Non riesco a tornare alla versione precedente: {0}", "Could not go back to the previous version: {0}" },

            ["others.warn"] = new[] { "Attivi anche {0} mod che cambiano la mappa (overlay di prova): disattivali",
                                      "{0} other mods that change the map are on (test overlays): turn them off" },
            ["others.done"] = new[] { "Disattivati anche: {0}.", "Also turned off: {0}." },
            ["others.label"] = new[] { "Altri mod che cambiano la mappa", "Other mods that change the map" },
            ["others.hint"] = new[] { "Overlay di prova (zz_mng_…) e altri zip con dentro la mappa Malcantone. Ogni installazione li disattiva da sola, così la mappa nuova non si mescola con file fatti per una versione vecchia. Si riaccendono dal gestore mod del gioco.",
                                      "Test overlays (zz_mng_…) and other zips with the Malcantone map inside. Every install turns them off by itself, so the new map never mixes with files made for an old version. Turn them back on in the game's mod manager." },
            ["others.none"] = new[] { "Nessuno.", "None." },
            ["others.on"] = new[] { "acceso", "on" },
            ["others.off"] = new[] { "spento", "off" },
            ["others.button"] = new[] { "Disattivali", "Turn them off" },

            ["link.report"] = new[] { "Segnala un problema", "Report a problem" },
            ["link.site"] = new[] { "Sito", "Website" },
            ["link.news"] = new[] { "Notizie sul sito", "News on the website" },
            ["link.donate"] = new[] { "Dona con PayPal", "Donate with PayPal" },

            ["gfx.hint2"] = new[] { "I preset del gioco (gli stessi del suo menu). Valgono dal prossimo avvio. Le impostazioni di prima restano salvate: «Torna alla grafica di prima» le rimette.",
                                    "The game's own presets (as in its menu). They apply from the next start. Your settings of before are kept: «Restore my graphics» puts them back." },
            ["gfx.p.lowest"] = new[] { "Minimo", "Lowest" },
            ["gfx.p.low"] = new[] { "Basso", "Low" },
            ["gfx.p.normal"] = new[] { "Medio", "Medium" },
            ["gfx.p.ultra"] = new[] { "Ultra", "Ultra" },
            ["gfx.p.ram16"] = new[] { "PC con 16 GB di RAM", "PC with 16 GB of RAM" },
            ["gfx.ramhint"] = new[] { "«PC con 16 GB di RAM»: grafica bassa, oggetti lontani più semplici, niente erba, meno auto nel traffico (3 in giro, 6 parcheggiate) e i modelli semplici del traffico. Chiudi browser e altri programmi prima di giocare.",
                                      "«PC with 16 GB of RAM»: low graphics, simpler far objects, no grass, less traffic (3 driving, 6 parked) and the game's simple traffic models. Close the browser and other programs before playing." },
            ["gfx.preset.done"] = new[] { "Grafica «{0}» impostata. Vale dal prossimo avvio del gioco.", "Graphics «{0}» set. It applies from the next start of the game." },

            ["ver.label"] = new[] { "Versioni della mappa", "Map versions" },
            ["ver.keep"] = new[] { "Tieni sul PC la versione precedente, per tornare indietro senza scaricarla", "Keep the previous version on this PC, to go back without downloading it" },
            ["ver.keep.size"] = new[] { "Tieni sul PC la versione precedente, per tornare indietro senza scaricarla (ora occupa {0})", "Keep the previous version on this PC, to go back without downloading it (now {0})" },
            ["ver.drop.ask"] = new[] { "Cancello la versione precedente ({0}, {1}) dal PC?", "Delete the previous version ({0}, {1}) from this PC?" },
            ["ver.prev"] = new[] { "Versione precedente sul PC: {0}", "Previous version on this PC: {0}" },
            ["ver.prev.none"] = new[] { "Versione precedente sul PC: nessuna (arriva con il prossimo aggiornamento)", "Previous version on this PC: none (kept from the next update on)" },
            ["ver.prev.button"] = new[] { "Torna a questa", "Go back to it" },
            ["ver.other"] = new[] { "Oppure installa un'altra versione da GitHub (resta quella finché non ne scegli un'altra):", "Or install another version from GitHub (it stays until you choose another one):" },
            ["ver.install"] = new[] { "Installa", "Install" },
            ["ver.installed"] = new[] { "{0}  (installata)", "{0}  (installed)" },
            ["ver.same"] = new[] { "È già la versione installata.", "That is the installed version already." },
            ["verify.button"] = new[] { "Controlla i file della mappa", "Check the map files" },
            ["verify.running"] = new[] { "Controllo… {0} %", "Checking… {0} %" },
            ["verify.ok"] = new[] { "Tutti i file sono intatti.", "Every file is intact." },
            ["verify.bad"] = new[] { "{0} è rovinato o cambiato: premi «Installa» per scaricarlo di nuovo.", "{0} is damaged or changed: press «Install» to download it again." },
            ["verify.none"] = new[] { "Nessuna mappa installata dal launcher.", "No map installed by the launcher." },

            ["report.title"] = new[] { "Segnala un problema", "Report a problem" },
            ["report.intro"] = new[] { "Il launcher prepara uno zip sul Desktop con i log del gioco e del launcher, le impostazioni grafiche, la lista dei mod e le caratteristiche del PC (Windows, RAM, scheda video), poi apre una segnalazione su GitHub già compilata (serve un account GitHub). Lì trascini lo zip. Il launcher non invia niente da solo; lo zip contiene i percorsi delle cartelle del PC, guardalo prima se vuoi.",
                                       "The launcher makes a zip on the Desktop with the game's and the launcher's logs, the graphics settings, the list of mods and the PC (Windows, RAM, graphics card), then opens a GitHub issue already filled in (a GitHub account is needed). There you drag the zip in. The launcher sends nothing by itself; the zip holds the folder paths of this PC, look at it first if you like." },
            ["report.ask"] = new[] { "Cosa è successo? Dove sulla mappa?", "What happened? Where on the map?" },
            ["report.shots"] = new[] { "Allega gli ultimi 3 screenshot del gioco", "Attach the newest 3 screenshots of the game" },
            ["report.go"] = new[] { "Prepara la segnalazione", "Prepare the report" },
            ["report.show"] = new[] { "Mostra lo zip", "Show the zip" },
            ["report.working"] = new[] { "Preparo lo zip…", "Making the zip…" },
            ["report.done"] = new[] { "Fatto: {0} è sul Desktop. Si è aperta la pagina di GitHub: trascina lo zip nel riquadro del testo e premi «Create».",
                                      "Done: {0} is on the Desktop. The GitHub page is open: drag the zip into the text box and press «Create»." },
            ["report.failed"] = new[] { "Non riesco a preparare la segnalazione: {0}", "The report could not be made: {0}" },

            ["self.updating"] = new[] { "Aggiorno il launcher alla versione {0}…", "Updating the launcher to version {0}…" },
            ["self.failed"] = new[] { "Il launcher non si è potuto aggiornare: {0}", "The launcher could not update itself: {0}" },
            ["self.updated"] = new[] { "Launcher aggiornato alla versione {0}.", "Launcher updated to version {0}." },
            ["launcher"] = new[] { "Launcher {0}", "Launcher {0}" },
            ["website"] = new[] { "Sito", "Website" },
            ["already.open"] = new[] { "Il launcher è già aperto.", "The launcher is already open." },
            ["error"] = new[] { "Errore", "Error" },

            ["seconds"] = new[] { "{0} s", "{0} s" },
            ["minutes"] = new[] { "{0} min", "{0} min" },
            ["hours"] = new[] { "{0} h {1} min", "{0} h {1} min" },

            ["board.button"] = new[] { "Classifiche", "Leaderboards" },
            ["board.title"] = new[] { "Classifiche delle prove a tempo", "Time trial leaderboards" },
            ["board.intro"] = new[] { "Guida in free roam una delle prove a tempo della mappa (Magliaso-Pura, Penudria, Astano-Banco, Giro dei villaggi): il tempo finito resta sul tuo PC e, se scegli un nickname qui sotto, il launcher lo manda alla classifica. Ogni pilota conta con il suo tempo migliore.",
                                      "Drive one of the map's time trials in free roam (Magliaso-Pura, Penudria, Astano-Banco, villages tour): the finished time stays on your PC and, if you choose a nickname below, the launcher sends it to the leaderboard. Each driver counts with their best time." },
            ["board.col.rank"] = new[] { "POS.", "POS." },
            ["board.col.driver"] = new[] { "PILOTA", "DRIVER" },
            ["board.col.time"] = new[] { "TEMPO", "TIME" },
            ["board.col.gap"] = new[] { "DISTACCO", "GAP" },
            ["board.col.car"] = new[] { "AUTO", "CAR" },
            ["board.col.class"] = new[] { "CL.", "CL." },
            ["board.col.date"] = new[] { "DATA", "DATE" },
            ["board.refresh"] = new[] { "Aggiorna", "Refresh" },
            ["board.route"] = new[] { "Percorso", "Route" },
            ["board.class"] = new[] { "Classe dell'auto", "Car class" },
            ["board.class.all"] = new[] { "Tutte le classi", "All classes" },
            ["board.class.D"] = new[] { "Economiche", "Economy" },
            ["board.class.C"] = new[] { "Normali", "Standard" },
            ["board.class.B"] = new[] { "Sportive", "Sports" },
            ["board.class.A"] = new[] { "Alte prestazioni", "High performance" },
            ["board.class.S"] = new[] { "Supersportive", "Super sports" },
            ["board.class.X"] = new[] { "Modificate", "Modified" },
            ["board.fwd"] = new[] { "andata", "forward" },
            ["board.rev"] = new[] { "al contrario", "reverse" },
            ["board.drivers"] = new[] { "{0} piloti", "{0} drivers" },
            ["board.drivers1"] = new[] { "1 pilota", "1 driver" },
            ["board.recoveries"] = new[] { "({0} recuperi)", "({0} recoveries)" },
            ["board.recoveries1"] = new[] { "(1 recupero)", "(1 recovery)" },
            ["board.loading"] = new[] { "Carico la classifica…", "Loading the leaderboard…" },
            ["board.empty"] = new[] { "Ancora nessun tempo qui. Il primo può essere il tuo.", "No times here yet. The first one can be yours." },
            ["board.offline"] = new[] { "Il server delle classifiche non risponde. Riprova più tardi.", "The leaderboard server does not answer. Try again later." },
            ["board.closed"] = new[] { "Le classifiche non sono ancora aperte. I tempi che guidi vengono comunque salvati sul PC e partiranno appena apriranno.",
                                       "The leaderboards are not open yet. The times you drive are kept on your PC anyway and go out as soon as they open." },
            ["board.mine.none"] = new[] { "Nessun tempo salvato su questo PC. Serve la versione della mappa con le classifiche (v3.5 o più recente).",
                                          "No times kept on this PC. It needs the map version with the leaderboards (v3.5 or newer)." },
            ["board.mine.count"] = new[] { "{0} tempi salvati su questo PC.", "{0} times kept on this PC." },
            ["board.mine.best"] = new[] { "Il tuo migliore qui: {0} con {1} (classe {2}).", "Your best here: {0} with {1} (class {2})." },
            ["board.nick"] = new[] { "Il tuo nickname", "Your nickname" },
            ["board.nick.save"] = new[] { "Salva", "Save" },
            ["board.nick.ok"] = new[] { "Fatto: corri come «{0}».", "Done: you race as «{0}»." },
            ["board.send"] = new[] { "Manda i miei tempi alle classifiche", "Send my times to the leaderboards" },
            ["board.send.off"] = new[] { "Invio spento: i nuovi tempi restano solo sul PC.", "Sending is off: new times stay on your PC only." },
            ["board.saving"] = new[] { "Salvo…", "Saving…" },
            ["board.sync.none"] = new[] { "Nessun tempo nuovo da mandare.", "No new times to send." },
            ["board.sync.done"] = new[] { "Tempi mandati alla classifica: {0}.", "Times sent to the leaderboard: {0}." },
            ["board.sync.refused"] = new[] { "Scartati: {0} ({1}).", "Refused: {0} ({1})." },
            ["board.err.nickname_format"] = new[] { "Il nickname deve avere da 3 a 20 caratteri: lettere, numeri, spazio, _ . -", "The nickname needs 3 to 20 characters: letters, digits, space, _ . -" },
            ["board.err.nickname_taken"] = new[] { "Questo nickname è già preso. Scegline un altro.", "This nickname is taken. Choose another one." },
            ["board.err.nickname_not_allowed"] = new[] { "Questo nickname non è permesso.", "This nickname is not allowed." },
            ["board.err.banned"] = new[] { "Questo nickname è stato escluso dalle classifiche.", "This nickname was excluded from the leaderboards." },
            ["board.err.network"] = new[] { "Il server delle classifiche non risponde: riprovo più tardi.", "The leaderboard server does not answer: trying again later." },
            ["board.err.no_server"] = new[] { "Le classifiche non sono ancora aperte.", "The leaderboards are not open yet." },
            ["board.err.player_key"] = new[] { "Il server non riconosce questo launcher.", "The server does not recognise this launcher." },
            ["board.err.other"] = new[] { "Errore del server: {0}", "Server error: {0}" },
            ["board.why.too_fast"] = new[] { "tempo impossibile", "impossible time" },
            ["board.why.split_speed"] = new[] { "intertempo impossibile", "impossible split" },
            ["board.why.slow_motion"] = new[] { "rallentatore", "slow motion" },
            ["board.why.teleport"] = new[] { "teletrasporto", "teleport" },
            ["board.why.car_changed"] = new[] { "auto cambiata durante la prova", "car changed during the run" },
            ["board.why.editor"] = new[] { "editor aperto", "editor open" },
            ["board.why.checksum"] = new[] { "file dei tempi modificato", "times file edited" },
            ["board.why.route"] = new[] { "percorso sconosciuto", "unknown route" },

            ["online.button"] = new[] { "Online", "Online" },
            ["online.strip.live"] = new[] { "Server online", "Server online" },
            ["online.strip.asking"] = new[] { "Server ufficiale", "Official server" },
            ["online.strip.off"] = new[] { "Server offline", "Server offline" },
            ["online.strip.title"] = new[] { "Gioca online", "Play online" },
            ["online.strip.sub"] = new[] { "Il server ufficiale BeamMP di MagliasinaNG", "MagliasinaNG's official BeamMP server" },
            ["online.strip.empty"] = new[] { "Nessuno in pista: entra per primo!", "Nobody on the road: be the first!" },
            ["online.strip.players"] = new[] { "{0} giocatori in pista", "{0} players on the road" },
            ["online.strip.players1"] = new[] { "1 giocatore in pista", "1 player on the road" },
            ["online.strip.go"] = new[] { "Gioca online", "Play online" },
            ["online.title"] = new[] { "Gioca online", "Play online" },
            ["online.intro"] = new[] { "Il server ufficiale di MagliasinaNG gira con BeamMP, la mod multigiocatore gratuita di BeamNG.drive. «Gioca online» fa tutto da solo: installa BeamMP se manca, avvia il gioco ed entra nel server.",
                "The official MagliasinaNG server runs on BeamMP, the free multiplayer mod for BeamNG.drive. «Play online» does everything by itself: it installs BeamMP if it is missing, starts the game and joins the server." },
            ["online.checking"] = new[] { "Chiedo al server…", "Asking the server…" },
            ["online.on"] = new[] { "Online · {0} ms", "Online · {0} ms" },
            ["online.off"] = new[] { "Offline", "Offline" },
            ["online.off.text"] = new[] { "Il server non risponde in questo momento. Riprovo ogni 15 secondi.", "The server does not answer right now. Trying again every 15 seconds." },
            ["online.players"] = new[] { " giocatori online di {0}",
                " players online of {0}" },
            ["online.players.none"] = new[] { "Nessuno in pista adesso.", "Nobody on the road right now." },
            ["online.map"] = new[] { "Mappa sul server", "Map on the server" },
            ["online.map.yours"] = new[] { "La tua: {0}", "Yours: {0}" },
            ["online.map.none"] = new[] { "non installata", "not installed" },
            ["online.map.same"] = new[] { "Hai la stessa versione del server: il BeamMP Launcher non deve scaricarla di nuovo.", "You have the same version as the server: the BeamMP Launcher does not need to download it again." },
            ["online.map.diff"] = new[] { "Il server usa {0}, tu hai {1}. Per giocare online il BeamMP Launcher scaricherà la versione del server ({2}).",
                                          "The server uses {0}, you have {1}. To play online the BeamMP Launcher will download the server's version ({2})." },
            ["online.map.notyet"] = new[] { "Il server usa {0} e tu non hai la mappa installata: per giocare online il BeamMP Launcher scaricherà le mod del server ({1}).",
                                            "The server uses {0} and you do not have the map installed: to play online the BeamMP Launcher will download the server's mods ({1})." },
            ["online.map.diff2"] = new[] { "Il server usa {0}, tu hai {1}. Per giocare online il BeamMP Launcher scaricherà le mod del server ({2}).",
                                           "The server uses {0}, you have {1}. To play online the BeamMP Launcher will download the server's mods ({2})." },
            ["online.map.install"] = new[] { "Installa {0}", "Install {0}" },
            ["online.map.unknown"] = new[] { "Il server non dice che versione della mappa usa.", "The server does not say which map version it uses." },
            ["online.beammp"] = new[] { "BeamMP", "BeamMP" },
            ["online.beammp.found"] = new[] { "BeamMP Launcher trovato", "BeamMP Launcher found" },
            ["online.beammp.missing"] = new[] { "BeamMP non è installato su questo PC: «Gioca online» lo scarica da solo dal sito ufficiale di BeamMP (gratis, circa 8 MB).",
                "BeamMP is not installed on this PC: «Play online» downloads it by itself from BeamMP's official site (free, about 8 MB)." },
            ["online.beammp.get"] = new[] { "Sito di BeamMP",
                "BeamMP's site" },
            ["online.beammp.pick"] = new[] { "L'ho già: scegli BeamMP-Launcher.exe", "I have it: pick BeamMP-Launcher.exe" },
            ["online.beammp.bad"] = new[] { "Questo non è BeamMP-Launcher.exe.", "This is not BeamMP-Launcher.exe." },
            ["online.players.one"] = new[] { " giocatore online di {0}", " player online of {0}" },
            ["online.count.tip"] = new[] { "{0} giocatori sul server ufficiale adesso", "{0} players on the official server right now" },
            ["online.beammp.auto"] = new[] { "Installa BeamMP adesso", "Install BeamMP now" },
            ["online.beammp.installing"] = new[] { "Scarico BeamMP dal sito ufficiale… {0}", "Downloading BeamMP from its official site… {0}" },
            ["online.beammp.checking"] = new[] { "Controllo la firma di BeamMP…", "Checking BeamMP's signature…" },
            ["online.beammp.installed"] = new[] { "BeamMP installato.", "BeamMP installed." },
            ["online.beammp.failed"] = new[] { "Non sono riuscito a installare BeamMP ({0}). Scaricalo dal sito di BeamMP, oppure scegli BeamMP-Launcher.exe se ce l'hai già.",
                                               "Could not install BeamMP ({0}). Get it from BeamMP's site, or pick BeamMP-Launcher.exe if you have it already." },
            ["online.name"] = new[] { "Il tuo nome", "Your name" },
            ["online.name.saved"] = new[] { "Salvato.", "Saved." },
            ["online.name.empty"] = new[] { "Scegli un nome (3-20 caratteri).", "Choose a name (3-20 characters)." },
            ["online.name.spaces"] = new[] { "Niente spazi all'inizio, alla fine o doppi.", "No spaces at the start, at the end or twice in a row." },
            ["online.name.length"] = new[] { "Da 3 a 20 caratteri.", "3 to 20 characters." },
            ["online.name.chars"] = new[] { "Solo lettere, cifre, spazio, _ - .", "Only letters, digits, space, _ - ." },
            ["online.guest"] = new[] { "Se non hai fatto l'accesso a BeamMP, entra come ospite", "If you are not logged in to BeamMP, join as a guest" },
            ["online.name.note"] = new[] { "Sul server BeamMP mostra il nome del tuo account BeamMP; gli ospiti ricevono da BeamMP un nome automatico (guest…), che non si può scegliere. Per giocare col tuo nome crea un account gratuito su beammp.com e accedi una volta nel gioco: BeamMP lo ricorda.",
                                         "On the server BeamMP shows the name of your BeamMP account; guests get an automatic name from BeamMP (guest…), which cannot be chosen. To play with your own name make a free account on beammp.com and log in once in the game: BeamMP remembers it." },
            ["online.address"] = new[] { "Indirizzo del server", "Server address" },
            ["online.copy"] = new[] { "Copia indirizzo", "Copy address" },
            ["online.copied"] = new[] { "Indirizzo copiato.", "Address copied." },
            ["online.play"] = new[] { "Gioca online", "Play online" },
            ["online.how"] = new[] { "Se il gioco non entra da solo nel server: Multiplayer, «Direct Connect» (o cerca «{0}» nella lista dei server) e inserisci {1}.",
                "If the game does not join the server by itself: Multiplayer, «Direct Connect» (or look for «{0}» in the server list) and enter {1}." },
            ["online.preparing"] = new[] { "Preparo la mappa per BeamMP: copio {0}… {1} %", "Preparing the map for BeamMP: copying {0}… {1} %" },
            ["online.checking.zip"] = new[] { "Preparo la mappa per BeamMP: controllo {0}… {1} %", "Preparing the map for BeamMP: checking {0}… {1} %" },
            ["online.damaged"] = new[] { "{0} nella cartella mods è danneggiato: lo scaricherà il BeamMP Launcher. Per sistemarlo: Impostazioni, «Controlla i file della mappa».",
                                         "{0} in the mods folder is damaged: the BeamMP Launcher will download it. To fix it: Settings, «Check the map files»." },
            ["online.error"] = new[] { "Qualcosa è andato storto ({0}). Riprova; i dettagli sono nel log del launcher.",
                                       "Something went wrong ({0}). Try again; the details are in the launcher's log." },
            ["online.prepared"] = new[] { "Mappa pronta per BeamMP: non verrà scaricata di nuovo.", "Map ready for BeamMP: it will not be downloaded again." },
            ["online.prepare.failed"] = new[] { "Non sono riuscito a preparare la mappa per BeamMP ({0}): la scaricherà il BeamMP Launcher.", "Could not prepare the map for BeamMP ({0}): the BeamMP Launcher will download it." },
            ["online.started"] = new[] { "BeamMP Launcher avviato: tienine aperta la finestra mentre giochi. Se BeamNG mostra la sua finestra «Welcome», premi «Launch»: poi il gioco entra da solo nel server (solo la prima volta BeamMP ti chiede di accettare i suoi termini, nel suo menu).",
                "BeamMP Launcher started: keep its window open while you play. If BeamNG shows its «Welcome» window, press «Launch»: then the game joins the server by itself (only the first time BeamMP asks you to accept its terms, in its menu)." },
            ["online.running"] = new[] { "Il BeamMP Launcher è già aperto.", "The BeamMP Launcher is open already." },
            ["online.game.running"] = new[] { "Chiudi prima BeamNG.drive: il BeamMP Launcher deve avviarlo lui.", "Close BeamNG.drive first: the BeamMP Launcher has to start it itself." },
            ["online.start.failed"] = new[] { "Il BeamMP Launcher non è partito: {0}", "The BeamMP Launcher did not start: {0}" },
            ["online.nomap"] = new[] { "Nota: mentre giochi online BeamMP spegne le mod che il server non usa, anche la mappa nella tua cartella mods. «Gioca» qui nel launcher la riaccende.",
                                       "Note: while you play online BeamMP turns off the mods the server does not use, the map in your mods folder too. «Play» here in the launcher turns it back on." },

            // 1.12: the graphics for this PC, fast start
            ["advice.title"] = new[] { "Grafica consigliata per questo PC: {0}", "Recommended graphics for this PC: {0}" },
            ["advice.pc"] = new[] { "{0} con {1} di memoria, {2} di RAM.", "{0} with {1} of memory, {2} of RAM." },
            ["advice.why.lowest"] = new[] { "La scheda video ha poca memoria: partire dal minimo è la scelta più sicura.", "The graphics card has little memory: starting from the lowest is the safest choice." },
            ["advice.why.ram16"] = new[] { "La mappa usa molta RAM: questa impostazione ne chiede meno, anche con meno traffico.", "The map uses a lot of RAM: this setting asks for less of it, with less traffic too." },
            ["advice.why.low"] = new[] { "Più in alto la mappa può riempire la memoria della scheda video.", "Any higher and the map may fill the graphics card's memory." },
            ["advice.why.normal"] = new[] { "Un buon equilibrio. Se va liscio puoi provare Ultra.", "A good balance. If it runs well you can try Ultra." },
            ["advice.why.ultra"] = new[] { "C'è memoria per tutti i dettagli. Se va a scatti, scendi a Medio.", "There is memory for every detail. If it stutters, go down to Medium." },
            ["advice.use"] = new[] { "Usa questa", "Use it" },
            ["advice.is"] = new[] { "Già impostata", "Already set" },
            ["advice.none"] = new[] { "Non riesco a leggere la scheda video di questo PC: scegli tu dai preset qui sotto.", "The graphics card of this PC could not be read: choose one of the presets below." },
            ["advice.notice"] = new[] { "Il gioco è impostato su {0}, che per questo PC può essere troppo. {1}", "The game is set to {0}, which may be too much for this PC. {1}" },
            ["advice.close"] = new[] { "Lascia così", "Leave it" },
            ["fast.box"] = new[] { "Avvio veloce: spegni le altre mod mentre giochi ({0})", "Fast start: turn the other mods off while you play ({0})" },
            ["fast.hint"] = new[] { "Tornano accese da sole quando chiudi il gioco. Non avrai le auto che arrivano da altre mod.", "They come back on by themselves when you close the game. Cars from other mods are not there meanwhile." },
            ["fast.note"] = new[] { " Altre mod spente fino a quando chiudi il gioco: {0}.", " Other mods off until you close the game: {0}." },

            // 1.13: the player's photos, notices
            ["photo.link"] = new[] { "Le tue foto", "Your photos" },
            ["photo.title"] = new[] { "Le tue foto", "Your photos" },
            ["photo.hint"] = new[] { "Gli screenshot che hai fatto nel gioco, i più nuovi per primi. Aprine uno per copiarlo o prepararlo per Instagram.", "The screenshots you took in the game, newest first. Open one to copy it or make it ready for Instagram." },
            ["photo.none"] = new[] { "Qui trovi gli screenshot che fai nel gioco. Per ora non ce ne sono.\n{0}", "The screenshots you take in the game show up here. There are none yet.\n{0}" },
            ["photo.folder"] = new[] { "Apri la cartella", "Open the folder" },
            ["photo.copy"] = new[] { "Copia", "Copy" },
            ["photo.post"] = new[] { "Per un post", "For a post" },
            ["photo.story"] = new[] { "Per una storia", "For a story" },
            ["photo.show"] = new[] { "Mostra il file", "Show the file" },
            ["photo.copied"] = new[] { "Copiata: incollala dove vuoi.", "Copied: paste it wherever you like." },
            ["photo.saved"] = new[] { "Salvata in Immagini, MagliasinaNG: {0}", "Saved in Pictures, MagliasinaNG: {0}" },
            ["photo.failed"] = new[] { "Non riuscito: {0}", "That did not work: {0}" },
            ["notice.beaten.box"] = new[] { "Avvisami quando qualcuno batte un mio tempo", "Tell me when somebody beats one of my times" },
            ["notice.online.box"] = new[] { "Avvisami quando qualcuno entra nel server online", "Tell me when somebody joins the online server" },
            ["notice.hint"] = new[] { "Gli avvisi arrivano mentre il launcher è aperto, anche ridotto a icona, mai mentre giochi.", "Notices come while the launcher is open, also minimised, never while you play." },
            ["notice.see"] = new[] { "Vedi la classifica", "See the leaderboard" },
            ["notice.beaten.title"] = new[] { "{0} ti ha battuto il tempo", "{0} beat your time" },
            ["notice.beaten.text"] = new[] { "{0}: {1}, il tuo è {2}.", "{0}: {1}, yours is {2}." },
            ["notice.beaten.more"] = new[] { "E altri tempi superati: {0}.", "More times beaten: {0}." },
            ["notice.online.text"] = new[] { "Premi qui per entrare anche tu.", "Click here to join them." },

            ["race.001"] = new[] { "Cronoscalata Magliaso – Pura", "Hill climb Magliaso – Pura" },
            ["race.002"] = new[] { "Cronoscalata della Penudria", "Penudria hill climb" },
            ["race.003"] = new[] { "Tornanti Astano – Banco", "Astano – Banco hairpins" },
            ["race.004"] = new[] { "Giro dei villaggi Novaggio – Breno", "Village loop Novaggio – Breno" },
            ["race.005"] = new[] { "Prova speciale rally Novaggio – Aranno", "Rally stage Novaggio – Aranno" },
            ["github.limit"] = new[] { "GitHub ha rifiutato la richiesta (troppe richieste?): riprova fra qualche minuto.",
                                       "GitHub refused the request (too many requests?): try again in a few minutes." },
        };
    }
}
