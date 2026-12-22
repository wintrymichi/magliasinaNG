using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;

namespace MagliasinaLauncher.Core
{
    public sealed class SpawnPoint
    {
        public string Id;      // the object name in the level (spawn_magliaso)
        public string Label;   // Magliaso
        public override string ToString() => Label;
    }

    /// <summary>Where the car starts. The game's own way (BeamNG 0.41, lua/ge/setSpawnpoint.lua): the spawn point a
    /// player picked last for a level is &lt;user&gt;\settings\cloud\game-state.json, levels.&lt;level&gt;.defaultSpawnPointName,
    /// and spawn.lua takes it when the level loads (also through -level). The launcher writes the choice there before
    /// starting the game. The points are the level's own, read from info.json in the installed zip.</summary>
    public static class Spawns
    {
        const string InfoEntry = "levels/" + BeamNG.Level + "/info.json";

        public static List<SpawnPoint> Read(Installer inst)
        {
            var list = new List<SpawnPoint>();
            foreach (var name in inst.InstalledNames.OrderBy(n => n.Length))
            {
                string path = Path.Combine(inst.Mods, name);
                try
                {
                    if (!File.Exists(path)) continue;
                    using (var z = ZipFile.OpenRead(path))
                    {
                        var e = z.Entries.FirstOrDefault(x => string.Equals(x.FullName.Replace('\\', '/').TrimStart('/'), InfoEntry, StringComparison.OrdinalIgnoreCase));
                        if (e == null) continue;
                        string text;
                        using (var r = new StreamReader(e.Open(), Encoding.UTF8)) text = r.ReadToEnd();
                        if (!(Settings.Json.DeserializeObject(text) is Dictionary<string, object> info)) continue;
                        string def = info.TryGetValue("defaultSpawnPointName", out var d) ? d as string : null;
                        if (info.TryGetValue("spawnPoints", out var sp) && sp is IEnumerable arr)
                            foreach (var o in arr)
                                if (o is Dictionary<string, object> p && p.TryGetValue("objectname", out var on) && on is string id && id.Length > 0)
                                    list.Add(new SpawnPoint { Id = id, Label = Pretty(id) });
                        // the level's default first, then the three of the Cantonale, then the villages by name
                        list = list.OrderBy(x => x.Id == def ? 0 : x.Id == "spawn_mid" || x.Id == "spawn_pura" ? 1 : 2)
                                   .ThenBy(x => x.Id == "spawn_mid" ? 0 : 1).ThenBy(x => x.Label, StringComparer.CurrentCultureIgnoreCase).ToList();
                        Log.Write($"spawn points in {name}: {list.Count}");
                        return list;
                    }
                }
                catch (Exception x) { Log.Write($"spawn points of {name} not read: {x.Message}"); }
            }
            return list;
        }

        /// <summary>spawn_ponte_tresa -> Ponte Tresa; spawn_mid -> halfway up the Cantonale.</summary>
        public static string Pretty(string id)
        {
            if (id == "spawn_mid") return T.Get("spawn.mid");
            if (id == "spawn_pura") return T.Get("spawn.pura");
            string s = id.StartsWith("spawn_", StringComparison.OrdinalIgnoreCase) ? id.Substring(6) : id;
            var words = s.Split(new[] { '_' }, StringSplitOptions.RemoveEmptyEntries).Select(w => w.ToLowerInvariant()).ToList();
            var sb = new StringBuilder();
            for (int i = 0; i < words.Count; i++)
            {
                string w = words[i];
                bool small = i > 0 && (w == "di" || w == "da" || w == "del" || w == "della" || w == "al" || w == "sul");
                string t = small ? w : CultureInfo.InvariantCulture.TextInfo.ToTitleCase(w);
                // Cassina d'Agno: the slug lost the apostrophe (spawn_cassina_d_agno)
                if (w == "d" && i > 0 && i + 1 < words.Count) { sb.Append(" d'"); continue; }
                if (sb.Length > 0 && !sb.ToString().EndsWith("'")) sb.Append(' ');
                sb.Append(t);
            }
            return sb.ToString();
        }

        static string StateFile(string user) => Path.Combine(user, "settings", "cloud", "game-state.json");

        /// <summary>Writes the choice where the game reads it (null: the level's own default).</summary>
        public static void Apply(string user, string spawn, string level = null)
        {
            level = level ?? BeamNG.Level;
            if (user == null) return;
            string f = StateFile(user);
            try
            {
                Dictionary<string, object> d = null;
                if (File.Exists(f)) d = Settings.Json.DeserializeObject(File.ReadAllText(f, Encoding.UTF8)) as Dictionary<string, object>;
                if (d == null) d = new Dictionary<string, object>();
                if (!(d.TryGetValue("levels", out var l) && l is Dictionary<string, object> levels)) d["levels"] = levels = new Dictionary<string, object>();
                if (!(levels.TryGetValue(level, out var m) && m is Dictionary<string, object> lev)) levels[level] = lev = new Dictionary<string, object>();
                string before = lev.TryGetValue("defaultSpawnPointName", out var b) ? b as string : null;
                if (before == spawn) return;
                if (spawn == null) lev.Remove("defaultSpawnPointName"); else lev["defaultSpawnPointName"] = spawn;
                Directory.CreateDirectory(Path.GetDirectoryName(f));
                string tmp = f + ".magliasina.tmp";
                File.WriteAllText(tmp, Settings.Json.Serialize(d), new UTF8Encoding(false));
                if (File.Exists(f)) File.Replace(tmp, f, null); else File.Move(tmp, f);
                Log.Write($"spawn point for {level}: {spawn ?? "(level default)"} in {f}");
            }
            catch (Exception e) { Log.Write("spawn point not set: " + e.Message); }
        }
    }
}
