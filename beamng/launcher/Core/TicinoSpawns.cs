using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;

namespace MagliasinaLauncher.Core
{
    /// <summary>Where the car starts in the Ticino: the level's own spawn points, read from info.json in the installed
    /// ticino_base_1.zip: its default first (the lake front of Lugano), then the sights (spot_*, beamng/ticino/spots.py), then
    /// the villages by name. A place whose zone is not on the disk is left out: there is no ground there. The starts of the
    /// races belong to the tab Cronoscalate.</summary>
    public static class TicinoSpawns
    {
        public const string Level = "ticino";

        public sealed class List
        {
            public List<SpawnPoint> Sights = new List<SpawnPoint>(), Villages = new List<SpawnPoint>();
            public string Default;      // the level's own start
            public IEnumerable<SpawnPoint> All => Sights.Concat(Villages);

            /// <summary>The place chosen, or the default when nothing is chosen or its zone is not there; when the default's
            /// zone is not there either, the first place that is. Null: no place known.</summary>
            public SpawnPoint Pick(string id) =>
                All.FirstOrDefault(p => p.Id == id) ?? All.FirstOrDefault(p => p.Id == Default) ?? All.FirstOrDefault();
        }

        // the level has English names only; what is a name in every language is not here
        static readonly Dictionary<string, string> Italian = new Dictionary<string, string>
        {
            ["spot_lugano_lungolago"] = "Lugano, lungolago",
            ["spot_lugano_terminale"] = "Lugano, terminale dei bus",
            ["spot_mendrisio"] = "Mendrisio, centro storico",
            ["spot_chiasso"] = "Chiasso, Corso e dogana",
            ["spot_agno_aeroporto"] = "Agno, aeroporto",
            ["spot_cadenazzo"] = "Cadenazzo, semafori",
            ["spot_verzasca"] = "Diga della Verzasca",
            ["spot_gottardo"] = "Passo del San Gottardo",
        };

        static FileInfo Base(string[] places)
        {
            foreach (var p in places)
                try { var f = new FileInfo(Path.Combine(p, "ticino_base_1.zip")); if (f.Exists) return f; }
                catch { /* a folder that cannot be read */ }
            return null;
        }

        /// <summary>Changes when the installed places can have changed: another base, other zones.</summary>
        public static string Key(string[] places)
        {
            var f = Base(places);
            return f == null ? "" : f.FullName + "|" + f.Length + "|" + f.LastWriteTimeUtc.Ticks + "|"
                + string.Join(",", Ticino.Present(places).Distinct().OrderBy(z => z, StringComparer.Ordinal));
        }

        public static List Read(string[] places)
        {
            var got = new List();
            var f = Base(places);
            if (f == null) return got;
            try
            {
                using (var z = ZipFile.OpenRead(f.FullName))
                {
                    var e = z.GetEntry("levels/" + Level + "/info.json");
                    if (e == null) return got;
                    string text;
                    using (var r = new StreamReader(e.Open(), Encoding.UTF8)) text = r.ReadToEnd();
                    if (!(Settings.Json.DeserializeObject(text) is Dictionary<string, object> info)) return got;
                    got.Default = info.TryGetValue("defaultSpawnPointName", out var d) ? d as string : null;
                    var all = new List<SpawnPoint>();
                    if (info.TryGetValue("spawnPoints", out var sp) && sp is IEnumerable arr)
                        foreach (var o in arr)
                            if (o is Dictionary<string, object> p && p.TryGetValue("objectname", out var on) && on is string id && id.Length > 0
                                && !id.StartsWith("race_", StringComparison.Ordinal))
                                all.Add(new SpawnPoint { Id = id, Label = T.Lang == "it" && Italian.TryGetValue(id, out var it) ? it
                                    : p.TryGetValue("translationId", out var t) && t is string name && name.Length > 0 ? name : id });
                    Spawns.Places(z, all, Level);
                    int known = all.Count;
                    var zones = new HashSet<string>(Ticino.Present(places));
                    // without a place its zone is not known: it stays; no zone found at all: nothing can be said
                    if (zones.Count > 0) all = all.Where(p => ZoneOf(p) is var zone && (zone == null || zones.Contains(zone))).ToList();
                    bool Sight(SpawnPoint p) => p.Id == got.Default || p.Id.StartsWith("spot_", StringComparison.Ordinal);
                    got.Sights = all.Where(Sight).OrderBy(p => p.Id == got.Default ? 0 : 1).ToList();     // the level's order
                    got.Villages = all.Where(p => !Sight(p)).OrderBy(p => p.Label, StringComparer.CurrentCultureIgnoreCase).ToList();
                    Log.Write($"ticino spawn points: {got.Sights.Count} sights, {got.Villages.Count} villages of {known}, default {got.Default}");
                }
            }
            catch (Exception x) { Log.Write("ticino spawn points not read: " + x.Message); }
            return got;
        }

        /// <summary>The zone a place stands in. A village has it in its name (ti_m1_2_spawn_x); a sight only by its place:
        /// the zones are squares of 7680 m, counted from the corner of ti_0_0 (ZONE_X0, ZONE_Y0 of beamng/ticino/races.py).</summary>
        static string ZoneOf(SpawnPoint p)
        {
            int at = p.Id.IndexOf("_spawn_", StringComparison.Ordinal);
            if (at > 0 && p.Id.StartsWith("ti_", StringComparison.Ordinal)) return p.Id.Substring(0, at).ToLowerInvariant();
            if (p.X == null || p.Y == null) return null;
            return Ticino.Zone((int)Math.Floor((p.X.Value + 3390) / 7680), (int)Math.Floor((p.Y.Value + 891) / 7680));
        }

        /// <summary>Writes the start where the game reads it, before a start without a race. Always, also for the default:
        /// the game keeps the last start (a race's, or one picked in its own menu), and the launcher shows another one.</summary>
        public static void Apply(string user, List list, string id)
        {
            var p = list.Pick(id);
            if (p == null) TicinoRaces.ForgetStart(user);
            else Spawns.Apply(user, p.Id == list.Default ? null : p.Id, Level);
        }
    }
}
