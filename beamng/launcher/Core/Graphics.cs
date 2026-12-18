using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;

namespace MagliasinaLauncher.Core
{
    /// <summary>The game's graphics settings in &lt;user&gt;\settings\settings.json: "lowest" sets the heavy ones to the
    /// game's lowest values (after a crash, mostly out of video memory), "restore" puts the copy of before back.</summary>
    public static class Graphics
    {
        /// <summary>The lowest value of each setting, as the game's own graphics options define them (BeamNG 0.41).</summary>
        public static readonly Dictionary<string, object> Lowest = new Dictionary<string, object>
        {
            ["GraphicOverallQuality"] = "Lowest",
            ["GraphicMeshQuality"] = "Lowest",
            ["GraphicTextureQuality"] = "Lowest",
            ["GraphicLightingQuality"] = "Lowest",
            ["GraphicShadowsQuality"] = "Lowest",
            ["GraphicGrassDensity"] = 0,
        };

        /// <summary>The rest of the game's "Lowest" preset, set only on keys the file already has (their exact names
        /// were read from a player's file, not from the game's code): a part of the key name and its lowest value.</summary>
        static readonly (string part, object value)[] LowestIfPresent =
        {
            ("TerrainQuality", "Lowest"), ("ClusteredQuality", "Lowest"), ("Clustered", "Lowest"),
            ("Anisotropic", 0), ("MaxDecalCount", 2000),
            ("DynReflection", "Disabled"), ("DynMirrors", "Disabled"), ("Clouds", "Disabled"),
        };

        /// <summary>The keys of the file to set for "lowest".</summary>
        static Dictionary<string, object> Targets(Dictionary<string, object> d)
        {
            var t = new Dictionary<string, object>(Lowest);
            foreach (var k in d.Keys.ToList())
            {
                if (!k.StartsWith("Graphic", StringComparison.Ordinal) || t.ContainsKey(k)) continue;
                foreach (var (part, value) in LowestIfPresent)
                {
                    if (!k.EndsWith(part, StringComparison.Ordinal)) continue;
                    var old = d[k];
                    // a quality string stays a string, a number a number; booleans and other shapes are left alone
                    if (value is string && old is string || !(value is string) && IsNumber(old)) t[k] = value;
                    break;
                }
            }
            return t;
        }

        static bool IsNumber(object o) => o is int || o is long || o is decimal || o is double;

        public static string File(string user) => Path.Combine(user, "settings", "settings.json");
        static string Backup => Path.Combine(Settings.Dir, "game_settings_before_lowest.json");

        static string KeysFile => Path.Combine(Settings.Dir, "game_settings_lowest_keys.txt");

        public static bool HasBackup => System.IO.File.Exists(Backup);

        /// <summary>Sets the lowest values; the first time (no copy yet) keeps a copy of the file as it was.</summary>
        public static void SetLowest(string user)
        {
            if (BeamNG.Running()) throw new InvalidOperationException(T.Get("game.running.graphics"));
            string f = File(user);
            Directory.CreateDirectory(Path.GetDirectoryName(f));
            var d = Read(f);
            if (!HasBackup)
            {
                Directory.CreateDirectory(Settings.Dir);
                System.IO.File.WriteAllText(Backup, System.IO.File.Exists(f) ? System.IO.File.ReadAllText(f) : "", new UTF8Encoding(false));
            }
            var changed = new List<string>();
            var targets = Targets(d);
            System.IO.File.WriteAllText(KeysFile, string.Join("\n", targets.Keys), new UTF8Encoding(false));
            foreach (var kv in targets)
            {
                d.TryGetValue(kv.Key, out var old);
                if (!Equals(old?.ToString(), kv.Value?.ToString())) changed.Add($"{kv.Key} {old ?? "(default)"} -> {kv.Value}");
                d[kv.Key] = kv.Value;
            }
            Write(f, d);
            Log.Write($"graphics set to the lowest in {f}: " + (changed.Count == 0 ? "nothing to change" : string.Join(", ", changed)));
        }

        /// <summary>Puts the settings of before back (only the graphics keys: anything else the game saved since stays).</summary>
        public static void Restore(string user)
        {
            if (BeamNG.Running()) throw new InvalidOperationException(T.Get("game.running.graphics"));
            if (!HasBackup) return;
            string f = File(user);
            var before = Parse(System.IO.File.ReadAllText(Backup));
            var d = Read(f);
            var keys = System.IO.File.Exists(KeysFile)
                ? System.IO.File.ReadAllLines(KeysFile).Where(k => k.Length > 0).ToList()
                : Lowest.Keys.ToList();
            foreach (var k in keys)
            {
                if (before.TryGetValue(k, out var v)) d[k] = v;
                else d.Remove(k);   // was the game's default
            }
            Write(f, d);
            System.IO.File.Delete(Backup);
            if (System.IO.File.Exists(KeysFile)) System.IO.File.Delete(KeysFile);
            Log.Write($"graphics of before restored in {f}");
        }

        static Dictionary<string, object> Read(string f) =>
            System.IO.File.Exists(f) ? Parse(System.IO.File.ReadAllText(f)) : new Dictionary<string, object>();

        static Dictionary<string, object> Parse(string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return new Dictionary<string, object>();
            return Settings.Json.Deserialize<Dictionary<string, object>>(text) ?? new Dictionary<string, object>();
        }

        static void Write(string f, Dictionary<string, object> d)
        {
            string tmp = f + ".magliasina.tmp";
            System.IO.File.WriteAllText(tmp, Pretty(Settings.Json.Serialize(d)), new UTF8Encoding(false));
            if (System.IO.File.Exists(f)) System.IO.File.Replace(tmp, f, null);
            else System.IO.File.Move(tmp, f);
        }

        /// <summary>One key per line, as the game writes the file (JavaScriptSerializer writes one long line).</summary>
        static string Pretty(string json)
        {
            var sb = new StringBuilder();
            int depth = 0;
            bool str = false, esc = false;
            foreach (char c in json)
            {
                if (str)
                {
                    sb.Append(c);
                    if (esc) esc = false;
                    else if (c == '\\') esc = true;
                    else if (c == '"') str = false;
                    continue;
                }
                switch (c)
                {
                    case '"': str = true; sb.Append(c); break;
                    case '{': case '[': depth++; sb.Append(c).Append('\n').Append(new string(' ', depth * 2)); break;
                    case '}': case ']': depth--; sb.Append('\n').Append(new string(' ', depth * 2)).Append(c); break;
                    case ',': sb.Append(c).Append('\n').Append(new string(' ', depth * 2)); break;
                    case ':': sb.Append(": "); break;
                    default: sb.Append(c); break;
                }
            }
            return sb.ToString();
        }
    }
}
