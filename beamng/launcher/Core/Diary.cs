using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;

namespace MagliasinaLauncher.Core
{
    /// <summary>The driver's diary: a small mod of the launcher (mods\magliasina_diario.zip, Online/magliasinaDiario.lua)
    /// that writes on our levels where the car is, how long and how far it drove, and the defects the player marks. It is
    /// for the Discord status, «Your statistics» and the defect list; the files stay on this PC. Off in Settings: the mod
    /// goes, the files stay.</summary>
    public static class Diary
    {
        public const string ModZip = "magliasina_diario.zip";

        static string Dir(string user) => Path.Combine(user, "settings", "magliasina");

        /// <summary>Called just before the launcher starts the game. Never in the way of the start.</summary>
        public static void Prepare(Settings s, string user)
        {
            try
            {
                if (user == null) return;
                if (!s.Diary)
                {
                    string zip = Path.Combine(BeamNG.Mods(user), ModZip);
                    if (File.Exists(zip) && !BeamNG.Running()) { File.Delete(zip); Log.Write("diary: mod removed"); }
                    return;
                }
                Perf.PutMod(user, ModZip, "magliasinaDiario", "magliasina_diario", "modScriptDiario.lua");
                Log.Write("diary: mod in place");
            }
            catch (Exception e) { Log.Write("diary: " + e.Message); }
        }

        static Dictionary<string, object> Read(string user, string name)
        {
            string f = user == null ? null : Path.Combine(Dir(user), name);
            try { return f != null && File.Exists(f) ? Settings.Json.DeserializeObject(File.ReadAllText(f, Encoding.UTF8)) as Dictionary<string, object> : null; }
            catch (Exception e) { Log.Write("diary: " + name + " not read: " + e.Message); return null; }
        }

        static Dictionary<string, object> Obj(object o) => o as Dictionary<string, object>;
        static object Get(Dictionary<string, object> d, string k) => d != null && d.TryGetValue(k, out var v) ? v : null;
        static double Num(object o) { try { return o == null ? 0 : Convert.ToDouble(o, CultureInfo.InvariantCulture); } catch { return 0; } }

        // ------------------------------------------------------------------------------------------------ now

        public sealed class Now
        {
            public string Level, Place;
        }

        /// <summary>What the player is driving now, or null: not on our levels, or the file is old.</summary>
        public static Now Driving(string user)
        {
            var d = Read(user, "stato.json");
            if (!(Get(d, "driving") is bool on && on)) return null;
            // written every 10 s; a game that hangs or loads another map stops writing
            if (Math.Abs(DateTimeOffset.UtcNow.ToUnixTimeSeconds() - Num(Get(d, "at"))) > 60) return null;
            string name = Get(d, "name") as string, id = Get(d, "place") as string;
            if (name == id && id != null) name = Spawns.Pretty(id);
            // "Agra (0.4 km SW)" is a spawn point near Agra
            int bracket = name?.IndexOf(" (", StringComparison.Ordinal) ?? -1;
            return new Now { Level = Get(d, "level") as string, Place = bracket > 0 ? name.Substring(0, bracket) : name };
        }

        /// <summary>The level of ours that is loading («» = the launcher has just started the game, no level known yet), or
        /// null. The mod says so when a level starts to load; it cannot write again before the level is there.</summary>
        public static string Loading(string user, DateTime? gameStarted)
        {
            var d = Read(user, "stato.json");
            double now = DateTimeOffset.UtcNow.ToUnixTimeSeconds(), at = Num(Get(d, "at"));
            double started = gameStarted is DateTime t ? new DateTimeOffset(DateTime.SpecifyKind(t, DateTimeKind.Utc)).ToUnixTimeSeconds() : 0;
            if (at < started) return now - started < LoadingS ? "" : null;       // the file is of the game before
            return Get(d, "loading") is bool on && on && now - at < LoadingS ? Get(d, "level") as string : null;
        }

        const int LoadingS = 300;

        /// <summary>Tells the mod that Discord has the launcher's status: on our levels it takes BeamNG's own away, or Discord
        /// shows one of the two as it likes. Said again every 10 s; when it stops, the mod gives BeamNG's back.</summary>
        public static void DiscordShown(string user)
        {
            Directory.CreateDirectory(Dir(user));
            File.WriteAllText(Path.Combine(Dir(user), "discord.json"), Settings.Json.Serialize(new Dictionary<string, object>
            {
                ["at"] = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
            }), new UTF8Encoding(false));
        }

        // ------------------------------------------------------------------------------------------------ statistics

        public sealed class Totals
        {
            public double Seconds, Metres, TopKmh;
            public int Days;
            /// <summary>Hours of the last 14 days, the oldest first.</summary>
            public double[] Last = new double[14];
        }

        public static Totals Statistics(string user, DateTime today)
        {
            var t = new Totals();
            var d = Read(user, "statistiche.json");
            foreach (var o in Obj(Get(d, "levels"))?.Values.Select(Obj) ?? Enumerable.Empty<Dictionary<string, object>>())
            {
                t.Seconds += Num(Get(o, "seconds"));
                t.Metres += Num(Get(o, "metres"));
                t.TopKmh = Math.Max(t.TopKmh, Num(Get(o, "top_kmh")));
            }
            var days = Obj(Get(d, "days"));
            if (days == null) return t;
            t.Days = days.Count;
            for (int k = 0; k < t.Last.Length; k++)
                t.Last[k] = Num(Get(Obj(Get(days, today.Date.AddDays(k + 1 - t.Last.Length).ToString("yyyy-MM-dd", CultureInfo.InvariantCulture))), "seconds")) / 3600;
            return t;
        }

        // ------------------------------------------------------------------------------------------------ defects

        public sealed class Mark
        {
            public string Id, Level, Place, Picture, Game;
            public DateTime At;                 // local
            public double[] Car, Camera, Rotation;
        }

        static double[] Vector(object o, params string[] keys) => Obj(o) is Dictionary<string, object> v ? keys.Select(k => Num(Get(v, k))).ToArray() : null;

        /// <summary>The defects marked in the game, the newest first.</summary>
        public static List<Mark> Marks(string user)
        {
            var list = new List<Mark>();
            if (!(Get(Read(user, "difetti.json"), "marks") is object[] a)) return list;
            foreach (var m in a.Select(Obj).Where(x => Get(x, "id") is string))
            {
                string pic = Get(m, "picture") is string p ? Path.Combine(Dir(user), "difetti", Path.GetFileName(p)) : null;
                list.Add(new Mark
                {
                    Id = (string)Get(m, "id"), Level = Get(m, "level") as string, Place = Get(m, "name") as string, Game = Get(m, "game") as string,
                    Picture = pic != null && File.Exists(pic) ? pic : null,
                    At = DateTimeOffset.FromUnixTimeSeconds((long)Num(Get(m, "at"))).LocalDateTime,
                    Car = Vector(Get(m, "car"), "x", "y", "z"), Camera = Vector(Get(m, "camera"), "x", "y", "z"),
                    Rotation = Vector(Get(m, "rotation"), "x", "y", "z", "w"),
                });
            }
            list.Reverse();
            return list;
        }

        /// <summary>Asks the mod in the running game for a mark (it looks twice a second).</summary>
        public static void AskMark(string user)
        {
            Directory.CreateDirectory(Dir(user));
            File.WriteAllText(Path.Combine(Dir(user), "difetto_richiesta.json"), Settings.Json.Serialize(new Dictionary<string, object>
            {
                ["at"] = DateTimeOffset.UtcNow.ToUnixTimeSeconds(), ["text"] = T.Get("mark.done"),
            }), new UTF8Encoding(false));
        }

        /// <summary>Takes a mark off the list, with its picture. Not while the game runs: it writes the same file.</summary>
        public static void Remove(string user, Mark m)
        {
            string f = Path.Combine(Dir(user), "difetti.json");
            var d = Read(user, "difetti.json");
            if (!(Get(d, "marks") is object[] a)) return;
            d["marks"] = a.Where(x => (Get(Obj(x), "id") as string) != m.Id).ToArray();
            string tmp = f + ".mng_tmp";
            File.WriteAllText(tmp, Settings.Json.Serialize(d), new UTF8Encoding(false));
            File.Delete(f);
            File.Move(tmp, f);
            if (m.Picture != null) File.Delete(m.Picture);
        }

        static string V(double[] v, int digits) => v == null ? "?" : string.Join(", ", v.Select(x => x.ToString("F" + digits, CultureInfo.InvariantCulture)));

        /// <summary>Where it is, for the person who fixes it.</summary>
        public static string Facts(Settings s, Mark m)
        {
            var sb = new StringBuilder();
            sb.AppendLine("Level: " + m.Level + (m.Place != null ? ", near " + m.Place : ""));
            sb.AppendLine("Map: " + (s.InstalledName ?? "-") + " (" + (s.InstalledChannel ?? "-") + ")");
            sb.AppendLine("Game: " + (m.Game ?? "?"));
            sb.AppendLine("Car: " + V(m.Car, 2));
            sb.AppendLine("Camera: " + V(m.Camera, 2));
            sb.Append("Camera rotation (x, y, z, w): " + V(m.Rotation, 4));
            return sb.ToString();
        }

        /// <summary>A new GitHub issue with the place filled in; the picture is dragged in by the player.</summary>
        public static string IssueUrl(Settings s, Mark m, string text)
        {
            text = (text ?? "").Trim();
            if (text.Length > 2000) text = text.Substring(0, 2000);
            string first = text.Split('\n')[0].Trim();
            if (first.Length > 80) first = first.Substring(0, 77) + "...";
            string title = first.Length > 0 ? first : (T.Lang == "it" ? "Difetto nella mappa" : "Defect in the map") + (m.Place != null ? ": " + m.Place : "");
            string body = (text.Length > 0 ? text + "\n\n" : "")
                + (m.Picture == null ? "" : (T.Lang == "it" ? "**Foto**: trascina qui `" : "**Picture**: drag here `") + Path.GetFileName(m.Picture) + "`\n\n")
                + "```\n" + Facts(s, m) + "\n```\n";
            return Report.IssuesUrl + "?labels=bug&title=" + Uri.EscapeDataString(title) + "&body=" + Uri.EscapeDataString(body);
        }
    }
}
