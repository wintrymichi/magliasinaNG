using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>The time trial leaderboards (launcher 1.4). The map's mod writes every finished time trial to
    /// &lt;user&gt;\settings\magliasina\tempi.json (lua/ge/extensions/magliaso/tempi.lua); if the player turned it on in
    /// the Leaderboards panel, the launcher sends the runs it has not sent yet to the leaderboard server (a Cloudflare
    /// Worker, beamng/classifiche/worker) under the player's nickname, and shows the boards.
    /// The player is a random id and a random key made here (no account): the key only proves it is the same launcher
    /// when the nickname changes or more runs come. Nothing is sent before the player turns it on.</summary>
    public static class Leaderboard
    {
        static readonly HttpClient Http = new HttpClient { Timeout = TimeSpan.FromSeconds(15) };

        /// <summary>The server: MAGLIASINA_BOARD_API, else the address the build wrote (BoardApi.cs, from
        /// beamng/classifiche/deployed.json), else none (the panel says the leaderboards are not open yet).</summary>
        public static string Api
        {
            get
            {
                string env = Environment.GetEnvironmentVariable("MAGLIASINA_BOARD_API");
                string a = !string.IsNullOrWhiteSpace(env) ? env : BoardApi.Url;
                return string.IsNullOrWhiteSpace(a) ? null : a.TrimEnd('/');
            }
        }

        public static string TimesFile(string user) =>
            user == null ? null : Path.Combine(user, "settings", "magliasina", "tempi.json");

        // ------------------------------------------------------------------------------------------------ the routes

        public sealed class Route
        {
            public string Id { get; set; }
            public string Dir { get; set; }
            public string Name { get; set; }
            public long? RecordMs { get; set; }
            public int Drivers { get; set; }

            /// <summary>The race in the launcher's language; the server knows only the Italian name.</summary>
            public string Title
            {
                get
                {
                    string key = "race." + (Id ?? "").Split('-')[0], text = T.Get(key);
                    if (text != key) return text;
                    return TicinoRaces.Find(Id) is TicinoRace t ? "Ticino: " + t.Name : Name;
                }
            }
        }

        public sealed class Row
        {
            public int Rank { get; set; }
            public string Nickname { get; set; }
            public long TimeMs { get; set; }
            public int Recoveries { get; set; }
            public string Vehicle { get; set; }
            public string Model { get; set; }
            public string Class { get; set; }
            public DateTime? Driven { get; set; }
        }

        /// <summary>A run of the game's file (only what the panel shows of it; the whole object is sent as it is).</summary>
        public sealed class LocalRun
        {
            public string Id;
            public string Route;
            public string Dir;
            public long TimeMs;
            public string Vehicle;
            public string Class;
            public DateTime? Date;
            public Dictionary<string, object> Raw;
        }

        static Dictionary<string, object> Obj(object o) => o as Dictionary<string, object>;
        /// <summary>A JSON array: JavaScriptSerializer.DeserializeObject gives object[] (an ArrayList only when it
        /// deserializes into typed objects), so both are read.</summary>
        static IList<object> Arr(object o) =>
            o is object[] a ? a : o is System.Collections.ArrayList l ? l.Cast<object>().ToList() : null;
        static string Str(Dictionary<string, object> d, string k) => d != null && d.TryGetValue(k, out var v) && v != null ? v.ToString() : null;
        static long Num(Dictionary<string, object> d, string k)
        {
            if (d == null || !d.TryGetValue(k, out var v) || v == null) return 0;
            try { return Convert.ToInt64(Convert.ToDouble(v, System.Globalization.CultureInfo.InvariantCulture)); } catch { return 0; }
        }
        static DateTime? Date(string s) =>
            DateTime.TryParse(s, System.Globalization.CultureInfo.InvariantCulture,
                System.Globalization.DateTimeStyles.AdjustToUniversal | System.Globalization.DateTimeStyles.AssumeUniversal, out var d) ? d : (DateTime?)null;

        public static async Task<List<Route>> Routes()
        {
            string text = await Http.GetStringAsync(Api + "/api/routes");
            var d = Obj(Settings.Json.DeserializeObject(text));
            var list = new List<Route>();
            if (d != null && d.TryGetValue("routes", out var rs) && Arr(rs) is IList<object> arr)
                foreach (var o in arr)
                {
                    var r = Obj(o);
                    long rec = Num(r, "record_ms");
                    list.Add(new Route { Id = Str(r, "route"), Dir = Str(r, "dir"), Name = Str(r, "name"),
                                         RecordMs = rec > 0 ? rec : (long?)null, Drivers = (int)Num(r, "drivers") });
                }
            return list;
        }

        public static async Task<List<Row>> Board(string route, string dir, string cls)
        {
            string url = Api + "/api/board?limit=100&route=" + Uri.EscapeDataString(route) + "&dir=" + dir +
                         (string.IsNullOrEmpty(cls) ? "" : "&class=" + cls);
            string text = await Http.GetStringAsync(url);
            var d = Obj(Settings.Json.DeserializeObject(text));
            var list = new List<Row>();
            if (d != null && d.TryGetValue("rows", out var rs) && Arr(rs) is IList<object> arr)
                foreach (var o in arr)
                {
                    var r = Obj(o);
                    list.Add(new Row { Rank = (int)Num(r, "rank"), Nickname = Str(r, "nickname"), TimeMs = Num(r, "time_ms"),
                                       Recoveries = (int)Num(r, "recoveries"), Vehicle = Str(r, "vehicle_name"),
                                       Model = Str(r, "model"), Class = Str(r, "class"), Driven = Date(Str(r, "driven_at")) });
                }
            return list;
        }

        // ------------------------------------------------------------------------------------------------ the game's file

        public static List<LocalRun> ReadLocal(string user)
        {
            var list = new List<LocalRun>();
            string f = TimesFile(user);
            if (f == null || !File.Exists(f)) return list;
            try
            {
                var d = Obj(Settings.Json.DeserializeObject(File.ReadAllText(f, Encoding.UTF8)));
                if (d != null && d.TryGetValue("runs", out var rs) && Arr(rs) is IList<object> arr)
                    foreach (var o in arr)
                    {
                        var r = Obj(o);
                        if (r == null || Str(r, "id") == null) continue;
                        var v = r.TryGetValue("vehicle", out var vo) ? Obj(vo) : null;
                        list.Add(new LocalRun { Id = Str(r, "id"), Route = Str(r, "route"), Dir = Str(r, "dir"),
                                                TimeMs = Num(r, "time_ms"), Vehicle = Str(v, "name") ?? Str(v, "model"),
                                                Class = Str(v, "class"), Date = Date(Str(r, "date")), Raw = r });
                    }
            }
            catch (Exception e) { Log.Write("leaderboard: times file not read: " + e.Message); }
            return list;
        }

        // ------------------------------------------------------------------------------------------------ sending

        public sealed class SyncResult
        {
            public int Sent, Kept, Refused;
            public string Error;                    // a reason from the server (nickname_taken, ...) or a network failure
            public string Nickname;
            public List<string> Reasons = new List<string>();
        }

        static string Random(int bytes)
        {
            var b = new byte[bytes];
            using (var rng = RandomNumberGenerator.Create()) rng.GetBytes(b);
            return string.Concat(b.Select(x => x.ToString("x2")));
        }

        static void EnsurePlayer(Settings s)
        {
            if (string.IsNullOrEmpty(s.BoardPlayerId)) s.BoardPlayerId = Guid.NewGuid().ToString();
            if (string.IsNullOrEmpty(s.BoardKey)) s.BoardKey = Random(24);
        }

        static Dictionary<string, object> PlayerObj(Settings s) => new Dictionary<string, object>
        {
            ["id"] = s.BoardPlayerId, ["key"] = s.BoardKey, ["nickname"] = s.BoardNickname,
        };

        static async Task<Dictionary<string, object>> Post(string path, object body)
        {
            using (var r = await Http.PostAsync(Api + path, new StringContent(Settings.Json.Serialize(body), Encoding.UTF8, "application/json")))
            {
                string text = await r.Content.ReadAsStringAsync();
                var d = Obj(Settings.Json.DeserializeObject(text)) ?? new Dictionary<string, object>();
                d["_status"] = (int)r.StatusCode;
                return d;
            }
        }

        /// <summary>Registers the nickname (or renames the player). Null when it worked, else the server's reason.</summary>
        public static async Task<string> SetNickname(Settings s, string nick)
        {
            if (Api == null) return "no_server";
            EnsurePlayer(s);
            string old = s.BoardNickname;
            s.BoardNickname = nick;
            try
            {
                var d = await Post("/api/player", new Dictionary<string, object> { ["player"] = PlayerObj(s) });
                if (d.TryGetValue("error", out var err) && err != null) { s.BoardNickname = old; return err.ToString(); }
                var p = Obj(d.TryGetValue("player", out var po) ? po : null);
                s.BoardNickname = Str(p, "nickname") ?? nick;
                s.Save();
                Log.Write("leaderboard: nickname " + s.BoardNickname);
                return null;
            }
            catch (Exception e)
            {
                s.BoardNickname = old;
                Log.Write("leaderboard: nickname not sent: " + e.GetBaseException().Message);
                return "network";
            }
        }

        /// <summary>Sends the runs of the game's file that were not sent yet. Only when the player turned it on and
        /// has a nickname. A run the server refused is not sent again (its reasons go to the log and the panel).</summary>
        public static async Task<SyncResult> Sync(Settings s, string user)
        {
            var res = new SyncResult { Nickname = s.BoardNickname };
            if (!s.BoardSend || string.IsNullOrEmpty(s.BoardNickname) || Api == null) return res;
            EnsurePlayer(s);
            if (s.BoardSent == null) s.BoardSent = new List<string>();
            var sent = new HashSet<string>(s.BoardSent);
            var todo = ReadLocal(user).Where(r => !sent.Contains(r.Id)).ToList();
            for (int i = 0; i < todo.Count; i += 50)
            {
                var batch = todo.Skip(i).Take(50).ToList();
                Dictionary<string, object> d;
                try
                {
                    d = await Post("/api/runs", new Dictionary<string, object>
                    {
                        ["player"] = PlayerObj(s), ["map"] = s.InstalledTag ?? "", ["runs"] = batch.Select(r => r.Raw).ToList(),
                    });
                }
                catch (Exception e)
                {
                    res.Error = "network";
                    Log.Write("leaderboard: runs not sent: " + e.GetBaseException().Message);
                    break;
                }
                if (d.TryGetValue("error", out var err) && err != null) { res.Error = err.ToString(); Log.Write("leaderboard: " + res.Error); break; }
                if (d.TryGetValue("results", out var ro) && Arr(ro) is IList<object> results)
                    foreach (var o in results)
                    {
                        var x = Obj(o);
                        string id = Str(x, "id");
                        bool ok = x != null && x.TryGetValue("ok", out var okv) && okv is bool b && b;
                        var why = x != null && x.TryGetValue("why", out var w) && Arr(w) is IList<object> wl
                            ? wl.Select(z => z.ToString()).ToList() : new List<string>();
                        if (!ok && why.Contains("rate_limit")) continue;          // sent again next time
                        if (id != null) s.BoardSent.Add(id);
                        res.Sent++;
                        if (ok) res.Kept++;
                        else
                        {
                            res.Refused++;
                            foreach (var y in why) if (!res.Reasons.Contains(y)) res.Reasons.Add(y);
                            Log.Write("leaderboard: run " + id + " refused: " + string.Join(", ", why));
                        }
                    }
            }
            if (res.Sent > 0)
            {
                s.BoardLastSync = DateTime.UtcNow;
                s.Save();
                Log.Write($"leaderboard: {res.Kept} runs kept, {res.Refused} refused");
            }
            return res;
        }

        /// <summary>"3:05.250", "59.870".</summary>
        public static string Time(long ms)
        {
            var t = TimeSpan.FromMilliseconds(ms);
            return t.TotalMinutes >= 1
                ? $"{(int)t.TotalMinutes}:{t.Seconds:00}.{t.Milliseconds:000}"
                : $"{t.Seconds}.{t.Milliseconds:000}";
        }
    }
}
