using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Web.Script.Serialization;

namespace MagliasinaLauncher.Core
{
    /// <summary>One map zip as the launcher installed it.</summary>
    public sealed class InstalledFile
    {
        public string Name { get; set; }
        public string Sha256 { get; set; }
        public long Size { get; set; }
    }

    /// <summary>The launcher's settings and what it installed: %LOCALAPPDATA%\MagliasinaNG\launcher.json
    /// (MAGLIASINA_LAUNCHER_DIR moves it, for the tests of the build workflow).</summary>
    public sealed class Settings
    {
        public string Repo { get; set; } = "wintrymichi/magliasinaNG";
        public string Channel { get; set; } = "stable";       // stable | nightly
        public string Language { get; set; } = "auto";        // auto or a code of T.Languages
        public string GameFolder { get; set; }                // null: found on Steam
        public string UserFolder { get; set; }                // null: found by itself
        public bool OpenMap { get; set; } = true;
        public InstalledFile CronoFile { get; set; }          // the hill climb level's zip in mods (launcher 1.8, read only since 1.9)
        public List<InstalledFile> CronoFiles { get; set; } = new List<InstalledFile>();   // every time trial level's zip (Crono.cs)
        public string CronoRace { get; set; }                 // the time trial shown in the tab
        public string CronoMap { get; set; }                  // the map of the tab's races: null the Malcantone, "ticino"
        public string CronoTicinoRace { get; set; }           // the Ticino race shown in the tab
        public bool TicinoHidden { get; set; }                // the Ticino tab off on this PC: `--ticino-tab off` (1.17.1 to 1.18 kept "ShowTicino": false, not read any more)
        /// <summary>The Ticino's own channel: stable is the public version of the players, nightly the test build (Ticino.TagFor).</summary>
        public string TicinoChannel { get; set; } = "stable";
        /// <summary>The map tab the player opened last, "ticino" or "malcantone"; null: never chosen, the Ticino (1.25).</summary>
        public string MapTab { get; set; }
        public string TicinoTowns { get; set; }               // the Ticino's towns to download, "lugano,locarno" (null: everything)
        public string TicinoFolder { get; set; }              // where the Ticino zones go (null: mods), Ticino.cs
        public bool AutoUpdate { get; set; } = true;          // new map versions download at start (michi, 1.3.0)
        /// <summary>Set once the 1.3.0 default (AutoUpdate on) was given to a launcher.json written before it.</summary>
        public bool AutoUpdateDefault13 { get; set; } = true;
        public bool Stats { get; set; } = true;               // anonymous usage counts (Core/Stats.cs), off in Settings
        public string StatsId { get; set; }                   // random, made at the first event
        public bool StatsNoticeSeen { get; set; }             // the notice of the first start was closed
        public bool SafetySeen { get; set; }                  // «it's a game» was read (MainWindow.Safety.cs)
        public bool PerfSend { get; set; }                    // anonymous performance data (Core/Perf.cs): only after a yes
        public bool PerfAsked { get; set; }                   // the question of the first start was answered
        public DateTime? PerfStartedAt { get; set; }          // the launcher started the game (UTC), for the time to the map
        public string PerfLevel { get; set; }                 // the level it was started into
        public int? PerfExitCode { get; set; }                // how that game ended, when the launcher saw it
        public DateTime? GameStartedAt { get; set; }          // the launcher started the game (UTC): a crash is looked for
        public DateTime? CrashCheckedAt { get; set; }         // crash reports older than this were shown already

        public bool Diary { get; set; } = true;               // the driver's diary mod (Core/Diary.cs): stays on this PC
        public bool DiscordStatus { get; set; } = true;       // the status on the player's Discord (Core/Discord.cs)
        public DateTime? MarksSeen { get; set; }              // the diary was opened (UTC): later defects are new
        public bool FastStart { get; set; }                   // the other mods off while playing (Core/FastStart.cs)
        public string DriverSeen { get; set; }                // the old driver whose notice was closed (Core/Checks.cs)
        public bool AdviceSeen { get; set; }                  // the notice of the recommended graphics was answered

        public bool NotifyBeaten { get; set; } = true;        // notices (MainWindow.Photos.cs)
        public bool NotifyOnline { get; set; } = true;
        /// <summary>"route|dir" -> the drivers ahead of the player at the last look (Core/Notices.cs).</summary>
        public Dictionary<string, List<string>> BoardAhead { get; set; } = new Dictionary<string, List<string>>();

        // what is installed in mods (the files the launcher put there)
        public string InstalledTag { get; set; }
        public string InstalledName { get; set; }
        public string InstalledChannel { get; set; }
        public DateTime? InstalledPublished { get; set; }
        public List<InstalledFile> InstalledFiles { get; set; } = new List<InstalledFile>();

        // the version installed before the current one, kept in <user>\magliasina_previous (Installer.PreviousDir)
        // so that "back to the previous version" needs no download
        public bool KeepPrevious { get; set; } = true;
        public string PreviousTag { get; set; }
        public string PreviousName { get; set; }
        public string PreviousChannel { get; set; }
        public DateTime? PreviousPublished { get; set; }
        public List<InstalledFile> PreviousFiles { get; set; } = new List<InstalledFile>();

        /// <summary>The player went back to (or chose) this version on purpose: no automatic update away from it until
        /// they install another version themselves.</summary>
        public string HoldTag { get; set; }

        /// <summary>Where «Play» puts the car: a spawn point of the level (objectname), null = the level's own default.</summary>
        public string Spawn { get; set; }
        /// <summary>The same for the Ticino (Core/TicinoSpawns.cs), null = Lugano, the level's own.</summary>
        public string TicinoSpawn { get; set; }

        // the time trial leaderboards (Core/Leaderboard.cs): off until the player turns them on with a nickname
        public bool BoardSend { get; set; }
        public string BoardNickname { get; set; }
        public string BoardPlayerId { get; set; }             // random, made when the nickname is first sent
        public string BoardKey { get; set; }                  // random, proves to the server it is this launcher
        public List<string> BoardSent { get; set; } = new List<string>();   // ids of the game's runs already sent
        public DateTime? BoardLastSync { get; set; }

        /// <summary>BeamMP-Launcher.exe picked by hand in the Online panel (null: looked for, Core/BeamMP.cs).</summary>
        public string BeamMPExe { get; set; }
        /// <summary>The name the player chose in the Online panel (BeamMP.NameProblem checks it).</summary>
        public string OnlineName { get; set; }
        /// <summary>«Gioca online» may log in to BeamMP as a guest when the player is not logged in (Online/magliasinaOnline.lua).</summary>
        public bool OnlineGuest { get; set; } = true;

        public static string Dir =>
            Environment.GetEnvironmentVariable("MAGLIASINA_LAUNCHER_DIR") is string d && d.Length > 0
                ? d
                : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MagliasinaNG");

        static string FilePath => Path.Combine(Dir, "launcher.json");

        public static Settings Load()
        {
            try
            {
                if (File.Exists(FilePath))
                {
                    string text = File.ReadAllText(FilePath, Encoding.UTF8);
                    var s = Json.Deserialize<Settings>(text);
                    if (s != null)
                    {
                        // launchers before 1.3.0 saved AutoUpdate false (the old default) for everyone: turn it on once.
                        // A missing key keeps the initializer's value, so the key itself is looked for in the text.
                        if (!text.Contains("\"AutoUpdateDefault13\""))
                        {
                            Log.Write("automatic map updates turned on (new default of 1.3.0)");
                            s.AutoUpdate = true;
                            s.AutoUpdateDefault13 = true;
                            s.Save();
                        }
                        if (s.InstalledFiles == null) s.InstalledFiles = new List<InstalledFile>();
                        if (s.PreviousFiles == null) s.PreviousFiles = new List<InstalledFile>();
                        if (s.BoardSent == null) s.BoardSent = new List<string>();
                        if (s.BoardAhead == null) s.BoardAhead = new Dictionary<string, List<string>>();
                        if (s.CronoFiles == null) s.CronoFiles = new List<InstalledFile>();
                        if (s.Channel != "nightly") s.Channel = "stable";
                        if (s.TicinoChannel != "nightly") s.TicinoChannel = "stable";
                        return s;
                    }
                }
            }
            catch (Exception e) { Log.Write("settings not read: " + e.Message); }
            return new Settings();
        }

        public void Save()
        {
            try
            {
                Directory.CreateDirectory(Dir);
                string tmp = FilePath + ".tmp";
                File.WriteAllText(tmp, Json.Serialize(this), new UTF8Encoding(false));
                if (File.Exists(FilePath)) File.Delete(FilePath);
                File.Move(tmp, FilePath);
            }
            catch (Exception e) { Log.Write("settings not saved: " + e.Message); }
        }

        public static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue, RecursionLimit = 200 };
    }

    public static class Log
    {
        static readonly object Lock = new object();

        public static string FilePath => Path.Combine(Settings.Dir, "launcher.log");

        public static void Write(string line)
        {
            lock (Lock)
            {
                try
                {
                    Directory.CreateDirectory(Settings.Dir);
                    var fi = new FileInfo(FilePath);
                    if (fi.Exists && fi.Length > 2_000_000) fi.Delete();
                    File.AppendAllText(FilePath, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "  " + line + Environment.NewLine);
                }
                catch { /* no log */ }
            }
        }
    }
}
