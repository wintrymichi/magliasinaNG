using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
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
        static readonly object Lock = new object();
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

        /// <summary>Turns the mods on, starts the Ticino and the process that turns them off after the game.</summary>
        public static void Play(string user)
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
                if (!packs) return;
                watcher = Process.Start(new ProcessStartInfo(Process.GetCurrentProcess().MainModule.FileName, "--ticino-watch " + p.Id)
                { UseShellExecute = false, CreateNoWindow = true });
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
                bool Starting() { try { using (var p = Process.GetProcessById(starter)) return !p.HasExited; } catch { return false; } }

                // the game comes while start_ticino.ps1 runs (it waits up to 90 s), or a few seconds after
                var clock = Stopwatch.StartNew();
                var gone = Stopwatch.StartNew();
                while (!BeamNG.Running() && clock.Elapsed.TotalMinutes < 5)
                {
                    if (Starting()) gone.Restart();
                    else if (gone.Elapsed.TotalSeconds > 10) break;
                    Thread.Sleep(500);
                }
                bool came = BeamNG.Running();
                clock.Restart();
                gone.Restart();
                while (came)
                {
                    if (BeamNG.Running()) gone.Restart();
                    // Steam may close the game right after the start and open it again
                    else if (!Starting() && gone.Elapsed.TotalSeconds > (clock.Elapsed.TotalSeconds < 120 ? 20 : 3)) break;
                    Thread.Sleep(1000);
                }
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
            lock (Lock)
            {
                string mods = BeamNG.Mods(user), db = Path.Combine(mods, "db.json");
                // no list yet: the game makes it at its next start with every zip on
                if (!File.Exists(db)) return true;
                try
                {
                    if (!(Settings.Json.DeserializeObject(File.ReadAllText(db, Encoding.UTF8)) is Dictionary<string, object> root)
                        || !(root.TryGetValue("mods", out var m) && m is Dictionary<string, object> list))
                    {
                        Log.Write("ticino mods: db.json without mods");
                        return false;
                    }
                    int changed = 0;
                    var known = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                    foreach (var e in list.Values.OfType<Dictionary<string, object>>())
                    {
                        string full = ((e.TryGetValue("fullpath", out var f) ? f as string : null) ?? "").Replace('\\', '/');
                        if (!IsTicino(full.Substring(full.LastIndexOf('/') + 1)) || full.IndexOf("/multiplayer/", StringComparison.OrdinalIgnoreCase) >= 0) continue;
                        known.Add(full);
                        bool active = !(e.TryGetValue("active", out var a) && a is bool b && !b);
                        if (active == on) continue;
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
                    if (changed == 0) return true;
                    Directory.CreateDirectory(Settings.Dir);
                    File.Copy(db, Path.Combine(Settings.Dir, "db.json.bak"), true);
                    // whole or not at all: a half db.json would make the game turn every mod on
                    string tmp = db + ".mng_tmp";
                    File.WriteAllText(tmp, Settings.Json.Serialize(root), new UTF8Encoding(false));
                    File.Replace(tmp, db, null);
                    Log.Write($"ticino mods: {changed} turned {(on ? "on" : "off")} in mods\\db.json");
                    return true;
                }
                catch (Exception e) { Log.Write("ticino mods: db.json not changed: " + e.Message); return false; }
            }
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
