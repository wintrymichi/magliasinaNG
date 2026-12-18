using System;
using System.Collections.Generic;
using System.Globalization;

namespace MagliasinaLauncher.Core
{
    /// <summary>Every text of the launcher in Italian and English. The language is the one set in the settings, else the
    /// Windows display language (Italian for "it", English for everything else).</summary>
    public static class T
    {
        public static string Lang { get; private set; } = "it";

        public static void Use(string setting)
        {
            string l = setting;
            if (string.IsNullOrEmpty(l) || l == "auto")
                l = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "it" ? "it" : "en";
            Lang = l == "it" ? "it" : "en";
            Culture = new CultureInfo(Lang == "it" ? "it-CH" : "en-GB");
        }

        public static CultureInfo Culture { get; private set; } = new CultureInfo("it-CH");

        public static string Get(string key)
        {
            if (Texts.TryGetValue(key, out var pair)) return Lang == "it" ? pair[0] : pair[1];
            return key;
        }

        public static string F(string key, params object[] args) => string.Format(Culture, Get(key), args);

        /// <summary>"2,1 GB" / "340 MB".</summary>
        public static string Size(long bytes)
        {
            if (bytes >= 1L << 30) return (bytes / (double)(1L << 30)).ToString("0.0", Culture) + " GB";
            if (bytes >= 1L << 20) return (bytes / (double)(1L << 20)).ToString("0", Culture) + " MB";
            return Math.Max(1, bytes / 1024).ToString(Culture) + " KB";
        }

        public static string Date(DateTime utc) =>
            utc.ToLocalTime().ToString(Lang == "it" ? "d MMMM yyyy" : "d MMMM yyyy", Culture);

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
            ["stats.ok"] = new[] { "Ok", "OK" },
            ["stats.off"] = new[] { "Spegni", "Turn off" },
            ["author"] = new[] { "Creato da wintrymichi (Michele Beccarini)", "Made by wintrymichi (Michele Beccarini)" },
            ["author.tip"] = new[] { "@beamng.ticino su Instagram", "@beamng.ticino on Instagram" },
            ["crash.title"] = new[] { "BeamNG.drive si è chiuso all'improvviso", "BeamNG.drive closed unexpectedly" },
            ["crash.text"] = new[] { "Succede spesso quando la scheda video non ha abbastanza memoria. Prova con la grafica al minimo: puoi tornare a quella di prima dalle Impostazioni.",
                                     "This often happens when the graphics card runs out of memory. Try the lowest graphics: you can go back to your settings in Settings." },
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
        };
    }
}
