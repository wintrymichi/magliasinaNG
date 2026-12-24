using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>One line of a leaderboard in the panel.</summary>
    public sealed class BoardItem
    {
        public string RankText { get; set; }
        public Brush RankBrush { get; set; }
        public string Nickname { get; set; }
        public string TimeText { get; set; }
        public string Vehicle { get; set; }
        public string Class { get; set; }
        public Brush ClassBrush { get; set; }
        public string DateText { get; set; }
        public bool Mine { get; set; }
        // launcher 1.7: medals, avatars, the gap to the first, the podium
        public Brush RankFore { get; set; }
        public Visibility MedalVisible { get; set; }
        public Brush AvatarBrush { get; set; }
        public string Initial { get; set; }
        public string GapText { get; set; }
        public string Car { get; set; }
        public double TimeSize { get; set; }
        public double StepHeight { get; set; }
    }

    /// <summary>The Leaderboards panel (launcher 1.4): the boards of the map's time trials per route, direction and
    /// performance class, the player's nickname and the switch that sends the times (Core/Leaderboard.cs).</summary>
    public partial class MainWindow
    {
        List<Leaderboard.Route> boardRoutes;
        bool boardFilling;
        DispatcherTimer boardTimer;
        DateTime boardFileTime;
        int boardLoad;
        string boardWant;                  // the route a notice opens the panel on
        string shotMe;                     // the screenshots' made-up nickname (never saved)

        static readonly string[] ClassOrder = { "D", "C", "B", "A", "S", "X" };

        static Brush Hex(string h) => new SolidColorBrush((Color)ColorConverter.ConvertFromString(h));
        static readonly Dictionary<string, Brush> ClassBrushes = new Dictionary<string, Brush>
        {
            ["D"] = Hex("#8B8D85"), ["C"] = Hex("#2E7D32"), ["B"] = Hex("#00549B"),
            ["A"] = Hex("#C2410C"), ["S"] = Hex("#B3261E"), ["X"] = Hex("#6A3FA0"), ["?"] = Hex("#8B8D85"),
        };

        void ApplyBoardTexts()
        {
            BoardsText.Text = T.Get("board.button");
            BoardsButton.ToolTip = T.Get("board.button");
            FitTopBar();
            BoardTitle.Text = T.Get("board.title");
            BoardCloseText.Text = T.Get("settings.close");
            BoardRefreshText.Text = T.Get("board.refresh");
            BoardIntro.Text = T.Get("board.intro") + "\n" + T.Get("safety.board");
            BoardRouteLabel.Text = T.Get("board.route");
            BoardClassLabel.Text = T.Get("board.class");
            BoardNickLabel.Text = T.Get("board.nick");
            BoardNickSave.Content = T.Get("board.nick.save");
            BoardSendBox.Content = T.Get("board.send");
            BoardColRank.Text = T.Get("board.col.rank");
            BoardColDriver.Text = T.Get("board.col.driver");
            BoardColTime.Text = T.Get("board.col.time");
            BoardColGap.Text = T.Get("board.col.gap");
            BoardColCar.Text = T.Get("board.col.car");
            BoardColClass.Text = T.Get("board.col.class");
            BoardColDate.Text = T.Get("board.col.date");
            boardFilling = true;
            int ci = BoardClassBox.SelectedIndex;
            BoardClassBox.Items.Clear();
            BoardClassBox.Items.Add(new ComboBoxItem { Content = T.Get("board.class.all"), Tag = "" });
            foreach (var c in ClassOrder)
                BoardClassBox.Items.Add(new ComboBoxItem { Content = c + " · " + T.Get("board.class." + c), Tag = c });
            BoardClassBox.SelectedIndex = ci < 0 ? 0 : ci;
            boardFilling = false;
            FillRouteBox();
        }

        /// <summary>Starts watching the game's times file: a new run is sent within a minute (when sending is on).</summary>
        void StartBoardWatch()
        {
            boardTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(45) };
            boardTimer.Tick += async (o, e) => await BoardSyncIfChanged();
            boardTimer.Start();
            Dispatcher.BeginInvoke(new Action(async () => { await Task.Delay(4000); await BoardSyncIfChanged(); }));
        }

        async Task BoardSyncIfChanged()
        {
            if (Stats.Off || !s.BoardSend || string.IsNullOrEmpty(s.BoardNickname)) return;
            string f = Leaderboard.TimesFile(user);
            if (f == null || !File.Exists(f)) return;
            var t = File.GetLastWriteTimeUtc(f);
            if (t == boardFileTime) return;
            boardFileTime = t;
            await BoardSync(false);
        }

        async Task BoardSync(bool showAlways)
        {
            var r = await Leaderboard.Sync(s, user);
            if (r.Error != null) BoardStatusText(BoardError(r.Error), true);
            else if (r.Sent > 0 || showAlways) BoardStatusText(SyncText(r), r.Refused > 0);
            if (r.Kept > 0 && BoardPanel.Visibility == Visibility.Visible) await LoadBoard();
        }

        string SyncText(Leaderboard.SyncResult r)
        {
            if (r.Sent == 0) return T.Get("board.sync.none");
            string t = T.F("board.sync.done", r.Kept);
            if (r.Refused > 0) t += " " + T.F("board.sync.refused", r.Refused, string.Join(", ", r.Reasons.Select(ReasonText)));
            return t;
        }

        static string ReasonText(string why)
        {
            string k = "board.why." + why;
            string t = T.Get(k);
            return t == k ? why : t;
        }

        string BoardError(string err)
        {
            string k = "board.err." + err;
            string t = T.Get(k);
            return t == k ? T.F("board.err.other", err) : t;
        }

        void BoardStatusText(string text, bool bad)
        {
            BoardStatus.Text = text ?? "";
            BoardStatus.Foreground = B(bad ? "Red" : "Muted");
        }

        public async void ShowBoards(bool show)
        {
            BoardPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            if (!show) return;
            SettingsPanel.Visibility = Visibility.Collapsed;
            ReportPanel.Visibility = Visibility.Collapsed;
            ShowOnline(false);
            RenderBoardForm();
            if (Leaderboard.Api == null)
            {
                ClearBoard();
                BoardEmptyText(T.Get("board.closed"));
                return;
            }
            Stats.Send(s, "boards_open");
            await LoadRoutes();
            await LoadBoard();
            if (s.BoardSend && !string.IsNullOrEmpty(s.BoardNickname)) await BoardSync(false);
        }

        async void BoardRefresh_Click(object sender, RoutedEventArgs e)
        {
            if (Leaderboard.Api == null) return;
            BoardRefresh.IsEnabled = false;
            try
            {
                Stats.Send(s, "boards_refresh");
                if (!Stats.Off && s.BoardSend && !string.IsNullOrEmpty(s.BoardNickname))
                {
                    string f = Leaderboard.TimesFile(user);
                    if (f != null && File.Exists(f)) boardFileTime = File.GetLastWriteTimeUtc(f);
                    await BoardSync(true);
                }
                await LoadBoard();
            }
            finally { BoardRefresh.IsEnabled = true; }
        }

        void Boards_Click(object sender, RoutedEventArgs e) => ShowBoards(BoardPanel.Visibility != Visibility.Visible);
        void BoardsClose_Click(object sender, RoutedEventArgs e) => ShowBoards(false);

        void RenderBoardForm()
        {
            boardFilling = true;
            BoardNickBox.Text = s.BoardNickname ?? "";
            BoardSendBox.IsChecked = s.BoardSend;
            BoardSendBox.IsEnabled = !string.IsNullOrEmpty(s.BoardNickname);
            boardFilling = false;
            RenderMine();
        }

        /// <summary>The player's own best time on the chosen route, from the game's file (also what was never sent).</summary>
        void RenderMine()
        {
            var sel = (BoardRouteBox.SelectedItem as ComboBoxItem)?.Tag as Leaderboard.Route;
            var runs = Leaderboard.ReadLocal(user);
            if (runs.Count == 0) { BoardMine.Text = T.Get("board.mine.none"); return; }
            if (sel == null) { BoardMine.Text = T.F("board.mine.count", runs.Count); return; }
            var best = runs.Where(r => r.Route == sel.Id && r.Dir == sel.Dir).OrderBy(r => r.TimeMs).FirstOrDefault();
            BoardMine.Text = best == null
                ? T.F("board.mine.count", runs.Count)
                : T.F("board.mine.best", Leaderboard.Time(best.TimeMs), best.Vehicle, best.Class);
        }

        string RouteText(Leaderboard.Route r)
        {
            string t = r.Title + " · " + T.Get(r.Dir == "rev" ? "board.rev" : "board.fwd");
            if (r.Drivers > 0) t += " · " + T.F(r.Drivers == 1 ? "board.drivers1" : "board.drivers", r.Drivers);
            return t;
        }

        void FillRouteBox()
        {
            if (boardRoutes == null) return;
            boardFilling = true;
            string keep = boardWant ?? ((BoardRouteBox.SelectedItem as ComboBoxItem)?.Tag is Leaderboard.Route k ? k.Id + k.Dir : null);
            boardWant = null;
            BoardRouteBox.Items.Clear();
            int at = 0;
            foreach (var r in boardRoutes)
            {
                if (r.Id + r.Dir == keep) at = BoardRouteBox.Items.Count;
                BoardRouteBox.Items.Add(new ComboBoxItem { Content = RouteText(r), Tag = r });
            }
            BoardRouteBox.SelectedIndex = BoardRouteBox.Items.Count > 0 ? at : -1;
            boardFilling = false;
        }

        async Task LoadRoutes()
        {
            try
            {
                boardRoutes = await Leaderboard.Routes();
                FillRouteBox();
            }
            catch (Exception e)
            {
                Log.Write("leaderboard: routes not read: " + e.GetBaseException().Message);
                BoardEmptyText(T.Get("board.offline"));
            }
        }

        void BoardEmptyText(string text)
        {
            BoardEmpty.Text = text ?? "";
            BoardEmpty.Visibility = string.IsNullOrEmpty(text) ? Visibility.Collapsed : Visibility.Visible;
        }

        async Task LoadBoard()
        {
            RenderMine();
            var r = (BoardRouteBox.SelectedItem as ComboBoxItem)?.Tag as Leaderboard.Route;
            if (r == null) return;
            string cls = (BoardClassBox.SelectedItem as ComboBoxItem)?.Tag as string;
            int n = ++boardLoad;
            BoardEmptyText(T.Get("board.loading"));
            try
            {
                var rows = await Leaderboard.Board(r.Id, r.Dir, cls);
                if (n != boardLoad) return;
                ShowRows(rows);
                BoardEmptyText(rows.Count == 0 ? T.Get("board.empty") : null);
            }
            catch (Exception e)
            {
                if (n != boardLoad) return;
                Log.Write("leaderboard: board not read: " + e.GetBaseException().Message);
                ClearBoard();
                BoardEmptyText(T.Get("board.offline"));
            }
        }

        static readonly Brush[] Medals = { Hex("#D4A017"), Hex("#9AA3AD"), Hex("#B26B3A") };
        static readonly string[] Avatars = { "#E4572E", "#17A398", "#F2A541", "#5B8DEF", "#C04CFD", "#29BF12", "#FF6392", "#00A6ED" };

        /// <summary>The board: the first three on a podium (second, first, third), the rest in the table below, each
        /// with its gap to the first (launcher 1.7).</summary>
        void ShowRows(List<Leaderboard.Row> rows)
        {
            string me = shotMe ?? s.BoardNickname ?? "";
            long best = rows.Count > 0 ? rows.Min(x => x.TimeMs) : 0;
            var items = rows.Select(x =>
            {
                bool medal = x.Rank >= 1 && x.Rank <= 3;
                string nick = x.Nickname ?? "";
                int h = 0;
                foreach (char c in nick) h = unchecked(h * 31 + char.ToLowerInvariant(c));
                string t = nick.TrimStart('_', '-', '.', ' ');
                return new BoardItem
                {
                    RankText = x.Rank.ToString(T.Culture),
                    RankBrush = medal ? Medals[x.Rank - 1] : B("Muted"),
                    RankFore = medal ? Brushes.White : B("Muted"),
                    MedalVisible = medal ? Visibility.Visible : Visibility.Collapsed,
                    Nickname = nick,
                    Initial = t.Length > 0 ? char.ToUpperInvariant(t[0]).ToString() : "?",
                    AvatarBrush = Hex(Avatars[(h & 0x7fffffff) % Avatars.Length]),
                    TimeText = Leaderboard.Time(x.TimeMs),
                    GapText = x.TimeMs > best ? "+" + Leaderboard.Time(x.TimeMs - best) : "",
                    Car = x.Vehicle,
                    Vehicle = x.Vehicle + (x.Recoveries > 0 ? "  " + T.F(x.Recoveries == 1 ? "board.recoveries1" : "board.recoveries", x.Recoveries) : ""),
                    Class = x.Class,
                    ClassBrush = ClassBrushes.TryGetValue(x.Class ?? "?", out var cb) ? cb : ClassBrushes["?"],
                    DateText = x.Driven.HasValue ? x.Driven.Value.ToLocalTime().ToString("d MMM yyyy", T.Culture) : "",
                    Mine = me.Length > 0 && string.Equals(nick, me, StringComparison.OrdinalIgnoreCase),
                    TimeSize = x.Rank == 1 ? 22 : 18,
                    StepHeight = x.Rank == 1 ? 46 : x.Rank == 2 ? 30 : 18,
                };
            }).ToList();
            var top = items.Take(3).Where(i => i.MedalVisible == Visibility.Visible).ToList();
            foreach (var i in top) if (i.RankText == "1") i.GapText = "";
            // second, first, third: the first in the middle
            var podium = top.Count == 3 ? new List<BoardItem> { top[1], top[0], top[2] } : top.Count == 2 ? new List<BoardItem> { top[1], top[0] } : top;
            BoardPodium.ItemsSource = podium;
            BoardPodium.Visibility = podium.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
            var rest = items.Skip(top.Count).ToList();
            BoardList.ItemsSource = rest;
            BoardTable.Visibility = podium.Count > 0 && rest.Count == 0 ? Visibility.Collapsed : Visibility.Visible;
        }

        /// <summary>No board to show (loading, empty, offline): the podium away, the table with its message.</summary>
        void ClearBoard()
        {
            BoardList.ItemsSource = null;
            BoardPodium.ItemsSource = null;
            BoardPodium.Visibility = Visibility.Collapsed;
            BoardTable.Visibility = Visibility.Visible;
        }

        async void BoardFilter_Changed(object sender, SelectionChangedEventArgs e)
        {
            if (boardFilling || BoardPanel.Visibility != Visibility.Visible || Leaderboard.Api == null) return;
            await LoadBoard();
        }

        async void BoardNick_Click(object sender, RoutedEventArgs e)
        {
            string nick = (BoardNickBox.Text ?? "").Trim();
            if (nick.Length < 3) { BoardStatusText(T.Get("board.err.nickname_format"), true); return; }
            BoardNickSave.IsEnabled = false;
            BoardStatusText(T.Get("board.saving"), false);
            bool first = string.IsNullOrEmpty(s.BoardNickname);
            string err = await Leaderboard.SetNickname(s, nick);
            BoardNickSave.IsEnabled = true;
            if (err != null) { BoardStatusText(BoardError(err), true); return; }
            if (first && !s.BoardSend) { s.BoardSend = true; s.Save(); }   // choosing a nickname is the "yes"
            RenderBoardForm();
            BoardStatusText(T.F("board.nick.ok", s.BoardNickname), false);
            Stats.Send(s, "boards_join");
            await BoardSync(true);
            await LoadBoard();
        }

        async void BoardSend_Changed(object sender, RoutedEventArgs e)
        {
            if (boardFilling) return;
            s.BoardSend = BoardSendBox.IsChecked == true;
            s.Save();
            Log.Write("leaderboard: sending " + (s.BoardSend ? "on" : "off"));
            if (s.BoardSend) await BoardSync(true);
            else BoardStatusText(T.Get("board.send.off"), false);
        }

        /// <summary>For the build's screenshots: the panel with made-up rows (the server may not exist yet).</summary>
        public void ShotBoards(bool on)
        {
            BoardPanel.Visibility = on ? Visibility.Visible : Visibility.Collapsed;
            if (!on) return;
            SettingsPanel.Visibility = Visibility.Collapsed;
            boardRoutes = new List<Leaderboard.Route>
            {
                new Leaderboard.Route { Id = "001-Magliaso_Pura", Dir = "fwd", Name = "Cronoscalata Magliaso - Pura", Drivers = 7 },
                new Leaderboard.Route { Id = "001-Magliaso_Pura", Dir = "rev", Name = "Cronoscalata Magliaso - Pura", Drivers = 3 },
            };
            FillRouteBox();
            boardFilling = true;
            BoardNickBox.Text = "michi";
            BoardSendBox.IsChecked = true;
            boardFilling = false;
            string[] nicks = { "Pilota_Lugano", "michi", "AgnoRacer", "Tresa_Drift", "Lema88", "Caslanese", "Novaggio GT" };
            string[] cars = { "ETK 800 Series 856", "Hirochi Sunburst Sport", "Civetta Bolide 390", "Ibishu 200BX",
                              "Gavril D-Series", "ETK K-Series", "Cherrier FCV" };
            string[] cls = { "B", "B", "S", "C", "D", "A", "C" };
            long[] ms = { 171_250, 174_880, 176_020, 189_440, 203_115, 205_700, 231_090 };
            shotMe = "michi";
            ShowRows(Enumerable.Range(0, nicks.Length).Select(i => new Leaderboard.Row
            {
                Rank = i + 1, Nickname = nicks[i], TimeMs = ms[i], Vehicle = cars[i], Class = cls[i],
                Recoveries = i == 4 ? 1 : 0, Driven = DateTime.UtcNow.AddDays(-i),
            }).ToList());
            BoardEmptyText(null);
            BoardMine.Text = T.F("board.mine.best", Leaderboard.Time(174_880), "Hirochi Sunburst Sport", "B");
            BoardStatusText(T.F("board.sync.done", 3), false);
        }
    }
}
