using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;

namespace MagliasinaLauncher.Core
{
    /// <summary>«Avvio veloce» (off by default): the player's other mods are off while the map is played, because the game
    /// mounts and reads every active mod at each start. Before «Play» every active mod that is not ours goes to active
    /// false in mods\db.json (the game's own switch) and its path into mods_off.json beside launcher.json; a second
    /// launcher process without a window (--mods-watch) waits for the game to end, crash included, and turns on again
    /// exactly those. A mod the player had off is never in that list. The list is written before db.json, so nothing is
    /// lost when the PC goes off in between: the next start of the launcher turns them on.
    /// Not used by «Play online»: BeamMP turns the mods off and on by itself.</summary>
    public static class FastStart
    {
        const string WatchMutex = @"Local\MagliasinaNG.ModsWatch";
        static Process watcher;

        public sealed class Record
        {
            public string User { get; set; }
            public DateTime At { get; set; }
            public List<string> Mods { get; set; } = new List<string>();
        }

        static string FilePath => Path.Combine(Settings.Dir, "mods_off.json");

        static Record Read()
        {
            try
            {
                if (File.Exists(FilePath)) return Settings.Json.Deserialize<Record>(File.ReadAllText(FilePath, Encoding.UTF8));
            }
            catch (Exception e) { Log.Write("fast start: mods_off.json not read: " + e.Message); }
            return null;
        }

        static void Write(Record r)
        {
            Directory.CreateDirectory(Settings.Dir);
            string tmp = FilePath + ".tmp";
            File.WriteAllText(tmp, Settings.Json.Serialize(r), new UTF8Encoding(false));
            if (File.Exists(FilePath)) File.Replace(tmp, FilePath, null);
            else File.Move(tmp, FilePath);
        }

        /// <summary>Mods this never touches: the map and its other levels, the Ticino (TicinoMods has its own switch),
        /// BeamMP and what it brings (mods\multiplayer), our «Play online» extension.</summary>
        static bool Ours(string full, Settings s)
        {
            string name = full.Substring(full.LastIndexOf('/') + 1);
            bool Starts(string p) => name.StartsWith(p, StringComparison.OrdinalIgnoreCase);
            return Starts("magliaso_") || Starts("magliasina_") || Starts("ticino_") || Starts("BeamMP")
                || full.IndexOf("/multiplayer/", StringComparison.OrdinalIgnoreCase) >= 0
                || s.InstalledFiles.Concat(s.CronoFiles).Any(f => string.Equals(f.Name, name, StringComparison.OrdinalIgnoreCase));
        }

        static IEnumerable<Dictionary<string, object>> OthersOn(IEnumerable<object> entries, Settings s) =>
            entries.OfType<Dictionary<string, object>>().Where(e =>
            {
                string full = ModsDb.FullPath(e);
                return full.Length > 0 && ModsDb.IsOn(e) && !Ours(full, s);
            });

        /// <summary>How many mods it would turn off now (with those already off because of it).</summary>
        public static int Count(Settings s, string user) =>
            OthersOn(ModsDb.Entries(user).Values, s).Count() + (Read()?.Mods.Count ?? 0);

        /// <summary>A game started this way is loading or running.</summary>
        public static bool Watching()
        {
            try { if (watcher != null && !watcher.HasExited) return true; } catch { /* gone */ }
            if (!Mutex.TryOpenExisting(WatchMutex, out var m)) return false;
            m.Dispose();
            return true;
        }

        /// <summary>Turns the other mods off. Returns how many are off now.</summary>
        public static int Off(Settings s, string user)
        {
            var before = Read();
            if (before != null && !SameFolder(before.User, user)) { Restore(); before = Read(); }
            if (before != null && !SameFolder(before.User, user)) return 0;     // still waiting for the other user folder
            var r = before ?? new Record { User = user, At = DateTime.UtcNow };
            bool ok = ModsDb.Edit(user, "fast start", list =>
            {
                var on = OthersOn(list.Values, s).ToList();
                if (on.Count == 0) return 0;
                r.Mods = r.Mods.Union(on.Select(ModsDb.FullPath), StringComparer.OrdinalIgnoreCase).ToList();
                Write(r);
                foreach (var e in on) e["active"] = false;
                Log.Write($"fast start: {on.Count} mods turned off: {string.Join(", ", on.Select(ModsDb.FullPath))}");
                return on.Count;
            });
            return ok ? r.Mods.Count : 0;
        }

        static bool SameFolder(string a, string b) =>
            string.Equals((a ?? "").TrimEnd('\\'), (b ?? "").TrimEnd('\\'), StringComparison.OrdinalIgnoreCase);

        /// <summary>The process that turns them on again after the game.</summary>
        public static void StartWatch(Process game)
        {
            watcher = Process.Start(new ProcessStartInfo(Process.GetCurrentProcess().MainModule.FileName, "--mods-watch " + (game?.Id ?? 0))
            { UseShellExecute = false, CreateNoWindow = true });
        }

        /// <summary>Turns on again the mods this turned off. Nothing to do: true. A mod removed meanwhile is skipped.</summary>
        public static bool Restore()
        {
            var r = Read();
            if (r == null) return !File.Exists(FilePath);
            if (BeamNG.Running()) return false;
            var want = new HashSet<string>(r.Mods, StringComparer.OrdinalIgnoreCase);
            int n = 0;
            bool ok = ModsDb.Edit(r.User, "fast start", list =>
            {
                foreach (var e in list.Values.OfType<Dictionary<string, object>>())
                    if (want.Contains(ModsDb.FullPath(e)) && !ModsDb.IsOn(e)) { e["active"] = true; n++; }
                return n;
            });
            if (!ok) return false;
            try { File.Delete(FilePath); }
            catch (Exception x) { Log.Write("fast start: mods_off.json not deleted: " + x.Message); return false; }
            Log.Write($"fast start: {n} of {r.Mods.Count} mods turned on again");
            return true;
        }

        /// <summary>At the launcher's start and before a start that does not use it: mods left off by a PC that was switched
        /// off, unless that game is still at work.</summary>
        public static void RestoreIfIdle()
        {
            if (File.Exists(FilePath) && !BeamNG.Running() && !Watching()) Restore();
        }

        /// <summary>The process without a window.</summary>
        public static void Watch(int starter)
        {
            using (new Mutex(true, WatchMutex, out bool first))
            {
                if (!first) { Log.Write("fast start: another watch is at work"); return; }
                bool came = GameWatch.WaitForEnd(starter);
                Log.Write(came ? "fast start: the game has ended" : "fast start: the game did not start");
                for (int i = 0; i < 10 && !Restore(); i++) Thread.Sleep(1000);
            }
        }
    }
}
