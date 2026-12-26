using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading;

namespace MagliasinaLauncher.Core
{
    /// <summary>The Ticino's zips (~90, 690,000 files) are off in mods\db.json unless the Ticino was started from the
    /// launcher: with them on every start of the game, also for another map, waits about 85 s while it mounts them.
    /// Play in the Ticino tab turns them on; a second launcher process without a window (--ticino-watch) waits for the
    /// game to end, crash included, and turns them off, so it also works with the launcher closed. The launcher turns
    /// them off once more at its start and before it starts another map (PC switched off while playing).
    /// Only for an install in packs mode: in server mode just the base is in mods and the start is fast.</summary>
    public static class TicinoMods
    {
        const string WatchMutex = @"Local\MagliasinaNG.TicinoWatch";
        static Process watcher;

        public static bool Installed(string user) =>
            Ticino.Read(user) != null && File.Exists(Path.Combine(Ticino.Tools(user), "start_ticino.ps1"));

        /// <summary>A Ticino started from the launcher is loading or running.</summary>
        public static bool Watching()
        {
            try { if (watcher != null && !watcher.HasExited) return true; } catch { /* gone */ }
            if (!Mutex.TryOpenExisting(WatchMutex, out var m)) return false;
            m.Dispose();
            return true;
        }

        /// <summary>Off, when the Ticino is installed in packs mode and the game is closed.</summary>
        public static void Off(string user)
        {
            if (!Installed(user) || Ticino.Read(user)?.Mode == "server" || BeamNG.Running()) return;
            Set(user, false);
        }

        /// <summary>Turns the mods on, starts the Ticino and the process that turns them off after the game.
        /// Returns the start script: it ends once the game runs (0) or did not start (1).</summary>
        public static Process Play(string user)
        {
            bool packs = Ticino.Read(user)?.Mode != "server";
            // the zips or the links to them were taken out of mods: the game would open without the map
            var zips = Zips(BeamNG.Mods(user)).Values.Select(f => f.Name).ToList();
            bool IsBase(string n) => n.StartsWith("ticino_base_", StringComparison.OrdinalIgnoreCase);
            if (!zips.Any(IsBase) || packs && zips.All(IsBase)) throw new UserError(T.Get("ticino.nozips"));
            if (packs && !Set(user, true)) throw new UserError(T.Get("ticino.modsoff"));
            try
            {
                var p = Ticino.Start(user);
                if (!packs) return p;
                watcher = Process.Start(new ProcessStartInfo(Process.GetCurrentProcess().MainModule.FileName, "--ticino-watch " + p.Id)
                { UseShellExecute = false, CreateNoWindow = true });
                return p;
            }
            catch
            {
                if (packs && !BeamNG.Running()) Set(user, false);
                throw;
            }
        }

        /// <summary>The process without a window: waits for the game to come and to end, then turns the mods off.</summary>
        public static void Watch(string user, int starter)
        {
            using (var m = new Mutex(true, WatchMutex, out bool first))
            {
                if (!first) { Log.Write("ticino watch: another one is at work"); return; }
                bool came = GameWatch.WaitForEnd(starter);
                Log.Write(came ? "ticino watch: the game has ended" : "ticino watch: the game did not start");
                for (int i = 0; i < 10 && !Set(user, false); i++) Thread.Sleep(1000);
            }
        }

        static bool IsTicino(string name) =>
            name != null && name.StartsWith("ticino_", StringComparison.OrdinalIgnoreCase) && name.EndsWith(".zip", StringComparison.OrdinalIgnoreCase);

        /// <summary>Every Ticino zip on or off in mods\db.json. A zip the game has not listed yet is listed, or its next
        /// start would turn it on. False when the file could not be read or written.</summary>
        public static bool Set(string user, bool on)
        {
            string mods = BeamNG.Mods(user);
            return ModsDb.Edit(user, "ticino mods", list =>
            {
                int changed = 0;
                var known = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                foreach (var e in list.Values.OfType<Dictionary<string, object>>())
                {
                    string full = ModsDb.FullPath(e);
                    if (!IsTicino(full.Substring(full.LastIndexOf('/') + 1)) || full.IndexOf("/multiplayer/", StringComparison.OrdinalIgnoreCase) >= 0) continue;
                    known.Add(full);
                    if (ModsDb.IsOn(e) == on) continue;
                    e["active"] = on;
                    changed++;
                }
                foreach (var z in Zips(mods))
                {
                    if (known.Contains(z.Key)) continue;
                    // the game's own name of a mod: its path in mods, lower case, without the slashes
                    string name = z.Key.Substring("/mods/".Length).Replace("/", "").ToLowerInvariant();
                    name = name.Substring(0, name.Length - 4);
                    if (list.ContainsKey(name)) continue;
                    list[name] = Entry(z.Key, name, z.Value, on);
                    changed++;
                }
                if (changed > 0) Log.Write($"ticino mods: {changed} turned {(on ? "on" : "off")} in mods\\db.json");
                return changed;
            });
        }

        /// <summary>Full paths of the Ticino zips in mods and its folders.</summary>
        public static List<string> Files(string user)
        {
            try { return Zips(BeamNG.Mods(user)).Values.Select(f => f.FullName).ToList(); }
            catch (Exception e) { Log.Write("ticino mods: " + e.Message); return new List<string>(); }
        }

        /// <summary>The Ticino zips in mods and its folders (links to another disk included), by the game's path.</summary>
        static Dictionary<string, FileInfo> Zips(string mods)
        {
            var found = new Dictionary<string, FileInfo>(StringComparer.OrdinalIgnoreCase);
            var dirs = new List<KeyValuePair<string, string>> { new KeyValuePair<string, string>("/mods/", mods) };
            foreach (var d in Directory.GetDirectories(mods))
            {
                string n = Path.GetFileName(d).ToLowerInvariant();
                if (n != "unpacked" && n != "multiplayer" && n != "repo") dirs.Add(new KeyValuePair<string, string>("/mods/" + Path.GetFileName(d) + "/", d));
            }
            foreach (var d in dirs)
            {
                try
                {
                    foreach (var f in new DirectoryInfo(d.Value).GetFiles("ticino_*.zip"))
                        if (IsTicino(f.Name)) found[d.Key + f.Name] = f;
                }
                catch (Exception e) { Log.Write($"ticino mods: {d.Value} not read: {e.Message}"); }   // a link to a disk that is away
            }
            return found;
        }

        static Dictionary<string, object> Entry(string full, string name, FileInfo f, bool on)
        {
            long Unix(DateTime t) => new DateTimeOffset(t).ToUnixTimeSeconds();
            return new Dictionary<string, object>
            {
                ["active"] = on,
                ["dateAdded"] = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                ["dirname"] = full.Substring(0, full.LastIndexOf('/') + 1),
                ["filename"] = f.Name,
                ["fullpath"] = full,
                ["modType"] = "unknown",
                ["modname"] = name,
                ["stat"] = new Dictionary<string, object>
                {
                    ["accesstime"] = Unix(f.LastAccessTimeUtc), ["createtime"] = Unix(f.CreationTimeUtc), ["modtime"] = Unix(f.LastWriteTimeUtc),
                    ["filesize"] = f.Length, ["filetype"] = "file", ["readonly"] = f.IsReadOnly,
                },
            };
        }
    }
}
