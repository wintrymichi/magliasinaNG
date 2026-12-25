using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;
using System.Windows.Threading;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>1.16: what the driver's diary (Core/Diary.cs) is for: the statistics and the defects marked with
    /// Ctrl+Shift+D in the game, in one panel, and the Discord status (Core/Discord.cs).</summary>
    public partial class MainWindow
    {
        const int MarkKeyId = 0x4D4E;
        [DllImport("user32.dll", SetLastError = true)] static extern bool RegisterHotKey(IntPtr window, int id, uint modifiers, uint key);
        [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr window, int id);

        readonly Discord discord = new Discord();
        DispatcherTimer diaryTimer;
        bool diaryBusy, markKey, diaryGame;
        DateTime? drivingSince;

        void ApplyDiaryTexts()
        {
            DiaryTitle.Text = T.Get("diary.title");
            DiaryCloseText.Text = T.Get("settings.close");
            DiaryBox.Content = T.Get("diary.box");
            DiaryBoxHint.Text = T.Get("diary.hint");
            DiscordBox.Content = T.Get("discord.box");
            DiscordHint.Text = T.Get("discord.hint");
            DiscordBox.Visibility = DiscordHint.Visibility = Discord.Ready || App.ShotMode ? Visibility.Visible : Visibility.Collapsed;
            settingUp = true;
            DiaryBox.IsChecked = s.Diary;
            DiscordBox.IsChecked = s.DiscordStatus;
            DiscordBox.IsEnabled = s.Diary;
            settingUp = false;
            CountMarks();
        }

        void CountMarks()
        {
            int n = Diary.Marks(user).Count;
            DiaryText.Text = T.Get("diary.link") + (n > 0 ? " (" + n + ")" : "");
        }

        void Diary_Changed(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            s.Diary = DiaryBox.IsChecked == true;
            s.DiscordStatus = DiscordBox.IsChecked == true;
            s.Save();
            DiscordBox.IsEnabled = s.Diary;
            if (!s.Diary) Diary.Prepare(s, user);
            _ = DiaryTick();
        }

        // ------------------------------------------------------------------------------------------------ while playing

        void StartDiaryWatch()
        {
            if (App.ShotMode) return;
            diaryTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(10) };
            diaryTimer.Tick += async (o, e) => await DiaryTick();
            diaryTimer.Start();
            Closed += (o, e) => { MarkKey(false); discord.Dispose(); };
            _ = DiaryTick();
        }

        async Task DiaryTick()
        {
            if (diaryBusy) return;
            diaryBusy = true;
            try
            {
                bool running = BeamNG.Running();
                var now = running && s.Diary ? Diary.Driving(user) : null;
                MarkKey(now != null);
                if (now == null) drivingSince = null;
                else if (drivingSince == null) drivingSince = DateTime.UtcNow;
                await ShowOnDiscord(running, now);
                if (running) diaryGame = true;
                else if (diaryGame)
                {
                    diaryGame = false;
                    CountMarks();
                    int n = Diary.Marks(user).Count(m => m.At > (s.MarksSeen ?? DateTime.MinValue).ToLocalTime());
                    if (n > 0) Message(T.F("mark.waiting", n));
                }
            }
            catch (Exception x) { Log.Write("diary: " + x.Message); }
            finally { diaryBusy = false; }
        }

        /// <summary>Driving on our levels: where. Loading one: that. Game closed: the launcher is open. Another map or the
        /// game's menu: nothing, there BeamNG's own status is the right one.</summary>
        async Task ShowOnDiscord(bool running, Diary.Now now)
        {
            string loading = running && now == null ? Diary.Loading(user, s.GameStartedAt) : null;
            if (!s.Diary || !s.DiscordStatus || running && now == null && loading == null || s.TicinoHidden && (now?.Level ?? loading) == "ticino")
            {
                await discord.Show(null, null, null);
                return;
            }
            if (now != null) await discord.Show(now.Place == null ? T.Get("discord.driving") : T.F("discord.near", now.Place), LevelName(now.Level), drivingSince);
            else if (loading != null) await discord.Show(T.Get("discord.loading"), LevelName(loading), null);
            else await discord.Show(T.Get("discord.idle"), T.Get("discord.ready"), null);
            if (running && discord.Showing) Diary.DiscordShown(user);
        }

        /// <summary>The second line of the Discord status, in the launcher's language like the first and the button.</summary>
        internal static string LevelName(string level)
        {
            if (level == BeamNG.Level) return T.Get("discord.region");
            if (level == "ticino") return "Ticino";
            return Crono.Races.FirstOrDefault(c => c.Level == level)?.Name ?? "MagliasinaNG";
        }

        /// <summary>Ctrl+Shift+D belongs to the launcher only while one of our levels is being driven.</summary>
        void MarkKey(bool on)
        {
            if (on == markKey) return;
            var h = new WindowInteropHelper(this).Handle;
            if (!on) { UnregisterHotKey(h, MarkKeyId); markKey = false; return; }
            var source = HwndSource.FromHwnd(h);
            if (source == null) return;
            source.RemoveHook(MarkHook);
            source.AddHook(MarkHook);
            markKey = RegisterHotKey(h, MarkKeyId, 0x4002 | 0x0004, 0x44);     // no repeat, Ctrl, Shift; D
            if (!markKey) Log.Write("diary: Ctrl+Shift+D is taken by another program");
        }

        IntPtr MarkHook(IntPtr window, int message, IntPtr w, IntPtr l, ref bool handled)
        {
            if (message != 0x0312 || w.ToInt32() != MarkKeyId) return IntPtr.Zero;
            handled = true;
            try { Diary.AskMark(user); Log.Write("diary: defect asked for"); }
            catch (Exception x) { Log.Write("diary: " + x.Message); }
            return IntPtr.Zero;
        }

        // ------------------------------------------------------------------------------------------------ the panel

        void Diary_Click(object sender, RoutedEventArgs e) => ShowDiary(DiaryPanel.Visibility != Visibility.Visible);
        void DiaryClose_Click(object sender, RoutedEventArgs e) => ShowDiary(false);

        public void ShowDiary(bool show)
        {
            DiaryPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            if (!show) return;
            Stats.Send(s, "diary_open");
            s.MarksSeen = DateTime.UtcNow;
            s.Save();
            RenderDiary(Diary.Statistics(user, DateTime.Today), Leaderboard.ReadLocal(user), Diary.Marks(user));
        }

        TextBlock Line(string text, double size = 13.5, string colour = "Ink", bool bold = false) => new TextBlock
        {
            Text = text, FontSize = size, Foreground = B(colour), TextWrapping = TextWrapping.Wrap,
            FontWeight = bold ? FontWeights.SemiBold : FontWeights.Normal,
        };

        static string Hours(double seconds) => seconds < 3600 ? T.F("diary.minutes", Math.Round(seconds / 60)) : T.F("diary.hours", (seconds / 3600).ToString("0.0", T.Culture));

        void RenderDiary(Diary.Totals t, List<Leaderboard.LocalRun> runs, List<Diary.Mark> marks)
        {
            DiaryRows.Children.Clear();
            if (t.Seconds < 1 && runs.Count == 0) DiaryRows.Children.Add(Line(T.Get(s.Diary ? "diary.none" : "diary.isoff"), 13.5, "Muted"));
            if (t.Seconds >= 1)
            {
                var tiles = new System.Windows.Controls.Primitives.UniformGrid { Columns = 4, Margin = new Thickness(-5, 0, -5, 0) };
                foreach (var (value, label) in new[]
                {
                    (Hours(t.Seconds), "diary.time"), (T.F("diary.km", (t.Metres / 1000).ToString(t.Metres < 100000 ? "0.0" : "0", T.Culture)), "diary.driven"),
                    (T.F("diary.kmh", Math.Round(t.TopKmh)), "diary.top"), (t.Days.ToString(T.Culture), "diary.days"),
                })
                {
                    var cell = new StackPanel();
                    var big = Line(value, 21, "Ink", true);
                    big.TextWrapping = TextWrapping.NoWrap;
                    cell.Children.Add(big);
                    cell.Children.Add(Line(T.Get(label), 12, "Muted"));
                    tiles.Children.Add(new Border
                    {
                        Background = B("Card"), BorderBrush = B("Rule"), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(10),
                        Padding = new Thickness(14, 10, 14, 10), Margin = new Thickness(5, 0, 5, 0), Child = cell,
                    });
                }
                DiaryRows.Children.Add(tiles);
                DiaryRows.Children.Add(Days(t.Last));
            }

            var best = runs.Where(r => r.TimeMs > 0 && r.Route != null).GroupBy(r => r.Route + "|" + r.Dir).ToList();
            if (best.Count > 0)
            {
                Head("diary.races");
                foreach (var g in best.OrderBy(g => g.Key, StringComparer.Ordinal))
                {
                    var ordered = g.OrderBy(r => r.Date ?? DateTime.MinValue).ToList();
                    var top = g.OrderBy(r => r.TimeMs).First();
                    long first = ordered[0].TimeMs;
                    var row = new DockPanel { Margin = new Thickness(0, 0, 0, 8) };
                    var time = Line(Leaderboard.Time(top.TimeMs), 15, "Ink", true);
                    DockPanel.SetDock(time, Dock.Right);
                    row.Children.Add(time);
                    var text = new StackPanel();
                    text.Children.Add(Line(new Leaderboard.Route { Id = top.Route, Name = top.Route }.Title + " · " + T.Get(top.Dir == "rev" ? "board.rev" : "board.fwd")));
                    text.Children.Add(Line(T.F("diary.runs", g.Count()) + (first > top.TimeMs ? " · " + T.F("diary.better", Leaderboard.Time(first - top.TimeMs)) : "")
                                           + (top.Vehicle != null ? " · " + top.Vehicle : ""), 12, "Muted"));
                    row.Children.Add(text);
                    DiaryRows.Children.Add(row);
                }
            }

            Head("mark.title");
            DiaryRows.Children.Add(Line(T.Get("mark.how"), 12.5, "Muted"));
            foreach (var m in marks) DiaryRows.Children.Add(MarkRow(m));
        }

        void Head(string key)
        {
            var h = Line(T.Get(key), 16, "Ink", true);
            h.Margin = new Thickness(0, 22, 0, 8);
            DiaryRows.Children.Add(h);
        }

        /// <summary>Hours of the last 14 days as bars.</summary>
        UIElement Days(double[] hours)
        {
            double most = Math.Max(0.25, hours.Max());
            var grid = new System.Windows.Controls.Primitives.UniformGrid { Rows = 1, Height = 64 };
            for (int k = 0; k < hours.Length; k++)
                grid.Children.Add(new Rectangle
                {
                    Height = Math.Max(2, 60 * hours[k] / most), VerticalAlignment = VerticalAlignment.Bottom, Margin = new Thickness(3, 0, 3, 0),
                    Fill = B(hours[k] > 0 ? "Blue" : "Rule"), RadiusX = 2, RadiusY = 2,
                    ToolTip = DateTime.Today.AddDays(k + 1 - hours.Length).ToString("d MMMM", T.Culture) + ": " + Hours(hours[k] * 3600),
                });
            var box = new StackPanel { Margin = new Thickness(0, 16, 0, 0) };
            var label = Line(T.Get("diary.last14"), 12, "Muted");
            label.Margin = new Thickness(0, 6, 0, 0);
            box.Children.Add(grid);
            box.Children.Add(label);
            return box;
        }

        UIElement MarkRow(Diary.Mark m)
        {
            var row = new DockPanel();
            if (m.Picture != null)
                try
                {
                    var b = new BitmapImage();
                    b.BeginInit();
                    b.CacheOption = BitmapCacheOption.OnLoad;       // the file stays free to be deleted
                    b.DecodePixelWidth = 320;
                    b.UriSource = new Uri(m.Picture);
                    b.EndInit();
                    var picture = new Image { Source = b, Width = 160, Height = 90, Stretch = Stretch.UniformToFill, Margin = new Thickness(0, 0, 14, 0), VerticalAlignment = VerticalAlignment.Top };
                    DockPanel.SetDock(picture, Dock.Left);
                    row.Children.Add(picture);
                }
                catch (Exception x) { Log.Write("diary: picture not shown: " + x.Message); }

            var note = new TextBox { MinHeight = 44, MaxHeight = 90, AcceptsReturn = true, TextWrapping = TextWrapping.Wrap, FontSize = 13, Padding = new Thickness(6), BorderBrush = B("Rule") };
            var send = new Button { Content = T.Get("mark.send"), Style = (Style)FindResource("Secondary") };
            var remove = new Button { Content = T.Get("mark.remove"), Style = (Style)FindResource("Link"), Margin = new Thickness(16, 0, 0, 0), VerticalAlignment = VerticalAlignment.Center };
            var box = new Border
            {
                Background = B("Card"), BorderBrush = B("Rule"), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(10),
                Padding = new Thickness(14), Margin = new Thickness(0, 12, 0, 0), Child = row,
            };
            send.Click += (o, e) =>
            {
                OpenUrl(Diary.IssueUrl(s, m, note.Text));
                if (m.Picture != null) ShowInExplorer(m.Picture);
                Stats.Send(s, "mark_send");
            };
            remove.Click += (o, e) =>
            {
                if (BeamNG.Running()) { DiaryMessage.Text = T.Get("game.running"); return; }
                try { Diary.Remove(user, m); DiaryRows.Children.Remove(box); DiaryMessage.Text = ""; }
                catch (Exception x) { Log.Write("diary: mark not removed: " + x.Message); DiaryMessage.Text = x.Message; }
                CountMarks();
            };
            var buttons = new StackPanel { Orientation = Orientation.Horizontal, Margin = new Thickness(0, 8, 0, 0) };
            buttons.Children.Add(send);
            buttons.Children.Add(remove);
            var right = new StackPanel();
            right.Children.Add(Line((m.Place != null ? m.Place + " · " : "") + m.At.ToString("g", T.Culture), 13.5, "Ink", true));
            var ask = Line(T.Get("mark.what"), 12, "Muted");
            ask.Margin = new Thickness(0, 4, 0, 4);
            right.Children.Add(ask);
            right.Children.Add(note);
            right.Children.Add(buttons);
            row.Children.Add(right);
            return box;
        }

        /// <summary>Screenshots: made-up numbers, one mark with a picture of the player's folder.</summary>
        public void ShotDiary(bool on)
        {
            DiaryPanel.Visibility = on ? Visibility.Visible : Visibility.Collapsed;
            if (!on) return;
            var day = DateTime.Today.AddHours(18);
            RenderDiary(new Diary.Totals { Seconds = 151_200, Metres = 1_874_000, TopKmh = 187, Days = 23, Last = new[] { 0, 1.2, 0, 0.6, 2.4, 0, 0, 1.1, 0.4, 0, 3.1, 1.8, 0, 0.9 } },
                new List<Leaderboard.LocalRun>
                {
                    new Leaderboard.LocalRun { Route = "001-Magliaso_Pura", Dir = "fwd", TimeMs = 191_420, Date = day.AddDays(-9), Vehicle = "ETK 800" },
                    new Leaderboard.LocalRun { Route = "001-Magliaso_Pura", Dir = "fwd", TimeMs = 174_880, Date = day.AddDays(-2), Vehicle = "ETK 800" },
                    new Leaderboard.LocalRun { Route = "002-Penudria", Dir = "rev", TimeMs = 143_050, Date = day.AddDays(-1), Vehicle = "Vivace" },
                },
                new List<Diary.Mark> { new Diary.Mark { Id = "x", Place = "Pura", At = day, Picture = Photos.List(user, 1).FirstOrDefault()?.FullName } });
        }
    }
}
