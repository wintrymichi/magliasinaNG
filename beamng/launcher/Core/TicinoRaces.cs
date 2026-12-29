using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace MagliasinaLauncher.Core
{
    /// <summary>A hill climb or rally stage of the Ticino map.</summary>
    public sealed class TicinoRace
    {
        public string Id, Name, Spawn;
        public bool Rally, Shared;      // Shared: one of the Malcantone's own, the very same in both maps
        public int Length, Climb, From, To, Low, High, Laps, Gold;
        public string[] Zones;
        public double[] Profile;        // heights along the whole race

        /// <summary>The Malcantone's have the names of its list, in the launcher's language; the others are place names.</summary>
        public string Title => Shared ? T.Get("race." + Id.Substring(0, 3)) : Name;
    }

    /// <summary>The races of the Ticino level (michi, 2026-12-25: "aggiungi le cronoscalate a tua scelta nel ticino E nel
    /// launcher ... anche i percorsi rally ticino, tutti"): unlike the Malcantone's they are no levels of their own but
    /// missions inside the Ticino, each with a spawn point on its start. The list is Assets\ticino_races.json, the same file
    /// as dati/races.json on branch ticino (made by beamng/ticino/races.py).</summary>
    public static class TicinoRaces
    {
        public enum State { NoTicino, Old, Zones, Ready }

        static List<TicinoRace> all, malcantone;
        public static List<TicinoRace> All => all ?? (all = Load("ticino_races"));

        /// <summary>The numbers and heights of the Malcantone's time trials (Crono.Races), made by beamng/ticino/race_maps.py.</summary>
        public static List<TicinoRace> Malcantone => malcantone ?? (malcantone = Load("malcantone_races"));

        public static TicinoRace Find(string id) => All.FirstOrDefault(r => r.Id == id);

        static double Num(object o) => Convert.ToDouble(o, CultureInfo.InvariantCulture);
        static object[] Arr(object o) => o as object[] ?? new object[0];

        static List<TicinoRace> Load(string file)
        {
            string text;
            using (var r = new StreamReader(typeof(TicinoRaces).Assembly.GetManifestResourceStream("MagliasinaLauncher." + file + ".json"), Encoding.UTF8))
                text = r.ReadToEnd();
            var root = (Dictionary<string, object>)Settings.Json.DeserializeObject(text);
            return Arr(root["races"]).Cast<Dictionary<string, object>>().Select(d => new TicinoRace
            {
                Id = (string)d["id"], Name = (string)d["name"], Spawn = (string)d["spawn"], Rally = (string)d["kind"] == "rally", Shared = d.ContainsKey("malcantone"),
                Length = (int)Num(d["length_m"]), Climb = (int)Num(d["climb_m"]), From = (int)Num(d["from_m"]), To = (int)Num(d["to_m"]),
                Low = (int)Num(d["low_m"]), High = (int)Num(d["high_m"]), Laps = (int)Num(d["laps"]), Gold = (int)Num(d["gold_s"]),
                Zones = Arr(d["zones"]).Cast<string>().ToArray(),
                Profile = Arr(d["profile"]).Select(Num).ToArray(),
            }).ToList();
        }

        static readonly Regex Entry = new Regex(@"^gameplay/missions/ticino/timeTrial/([^/]+)/info\.json$", RegexOptions.IgnoreCase);
        static string readKey;
        static HashSet<string> readIds = new HashSet<string>();

        /// <summary>The races inside the installed Ticino: the missions in the first zip of its base.</summary>
        static HashSet<string> Inside(string[] places)
        {
            foreach (var p in places)
            {
                var f = new FileInfo(Path.Combine(p, "ticino_base_1.zip"));
                try { if (!f.Exists) continue; } catch { continue; }
                string key = f.FullName + "|" + f.Length + "|" + f.LastWriteTimeUtc.Ticks;
                if (key == readKey) return readIds;
                var ids = new HashSet<string>();
                try
                {
                    using (var z = ZipFile.OpenRead(f.FullName))
                        foreach (var e in z.Entries)
                            if (Entry.Match(e.FullName.Replace('\\', '/')) is Match m && m.Success) ids.Add(m.Groups[1].Value);
                }
                catch (Exception x) { Log.Write("ticino races: " + f.Name + " not read: " + x.Message); }
                Log.Write($"ticino races: {ids.Count} in {f.FullName}");
                readKey = key;
                return readIds = ids;
            }
            return new HashSet<string>();
        }

        /// <summary>Whether a race can start now; Zones: missing says which zones are not on the disk.</summary>
        public static State Of(TicinoRace r, string user, string folder, out List<string> missing)
        {
            missing = new List<string>();
            if (!TicinoMods.Installed(user)) return State.NoTicino;
            var places = Ticino.Places(user, folder);
            if (!Inside(places).Contains(r.Id)) return State.Old;
            var there = new HashSet<string>(Ticino.Present(places));
            missing = r.Zones.Where(z => !there.Contains(z)).ToList();
            return missing.Count > 0 ? State.Zones : State.Ready;
        }

        /// <summary>The town of the Ticino tab whose download (its zones and the ones round it) covers the race.</summary>
        public static Ticino.Town TownOf(TicinoRace r) => Ticino.Towns.FirstOrDefault(t => r.Zones.All(Ticino.Around(t).Contains));

        /// <summary>The Ticino started without a race: the car no longer at the last race's start.</summary>
        public static void ForgetStart(string user)
        {
            if ((Spawns.Current(user, "ticino") ?? "").StartsWith("race_", StringComparison.Ordinal)) Spawns.Apply(user, null, "ticino");
        }
    }
}
