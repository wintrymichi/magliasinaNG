using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    public partial class MainWindow : Window
    {
        readonly Settings s;
        List<Release> releases;
        string loadError;
        bool loading;
        string game, user;
        Installer inst;
        CancellationTokenSource download, adopting;
        bool settingUp;

        Release Selected => releases == null ? null : GitHub.Pick(releases, s.Channel);
        Channel Chan => s.Channel == "nightly" ? Channel.Nightly : Channel.Stable;

        Brush B(string key) => (Brush)FindResource(key);

        public MainWindow(Settings settings)
        {
            s = settings;
            InitializeComponent();
            settingUp = true;
            (s.Channel == "nightly" ? NightlyTab : StableTab).IsChecked = true;
            settingUp = false;
            ApplyTexts();
            Locate();
            Render();
        }

        // ------------------------------------------------------------------------------------------------ texts

        void ApplyTexts()
        {
            T.Use(s.Language);
            Subtitle.Text = T.Get("subtitle");
            StableTab.Content = T.Get("stable");
            NightlyTab.Content = T.Get("nightly");
            SettingsText.Text = T.Get("settings");
            NewsTitle.Text = T.Get("news");
            NewsNote.Text = T.Get("news.english");
            CancelButton.Content = T.Get("btn.cancel");
            LauncherVersion.Text = T.F("launcher", SelfUpdate.Current.ToString(3));
            AuthorText.Text = T.Get("author");
            AuthorLink.ToolTip = T.Get("author.tip");
            ModsLabel.Text = T.Get("mods.folder");

            SettingsTitle.Text = T.Get("settings");
            CloseText.Text = T.Get("settings.close");
            LangLabel.Text = T.Get("settings.language");
            GameLabel2.Text = T.Get("settings.game");
            UserLabel.Text = T.Get("settings.user");
            GameBrowse.Content = T.Get("settings.browse");
            UserBrowse.Content = T.Get("settings.browse");
            GameReset.Content = T.Get("settings.reset");
            UserReset.Content = T.Get("settings.reset");
            OpenMapBox.Content = T.Get("settings.openmap");
            AutoUpdateBox.Content = T.Get("settings.autoupdate");
            StatsBox.Content = T.Get("settings.stats");
            StatsText.Text = T.Get("stats.notice");
            StatsOk.Content = T.Get("stats.ok");
            StatsOff.Content = T.Get("stats.off");
            CrashTitle.Text = T.Get("crash.title");
            CrashText.Text = T.Get("crash.text");
            CrashLowest.Content = T.Get("crash.lowest");
            CrashClose.Content = T.Get("crash.close");
            GfxLabel.Text = T.Get("gfx.label");
            GfxHint.Text = T.Get("gfx.hint");
            GfxLowestButton.Content = T.Get("gfx.lowest");
            GfxRestoreButton.Content = T.Get("gfx.restore");
            OpenModsButton.Content = T.Get("settings.openmods");
            RemoveButton.Content = T.Get("settings.remove");

            settingUp = true;
            LangBox.Items.Clear();
            LangBox.Items.Add(new ComboBoxItem { Content = T.Get("settings.lang.auto"), Tag = "auto" });
            LangBox.Items.Add(new ComboBoxItem { Content = "Italiano", Tag = "it" });
            LangBox.Items.Add(new ComboBoxItem { Content = "English", Tag = "en" });
            LangBox.SelectedIndex = s.Language == "it" ? 1 : s.Language == "en" ? 2 : 0;
            OpenMapBox.IsChecked = s.OpenMap;
            AutoUpdateBox.IsChecked = s.AutoUpdate;
            StatsBox.IsChecked = s.Stats;
            settingUp = false;
        }

        // ------------------------------------------------------------------------------------------------ state

        /// <summary>Finds the game and the user folder again (cheap: a few registry and file checks).</summary>
        void Locate()
        {
            game = BeamNG.FindGame(s);
            user = BeamNG.FindUserFolder(s, game);
            inst = new Installer(s, user);
            inst.Prune();
        }

        public async Task Refresh(bool afterStart = false)
        {
            if (loading) return;
            loading = true;
            loadError = null;
            Render();
            try { releases = await new GitHub(s.Repo).Releases(CancellationToken.None); }
            catch (Exception e)
            {
                Log.Write("releases not read: " + e.Message);
                loadError = e is System.Net.Http.HttpRequestException || e.InnerException is System.Net.WebException
                    ? T.Get("offline") : e.Message;
            }
            finally { loading = false; }
            Render();
            await TryAdopt();
            if (afterStart && s.AutoUpdate && download == null && !App.ShotMode)
            {
                var r = Selected;
                if (r != null && inst.HasInstalled() && !inst.Matches(r) && s.InstalledChannel == s.Channel && !BeamNG.Running())
                {
                    Log.Write("automatic update to " + r.Tag);
                    await Install(r);
                }
            }
        }

        /// <summary>The zips of the shown version are in mods already (installed by hand): check them once.</summary>
        async Task TryAdopt()
        {
            if (releases == null || download != null || adopting != null || inst.HasInstalled()) return;
            // the shown channel first, then the other one: a nightly put in by hand is "installed" on Stable too
            var other = s.Channel == "nightly" ? "stable" : "nightly";
            foreach (var ch in new[] { s.Channel, other })
            {
                var r = GitHub.Pick(releases, ch);
                if (r == null || r.MapZips.Count == 0) continue;
                if (!r.MapZips.All(a => File.Exists(Path.Combine(inst.Mods, a.Name)))) continue;
                adopting = new CancellationTokenSource();
                Render();
                bool ok = false;
                try { ok = await inst.Adopt(r, ch == "nightly" ? Channel.Nightly : Channel.Stable, adopting.Token); }
                catch (Exception e) { Log.Write("adopt: " + e.Message); }
                finally { adopting = null; }
                Render();
                if (ok) return;
            }
        }

        void SetState(string text, string colour)
        {
            StateText.Text = text;
            StateDot.Fill = B(colour);
            StateText.Foreground = colour == "Grey" ? B("Muted") : B(colour);
        }

        /// <summary>Puts the whole window in line with the state: one place decides what is shown.</summary>
        public void Render()
        {
            ChannelHint.Text = T.Get(s.Channel == "nightly" ? "nightly.hint" : "stable.hint");

            // footer
            bool hasGame = game != null;
            GameMark.Text = hasGame ? "\uE73E" : "\uE7BA";
            GameMark.Foreground = hasGame ? B("Green") : B("Orange");
            GameLabel.Text = hasGame ? T.Get("game.found") : T.Get("game.missing");
            GamePath.Text = game ?? "";
            ModsPath.Text = inst.Mods;
            bool hasMods = Directory.Exists(inst.Mods);
            ModsMark.Text = hasMods ? "\uE73E" : "\uE7BA";
            ModsMark.Foreground = hasMods ? B("Green") : B("Grey");
            GameBox.Text = s.GameFolder ?? (game != null ? game + "   (" + T.Get("settings.auto") + ")" : T.Get("game.missing"));
            UserBox.Text = s.UserFolder ?? user + "   (" + T.Get("settings.auto") + ")";
            GameReset.Visibility = s.GameFolder != null ? Visibility.Visible : Visibility.Collapsed;
            UserReset.Visibility = s.UserFolder != null ? Visibility.Visible : Visibility.Collapsed;
            RemoveButton.IsEnabled = inst.LocalZips().Count > 0;

            bool installed = inst.HasInstalled();
            var r = Selected;
            PlayOldButton.Visibility = Visibility.Collapsed;
            PrimaryButton.IsEnabled = true;

            if (download != null)
            {
                ActionRow.Visibility = Visibility.Collapsed;
                ProgressPanel.Visibility = Visibility.Visible;
            }
            else
            {
                ActionRow.Visibility = Visibility.Visible;
                ProgressPanel.Visibility = Visibility.Collapsed;
            }

            if (r == null)
            {
                News.Document = Markdown.Render("", B("Ink"), B("Muted"), B("Blue"), (FontFamily)FindResource("Heading"));
                if (releases == null && loadError == null)
                {
                    VersionText.Text = "…";
                    DetailText.Text = T.Get("checking");
                    SetState(T.Get("checking").TrimEnd('…'), "Grey");
                    StateBadge.Visibility = Visibility.Collapsed;
                    PrimaryButton.Content = T.Get("btn.install");
                    PrimaryButton.IsEnabled = false;
                }
                else
                {
                    StateBadge.Visibility = Visibility.Collapsed;
                    VersionText.Text = s.Channel == "nightly" ? T.Get("nightly") : T.Get("stable");
                    DetailText.Text = loadError ?? T.Get("none.channel");
                    PrimaryButton.Content = loadError != null ? T.Get("retry") : T.Get("btn.install");
                    PrimaryButton.IsEnabled = loadError != null;
                }
                if (installed && loadError != null)
                {
                    // offline, but the map is there: play it
                    PrimaryButton.Content = T.Get("btn.play");
                    PrimaryButton.IsEnabled = true;
                    StateBadge.Visibility = Visibility.Visible;
                    SetState(T.F("state.other", s.InstalledName), "Grey");
                }
                return;
            }

            StateBadge.Visibility = Visibility.Visible;
            VersionText.Text = r.ShortName;
            long left = inst.Remaining(r);
            string files = r.MapZips.Count > 1 ? " (" + T.F("zips", r.MapZips.Count) + ")" : "";
            DetailText.Text = T.F("released", T.Date(r.Date)) + "  ·  " + (left < r.MapSize && !inst.Matches(r)
                ? T.F("download.left", T.Size(left), T.Size(r.MapSize)) : T.F("download.size", T.Size(r.MapSize))) + files;
            News.Document = Markdown.Render(r.Body.Trim().Length > 0 ? r.Body : T.Get("news.empty"), B("Ink"), B("Muted"), B("Blue"),
                (FontFamily)FindResource("Heading"));

            bool same = inst.Matches(r);
            if (adopting != null)
            {
                SetState(T.Get("state.verifying"), "Grey");
                PrimaryButton.Content = T.Get("btn.install");
                PrimaryButton.IsEnabled = false;
            }
            else if (same)
            {
                SetState(T.Get("state.ok"), "Green");
                PrimaryButton.Content = T.Get("btn.play");
            }
            else if (installed)
            {
                bool sameChannel = s.InstalledChannel == s.Channel;
                SetState(sameChannel ? T.Get("state.update") : T.F("state.other", s.InstalledName), sameChannel ? "Orange" : "Grey");
                PrimaryButton.Content = sameChannel ? T.Get("btn.update") : T.Get("btn.switch");
                PlayOldText.Text = T.F("play.old", s.InstalledName);
                PlayOldButton.Visibility = Visibility.Visible;
            }
            else
            {
                SetState(T.Get("state.none"), "Grey");
                PrimaryButton.Content = T.Get("btn.install");
            }
        }

        // ------------------------------------------------------------------------------------------------ actions

        void Message(string text, bool error = false)
        {
            MessageText.Text = text ?? "";
            MessageText.Foreground = error ? B("Red") : B("Muted");
            MessageText.Visibility = string.IsNullOrEmpty(text) ? Visibility.Collapsed : Visibility.Visible;
        }

        async void Primary_Click(object sender, RoutedEventArgs e)
        {
            Message(null);
            var r = Selected;
            if (r == null)
            {
                if (inst.HasInstalled()) { Play(); return; }
                await Refresh();
                return;
            }
            if (inst.Matches(r)) { Play(); return; }
            await Install(r);
        }

        void PlayOld_Click(object sender, RoutedEventArgs e) => Play();

        void Play()
        {
            try
            {
                if (BeamNG.Running()) { Message(T.Get("game.starting")); return; }
                inst.FixDb();
                var p = BeamNG.Start(s, game);
                s.GameStartedAt = DateTime.UtcNow;
                s.Save();
                Watch(p);
                Stats.Send(s, "game_start");
                Message(T.Get("game.starting"));
            }
            catch (Exception x)
            {
                Log.Write("start: " + x.Message);
                Message(T.F("game.start.failed", x.Message), true);
            }
        }

        public async Task Install(Release r)
        {
            if (BeamNG.Running()) { Message(T.Get("game.running"), true); return; }
            download = new CancellationTokenSource();
            Message(null);
            Bar.Value = 0;
            ProgressText.Text = T.Get("checking");
            ProgressSpeed.Text = ProgressFile.Text = "";
            Render();
            var started = DateTime.UtcNow;
            try
            {
                await inst.Install(r, Chan, p => Dispatcher.BeginInvoke(new Action(() => ShowProgress(p))), download.Token);
                Stats.Send(s, "map_install", new Dictionary<string, object> { ["minutes"] = Math.Round((DateTime.UtcNow - started).TotalMinutes, 1) });
                Message(T.Get("dl.done"));
            }
            catch (OperationCanceledException) { Message(T.Get("dl.cancelled")); }
            catch (Exception x)
            {
                Log.Write("install: " + x);
                Message(x is UserError ? x.Message : T.F("dl.failed", x.Message), true);
            }
            finally
            {
                download = null;
                Locate();
                Render();
            }
        }

        public void ShowProgress(Progress p)
        {
            if (download == null && !App.ShotMode) return;
            Bar.Value = p.Total > 0 ? 1000.0 * p.Done / p.Total : 0;
            if (p.Phase == "verify") { ProgressText.Text = T.Get("dl.verify"); ProgressSpeed.Text = ""; }
            else if (p.Phase == "finish") { ProgressText.Text = T.Get("dl.finish"); ProgressSpeed.Text = ""; }
            else
            {
                ProgressText.Text = T.F("dl.progress", T.Size(p.Done), T.Size(p.Total));
                ProgressSpeed.Text = p.BytesPerSecond > 1
                    ? T.F("dl.speed", T.Size((long)p.BytesPerSecond), T.Duration(TimeSpan.FromSeconds((p.Total - p.Done) / p.BytesPerSecond)))
                    : "";
            }
            ProgressFile.Text = p.Files > 0 ? T.F("dl.file", p.File, p.Files, p.FileName) : "";
        }

        void Cancel_Click(object sender, RoutedEventArgs e)
        {
            if (download == null) return;
            Log.Write("download cancelled by the player");
            download.Cancel();
        }

        async void Channel_Checked(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            string ch = NightlyTab.IsChecked == true ? "nightly" : "stable";
            if (ch == s.Channel) return;
            s.Channel = ch;
            s.Save();
            Message(null);
            Render();
            await TryAdopt();
        }

        // ------------------------------------------------------------------------------------------------ settings

        public void ShowSettings(bool show)
        {
            SettingsPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            SettingsMessage.Text = "";
            RenderGfx();
            Render();
        }

        void Settings_Click(object sender, RoutedEventArgs e) => ShowSettings(SettingsPanel.Visibility != Visibility.Visible);

        void Lang_Changed(object sender, SelectionChangedEventArgs e)
        {
            if (settingUp || !(LangBox.SelectedItem is ComboBoxItem it)) return;
            s.Language = (string)it.Tag;
            s.Save();
            ApplyTexts();
            Render();
        }

        void Options_Changed(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            s.OpenMap = OpenMapBox.IsChecked == true;
            s.AutoUpdate = AutoUpdateBox.IsChecked == true;
            if (s.Stats != (StatsBox.IsChecked == true)) Log.Write("statistics " + (StatsBox.IsChecked == true ? "on" : "off"));
            s.Stats = StatsBox.IsChecked == true;
            s.Save();
        }

        static string PickFolder(string description, string start)
        {
            using (var d = new System.Windows.Forms.FolderBrowserDialog { Description = description, ShowNewFolderButton = false })
            {
                if (start != null && Directory.Exists(start)) d.SelectedPath = start;
                return d.ShowDialog() == System.Windows.Forms.DialogResult.OK ? d.SelectedPath : null;
            }
        }

        void GameBrowse_Click(object sender, RoutedEventArgs e)
        {
            string p = PickFolder(T.Get("settings.pick.game"), game);
            if (p == null) return;
            // the Bin64 folder or the exe's own folder picked: go up to the game folder
            if (BeamNG.GameExe(p) == null && BeamNG.GameExe(Path.GetDirectoryName(p)) != null) p = Path.GetDirectoryName(p);
            if (BeamNG.GameExe(p) == null) { SettingsMessage.Text = T.Get("settings.bad.game"); return; }
            s.GameFolder = p;
            s.Save();
            Locate();
            Render();
        }

        void GameReset_Click(object sender, RoutedEventArgs e)
        {
            s.GameFolder = null;
            s.Save();
            Locate();
            Render();
        }

        async void UserBrowse_Click(object sender, RoutedEventArgs e)
        {
            string p = PickFolder(T.Get("settings.pick.user"), user);
            if (p == null) return;
            if (string.Equals(Path.GetFileName(p), "mods", StringComparison.OrdinalIgnoreCase)) p = Path.GetDirectoryName(p);
            s.UserFolder = p;
            s.Save();
            Locate();
            Render();
            await TryAdopt();
        }

        async void UserReset_Click(object sender, RoutedEventArgs e)
        {
            s.UserFolder = null;
            s.Save();
            Locate();
            Render();
            await TryAdopt();
        }

        void OpenMods_Click(object sender, RoutedEventArgs e)
        {
            try
            {
                Directory.CreateDirectory(inst.Mods);
                Process.Start(new ProcessStartInfo("explorer.exe", "\"" + inst.Mods + "\"") { UseShellExecute = true });
            }
            catch (Exception x) { SettingsMessage.Text = x.Message; }
        }

        void Remove_Click(object sender, RoutedEventArgs e)
        {
            var zips = inst.LocalZips();
            if (zips.Count == 0) return;
            string list = string.Join(", ", zips.Select(z => z.Name));
            if (MessageBox.Show(this, T.F("settings.remove.ask", list), "MagliasinaNG", MessageBoxButton.YesNo, MessageBoxImage.Question)
                != MessageBoxResult.Yes) return;
            try
            {
                inst.Remove();
                SettingsMessage.Text = T.Get("settings.removed");
            }
            catch (Exception x) { SettingsMessage.Text = x.Message; }
            Locate();
            Render();
        }

        // ------------------------------------------------------------------------------------------------ self update

        public void ShowSelfUpdate(string text)
        {
            SelfUpdateText.Text = text;
            SelfUpdatePanel.Visibility = text == null ? Visibility.Collapsed : Visibility.Visible;
        }

        protected override void OnClosing(System.ComponentModel.CancelEventArgs e)
        {
            download?.Cancel();
            base.OnClosing(e);
        }

        protected override void OnClosed(EventArgs e)
        {
            base.OnClosed(e);
            Application.Current.Shutdown();
        }

        // ------------------------------------------------------------------------------------------------ screenshots

        /// <summary>For the build's screenshots: a download in the middle, with made-up numbers.</summary>
        public void FakeDownload(bool on)
        {
            if (on)
            {
                download = new CancellationTokenSource();
                Render();
                var r = Selected;
                long total = r?.MapSize ?? 2_500_000_000;
                ShowProgress(new Progress
                {
                    Phase = "download", Total = total, Done = (long)(total * 0.42), BytesPerSecond = 38.5 * (1 << 20),
                    File = 1, Files = r?.MapZips.Count ?? 1, FileName = r?.MapZips.FirstOrDefault()?.Name ?? "",
                });
            }
            else
            {
                download = null;
                Render();
            }
        }

        public void SetChannel(string ch)
        {
            s.Channel = ch;
            settingUp = true;
            (ch == "nightly" ? NightlyTab : StableTab).IsChecked = true;
            settingUp = false;
            Render();
        }

        public void SetLanguage(string l)
        {
            s.Language = l;
            ApplyTexts();
            Render();
        }

        public void ShotMessage(string text) => Message(text);

        /// <summary>The notice about the statistics, once, at the first start.</summary>
        public const string Instagram = "https://www.instagram.com/beamng.ticino/";

        void Author_Click(object sender, RoutedEventArgs e)
        {
            try { Process.Start(new ProcessStartInfo(Instagram) { UseShellExecute = true }); }
            catch (Exception x) { Log.Write("instagram link: " + x.Message); }
        }

        // ------------------------------------------------------------------------------------------------ crashes

        /// <summary>The game this launcher started: an exit code other than 0 after more than a few seconds is a crash.</summary>
        void Watch(Process p)
        {
            if (p == null) return;
            var started = DateTime.UtcNow;
            try
            {
                p.EnableRaisingEvents = true;
                p.Exited += (o, e) =>
                {
                    int code;
                    try { code = p.ExitCode; } catch { code = 0; }
                    var ran = DateTime.UtcNow - started;
                    Log.Write($"game ended after {ran.TotalMinutes:0.0} min, exit code {code}");
                    Dispatcher.BeginInvoke(new Action(() =>
                    {
                        string report = Crash.Since(user, game, started);
                        if (report != null) Log.Write("crash report: " + report);
                        CrashSeen(code != 0 && ran.TotalSeconds > 5 || report != null);
                    }));
                };
            }
            catch (Exception e) { Log.Write("game not watched: " + e.Message); }
        }

        /// <summary>At the start of the launcher: a crash report written since the game was last started by the launcher
        /// (or since the last check), with the game no longer running.</summary>
        public void CheckCrashAtStart()
        {
            if (BeamNG.Running()) return;
            var since = s.GameStartedAt ?? s.CrashCheckedAt ?? DateTime.UtcNow.AddDays(-1);
            string r = Crash.Since(user, game, since);
            if (r != null) Log.Write("crash since " + since.ToString("u") + ": " + r);
            CrashSeen(r != null);
        }

        void CrashSeen(bool crashed)
        {
            s.GameStartedAt = null;
            s.CrashCheckedAt = DateTime.UtcNow;
            s.Save();
            if (crashed) ShowCrashNotice(true);
        }

        public void ShowCrashNotice(bool show) => CrashNotice.Visibility = show ? Visibility.Visible : Visibility.Collapsed;

        void CrashClose_Click(object sender, RoutedEventArgs e) => ShowCrashNotice(false);

        void CrashLowest_Click(object sender, RoutedEventArgs e)
        {
            if (SetLowest(m => Message(m, true))) { ShowCrashNotice(false); Message(T.Get("gfx.done")); }
        }

        void GfxLowest_Click(object sender, RoutedEventArgs e)
        {
            if (SetLowest(m => SettingsMessage.Text = m)) SettingsMessage.Text = T.Get("gfx.done");
            RenderGfx();
        }

        void GfxRestore_Click(object sender, RoutedEventArgs e)
        {
            try { Graphics.Restore(user); SettingsMessage.Text = T.Get("gfx.restored"); }
            catch (Exception x)
            {
                Log.Write("graphics restore: " + x.Message);
                SettingsMessage.Text = x is InvalidOperationException ? x.Message : T.F("gfx.failed", x.Message);
            }
            RenderGfx();
        }

        bool SetLowest(Action<string> error)
        {
            try { Graphics.SetLowest(user); Stats.Send(s, "graphics_lowest"); return true; }
            catch (Exception x)
            {
                Log.Write("graphics lowest: " + x.Message);
                error(x is InvalidOperationException ? x.Message : T.F("gfx.failed", x.Message));
                return false;
            }
        }

        void RenderGfx() => GfxRestoreButton.Visibility = Graphics.HasBackup ? Visibility.Visible : Visibility.Collapsed;

        public void ShowStatsNotice(bool show) => StatsNotice.Visibility = show ? Visibility.Visible : Visibility.Collapsed;

        void StatsOk_Click(object sender, RoutedEventArgs e)
        {
            s.StatsNoticeSeen = true;
            s.Save();
            ShowStatsNotice(false);
        }

        void StatsOff_Click(object sender, RoutedEventArgs e)
        {
            s.StatsNoticeSeen = true;
            s.Stats = false;
            s.Save();
            Log.Write("statistics off (first-start notice)");
            settingUp = true;
            StatsBox.IsChecked = false;
            settingUp = false;
            ShowStatsNotice(false);
        }
    }
}
