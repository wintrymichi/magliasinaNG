using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>The hill climb level (michi, 2026-12-22: "livello solo della magliasina che avvii dal launcher"): the
    /// Magliaso - Pura time trial cut out of the map as a small level of its own, magliasina_cronoscalata. One zip
    /// (magliasina_cronoscalata*.zip) on the release "cronoscalata" (beamng/pipeline/cronoscalata.py, workflow
    /// cronoscalata.yml). It sits in mods beside the map and never touches the map's zips: the map's installer only
    /// handles magliaso_pura*.zip. The time trial is the same route as the map's, so its times go to the same
    /// leaderboards (the level's own copy of tempi.lua writes them into the same settings\magliasina\tempi.json).</summary>
    /// <summary>One time trial of the map as a level of its own (beamng/pipeline/cronoscalata.py RACES).</summary>
    public sealed class CronoRace
    {
        public string Id, Level, NameIt, NameEn;
        public string Name => T.Lang == "it" ? NameIt : NameEn;
    }

    public static class Crono
    {
        public const string Tag = "cronoscalata";

        /// <summary>Every level on the release, in the order of the map's time trials (michi 2026-12-22: "metti anche
        /// le altre cronoscalate"). The level names must match cronoscalata.RACES; none is the start of another, so a
        /// zip belongs to one level only.</summary>
        public static readonly CronoRace[] Races =
        {
            new CronoRace { Id = "001-Magliaso_Pura", Level = "magliasina_cronoscalata", NameIt = "Cronoscalata Magliaso – Pura", NameEn = "Hill climb Magliaso – Pura" },
            new CronoRace { Id = "002-Penudria", Level = "magliasina_crono_penudria", NameIt = "Cronoscalata della Penudria", NameEn = "Penudria hill climb" },
            new CronoRace { Id = "003-Astano_Banco", Level = "magliasina_crono_astano", NameIt = "Tornanti Astano – Banco", NameEn = "Astano – Banco hairpins" },
            new CronoRace { Id = "004-Giro_villaggi", Level = "magliasina_crono_villaggi", NameIt = "Giro dei villaggi Novaggio – Breno", NameEn = "Village loop Novaggio – Breno" },
            new CronoRace { Id = "005-Prova_speciale_Aranno", Level = "magliasina_rally_aranno", NameIt = "Prova speciale rally Novaggio – Aranno", NameEn = "Rally stage Novaggio – Aranno" },
        };

        public static CronoRace Find(string id) => Races.FirstOrDefault(r => r.Id == id) ?? Races[0];

        static bool IsZip(CronoRace c, string name) =>
            name.StartsWith(c.Level, StringComparison.OrdinalIgnoreCase) && name.EndsWith(".zip", StringComparison.OrdinalIgnoreCase);

        public static Asset Zip(CronoRace c, Release r) => r?.Assets.Where(a => IsZip(c, a.Name)).OrderBy(a => a.Name.Length).FirstOrDefault();

        /// <summary>The level's zips in mods (whoever put them there).</summary>
        public static List<FileInfo> Local(CronoRace c, string mods)
        {
            try { return Directory.Exists(mods) ? new DirectoryInfo(mods).GetFiles("*.zip").Where(f => IsZip(c, f.Name)).ToList() : new List<FileInfo>(); }
            catch (Exception e) { Log.Write("crono: mods not read: " + e.Message); return new List<FileInfo>(); }
        }

        /// <summary>What the launcher installed of this level (CronoFile: the only level of launcher 1.8).</summary>
        public static InstalledFile Owned(Settings s, CronoRace c) =>
            s.CronoFiles.FirstOrDefault(f => IsZip(c, f.Name)) ?? (s.CronoFile != null && IsZip(c, s.CronoFile.Name) ? s.CronoFile : null);

        static void SetFile(Settings s, CronoRace c, InstalledFile f)
        {
            s.CronoFiles.RemoveAll(x => IsZip(c, x.Name));
            if (s.CronoFile != null && IsZip(c, s.CronoFile.Name)) s.CronoFile = null;
            if (f != null) s.CronoFiles.Add(f);
            s.Save();
        }

        /// <summary>The zip the launcher put in mods, still there with its size.</summary>
        public static bool Installed(Settings s, CronoRace c, string mods)
        {
            var f = Owned(s, c);
            if (f == null) return false;
            var fi = new FileInfo(Path.Combine(mods, f.Name));
            return fi.Exists && fi.Length == f.Size;
        }

        /// <summary>The installed zip is the release's (sha256, else name and size).</summary>
        public static bool Current(Settings s, CronoRace c, Release r)
        {
            var a = Zip(c, r);
            var f = Owned(s, c);
            if (a == null || f == null) return false;
            if (!string.Equals(a.Name, f.Name, StringComparison.OrdinalIgnoreCase) || a.Size != f.Size) return false;
            return a.Sha256 == null || f.Sha256 == null || a.Sha256 == f.Sha256;
        }

        static string Part(string mods, Asset a) => Path.Combine(mods, a.Name + ".part");

        /// <summary>Downloads the zip into mods (a .part file that goes on after a stop), checks its sha256, removes
        /// older zips of the level, turns it on in mods\db.json and clears the level's cache.</summary>
        public static async Task Install(Settings s, CronoRace c, string user, Release r, Action<long, long> report, CancellationToken ct)
        {
            if (BeamNG.Running()) throw new UserError(T.Get("game.running"));
            var a = Zip(c, r) ?? throw new UserError(T.Get("crono.none"));
            string mods = BeamNG.Mods(user);
            Directory.CreateDirectory(mods);
            string part = Part(mods, a);
            string info = part + ".info";
            string key = (a.Sha256 ?? a.Updated.ToString("o")) + "|" + a.Size;
            if (!File.Exists(info) || File.ReadAllText(info) != key) { TryDelete(part); File.WriteAllText(info, key); }
            long have = File.Exists(part) ? new FileInfo(part).Length : 0;
            if (have > a.Size) { TryDelete(part); have = 0; }
            var gh = new GitHub(s.Repo);
            for (int attempt = 0; have < a.Size; attempt++)
            {
                try
                {
                    using (var resp = await gh.Open(a, have, ct))
                    {
                        if (have > 0 && resp.StatusCode != HttpStatusCode.PartialContent) { have = 0; TryDelete(part); }
                        using (var src = await resp.Content.ReadAsStreamAsync())
                        using (var dst = new FileStream(part, FileMode.Append, FileAccess.Write, FileShare.Read, 1 << 20))
                        {
                            var buf = new byte[1 << 20];
                            int n;
                            var last = DateTime.MinValue;
                            while ((n = await src.ReadAsync(buf, 0, buf.Length, ct)) > 0)
                            {
                                await dst.WriteAsync(buf, 0, n, ct);
                                have += n;
                                if ((DateTime.UtcNow - last).TotalMilliseconds > 150) { last = DateTime.UtcNow; report(have, a.Size); }
                            }
                        }
                    }
                    if (have < a.Size) throw new IOException("the connection closed early");
                }
                catch (Exception e) when (!(e is OperationCanceledException) && attempt < 5)
                {
                    Log.Write($"crono download: {e.Message}, again from {have} bytes");
                    await Task.Delay(2000 * (attempt + 1), ct);
                    have = File.Exists(part) ? new FileInfo(part).Length : 0;
                }
            }
            report(a.Size, a.Size);
            string sha = await Task.Run(() => Hash(part, ct), ct);
            if (a.Sha256 != null && sha != a.Sha256)
            {
                TryDelete(part);
                throw new UserError(T.Get("crono.bad"));
            }
            if (BeamNG.Running()) throw new UserError(T.Get("game.running"));
            foreach (var f in Local(c, mods)) { f.Delete(); Log.Write("crono: old zip removed: " + f.FullName); }
            File.Move(part, Path.Combine(mods, a.Name));
            TryDelete(info);
            SetFile(s, c, new InstalledFile { Name = a.Name, Size = a.Size, Sha256 = sha });
            ClearCache(c, user);
            TurnOn(mods, a.Name);
            Log.Write($"crono: installed {a.Name} ({a.Size} bytes)");
        }

        public static void Remove(Settings s, CronoRace c, string user)
        {
            if (BeamNG.Running()) throw new UserError(T.Get("game.running"));
            string mods = BeamNG.Mods(user);
            foreach (var f in Local(c, mods)) { f.Delete(); Log.Write("crono: removed " + f.FullName); }
            try { foreach (var f in Directory.GetFiles(mods, c.Level + "*.zip.part*")) File.Delete(f); } catch { /* in use */ }
            ClearCache(c, user);
            SetFile(s, c, null);
        }

        static void ClearCache(CronoRace c, string user)
        {
            string cache = Path.Combine(user, "temp", "levels", c.Level);
            try { if (Directory.Exists(cache)) Directory.Delete(cache, true); }
            catch (Exception e) { Log.Write("crono: cache not cleared: " + e.Message); }
        }

        /// <summary>mods\db.json: the level's zip on (the game turns every mod off after an update). Untouched when it
        /// cannot be read; the game adds a new zip by itself, active.</summary>
        public static void TurnOn(string mods, string name)
        {
            string db = Path.Combine(mods, "db.json");
            if (!File.Exists(db)) return;
            try
            {
                var root = Settings.Json.DeserializeObject(File.ReadAllText(db, Encoding.UTF8)) as Dictionary<string, object>;
                if (root == null || !(root.TryGetValue("mods", out var m) && m is Dictionary<string, object> list)) return;
                int changed = 0;
                foreach (var e in list.Values.OfType<Dictionary<string, object>>())
                {
                    string file = e.TryGetValue("filename", out var fn) && fn is string fs ? Path.GetFileName(fs.Replace('/', '\\')) : null;
                    if (!string.Equals(file, name, StringComparison.OrdinalIgnoreCase)) continue;
                    if (e.TryGetValue("active", out var act) && act is bool on && on) continue;
                    e["active"] = true;
                    changed++;
                }
                if (changed == 0) return;
                File.WriteAllText(db, Settings.Json.Serialize(root), new UTF8Encoding(false));
                Log.Write("crono: turned on in mods\\db.json");
            }
            catch (Exception e) { Log.Write("crono: mods\\db.json not changed: " + e.Message); }
        }

        /// <summary>Starts the game straight into the level. The level's default spawn point is on the start of its
        /// race (spawn_start), so a spawn chosen earlier for it is taken back.</summary>
        public static Process Start(Settings s, CronoRace c, string game, string user)
        {
            string exe = BeamNG.GameExe(game) ?? throw new UserError(T.Get("game.missing"));
            TurnOn(BeamNG.Mods(user), Owned(s, c)?.Name);
            Spawns.Apply(user, null, c.Level);
            var psi = new ProcessStartInfo(exe) { WorkingDirectory = game, UseShellExecute = false, Arguments = "-level " + c.Level + "/main.level.json" };
            var p = Process.Start(psi);
            Log.Write($"crono: game started: {exe} {psi.Arguments}");
            return p;
        }

        static string Hash(string path, CancellationToken ct)
        {
            using (var sha = SHA256.Create())
            using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
            {
                var buf = new byte[1 << 20];
                int n;
                while ((n = f.Read(buf, 0, buf.Length)) > 0) { ct.ThrowIfCancellationRequested(); sha.TransformBlock(buf, 0, n, null, 0); }
                sha.TransformFinalBlock(buf, 0, 0);
                return string.Concat(sha.Hash.Select(b => b.ToString("x2")));
            }
        }

        static void TryDelete(string path)
        {
            try { if (File.Exists(path)) File.Delete(path); } catch { /* in use */ }
        }
    }
}
