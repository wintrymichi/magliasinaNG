using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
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
        List<SpawnPoint> spawns = new List<SpawnPoint>();
        string spawnsFor;
        List<OtherMod> others = new List<OtherMod>();
        string galleryFor;
        List<KeyValuePair<string, string>> pictures = new List<KeyValuePair<string, string>>();
        int viewerAt;
        List<KeyValuePair<string, string>> viewerPhotos;     // the player's photos in the viewer, null: those of the notes
        Report.Result lastReport;

        public const string Site = "https://wintrymichi.ch";
        public const string PayPal = "https://paypal.me/wintrymichii";

        Release Selected => releases == null ? null : GitHub.Pick(releases, s.Channel);
        Channel Chan => s.Channel == "nightly" ? Channel.Nightly : Channel.Stable;

        Brush B(string key) => (Brush)FindResource(key);

        public MainWindow(Settings settings)
        {
            s = settings;
            InitializeComponent();
            settingUp = true;
            // the main map is the Ticino (michi, 1.25); after that the map the player opened last
            (s.TicinoHidden || s.MapTab == "malcantone" ? StableTab : TicinoTab).IsChecked = true;
            settingUp = false;
            ApplyTexts();
            Locate();
            Render();
            StartBoardWatch();
            StartCountWatch();
            StartBeatenWatch();
            LinkPanels();
            StartPerfWatch();
            StartDiaryWatch();
            StartChecks();
            TopBar.SizeChanged += (o, e) => FitTopBar();
            foreach (FrameworkElement c in TopBar.Children) c.SizeChanged += (o, e) => FitTopBar();
        }

        /// <summary>The bar with the tabs and the buttons is wider than the window (screenshots: an error).</summary>
        public bool TopBarCut { get; private set; }

        /// <summary>Three tabs and long words (French, Portuguese, Russian) pushed the settings button out of the bar: the
        /// leaderboards are then only their icon, with the word as tooltip.</summary>
        void FitTopBar()
        {
            if (TopBar.ActualWidth <= 0) return;
            double Needed()
            {
                // a Measure does nothing while the element itself is not marked: the word's change only marks its own parent
                for (DependencyObject d = BoardsText; d != null && d != TopBar; d = VisualTreeHelper.GetParent(d)) (d as UIElement)?.InvalidateMeasure();
                double sum = 0;
                foreach (UIElement c in TopBar.Children) { c.Measure(new Size(double.PositiveInfinity, double.PositiveInfinity)); sum += c.DesiredSize.Width; }
                return sum;
            }
            BoardsText.Visibility = Visibility.Visible;
            if (Needed() > TopBar.ActualWidth) BoardsText.Visibility = Visibility.Collapsed;
            TopBarCut = Needed() > TopBar.ActualWidth;
            foreach (UIElement c in TopBar.Children) c.InvalidateMeasure();
            TopBar.InvalidateMeasure();
        }

        // ------------------------------------------------------------------------------------------------ texts

        readonly FontFamily headingFont = (FontFamily)Application.Current.Resources["Heading"];

        void ApplyTexts()
        {
            T.Use(s.Language);
            Application.Current.Resources["Heading"] = T.OwnHeadingFont ? headingFont : new FontFamily("Segoe UI");
            Subtitle.Text = T.Get("subtitle");
            StableTab.Content = "Malcantone";      // stable or nightly: its card says which
            NightlyBox.Content = T.Get("settings.nightly");
            TicinoNightlyBox.Content = T.Get("settings.nightly.ticino");
            NightlyTab.Content = T.Get("nightly");
            TicinoTab.Content = "Ticino";      // the long name of the card pushed the settings button out of the bar
            CronoTab.Content = T.Get("crono");
            SettingsText.Text = T.Get("settings");
            SettingsButton.ToolTip = T.Get("settings");
            NewsTitle.Text = T.Get("news");
            NewsTitle.ToolTip = T.Get("news.english") is string note && note.Length > 0 ? note : null;
            CancelButton.Content = T.Get("btn.cancel");
            LauncherVersion.Text = T.F("launcher", SelfUpdate.Current.ToString(3));
            AuthorText.Text = T.Get("author");
            AuthorLink.ToolTip = T.Get("author.tip");
            DiscordLinkText.Text = T.Get("community");
            DiscordLink.ToolTip = T.Get("community.tip");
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
            ApplySafetyTexts();
            ApplyPerfTexts();
            ApplyDiaryTexts();
            ApplyMapTexts();
            StatsText.Text = T.Get("stats.notice");
            StatsOk.Content = T.Get("stats.ok");
            StatsOff.Content = T.Get("stats.off");
            CrashTitle.Text = T.Get("crash.title");
            CrashText.Text = T.Get("crash.text") + " " + T.Get("crash.crono");
            CrashLowest.Content = T.Get("crash.lowest");
            CrashClose.Content = T.Get("crash.close");
            NoGameTitle.Text = T.Get("nogame.title");
            NoGameText.Text = T.Get("nogame.text");
            NoGameText2.Text = T.Get("nogame.text2");
            NoGameSteam.Content = T.Get("nogame.steam");
            NoGameBrowse.Content = T.Get("nogame.browse");
            NoGameClose.Content = T.Get("nogame.close");
            GfxLabel.Text = T.Get("gfx.label");
            GfxHint.Text = T.Get("gfx.hint");
            GfxLowestButton.Content = T.Get("gfx.lowest");
            GfxRestoreButton.Content = T.Get("gfx.restore");
            GfxHint.Text = T.Get("gfx.hint2");
            GfxLowestButton.Content = T.Get("gfx.p.lowest");
            GfxLowButton.Content = T.Get("gfx.p.low");
            GfxNormalButton.Content = T.Get("gfx.p.normal");
            GfxUltraButton.Content = T.Get("gfx.p.ultra");
            GfxRam16Button.Content = T.Get("gfx.p.ram16");
            GfxRamHint.Text = T.Get("gfx.ramhint");
            SpawnLabel.Text = T.Get("spawn.label");
            VerLabel.Text = T.Get("ver.label");
            PrevButton.Content = T.Get("ver.prev.button");
            OtherVerLabel.Text = T.Get("ver.other");
            VersionInstall.Content = T.Get("ver.install");
            VerifyButton.Content = T.Get("verify.button");
            OthersLabel.Text = T.Get("others.label");
            OthersHint.Text = T.Get("others.hint");
            OthersButton.Content = T.Get("others.button");
            ReportLinkText.Text = T.Get("link.report");
            SiteLinkText.Text = T.Get("link.site");
            NewsPageText.Text = T.Get("link.news");
            DonateLinkText.Text = T.Get("link.donate");
            ReportTitle.Text = T.Get("report.title");
            ReportCloseText.Text = T.Get("settings.close");
            ReportIntro.Text = T.Get("report.intro");
            ReportAsk.Text = T.Get("report.ask");
            ReportShots.Content = T.Get("report.shots");
            ReportGo.Content = T.Get("report.go");
            ReportShow.Content = T.Get("report.show");
            OpenModsButton.Content = T.Get("settings.openmods");
            RemoveButton.Content = T.Get("settings.remove");
            ApplyBoardTexts();
            ApplyOnlineTexts();
            ApplyExtraTexts();
            ApplyPhotoTexts();
            ApplyCareTexts();

            settingUp = true;
            LangBox.Items.Clear();
            LangBox.Items.Add(new ComboBoxItem { Content = T.Get("settings.lang.auto"), Tag = "auto" });
            foreach (var l in T.Languages) LangBox.Items.Add(new ComboBoxItem { Content = l[1], Tag = l[0] });
            LangBox.SelectedIndex = Array.FindIndex(T.Languages, l => l[0] == s.Language) + 1;
            OpenMapBox.IsChecked = s.OpenMap;
            AutoUpdateBox.IsChecked = s.AutoUpdate;
            NightlyBox.IsChecked = s.Channel == "nightly";
            TicinoNightlyBox.IsChecked = TicinoNightly;
            StatsBox.IsChecked = s.Stats;
            PerfBox.IsChecked = s.PerfSend;
            KeepPrevBox.IsChecked = s.KeepPrevious;
            settingUp = false;
            spawnsFor = null;   // the labels are translated
        }

        // ------------------------------------------------------------------------------------------------ state

        /// <summary>Finds the game and the user folder again (cheap: a few registry and file checks).</summary>
        void Locate()
        {
            game = BeamNG.FindGame(s);
            user = BeamNG.FindUserFolder(s, game);
            inst = new Installer(s, user);
            inst.Prune();
            // for everybody since 1.19 (michi 2026-12-24), installed or not
            TicinoTab.Visibility = s.TicinoHidden ? Visibility.Collapsed : Visibility.Visible;
            CountFast();
            _ = FindOthers();
        }

        /// <summary>The other mods that change the map (read in the background: zips are opened).</summary>
        async Task FindOthers()
        {
            var i = inst;
            List<OtherMod> found;
            try { found = await Task.Run(() => OtherMods.Find(i)); }
            catch (Exception e) { Log.Write("other mods: " + e.Message); return; }
            if (i != inst) return;
            others = found;
            if (found.Count > 0) Log.Write("other mods that change the map: " + string.Join(", ", found.Select(m => m.Name + (m.Active ? " (on)" : " (off)"))));
            Render();
            RenderSettings();
        }

        /// <summary>The spawn points of the installed zip (read in the background, once per installed version).</summary>
        async Task LoadSpawns()
        {
            string key = s.InstalledTag + "|" + string.Join(",", inst.InstalledNames) + "|" + T.Lang;
            if (key == spawnsFor) return;
            spawnsFor = key;
            var i = inst;
            var list = inst.HasInstalled() ? await Task.Run(() => Spawns.Read(i)) : new List<SpawnPoint>();
            if (key != spawnsFor) return;
            spawns = list;
            settingUp = true;
            SpawnBox.Items.Clear();
            SpawnBox.Items.Add(new ComboBoxItem { Content = T.Get("spawn.last"), Tag = null });
            foreach (var p in list) SpawnBox.Items.Add(new ComboBoxItem { Content = p.Label, Tag = p.Id });
            int at = list.FindIndex(p => p.Id == s.Spawn);
            SpawnBox.SelectedIndex = at >= 0 ? at + 1 : 0;
            settingUp = false;
            Render();
        }

        void Spawn_Changed(object sender, SelectionChangedEventArgs e)
        {
            if (settingUp || !(SpawnBox.SelectedItem is ComboBoxItem it)) return;
            s.Spawn = it.Tag as string;
            s.Save();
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
            if (TicinoShown) _ = LoadTicino();
            await TryAdopt();
            if (afterStart && s.AutoUpdate && download == null && !App.ShotMode)
            {
                var r = Selected;
                if (r != null && inst.HasInstalled() && !inst.Matches(r) && s.InstalledChannel == s.Channel && s.HoldTag == null && !BeamNG.Running())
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
            TicinoNightlyBox.Visibility = s.TicinoHidden ? Visibility.Collapsed : Visibility.Visible;
            TicinoNightlyBox.IsEnabled = !ticinoBusy;
            RemoveButton.IsEnabled = inst.LocalZips().Count > 0;

            // an update of the Malcantone goes on behind the other tabs
            StableTab.Content = download != null && StableTab.IsChecked != true ? "Malcantone ↓" : "Malcantone";
            ShowHero(TicinoShown);
            NewsArea.Visibility = Visibility.Visible;
            if (TicinoShown) { RenderTicino(); return; }
            if (CronoShown) { RenderCrono(); return; }
            ShowMapCard();

            bool installed = inst.HasInstalled();
            var r = Selected;
            PlayOldButton.Visibility = Visibility.Collapsed;
            PrimaryButton.IsEnabled = true;

            bool idle = download == null && adopting == null;
            bool hasPrev = inst.HasPrevious();
            RollbackLink.Visibility = idle && hasPrev ? Visibility.Visible : Visibility.Collapsed;
            if (hasPrev) RollbackText.Text = T.F("prev.link", s.PreviousName ?? s.PreviousTag);
            int on = others.Count(m => m.Active);
            OthersLink.Visibility = idle && on > 0 && installed ? Visibility.Visible : Visibility.Collapsed;
            OthersText.Text = T.F("others.warn", on);
            SubRow.Visibility = RollbackLink.Visibility == Visibility.Visible || OthersLink.Visibility == Visibility.Visible
                ? Visibility.Visible : Visibility.Collapsed;
            if (installed) _ = LoadSpawns();
            FastPanel.Visibility = CheckRows.Visibility = Visibility.Collapsed;
            SpawnPanel.Visibility = Visibility.Collapsed;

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
                ShowGallery(null);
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
            long cost = installed && !inst.Matches(r) ? UpdateCost(r) : -1;
            string files = r.MapZips.Count > 1 && cost < 0 ? " (" + T.F("zips", r.MapZips.Count) + ")" : "";
            DetailText.Text = T.F("released", T.Date(r.Date)) + "  ·  " + (cost >= 0 && cost < left
                ? T.F("download.patch", T.Size(cost), T.Size(r.MapSize)) : left < r.MapSize && !inst.Matches(r)
                ? T.F("download.left", T.Size(left), T.Size(r.MapSize)) : T.F("download.size", T.Size(r.MapSize))) + files;
            News.Document = Markdown.Render(r.Body.Trim().Length > 0 ? r.Body : T.Get("news.empty"), B("Ink"), B("Muted"), B("Blue"),
                (FontFamily)FindResource("Heading"));
            ShowGallery(r);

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
                ShowFast();
                ShowChecks();
                SpawnPanel.Visibility = game != null && s.OpenMap && spawns.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
                MapLink.Visibility = spawns.Any(p => p.X != null) ? Visibility.Visible : Visibility.Collapsed;
            }
            else if (installed)
            {
                bool sameChannel = s.InstalledChannel == s.Channel;
                bool held = s.HoldTag != null && s.HoldTag == s.InstalledTag;
                if (held) SetState(T.F("state.held", s.InstalledName), "Grey");
                else SetState(sameChannel ? T.Get("state.update") : T.F("state.other", s.InstalledName), sameChannel ? "Orange" : "Grey");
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

        /// <summary>The photo and the names on the left are those of the map shown.</summary>
        void ShowHero(bool ticino)
        {
            HeroTicino.Visibility = ticino ? Visibility.Visible : Visibility.Collapsed;
            HeroMalcantone.Visibility = ticino ? Visibility.Collapsed : Visibility.Visible;
            HeroTitle.Text = ticino ? "Ticino" : "Malcantone";
            HeroPlaces.Text = ticino ? "Lugano · Bellinzona · Locarno · Mendrisio" : "Magliaso · Pura · Caslano · Agno · Ponte Tresa";
        }

        readonly Dictionary<string, long> updateCosts = new Dictionary<string, long>();

        /// <summary>Bytes the update to r downloads when only what changed is taken, -1 while it is not known (looked up
        /// once in the background: the release's small update files) or when it has to be downloaded whole.</summary>
        long UpdateCost(Release r)
        {
            string key = s.InstalledTag + "|" + string.Join("|", s.InstalledFiles.Select(f => f.Sha256)) + ">" + string.Join("|", r.MapZips.Select(a => a.Sha256));
            if (updateCosts.TryGetValue(key, out long known)) return known;
            if (download != null || !r.MapZips.Any(a => Updates.Any(r, a))) return -1;
            updateCosts[key] = -1;
            LookUp();
            return -1;

            async void LookUp()
            {
                try
                {
                    long c = await inst.UpdateCost(r, CancellationToken.None);
                    Log.Write($"update to {r.Tag}: {c} bytes to download of {r.MapSize}");
                    updateCosts[key] = c;
                    if (c >= 0) Render();
                }
                catch (Exception e) { Log.Write("update size: " + e.Message); }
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
            if (!GameThere()) return;
            var r = Selected;
            if (r == null)
            {
                if (inst.HasInstalled()) { if (ReadyToPlay()) Play(); return; }
                await Refresh();
                return;
            }
            if (inst.Matches(r)) { if (ReadyToPlay()) Play(); return; }
            await Install(r);
        }

        void PlayOld_Click(object sender, RoutedEventArgs e) { if (GameThere() && ReadyToPlay()) Play(); }

        // ------------------------------------------------------------------------------------------------ no game

        /// <summary>BeamNG.drive is on this PC (looked for again: it may have been installed while the launcher was
        /// open). If not, the pop-up says the map needs the game, bought on Steam, and nothing is downloaded: people
        /// without the game pressed Install and then asked on Instagram why nothing worked (michi, 2026-12-21).</summary>
        bool GameThere()
        {
            if (game != null) return true;
            Locate();
            Render();
            if (game != null) return true;
            Log.Write("button pressed, BeamNG.drive not found: no-game pop-up");
            Stats.Send(s, "no_game");
            ShowNoGame(true);
            return false;
        }

        public void ShowNoGame(bool show)
        {
            NoGameMessage.Visibility = Visibility.Collapsed;
            NoGamePanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
        }

        void NoGameClose_Click(object sender, RoutedEventArgs e) => ShowNoGame(false);

        void NoGameSteam_Click(object sender, RoutedEventArgs e)
        {
            Log.Write("no-game pop-up: Steam page opened");
            OpenUrl(BeamNG.StoreUrl);
        }

        void NoGameBrowse_Click(object sender, RoutedEventArgs e)
        {
            string p = PickFolder(T.Get("settings.pick.game"), null);
            if (p == null) return;
            if (BeamNG.GameExe(p) == null && BeamNG.GameExe(Path.GetDirectoryName(p)) != null) p = Path.GetDirectoryName(p);
            if (BeamNG.GameExe(p) == null)
            {
                NoGameMessage.Text = T.Get("settings.bad.game");
                NoGameMessage.Visibility = Visibility.Visible;
                return;
            }
            s.GameFolder = p;
            s.Save();
            Locate();
            ShowNoGame(false);
            Render();
            Say(T.Get("nogame.found"));
        }

        async void Play()
        {
            try
            {
                if (BeamNG.Running()) { Message(T.Get("game.starting")); return; }
                if (!await SafetyRead()) return;
                BeamMP.ClearJoinRequest(user);     // a «Gioca online» whose game never started must not join now
                inst.FixDb();
                TicinoMods.Off(user);
                if (s.OpenMap && s.Spawn != null && spawns.Any(p => p.Id == s.Spawn)) Spawns.Apply(user, s.Spawn);
                Perf.Started(s, user, s.OpenMap ? BeamNG.Level : null);
                int off = FastOff();
                var p = StartFast(off, () => BeamNG.Start(s, game));
                s.GameStartedAt = DateTime.UtcNow;
                s.Save();
                Watch(p);
                Stats.Send(s, "game_start", new Dictionary<string, object> { ["fast"] = off > 0 ? 1 : 0 });
                Message(T.Get("game.starting") + FastNote(off));
            }
            catch (Exception x)
            {
                Log.Write("start: " + x.Message);
                Message(T.F("game.start.failed", x.Message), true);
            }
        }

        public async Task Install(Release r, bool hold = false)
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
                var ch = r.Tag == GitHub.NightlyTag ? Channel.Nightly : Channel.Stable;
                await inst.Install(r, ch, p => Dispatcher.BeginInvoke(new Action(() => ShowProgress(p))), download.Token);
                s.HoldTag = hold ? r.Tag : null;
                s.Save();
                Stats.Send(s, "map_install", new Dictionary<string, object> { ["minutes"] = Math.Round((DateTime.UtcNow - started).TotalMinutes, 1) });
                Message(T.Get("dl.done") + (inst.DisabledOthers.Count > 0 ? " " + T.F("others.done", string.Join(", ", inst.DisabledOthers)) : ""));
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
            else if (p.Phase == "patch")
            {
                ProgressText.Text = T.F("dl.patch", T.Size(p.Fetched), T.Size(p.ToFetch));
                ProgressSpeed.Text = Speed.Time(p.BytesPerSecond, p.Total - p.Done);
            }
            else
            {
                ProgressText.Text = T.F("dl.progress", T.Size(p.Done), T.Size(p.Total));
                ProgressSpeed.Text = Speed.Text(p.BytesPerSecond, p.BytesPerSecond, p.Total - p.Done);
            }
            ProgressFile.Text = p.Files > 0 ? T.F("dl.file", p.File, p.Files, p.FileName) : "";
        }

        void Cancel_Click(object sender, RoutedEventArgs e)
        {
            if (download == null) return;
            Log.Write("download cancelled by the player");
            download.Cancel();
        }

        /// <summary>A map tab clicked by the player: the launcher opens on it the next time.</summary>
        void MapTab_Click(object sender, RoutedEventArgs e) => RememberTab(sender == TicinoTab ? "ticino" : "malcantone");

        void RememberTab(string map)
        {
            if (s.MapTab == map) return;
            s.MapTab = map;
            s.Save();
        }

        /// <summary>The button beside the Ticino's «Install»: the installed Malcantone starts with one click.</summary>
        async void PlayMalcantone_Click(object sender, RoutedEventArgs e)
        {
            if (!GameThere()) return;
            await LoadSpawns();                 // «Play» puts the car at the chosen place only when it knows the places
            RememberTab("malcantone");
            StableTab.IsChecked = true;
            if (ReadyToPlay()) Play();
        }

        /// <summary>A message on the card of the map shown.</summary>
        void Say(string text, bool error = false)
        {
            if (TicinoShown) TicinoMsg(text, error); else Message(text, error);
        }

        async void Channel_Checked(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            if (TicinoShown) { Message(null); Render(); _ = LoadTicino(); return; }
            if (CronoShown) { Message(null); Render(); _ = LoadCrono(); return; }
            string ch = s.Channel;      // the map tab shows the channel chosen in Settings
            if (ch == s.Channel) { Render(); return; }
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
            if (show) { ReportPanel.Visibility = Visibility.Collapsed; BoardPanel.Visibility = Visibility.Collapsed; OnlinePanel.Visibility = Visibility.Collapsed; }
            SettingsMessage.Text = "";
            VerifyText.Text = "";
            RenderGfx();
            RenderSettings();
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
            _ = DiaryTick();     // the Discord status in the new language
        }

        void Options_Changed(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            s.OpenMap = OpenMapBox.IsChecked == true;
            s.AutoUpdate = AutoUpdateBox.IsChecked == true;
            if (s.Stats != (StatsBox.IsChecked == true)) Log.Write("statistics " + (StatsBox.IsChecked == true ? "on" : "off"));
            s.Stats = StatsBox.IsChecked == true;
            s.Save();
            Render();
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

        // ------------------------------------------------------------------------------------------------ versions

        /// <summary>The parts of the settings that follow the state: previous version, other versions, other mods.</summary>
        void RenderSettings()
        {
            bool hasPrev = inst.HasPrevious();
            KeepPrevBox.Content = hasPrev ? T.F("ver.keep.size", T.Size(inst.PreviousSize)) : T.Get("ver.keep");
            PrevText.Text = hasPrev ? T.F("ver.prev", s.PreviousName ?? s.PreviousTag) : T.Get("ver.prev.none");
            PrevButton.Visibility = hasPrev ? Visibility.Visible : Visibility.Collapsed;
            VerifyButton.IsEnabled = inst.HasInstalled() && download == null;

            var list = (releases ?? new List<Release>()).Where(r => !r.Draft && r.MapZips.Count > 0
                    && (!r.Prerelease || r.Tag == GitHub.NightlyTag))     // no test pre-releases (optimization-test)
                .OrderByDescending(r => r.Date).ToList();
            string was = (VersionBox.SelectedItem as ComboBoxItem)?.Tag as string;
            VersionBox.Items.Clear();
            foreach (var r in list)
            {
                string label = r.ShortName + "  ·  " + T.Date(r.Date) + "  ·  " + T.Size(r.MapSize);
                if (inst.Matches(r)) label = T.F("ver.installed", label);
                VersionBox.Items.Add(new ComboBoxItem { Content = label, Tag = r.Tag });
            }
            int at = list.FindIndex(r => r.Tag == was);
            VersionBox.SelectedIndex = at >= 0 ? at : (list.Count > 1 ? 1 : list.Count - 1);
            VersionBox.IsEnabled = VersionInstall.IsEnabled = list.Count > 0 && download == null;

            OthersList.Text = others.Count == 0 ? T.Get("others.none")
                : string.Join("\n", others.Select(m => "•  " + m.Name + "  (" + T.Get(m.Active ? "others.on" : "others.off") + ")"));
            OthersButton.IsEnabled = others.Any(m => m.Active);
        }

        void KeepPrev_Changed(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            bool keep = KeepPrevBox.IsChecked == true;
            if (!keep && inst.HasPrevious())
            {
                if (MessageBox.Show(this, T.F("ver.drop.ask", s.PreviousName ?? s.PreviousTag, T.Size(inst.PreviousSize)), "MagliasinaNG",
                        MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes)
                {
                    settingUp = true;
                    KeepPrevBox.IsChecked = true;
                    settingUp = false;
                    return;
                }
                inst.DropPrevious();
            }
            s.KeepPrevious = keep;
            s.Save();
            Log.Write("keep the previous version: " + (keep ? "on" : "off"));
            RenderSettings();
            Render();
        }

        void Rollback_Click(object sender, RoutedEventArgs e)
        {
            if (!inst.HasPrevious()) return;
            if (MessageBox.Show(this, T.F("prev.ask", s.PreviousName ?? s.PreviousTag, s.InstalledName ?? s.InstalledTag), "MagliasinaNG",
                    MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes) return;
            try
            {
                inst.Rollback();
                Stats.Send(s, "map_rollback");
                spawnsFor = null;
                Message(T.F("prev.done", s.InstalledName ?? s.InstalledTag));
                SettingsMessage.Text = T.F("prev.done", s.InstalledName ?? s.InstalledTag);
            }
            catch (Exception x)
            {
                Log.Write("rollback: " + x);
                string m = x is UserError ? x.Message : T.F("prev.failed", x.Message);
                Message(m, true);
                SettingsMessage.Text = m;
            }
            Locate();
            Render();
            RenderSettings();
        }

        async void VersionInstall_Click(object sender, RoutedEventArgs e)
        {
            string tag = (VersionBox.SelectedItem as ComboBoxItem)?.Tag as string;
            var r = releases?.FirstOrDefault(x => x.Tag == tag);
            if (r == null) return;
            if (inst.Matches(r)) { SettingsMessage.Text = T.Get("ver.same"); return; }
            // the newest of its channel is no choice to hold on to: it is what the launcher would install anyway
            bool hold = GitHub.Pick(releases, r.Tag == GitHub.NightlyTag ? "nightly" : "stable") != r;
            Log.Write($"version picked by hand: {r.Tag}{(hold ? " (held)" : "")}");
            ShowSettings(false);
            StableTab.IsChecked = true;      // its card has the progress
            await Install(r, hold);
        }

        async void Verify_Click(object sender, RoutedEventArgs e)
        {
            if (!inst.HasInstalled()) { VerifyText.Text = T.Get("verify.none"); return; }
            VerifyButton.IsEnabled = false;
            VerifyText.Foreground = B("Muted");
            VerifyText.Text = T.F("verify.running", 0);
            try
            {
                string bad = await inst.VerifyInstalled(f => Dispatcher.BeginInvoke(new Action(() => VerifyText.Text = T.F("verify.running", (int)(f * 100)))),
                    CancellationToken.None);
                await Dispatcher.InvokeAsync(() => { }, System.Windows.Threading.DispatcherPriority.Background);
                if (bad == null) { VerifyText.Foreground = B("Green"); VerifyText.Text = T.Get("verify.ok"); }
                else
                {
                    inst.ForgetInstalled();
                    VerifyText.Foreground = B("Red");
                    VerifyText.Text = T.F("verify.bad", bad);
                }
            }
            catch (Exception x) { VerifyText.Foreground = B("Red"); VerifyText.Text = x.Message; }
            VerifyButton.IsEnabled = true;
            Render();
        }

        void OthersOff_Click(object sender, RoutedEventArgs e)
        {
            if (BeamNG.Running()) { Message(T.Get("game.running"), true); SettingsMessage.Text = T.Get("game.running"); return; }
            var done = OtherMods.DisableAll(inst);
            string m = done.Count > 0 ? T.F("others.done", string.Join(", ", done)) : T.Get("others.none");
            Message(m);
            SettingsMessage.Text = m;
            _ = FindOthers();
        }

        // ------------------------------------------------------------------------------------------------ screenshots of the notes

        void ShowGallery(Release r)
        {
            string key = r == null ? "" : r.Tag + "|" + r.Date.Ticks;
            if (key == galleryFor) return;
            galleryFor = key;
            Gallery.Children.Clear();
            pictures = r == null ? new List<KeyValuePair<string, string>>() : Markdown.Images(r.Body);
            GalleryScroll.Visibility = pictures.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
            for (int i = 0; i < pictures.Count; i++)
            {
                int at = i;
                var img = new Image { Stretch = Stretch.UniformToFill, Width = 136, Height = 77 };
                try
                {
                    var bi = new BitmapImage();
                    bi.BeginInit();
                    bi.UriSource = new Uri(pictures[i].Value);
                    bi.DecodePixelWidth = 272;
                    bi.CacheOption = BitmapCacheOption.OnLoad;
                    bi.CreateOptions = BitmapCreateOptions.IgnoreColorProfile;
                    bi.EndInit();
                    img.Source = bi;
                }
                catch (Exception e) { Log.Write("picture not loaded: " + e.Message); continue; }
                var b = new Border
                {
                    Child = img, Width = 136, Height = 77, Margin = new Thickness(0, 0, 8, 0), CornerRadius = new CornerRadius(6),
                    Background = B("Rule"), Cursor = Cursors.Hand, ToolTip = pictures[i].Key.Length > 0 ? pictures[i].Key : null,
                    ClipToBounds = true,
                };
                b.Clip = new RectangleGeometry(new Rect(0, 0, 136, 77), 6, 6);
                b.MouseLeftButtonUp += (o, e) => { viewerPhotos = null; OpenViewer(at); };
                Gallery.Children.Add(b);
            }
        }

        void Gallery_Wheel(object sender, MouseWheelEventArgs e)
        {
            GalleryScroll.ScrollToHorizontalOffset(GalleryScroll.HorizontalOffset - e.Delta);
            e.Handled = true;
        }

        void OpenViewer(int at)
        {
            var list = viewerPhotos ?? pictures;
            if (list.Count == 0) return;
            viewerAt = (at % list.Count + list.Count) % list.Count;
            var p = list[viewerAt];
            ViewerSay(null);
            PhotoActions.Visibility = viewerPhotos != null ? Visibility.Visible : Visibility.Collapsed;
            try
            {
                var bi = new BitmapImage();
                bi.BeginInit();
                bi.UriSource = new Uri(p.Value);
                bi.DecodePixelWidth = 1920;
                bi.CacheOption = BitmapCacheOption.OnLoad;
                bi.CreateOptions = BitmapCreateOptions.IgnoreColorProfile;
                bi.EndInit();
                ViewerImage.Source = bi;
            }
            catch (Exception e) { Log.Write("picture not loaded: " + e.Message); return; }
            ViewerCaption.Text = (viewerAt + 1) + " / " + list.Count + (p.Key.Length > 0 ? "   " + p.Key : "");
            Viewer.Visibility = Visibility.Visible;
        }

        void Viewer_Click(object sender, MouseButtonEventArgs e) => Viewer.Visibility = Visibility.Collapsed;
        void ViewerNext_Click(object sender, RoutedEventArgs e) => OpenViewer(viewerAt + 1);
        void ViewerPrev_Click(object sender, RoutedEventArgs e) => OpenViewer(viewerAt - 1);

        protected override void OnPreviewKeyDown(KeyEventArgs e)
        {
            if (Viewer.Visibility == Visibility.Visible)
            {
                if (e.Key == Key.Escape) { Viewer.Visibility = Visibility.Collapsed; e.Handled = true; }
                else if (e.Key == Key.Right) { OpenViewer(viewerAt + 1); e.Handled = true; }
                else if (e.Key == Key.Left) { OpenViewer(viewerAt - 1); e.Handled = true; }
            }
            base.OnPreviewKeyDown(e);
        }

        // ------------------------------------------------------------------------------------------------ report a problem, links

        public void ShowReport(bool show)
        {
            ReportPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            if (show) { SettingsPanel.Visibility = Visibility.Collapsed; BoardPanel.Visibility = Visibility.Collapsed; OnlinePanel.Visibility = Visibility.Collapsed; }
        }

        void Report_Click(object sender, RoutedEventArgs e) => ShowReport(ReportPanel.Visibility != Visibility.Visible);
        void ReportClose_Click(object sender, RoutedEventArgs e) => ShowReport(false);

        async void ReportGo_Click(object sender, RoutedEventArgs e)
        {
            ReportGo.IsEnabled = false;
            ReportResult.Foreground = B("Muted");
            ReportResult.Text = T.Get("report.working");
            string text = ReportBox.Text;
            bool shots = ReportShots.IsChecked == true;
            try
            {
                var r = await Task.Run(() => Report.Make(s, game, user, text, shots));
                lastReport = r;
                Report.Open(r);
                Stats.Send(s, "report_problem");
                ReportResult.Text = T.F("report.done", System.IO.Path.GetFileName(r.Zip));
                ReportShow.Visibility = Visibility.Visible;
            }
            catch (Exception x)
            {
                Log.Write("report: " + x);
                ReportResult.Foreground = B("Red");
                ReportResult.Text = T.F("report.failed", x.Message);
            }
            ReportGo.IsEnabled = true;
        }

        void ReportShow_Click(object sender, RoutedEventArgs e) { if (lastReport != null) Report.Open(lastReport); }

        static void OpenUrl(string url)
        {
            try { Process.Start(new ProcessStartInfo(url) { UseShellExecute = true }); }
            catch (Exception x) { Log.Write("link not opened: " + x.Message); }
        }

        void Site_Click(object sender, RoutedEventArgs e) => OpenUrl(Site);

        /// <summary>The website's News page in the launcher's language (i18n.js reads ?lang=).</summary>
        void NewsPage_Click(object sender, RoutedEventArgs e)
        {
            Stats.Send(s, "news_open");
            OpenUrl(Site.TrimEnd('/') + "/news.html?lang=" + T.Lang);
        }
        void Donate_Click(object sender, RoutedEventArgs e) => OpenUrl(PayPal);

        // ------------------------------------------------------------------------------------------------ self update

        public void ShowSelfUpdate(string text)
        {
            SelfUpdateText.Text = text;
            SelfUpdatePanel.Visibility = text == null ? Visibility.Collapsed : Visibility.Visible;
            SelfUpdateBar.IsIndeterminate = true;
            SelfUpdateLeft.Text = "";
        }

        /// <summary>The launcher's own download: the bar and the time left.</summary>
        public void ShowSelfUpdateProgress(long done, long total, Speed speed)
        {
            SelfUpdateBar.IsIndeterminate = total <= 0;
            SelfUpdateBar.Value = total > 0 ? 1000.0 * done / total : 0;
            SelfUpdateLeft.Text = T.F("dl.progress", T.Size(done), T.Size(total)) + (done < total ? "  ·  " + speed.Text(total - done) : "");
        }

        protected override void OnClosing(System.ComponentModel.CancelEventArgs e)
        {
            download?.Cancel();
            ticinoStop?.Cancel();
            base.OnClosing(e);
        }

        protected override void OnClosed(EventArgs e)
        {
            base.OnClosed(e);
            Application.Current.Shutdown();
        }

        // ------------------------------------------------------------------------------------------------ screenshots

        /// <summary>For the build's screenshots: a download in the middle, with made-up numbers.</summary>
        public void FakeDownload(bool on, bool patch = false)
        {
            if (on)
            {
                download = new CancellationTokenSource();
                Render();
                var r = Selected;
                long total = r?.MapSize ?? 2_500_000_000;
                ShowProgress(new Progress
                {
                    Phase = patch ? "patch" : "download", Total = total, Done = (long)(total * 0.42), BytesPerSecond = 38.5 * (1 << 20),
                    Fetched = 5 << 20, ToFetch = 9 << 20,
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
            StableTab.IsChecked = true;
            NightlyBox.IsChecked = ch == "nightly";
            settingUp = false;
            Render();
        }

        /// <summary>Settings: the nightly instead of the stable version (1.9: no tab of its own any more).</summary>
        async void Nightly_Changed(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            string ch = NightlyBox.IsChecked == true ? "nightly" : "stable";
            if (ch == s.Channel) return;
            Log.Write("channel from Settings: " + ch);
            SetChannel(ch);
            s.Save();
            Message(null);
            await TryAdopt();
        }

        public void SetLanguage(string l)
        {
            s.Language = l;
            ApplyTexts();
            Render();
        }

        public void ShotMessage(string text) => Message(text);

        public void ScrollSettingsEnd() => (SettingsPanel.Child as ScrollViewer)?.ScrollToEnd();

        public void ShotViewer(bool on) { viewerPhotos = null; if (on) OpenViewer(0); else Viewer.Visibility = Visibility.Collapsed; }

        /// <summary>The notice about the statistics, once, at the first start.</summary>
        public const string Instagram = "https://www.instagram.com/beamng.ticino/";

        void Author_Click(object sender, RoutedEventArgs e)
        {
            try { Process.Start(new ProcessStartInfo(Instagram) { UseShellExecute = true }); }
            catch (Exception x) { Log.Write("instagram link: " + x.Message); }
        }

        /// <summary>The community's Discord server (michi, 2026-12-28).</summary>
        public const string Community = "https://discord.gg/hsNutadgVh";

        void Discord_Click(object sender, RoutedEventArgs e)
        {
            try { Process.Start(new ProcessStartInfo(Community) { UseShellExecute = true }); }
            catch (Exception x) { Log.Write("discord link: " + x.Message); }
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
                        s.PerfExitCode = code;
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
            if (!TicinoMods.Watching()) TicinoMods.Off(user);
            FastStart.RestoreIfIdle();
            CountFast();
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
            if (SetLowest(m => Say(m, true))) { ShowCrashNotice(false); Say(T.Get("gfx.done")); }
        }

        void GfxLowest_Click(object sender, RoutedEventArgs e)
        {
            if (SetLowest(m => SettingsMessage.Text = m)) SettingsMessage.Text = T.Get("gfx.done");
            RenderGfx();
        }

        void GfxPreset_Click(object sender, RoutedEventArgs e)
        {
            string preset = (string)((Button)sender).Tag;
            try
            {
                Graphics.Apply(user, game, preset);
                Stats.Send(s, "graphics_preset", new Dictionary<string, object> { ["preset"] = preset });
                SettingsMessage.Text = T.F("gfx.preset.done", ((Button)sender).Content);
            }
            catch (Exception x)
            {
                Log.Write("graphics " + preset + ": " + x.Message);
                SettingsMessage.Text = x is InvalidOperationException ? x.Message : T.F("gfx.failed", x.Message);
            }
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
            try { Graphics.SetLowest(user, game); Stats.Send(s, "graphics_lowest"); return true; }
            catch (Exception x)
            {
                Log.Write("graphics lowest: " + x.Message);
                error(x is InvalidOperationException ? x.Message : T.F("gfx.failed", x.Message));
                return false;
            }
        }

        void RenderGfx()
        {
            GfxRestoreButton.Visibility = Graphics.HasBackup ? Visibility.Visible : Visibility.Collapsed;
            _ = LoadAdvice();
        }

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
