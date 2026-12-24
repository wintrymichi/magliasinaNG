using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>The anonymous performance data (michi, 2026-12-23): how the map runs on the players' PCs. Off until the
    /// player says yes (the question at the start, or Settings).
    /// After a yes the launcher puts mods\magliasina_perf.zip in place (Online/magliasinaPerf.lua), which measures on our
    /// levels only and writes &lt;user&gt;\settings\magliasina\prestazioni.json. With the game closed the launcher takes the
    /// sessions out of that file, adds what it knows (how the game ended, versions, the kinds of errors in beamng.log),
    /// keeps each as a file in &lt;launcher folder&gt;\prestazioni and sends it to beamng/prestazioni/worker.
    /// No id of the player or the PC: each session has a random number used once, so that one sent twice counts once.
    /// Times of day are used here and not sent.</summary>
    public static class Perf
    {
        public const string ModZip = "magliasina_perf.zip";
        const int KeepSent = 20, KeepPending = 40;
        static readonly HttpClient Http = new HttpClient { Timeout = TimeSpan.FromSeconds(20) };

        /// <summary>The server; MAGLIASINA_PERF_API replaces it in the build's tests.</summary>
        static string Api => (Environment.GetEnvironmentVariable("MAGLIASINA_PERF_API") is string e && e.Length > 0 ? e : PerfApi.Url).TrimEnd('/');
        public static bool Open => Api.Length > 0;

        static string Folder => Path.Combine(Settings.Dir, "prestazioni");
        static string GameFile(string user) => Path.Combine(user, "settings", "magliasina", "prestazioni.json");

        static Dictionary<string, object> Obj(object o) => o as Dictionary<string, object>;
        static object Get(Dictionary<string, object> d, string k) => d != null && d.TryGetValue(k, out var v) ? v : null;
        static long Long(object o) { try { return o == null ? 0 : Convert.ToInt64(o); } catch { return 0; } }

        // ------------------------------------------------------------------------------------------------ yes and no

        public static void Answer(Settings s, string user, bool yes)
        {
            s.PerfAsked = true;
            s.PerfSend = yes;
            s.PerfStartedAt = null;
            s.Save();
            Log.Write("performance data: " + (yes ? "yes" : "no"));
            if (yes) return;
            Drop(user);
            foreach (var f in Files("pending_*.json")) Delete(f.FullName);
        }

        /// <summary>After a no: the mod and what it measured go. The game holds the zip open while it runs: the window's
        /// timer calls this again.</summary>
        public static void Drop(string user)
        {
            if (user == null || BeamNG.Running()) return;
            Delete(Path.Combine(BeamNG.Mods(user), ModZip));
            Delete(GameFile(user));
        }

        static void Delete(string f)
        {
            try { if (File.Exists(f)) { File.Delete(f); Log.Write("performance data: removed " + Path.GetFileName(f)); } }
            catch (Exception e) { Log.Write("performance data: " + Path.GetFileName(f) + " not removed: " + e.Message); }
        }

        // ------------------------------------------------------------------------------------------------ before the game

        /// <summary>Called just before the launcher starts the game. Never in the way of the start.</summary>
        public static void Started(Settings s, string user, string level)
        {
            Prepare(s, user);
            Diary.Prepare(s, user);
            s.PerfStartedAt = s.PerfSend && level != null ? DateTime.UtcNow : (DateTime?)null;
            s.PerfLevel = level;
            s.PerfExitCode = null;
            s.Save();
        }

        /// <summary>The mod in mods after a yes (written only when its bytes differ), out of it otherwise.</summary>
        public static void Prepare(Settings s, string user)
        {
            try
            {
                if (user == null) return;
                if (!s.PerfSend || !Open) { Drop(user); return; }
                Log.Write("performance data: mod in place, " + PutMod(user, ModZip, "magliasinaPerf", "magliasina_perf", "modScriptPerf.lua"));
            }
            catch (Exception e) { Log.Write("performance data: mod not in place: " + e.Message); }
        }

        /// <summary>One of the launcher's small mods in mods (written only when its bytes differ) and on in db.json.</summary>
        public static string PutMod(string user, string modZip, string extension, string folder, string script)
        {
            string mods = BeamNG.Mods(user), zip = Path.Combine(mods, modZip);
            Directory.CreateDirectory(mods);
            var want = ModBytes(extension, folder, script);
            if (!File.Exists(zip) || !File.ReadAllBytes(zip).SequenceEqual(want))
            {
                string tmp = zip + ".mng_tmp";
                File.WriteAllBytes(tmp, want);
                if (File.Exists(zip)) File.Delete(zip);
                File.Move(tmp, zip);
            }
            return BeamMP.ActivateInDb(mods, modZip);
        }

        static byte[] ModBytes(string extension, string folder, string script)
        {
            var asm = typeof(Perf).Assembly;
            using (var mem = new MemoryStream())
            {
                using (var z = new ZipArchive(mem, ZipArchiveMode.Create, true))
                    foreach (var e in new[] { ("lua/ge/extensions/" + extension + ".lua", extension + ".lua"), ("scripts/" + folder + "/modScript.lua", script) })
                    {
                        var entry = z.CreateEntry(e.Item1, CompressionLevel.Optimal);
                        entry.LastWriteTime = new DateTimeOffset(2026, 12, 23, 0, 0, 0, TimeSpan.Zero);
                        using (var r = asm.GetManifestResourceStream("MagliasinaLauncher.Online." + e.Item2)
                                       ?? throw new InvalidOperationException("resource missing: " + e.Item2))
                        using (var w = entry.Open()) r.CopyTo(w);
                    }
                return mem.ToArray();
            }
        }

        // ------------------------------------------------------------------------------------------------ after the game

        /// <summary>The sessions of the game's file, each as a file waiting to be sent. Only with the game closed.</summary>
        public static int Collect(Settings s, string user, string game)
        {
            if (!s.PerfSend || !Open || user == null || BeamNG.Running()) return 0;
            string f = GameFile(user);
            var sessions = new List<Dictionary<string, object>>();
            if (File.Exists(f))
            {
                try
                {
                    var list = Get(Obj(Settings.Json.DeserializeObject(File.ReadAllText(f, Encoding.UTF8))), "sessions");
                    if (list is object[] a) sessions.AddRange(a.Select(Obj).Where(x => x != null));
                }
                catch (Exception e) { Log.Write("performance data: the game's file not read: " + e.Message); }
            }
            long started = s.PerfStartedAt is DateTime t ? new DateTimeOffset(DateTime.SpecifyKind(t, DateTimeKind.Utc)).ToUnixTimeSeconds() : 0;
            bool mine = false;      // a session of the game the launcher started
            for (int k = 0; k < sessions.Count; k++)
            {
                var g = sessions[k];
                long at = Long(Get(g, "at")), ready = Long(Get(g, "ready_at"));
                bool last = k == sessions.Count - 1, first = started > 0 && at >= started && !mine;
                if (first) mine = true;
                bool ended = Get(g, "ended") is bool b && b;
                bool code = last && started > 0 && at >= started && s.PerfExitCode is int c && c != 0;
                var since = DateTimeOffset.FromUnixTimeSeconds(Math.Max(0, at)).UtcDateTime;
                string end = ended ? "clean" : last && (code || Crash.Since(user, game, since) != null) ? "crash" : "unknown";
                var p = Session(s, user, Get(g, "level") as string, Get(g, "phase") as string, end, code ? s.PerfExitCode : null);
                foreach (var key in new[] { "game", "limited", "load_s", "gfx", "drive", "cells", "memory" })
                    if (Get(g, key) is object v) p[key] = v;
                if (first && ready >= started) p["start_s"] = ready - started;
                var pc = Obj(Get(g, "pc")) ?? new Dictionary<string, object>();
                pc["windows"] = WindowsName();
                p["pc"] = pc;
                if (last) p["log"] = GameLog(user, since);
                Keep(p);
            }
            Delete(f);
            int n = sessions.Count;

            // the game went down before the map began to load: the measurement never started
            if (started > 0 && !mine && s.PerfLevel != null
                && (s.PerfExitCode is int x && x != 0 || Crash.Since(user, game, s.PerfStartedAt.Value) != null))
            {
                var p = Session(s, user, s.PerfLevel, "starting", "crash", s.PerfExitCode is int y && y != 0 ? s.PerfExitCode : null);
                p["pc"] = PcInfo();
                p["log"] = GameLog(user, s.PerfStartedAt.Value);
                Keep(p);
                n++;
                mine = true;
            }
            if (started > 0 && (mine || s.PerfExitCode != null || DateTime.UtcNow - s.PerfStartedAt > TimeSpan.FromHours(12)))
            {
                s.PerfStartedAt = null;
                s.PerfExitCode = null;
                s.Save();
            }
            if (n > 0) Log.Write($"performance data: {n} session(s) ready to send");
            return n;
        }

        static Dictionary<string, object> Session(Settings s, string user, string level, string phase, string end, int? code)
        {
            var id = new byte[16];
            using (var r = System.Security.Cryptography.RandomNumberGenerator.Create()) r.GetBytes(id);
            var p = new Dictionary<string, object>
            {
                ["id"] = string.Concat(id.Select(x => x.ToString("x2"))),
                ["level"] = level, ["phase"] = phase, ["end"] = end,
                ["launcher"] = SelfUpdate.Current.ToString(3),
            };
            if (code != null) p["exit_code"] = code.Value;
            string v = MapVersion(s, user, level);
            if (v != null) p["map_version"] = v;
            return p;
        }

        static string MapVersion(Settings s, string user, string level)
        {
            if (level == BeamNG.Level)
                return s.InstalledTag == GitHub.NightlyTag && s.InstalledPublished is DateTime d ? "nightly " + d.ToString("yyyy-MM-dd") : s.InstalledTag;
            if (level == "ticino") return Ticino.Read(user)?.Tag;
            string name = level == null ? null : s.CronoFiles.FirstOrDefault(f => f.Name.StartsWith(level, StringComparison.OrdinalIgnoreCase))?.Name;
            return name == null ? null : Path.GetFileNameWithoutExtension(name);
        }

        static string WindowsName()
        {
            int build = Environment.OSVersion.Version.Build;
            return $"Windows {(build >= 22000 ? 11 : 10)} ({build})";
        }

        /// <summary>The PC as the launcher sees it, when the game had no time to say.</summary>
        static Dictionary<string, object> PcInfo()
        {
            string gpu = Regex.Replace(Report.Gpus()[0], @" \(driver .*$", "");
            var pc = new Dictionary<string, object> { ["ram_gb"] = Math.Round(Report.TotalRam() / (double)(1L << 30), 1), ["windows"] = WindowsName() };
            if (gpu != "?") pc["gpu"] = gpu;
            pc["threads"] = Environment.ProcessorCount;
            return pc;
        }

        // the kinds of errors counted in beamng.log; no line of it is sent (they hold folders with the user's name)
        static readonly (string Code, string[] Any)[] Codes =
        {
            ("no_material", new[] { "[no-material]" }),
            ("no_texture", new[] { "[no-texture]", "no texture", "missing texture", "failed to load texture" }),
            ("no_shape", new[] { "failed to load shape", "could not load shape", "unable to load shape" }),
            ("lua_error", new[] { "stack traceback", "attempt to index", "attempt to call", "attempt to compare", "attempt to perform arithmetic" }),
            ("out_of_memory", new[] { "out of memory", "out_of_memory", "outofmemory", "bad_alloc", "bad allocation" }),
            ("gpu_lost", new[] { "device_removed", "device_hung", "device_lost", "device removed", "device lost" }),
            ("shader_error", new[] { "failed to compile shader", "shader compile error", "shader compilation failed" }),
        };
        /// <summary>An error in one of our own scripts: its name in the mod and the line, nothing else of the message.</summary>
        static readonly Regex OurLua = new Regex(@"lua/ge/extensions/((?:magliaso|ticino|magliasina)[A-Za-z_/]{0,40}\.lua):(\d{1,6})", RegexOptions.Compiled);

        static Dictionary<string, object> GameLog(string user, DateTime since)
        {
            int errors = 0;
            var codes = new Dictionary<string, object>();
            var lua = new List<string>();
            try
            {
                var log = new FileInfo(Path.Combine(user, "beamng.log"));
                if (!log.Exists || log.LastWriteTimeUtc < since) return new Dictionary<string, object>();
                using (var fs = new FileStream(log.FullName, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                using (var r = new StreamReader(fs))
                {
                    string line;
                    for (int n = 0; n < 2_000_000 && (line = r.ReadLine()) != null; n++)
                    {
                        // "46.67970|E|source| message"; lines without a level go on with the message before them
                        int bar = line.IndexOf('|');
                        bool levelled = bar >= 0 && bar < 14 && line.Length > bar + 2 && line[bar + 2] == '|';
                        char lvl = levelled ? line[bar + 1] : ' ';
                        if (lvl == 'D' || lvl == 'I') continue;
                        if (lvl == 'E') errors++;
                        string low = line.ToLowerInvariant();
                        foreach (var c in Codes)
                            if (c.Any.Any(low.Contains)) codes[c.Code] = (codes.TryGetValue(c.Code, out var v) ? (int)v : 0) + 1;
                        if (lvl == 'W' || lua.Count >= 10) continue;
                        var m = OurLua.Match(line);
                        if (m.Success && !lua.Contains(m.Groups[1].Value + ":" + m.Groups[2].Value)) lua.Add(m.Groups[1].Value + ":" + m.Groups[2].Value);
                    }
                }
            }
            catch (Exception e) { Log.Write("performance data: beamng.log not read: " + e.Message); }
            return new Dictionary<string, object> { ["errors"] = errors, ["codes"] = codes, ["lua"] = lua };
        }

        // ------------------------------------------------------------------------------------------------ sending

        static List<FileInfo> Files(string pattern)
        {
            try { return Directory.Exists(Folder) ? new DirectoryInfo(Folder).GetFiles(pattern).OrderBy(f => f.LastWriteTimeUtc).ToList() : new List<FileInfo>(); }
            catch { return new List<FileInfo>(); }
        }

        static void Keep(Dictionary<string, object> p)
        {
            Directory.CreateDirectory(Folder);
            File.WriteAllText(Path.Combine(Folder, "pending_" + p["id"] + ".json"), Settings.Json.Serialize(p), new UTF8Encoding(false));
            foreach (var f in Files("pending_*.json").AsEnumerable().Reverse().Skip(KeepPending)) Delete(f.FullName);
        }

        /// <summary>Sends what waits; a file sent stays (the newest 20) so that the player can see it. False: something
        /// still waits (offline, the server busy): the next start tries again.</summary>
        public static async Task<bool> Send(Settings s)
        {
            foreach (var f in Files("pending_*.json"))
            {
                if (!s.PerfSend || !Open) return true;
                try
                {
                    string text = File.ReadAllText(f.FullName, Encoding.UTF8);
                    using (var r = await Http.PostAsync(Api + "/api/session", new StringContent(text, Encoding.UTF8, "application/json")))
                    {
                        int code = (int)r.StatusCode;
                        Log.Write("performance data: sent, answer " + code);
                        if (!r.IsSuccessStatusCode && code != 400 && code != 413) return false;
                        if (!r.IsSuccessStatusCode) { File.Delete(f.FullName); continue; }    // it will never take this one
                    }
                    if (!File.Exists(f.FullName)) continue;     // a no in the meantime
                    string sent = Path.Combine(Folder, "sent_" + f.Name.Substring("pending_".Length));
                    if (File.Exists(sent)) File.Delete(sent);
                    File.Move(f.FullName, sent);
                    File.SetLastWriteTimeUtc(sent, DateTime.UtcNow);
                }
                catch (Exception e) { Log.Write("performance data: not sent: " + e.GetBaseException().Message); return false; }
            }
            foreach (var f in Files("sent_*.json").AsEnumerable().Reverse().Skip(KeepSent)) Delete(f.FullName);
            return true;
        }

        // ------------------------------------------------------------------------------------------------ what is sent

        /// <summary>The last session sent, as it was sent; before the first one an example with this PC's parts.</summary>
        public static string Preview(Settings s, string user, out bool example)
        {
            example = true;
            try
            {
                var last = Files("sent_*.json").LastOrDefault();
                if (last != null) { string t = Graphics.Pretty(File.ReadAllText(last.FullName, Encoding.UTF8)); example = false; return t; }
            }
            catch (Exception e) { Log.Write("performance data: last one not read: " + e.Message); }
            var p = Session(s, user, BeamNG.Level, "driving", "clean", null);
            p["load_s"] = 142.5;
            p["start_s"] = 171;
            p["pc"] = PcInfo();
            p["gfx"] = new Dictionary<string, object> { ["GraphicOverallQuality"] = "Normal", ["GraphicDisplayResolutions"] = "1920 1080", ["vsync"] = false };
            p["drive"] = new Dictionary<string, object> { ["seconds"] = 1260, ["frames"] = 73080, ["fps"] = 58.0, ["p50_ms"] = 16.4, ["p99_ms"] = 31.0, ["over100"] = 9, ["cpu_ms"] = 9.8, ["gpu_ms"] = 15.1 };
            p["cells"] = new object[] { new Dictionary<string, object> { ["x"] = 3, ["y"] = -2, ["seconds"] = 95, ["fps"] = 44.0, ["over100"] = 3 } };
            p["memory"] = new Dictionary<string, object> { ["game_ram_gb"] = 14.2, ["free_ram_gb"] = 1.9, ["game_vram_gb"] = 6.4 };
            p["log"] = new Dictionary<string, object> { ["errors"] = 12, ["codes"] = new Dictionary<string, object> { ["no_material"] = 4 }, ["lua"] = new object[0] };
            return Graphics.Pretty(Settings.Json.Serialize(p));
        }
    }
}
