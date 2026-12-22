using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;

namespace MagliasinaLauncher.Core
{
    /// <summary>One mod in the mods folder that changes the Malcantone map besides the installed zips.</summary>
    public sealed class OtherMod
    {
        public string Name;        // file or folder name
        public string Path;
        public bool Folder;        // mods\unpacked\<name>
        public bool Active;        // on in mods\db.json, or not in it yet (the game turns new mods on)
        public string DbKey;       // its entry in db.json, or null
    }

    /// <summary>Mods that would mix with the installed map: the test overlays (zz_mng_*.zip, also unpacked) and any other
    /// zip or unpacked folder that carries levels/magliaso_pura. An install turns them off, so a new version never runs
    /// with an overlay made for an older one. Off = active false in mods\db.json (the game's own switch, the player can
    /// turn it back on in the mod manager); a mod the game has not listed yet is moved to &lt;user&gt;\magliasina_disabled.</summary>
    public static class OtherMods
    {
        const string LevelPrefix = "levels/" + BeamNG.Level + "/";
        static readonly Dictionary<string, bool> ZipCache = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);

        public static string DisabledDir(Installer inst) => System.IO.Path.Combine(inst.UserFolder, "magliasina_disabled");

        static bool IsOverlayName(string name) => name.StartsWith("zz_mng", StringComparison.OrdinalIgnoreCase);

        static bool IsMapZip(string name) =>
            name.StartsWith("magliaso_pura", StringComparison.OrdinalIgnoreCase) && name.EndsWith(".zip", StringComparison.OrdinalIgnoreCase);

        /// <summary>Does the zip carry files of the level? Read from its central directory (fast, also for big zips),
        /// remembered by name, size and date for the rest of the session.</summary>
        static bool HasLevel(FileInfo f)
        {
            string key = f.FullName + "|" + f.Length + "|" + f.LastWriteTimeUtc.Ticks;
            lock (ZipCache)
                if (ZipCache.TryGetValue(key, out bool known)) return known;
            bool has = false;
            try
            {
                using (var z = ZipFile.OpenRead(f.FullName))
                    has = z.Entries.Any(e => e.FullName.Replace('\\', '/').TrimStart('/').StartsWith(LevelPrefix, StringComparison.OrdinalIgnoreCase));
            }
            catch (Exception e) { Log.Write($"mod {f.Name} not read: {e.Message}"); }
            lock (ZipCache) ZipCache[key] = has;
            return has;
        }

        /// <summary>Every such mod, with whether the game would load it.</summary>
        public static List<OtherMod> Find(Installer inst)
        {
            var list = new List<OtherMod>();
            string mods = inst.Mods;
            if (!Directory.Exists(mods)) return list;
            var ours = new HashSet<string>(inst.InstalledNames, StringComparer.OrdinalIgnoreCase);
            try
            {
                foreach (var dir in new[] { mods, System.IO.Path.Combine(mods, "repo") })
                {
                    if (!Directory.Exists(dir)) continue;
                    foreach (var f in new DirectoryInfo(dir).GetFiles("*.zip"))
                    {
                        if (IsMapZip(f.Name) || ours.Contains(f.Name)) continue;
                        if (IsOverlayName(f.Name) || HasLevel(f))
                            list.Add(new OtherMod { Name = f.Name, Path = f.FullName });
                    }
                }
                string unpacked = System.IO.Path.Combine(mods, "unpacked");
                if (Directory.Exists(unpacked))
                    foreach (var d in new DirectoryInfo(unpacked).GetDirectories())
                        if (IsOverlayName(d.Name) || Directory.Exists(System.IO.Path.Combine(d.FullName, "levels", BeamNG.Level)))
                            list.Add(new OtherMod { Name = d.Name, Path = d.FullName, Folder = true });
            }
            catch (Exception e) { Log.Write("mods not read: " + e.Message); }

            var db = ReadDb(mods);
            foreach (var m in list)
            {
                m.DbKey = FindKey(db, m);
                m.Active = m.DbKey == null || !(Mods(db)[m.DbKey] is Dictionary<string, object> e) ||
                           !(e.TryGetValue("active", out var a) && a is bool on && !on);
            }
            return list;
        }

        /// <summary>Turns every active one off. Returns their names.</summary>
        public static List<string> DisableAll(Installer inst)
        {
            var done = new List<string>();
            List<OtherMod> found;
            try { found = Find(inst).Where(m => m.Active).ToList(); }
            catch (Exception e) { Log.Write("other mods not checked: " + e.Message); return done; }
            if (found.Count == 0) return done;
            if (BeamNG.Running()) { Log.Write("other mods left on: the game is running"); return done; }

            string mods = inst.Mods;
            var db = ReadDb(mods);
            int changed = 0;
            foreach (var m in found)
            {
                try
                {
                    if (m.DbKey != null && Mods(db)[m.DbKey] is Dictionary<string, object> e)
                    {
                        e["active"] = false;
                        changed++;
                        Log.Write($"other mod turned off in db.json: {m.Name}");
                    }
                    else
                    {
                        // not listed by the game yet: it would be turned on at the next start, so it goes out of mods
                        string to = DisabledDir(inst);
                        Directory.CreateDirectory(to);
                        string dst = System.IO.Path.Combine(to, m.Name);
                        if (m.Folder) { if (Directory.Exists(dst)) Directory.Delete(dst, true); Directory.Move(m.Path, dst); }
                        else { if (File.Exists(dst)) File.Delete(dst); File.Move(m.Path, dst); }
                        Log.Write($"other mod moved out of mods: {m.Path} -> {dst}");
                    }
                    done.Add(m.Name);
                }
                catch (Exception x) { Log.Write($"other mod {m.Name} not turned off: {x.Message}"); }
            }
            if (changed > 0) WriteDb(mods, db);
            return done;
        }

        // ------------------------------------------------------------------------------------------------ db.json

        static Dictionary<string, object> ReadDb(string mods)
        {
            string f = System.IO.Path.Combine(mods, "db.json");
            try
            {
                if (File.Exists(f) && Settings.Json.DeserializeObject(File.ReadAllText(f, Encoding.UTF8)) is Dictionary<string, object> root) return root;
            }
            catch (Exception e) { Log.Write("mods\\db.json not read: " + e.Message); }
            return null;
        }

        static Dictionary<string, object> Mods(Dictionary<string, object> db) =>
            db != null && db.TryGetValue("mods", out var m) && m is Dictionary<string, object> d ? d : new Dictionary<string, object>();

        static string FindKey(Dictionary<string, object> db, OtherMod m)
        {
            foreach (var kv in Mods(db))
            {
                if (!(kv.Value is Dictionary<string, object> e)) continue;
                string fn = e.TryGetValue("filename", out var a) ? a as string : null;
                string full = (e.TryGetValue("fullpath", out var b) ? b as string : null) ?? "";
                if (m.Folder)
                {
                    if (full.Replace('\\', '/').TrimEnd('/').EndsWith("/unpacked/" + m.Name, StringComparison.OrdinalIgnoreCase)) return kv.Key;
                }
                else if (string.Equals(System.IO.Path.GetFileName((fn ?? "").Replace('/', '\\')), m.Name, StringComparison.OrdinalIgnoreCase)
                         || full.Replace('\\', '/').EndsWith("/" + m.Name, StringComparison.OrdinalIgnoreCase))
                    return kv.Key;
            }
            return null;
        }

        static void WriteDb(string mods, Dictionary<string, object> db)
        {
            string f = System.IO.Path.Combine(mods, "db.json");
            try
            {
                Directory.CreateDirectory(Settings.Dir);
                File.Copy(f, System.IO.Path.Combine(Settings.Dir, "db.json.bak"), true);
                File.WriteAllText(f, Settings.Json.Serialize(db), new UTF8Encoding(false));
            }
            catch (Exception e) { Log.Write("mods\\db.json not written: " + e.Message); }
        }
    }
}
