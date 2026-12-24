using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>«Somebody beat your time»: on every time trial where the player is on the leaderboard, the drivers ahead
    /// are remembered (launcher.json, BoardAhead); one who was not ahead the last time is worth a notice. The first look at
    /// a board only remembers.</summary>
    public static class Notices
    {
        public sealed class Beaten
        {
            public Leaderboard.Route Route;
            public string Nickname;
            public long TimeMs, MineMs;
        }

        public static async Task<List<Beaten>> Check(Settings s, string user)
        {
            var found = new List<Beaten>();
            if (Leaderboard.Api == null || string.IsNullOrEmpty(s.BoardNickname)) return found;
            var driven = new HashSet<string>(Leaderboard.ReadLocal(user).Select(r => r.Route + "|" + r.Dir));
            driven.UnionWith(s.BoardAhead.Keys);
            if (driven.Count == 0) return found;
            bool save = false;
            foreach (var route in (await Leaderboard.Routes()).Where(r => driven.Contains(r.Id + "|" + r.Dir)))
            {
                string key = route.Id + "|" + route.Dir;
                var rows = await Leaderboard.Board(route.Id, route.Dir, null);
                var me = rows.FirstOrDefault(r => string.Equals(r.Nickname, s.BoardNickname, StringComparison.OrdinalIgnoreCase));
                if (me == null) continue;       // not sent, hidden, or past the first hundred
                var ahead = rows.Where(r => r.TimeMs < me.TimeMs).ToList();
                bool known = s.BoardAhead.TryGetValue(key, out var before) && before != null;
                var now = ahead.Select(r => r.Nickname).ToList();
                if (known)
                    found.AddRange(ahead.Where(r => !before.Contains(r.Nickname, StringComparer.OrdinalIgnoreCase))
                        .Select(r => new Beaten { Route = route, Nickname = r.Nickname, TimeMs = r.TimeMs, MineMs = me.TimeMs }));
                if (known && now.SequenceEqual(before)) continue;
                s.BoardAhead[key] = now;
                save = true;
            }
            if (save) s.Save();
            foreach (var b in found) Log.Write($"beaten: {b.Nickname} {b.TimeMs} ms, mine {b.MineMs} ms on {b.Route.Id} {b.Route.Dir}");
            return found;
        }
    }
}
