using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;

namespace MagliasinaLauncher.Core
{
    /// <summary>The game's graphics settings in &lt;user&gt;\settings\settings.json: a preset (the game's own Lowest, Low,
    /// Normal, Ultra, or the launcher's "16 GB of RAM"), offered after a crash and in Settings; "restore" puts the copy of
    /// the file from before the first preset back.</summary>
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

        /// <summary>The presets the launcher offers: the game's own Lowest, Low, Normal and Ultra, and "Ram16" (Low with
        /// less traffic, simple traffic cars, no grass and the lowest meshes, for PCs with 16 GB of RAM).</summary>
        public static readonly string[] Presets = { "Lowest", "Low", "Normal", "Ultra", "Ram16" };

        /// <summary>The game's presets file (BeamNG 0.41: lua/ge/extensions/core/settings/settingsPresets.json, what its
        /// own "Overall quality" menu applies), read from the installed game; a copy of the 0.41 file when it is not found.</summary>
        static Dictionary<string, object> GamePreset(string game, string name)
        {
            try
            {
                string f = game == null ? null : Path.Combine(game, "lua", "ge", "extensions", "core", "settings", "settingsPresets.json");
                if (f != null && System.IO.File.Exists(f)
                    && Settings.Json.DeserializeObject(System.IO.File.ReadAllText(f)) is Dictionary<string, object> all
                    && all.TryGetValue(name, out var p) && p is Dictionary<string, object> d && d.Count > 0)
                    return new Dictionary<string, object>(d);
            }
            catch (Exception e) { Log.Write("game presets not read: " + e.Message); }
            return Settings.Json.DeserializeObject(Fallback) is Dictionary<string, object> fb && fb.TryGetValue(name, out var q)
                && q is Dictionary<string, object> dd ? new Dictionary<string, object>(dd) : new Dictionary<string, object>();
        }

        /// <summary>Every key the preset sets, GraphicOverallQuality included (the game shows the preset by that name).</summary>
        static Dictionary<string, object> PresetKeys(Dictionary<string, object> file, string game, string name)
        {
            if (name == "Lowest")
            {
                var t = Targets(file);
                foreach (var kv in GamePreset(game, "Lowest")) if (!t.ContainsKey(kv.Key)) t[kv.Key] = kv.Value;
                return t;
            }
            if (name == "Ram16")
            {
                var r = GamePreset(game, "Low");
                r["GraphicOverallQuality"] = "Custom";
                r["GraphicMeshQuality"] = "Lowest";
                r["GraphicGrassDensity"] = 0;
                // traffic cars take the most memory after the map: fewer, and the game's simple traffic models
                // (gameplay/traffic: trafficAmount 0 = as many as the CPU allows)
                r["trafficAmount"] = 3;
                r["trafficParkingAmount"] = 6;
                r["trafficExtraAmount"] = 0;
                r["trafficSimpleVehicles"] = true;
                return r;
            }
            var g = GamePreset(game, name);
            g["GraphicOverallQuality"] = name;
            return g;
        }

        /// <summary>The preset the game is set to ("Ultra", "Custom"...), null when its settings file has none.</summary>
        public static string Current(string user)
        {
            try { return Read(File(user)).TryGetValue("GraphicOverallQuality", out var v) ? v as string : null; }
            catch (Exception e) { Log.Write("graphics settings not read: " + e.Message); return null; }
        }

        /// <summary>Sets the lowest values (kept for the crash notice and the build's test).</summary>
        public static void SetLowest(string user, string game = null) => Apply(user, game, "Lowest");

        /// <summary>Sets a preset; the first time (no copy yet) keeps a copy of the file as it was. The keys changed are
        /// remembered across presets, so «restore» puts back every one of them.</summary>
        public static void Apply(string user, string game, string preset)
        {
            if (BeamNG.Running()) throw new InvalidOperationException(T.Get("game.running.graphics"));
            if (!Presets.Contains(preset)) throw new ArgumentException("unknown preset " + preset);
            string f = File(user);
            Directory.CreateDirectory(Path.GetDirectoryName(f));
            var d = Read(f);
            if (!HasBackup)
            {
                Directory.CreateDirectory(Settings.Dir);
                System.IO.File.WriteAllText(Backup, System.IO.File.Exists(f) ? System.IO.File.ReadAllText(f) : "", new UTF8Encoding(false));
                if (System.IO.File.Exists(KeysFile)) System.IO.File.Delete(KeysFile);
            }
            var changed = new List<string>();
            var targets = PresetKeys(d, game, preset);
            var keys = new HashSet<string>(System.IO.File.Exists(KeysFile) ? System.IO.File.ReadAllLines(KeysFile).Where(k => k.Length > 0) : Enumerable.Empty<string>());
            keys.UnionWith(targets.Keys);
            System.IO.File.WriteAllText(KeysFile, string.Join("\n", keys), new UTF8Encoding(false));
            foreach (var kv in targets)
            {
                d.TryGetValue(kv.Key, out var old);
                if (!Equals(old?.ToString(), kv.Value?.ToString())) changed.Add($"{kv.Key} {old ?? "(default)"} -> {kv.Value}");
                d[kv.Key] = kv.Value;
            }
            Write(f, d);
            Log.Write($"graphics preset {preset} in {f}: " + (changed.Count == 0 ? "nothing to change" : string.Join(", ", changed)));
        }

        /// <summary>Puts the settings of before back (only the keys the launcher set: anything else the game saved since stays).</summary>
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

        /// <summary>A copy of settingsPresets.json of BeamNG 0.41 (the four presets the launcher uses).</summary>
        const string Fallback = @"{
""Lowest"":{""GraphicMeshQuality"":""Lowest"",""GraphicTerrainQuality"":""Lowest"",""GraphicTextureQuality"":""Lowest"",""GraphicLightingQuality"":""Lowest"",""GraphicShadowsQuality"":""Lowest"",""lastSplitCastersEnabled"":false,""vehicleShadowEnabled"":false,""GraphicMaxDecalCount"":2000,""GraphicAnisotropic"":0,""GraphicGrassDensity"":0,""GraphicDynReflectionQuality"":""Disabled"",""GraphicDynMirrorsQuality"":""Disabled"",""GraphicCloudsQuality"":""Disabled"",""GraphicClusteredQuality"":""Lowest"",""PostFXSSAOGeneralQuality"":""Off"",""PostFXScreenSpaceShadowsEnabled"":false,""PostFXSpecularOcclusionEnabled"":false,""PostFXSSREnabled"":false,""PostFXSSRQuality"":""Off"",""SkipGenerateLicencePlate"":true},
""Low"":{""GraphicMeshQuality"":""Low"",""GraphicTerrainQuality"":""Low"",""GraphicTextureQuality"":""Low"",""GraphicLightingQuality"":""Low"",""GraphicShadowsQuality"":""Low"",""lastSplitCastersEnabled"":false,""vehicleShadowEnabled"":false,""GraphicMaxDecalCount"":3000,""GraphicAnisotropic"":2,""GraphicGrassDensity"":0.25,""GraphicDynReflectionQuality"":""Disabled"",""GraphicDynMirrorsQuality"":""Disabled"",""GraphicCloudsQuality"":""Low"",""GraphicClusteredQuality"":""Low"",""PostFXSSAOGeneralQuality"":""Off"",""PostFXScreenSpaceShadowsEnabled"":false,""PostFXSpecularOcclusionEnabled"":false,""PostFXSSREnabled"":false,""PostFXSSRQuality"":""Off"",""SkipGenerateLicencePlate"":true},
""Normal"":{""GraphicMeshQuality"":""Normal"",""GraphicTerrainQuality"":""Normal"",""GraphicTextureQuality"":""Normal"",""GraphicLightingQuality"":""High"",""lastSplitCastersEnabled"":false,""vehicleShadowEnabled"":false,""GraphicShadowsQuality"":""Normal"",""GraphicMaxDecalCount"":4000,""GraphicAnisotropic"":4,""GraphicGrassDensity"":0.5,""GraphicDynReflectionQuality"":""Disabled"",""GraphicDynMirrorsQuality"":""Normal"",""GraphicCloudsQuality"":""Normal"",""GraphicClusteredQuality"":""Normal"",""PostFXSSAOGeneralQuality"":""Normal"",""PostFXScreenSpaceShadowsEnabled"":true,""PostFXSpecularOcclusionEnabled"":false,""PostFXSSREnabled"":false,""PostFXSSRQuality"":""Off"",""SkipGenerateLicencePlate"":false},
""Ultra"":{""GraphicMeshQuality"":""Ultra"",""GraphicTerrainQuality"":""High"",""GraphicTextureQuality"":""Normal"",""GraphicLightingQuality"":""Ultra"",""lastSplitCastersEnabled"":false,""vehicleShadowEnabled"":false,""GraphicShadowsQuality"":""High"",""GraphicMaxDecalCount"":8000,""GraphicAnisotropic"":16,""GraphicGrassDensity"":1.0,""GraphicDynReflectionQuality"":""High"",""GraphicDynMirrorsQuality"":""High"",""GraphicCloudsQuality"":""High"",""GraphicClusteredQuality"":""Ultra"",""PostFXSSAOGeneralQuality"":""Normal"",""PostFXScreenSpaceShadowsEnabled"":true,""PostFXSpecularOcclusionEnabled"":false,""PostFXSSREnabled"":false,""PostFXSSRQuality"":""Off"",""SkipGenerateLicencePlate"":false}
}";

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
        internal static string Pretty(string json)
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
