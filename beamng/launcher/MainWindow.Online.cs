using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Media;
using System.Windows.Threading;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>A player on the official server, as a chip with a coloured initial in the Online panel (launcher 1.7).</summary>
    public sealed class PlayerChip
    {
        public string Name { get; set; }
        public string Initial { get; set; }
        public Brush Colour { get; set; }

        static readonly string[] Colours = { "#E4572E", "#17A398", "#F2A541", "#5B8DEF", "#C04CFD", "#29BF12", "#FF6392", "#00A6ED" };

        public static PlayerChip Of(string name)
        {
            name = name ?? "?";
            int h = 0;
            foreach (char c in name) h = unchecked(h * 31 + char.ToLowerInvariant(c));   // the same colour for the same name
            var t = name.TrimStart('_', '-', '.', ' ');
            return new PlayerChip
            {
                Name = name,
                Initial = t.Length > 0 ? char.ToUpperInvariant(t[0]).ToString() : "?",
                Colour = new SolidColorBrush((Color)ColorConverter.ConvertFromString(Colours[(h & 0x7fffffff) % Colours.Length])),
            };
        }
    }

    /// <summary>The Online panel (launcher 1.6): the official BeamMP server's state (asked every 15 s while the panel is
    /// open, every 60 s for the count on the «Online» button), its map version against the installed one, the player's
    /// name, BeamMP on this PC and «Play online» in one click: BeamMP downloaded from BeamMP when missing
    /// (Core/BeamMPJoin.cs), the installed map put into the BeamMP cache so the BeamMP Launcher does not download it again
    /// (Core/BeamMP.cs), a one-shot join request for our in-game extension (Online/magliasinaOnline.lua), then the BeamMP
    /// Launcher, which starts the game.</summary>
    public partial class MainWindow
    {
        BeamMP.Info onlineInfo;
        DispatcherTimer onlineTimer, countTimer;
        string onlineExe;
        bool onlineBusy;
        int onlineAsk, countAsk;
        double? onlineInstallPart;     // BeamMP being downloaded: 0..1, -1 = size unknown, null = not

        void ApplyOnlineTexts()
        {
            OnlineText.Text = T.Get("online.button");
            OnlineTitle.Text = T.Get("online.title");
            OnlineCloseText.Text = T.Get("settings.close");
            OnlineIntro.Text = T.Get("online.intro");
            OnlineMapLabel.Text = T.Get("online.map");
            OnlineAddrLabel.Text = T.Get("online.address");
            OnlineAddress.Text = BeamMP.Address;
            OnlineCopy.Content = T.Get("online.copy");
            OnlineGetText.Text = T.Get("online.beammp.get");
            OnlinePickText.Text = T.Get("online.beammp.pick");
            OnlineAutoText.Text = T.Get("online.beammp.auto");
            OnlineNameLabel.Text = T.Get("online.name");
            OnlineGuestBox.Content = T.Get("online.guest");
            OnlineNameNote.Text = T.Get("online.name.note");
            OnlinePlay.Content = T.Get("online.play");
            OnlineNote.Text = T.Get("online.nomap");
            RenderStrip();
            if (OnlinePanel.Visibility == Visibility.Visible) RenderOnline();
        }

        /// <summary>From the «Join the server» link on Discord (Core/Link.cs): the panel only, the player presses Play.</summary>
        public void OpenOnline()
        {
            if (WindowState == WindowState.Minimized) WindowState = WindowState.Normal;
            Activate();
            ShowOnline(true);
        }

        public void ShowOnline(bool show)
        {
            OnlinePanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            if (!show)
            {
                onlineTimer?.Stop();
                return;
            }
            SettingsPanel.Visibility = Visibility.Collapsed;
            ReportPanel.Visibility = Visibility.Collapsed;
            BoardPanel.Visibility = Visibility.Collapsed;
            OnlineMsg(null);
            onlineExe = BeamMP.FindLauncher(s);
            ShowOnlineName();
            Stats.Send(s, "online_open");
            RenderOnline();
            if (onlineTimer == null)
            {
                onlineTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(15) };
                onlineTimer.Tick += async (o, e) => await AskServerSafe();
            }
            onlineTimer.Start();
            _ = AskServerSafe();
        }

        /// <summary>AskServer for the timer and fire-and-forget calls: no exception may leave an async handler.</summary>
        async Task AskServerSafe()
        {
            try { await AskServer(); }
            catch (Exception x)
            {
                Log.Write("online: asking the server failed: " + x);
                try { OnlineMsg(T.F("online.error", x.GetBaseException().Message), true); } catch { /* the window is closing */ }
            }
        }

        void Online_Click(object sender, RoutedEventArgs e) => ShowOnline(OnlinePanel.Visibility != Visibility.Visible);
        void OnlineClose_Click(object sender, RoutedEventArgs e) => ShowOnline(false);
        void OnlineStrip_Click(object sender, RoutedEventArgs e) => ShowOnline(true);

        async Task AskServer()
        {
            if (OnlinePanel.Visibility != Visibility.Visible) return;
            int n = ++onlineAsk;
            var info = await BeamMP.Query();
            if (n != onlineAsk || OnlinePanel.Visibility != Visibility.Visible) return;
            if (info.Online != (onlineInfo?.Online ?? !info.Online) || info.Error != onlineInfo?.Error)
                Log.Write(info.Online ? $"beammp server: online, {info.Players}/{info.MaxPlayers}, map {info.MapVersion ?? "?"}, {info.PingMs} ms"
                                      : "beammp server: offline (" + info.Error + ")");
            onlineInfo = info;
            ShowCount(info);
            RenderOnline();
        }

        // ------------------------------------------------------------------------- the count on the «Online» button

        /// <summary>Asks the server every 60 s while the launcher is open (not in the build's screenshots: canned there).</summary>
        void StartCountWatch()
        {
            if (App.ShotMode) { ShowCount(BeamMP.ParseJson(SampleReply)); return; }   // canned: 3 players
            countTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(60) };
            countTimer.Tick += async (o, e) => await AskCount();
            countTimer.Start();
            Dispatcher.BeginInvoke(new Action(async () => { await Task.Delay(2500); await AskCount(); }));
        }

        async Task AskCount()
        {
            try
            {
                if (OnlinePanel.Visibility == Visibility.Visible) return;   // the panel's own 15 s timer asks then
                int n = ++countAsk;
                var info = await BeamMP.Query();
                if (n == countAsk) ShowCount(info);
            }
            catch (Exception x) { Log.Write("online count: " + x.Message); }
        }

        /// <summary>The number of players on the «Online» button: hidden when the server does not answer.</summary>
        void ShowCount(BeamMP.Info i)
        {
            countInfo = i;
            NoticeOnline(i);
            RenderStrip();
            bool show = i != null && i.Online && (i.Players > 0 || i.MaxPlayers > 0);
            OnlineCount.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            if (!show) { OnlineButton.ToolTip = null; return; }
            OnlineCountText.Text = i.Players.ToString();
            OnlineCountText.Foreground = i.Players > 0 ? B("LiveDark") : B("Grey");
            OnlineButton.ToolTip = T.F("online.count.tip", i.Players);
        }

        BeamMP.Info countInfo;

        /// <summary>The card of the official server on the photo of the main screen (launcher 1.7): live state, players,
        /// a way in. It opens the Online panel, where «Gioca online» checks the name, BeamMP and the map first.</summary>
        void RenderStrip()
        {
            var i = countInfo;
            OnlineStripGoText.Text = T.Get("online.strip.go");
            bool on = i != null && i.Online;
            OnlineStripDot.Fill = i == null ? Hex("#CFD8E3") : on ? Hex("#4ADE80") : Hex("#FF9B8F");
            OnlineStripKicker.Foreground = OnlineStripDot.Fill;
            OnlineStripKicker.Text = (i == null ? T.Get("online.strip.asking") : on ? T.Get("online.strip.live") : T.Get("online.strip.off")).ToUpper(T.Culture) + " · MALCANTONE";      // the server has no Ticino
            if (on && i.Players > 0)
            {
                OnlineStripTitle.Text = T.F(i.Players == 1 ? "online.strip.players1" : "online.strip.players", i.Players);
                OnlineStripText.Text = string.Join(" · ", i.PlayerNames.Take(4)) + (i.PlayerNames.Count > 4 ? " …" : "");
            }
            else
            {
                OnlineStripTitle.Text = T.Get("online.strip.title");
                OnlineStripText.Text = on ? T.Get("online.strip.empty") : T.Get("online.strip.sub");
            }
        }

        // ------------------------------------------------------------------------- the player's name

        void ShowOnlineName()
        {
            OnlineNameBox.Text = s.OnlineName ?? s.BoardNickname ?? "";
            settingUp = true;
            OnlineGuestBox.IsChecked = s.OnlineGuest;
            settingUp = false;
            OnlineNameState.Text = "";
        }

        /// <summary>Checks and saves the name; false (and the problem next to the box) when it is not good. Empty is fine.</summary>
        bool SaveOnlineName(bool quiet = false)
        {
            string n = OnlineNameBox.Text ?? "";
            if (n.Trim().Length == 0)
            {
                if (s.OnlineName != null) { s.OnlineName = null; s.Save(); }
                OnlineNameState.Text = "";
                return true;
            }
            string bad = BeamMP.NameProblem(n);
            if (bad != null)
            {
                OnlineNameState.Text = T.Get(bad);
                OnlineNameState.Foreground = B("Red");
                return false;
            }
            if (s.OnlineName != n)
            {
                s.OnlineName = n;
                s.Save();
                if (!quiet) { OnlineNameState.Text = T.Get("online.name.saved"); OnlineNameState.Foreground = B("Green"); }
            }
            return true;
        }

        void OnlineName_LostFocus(object sender, RoutedEventArgs e) => SaveOnlineName();

        void OnlineGuest_Changed(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            s.OnlineGuest = OnlineGuestBox.IsChecked == true;
            s.Save();
        }

        /// <summary>The release whose map zips are the ones the server uses (by name), when GitHub was read.</summary>
        Release ServerRelease(BeamMP.Info info)
        {
            var want = info?.MapMods;
            if (want == null || want.Count == 0 || releases == null) return null;
            return releases.FirstOrDefault(r => !r.Draft && r.MapZips.Count == want.Count
                && r.MapZips.All(a => want.Any(m => string.Equals(m, Path.GetFileNameWithoutExtension(a.Name), StringComparison.OrdinalIgnoreCase))));
        }

        /// <summary>Every Magliaso zip the server uses is installed here (same names, still in mods).</summary>
        bool SameMapAsServer(BeamMP.Info info)
        {
            var want = info?.MapMods;
            if (want == null || want.Count == 0 || inst == null || !inst.HasInstalled()) return false;
            return want.All(m => s.InstalledFiles.Any(f => string.Equals(m, Path.GetFileNameWithoutExtension(f.Name), StringComparison.OrdinalIgnoreCase)));
        }

        void RenderOnline()
        {
            var i = onlineInfo;
            // the server
            OnlineName.Text = !string.IsNullOrEmpty(i?.Name) ? i.Name : BeamMP.Host;
            OnlineTags.Text = i?.Online == true && !string.IsNullOrEmpty(i.Tags) ? i.Tags.Replace(",", " · ") + (string.IsNullOrEmpty(i.Version) ? "" : "   ·   BeamMP-Server " + i.Version) : "";
            // light colours: the card is dark blue (launcher 1.7)
            var light = i == null ? Hex("#CFD8E3") : i.Online ? Hex("#4ADE80") : Hex("#FF9B8F");
            OnlineState.Text = i == null ? T.Get("online.checking") : i.Online ? T.F("online.on", i.PingMs) : T.Get("online.off");
            OnlineDot.Fill = light;
            OnlineState.Foreground = light;
            OnlineChips.ItemsSource = null;
            if (i == null || !i.Online)
            {
                OnlinePlayersNum.Text = "";
                OnlinePlayers.Text = i == null ? "" : T.Get("online.off.text");
                OnlineNames.Text = "";
            }
            else
            {
                OnlinePlayersNum.Text = i.Players.ToString();
                OnlinePlayers.Text = T.F(i.Players == 1 ? "online.players.one" : "online.players", i.MaxPlayers);
                OnlineChips.ItemsSource = i.PlayerNames.Select(PlayerChip.Of).ToList();
                OnlineNames.Text = i.PlayerNames.Count > 0 ? "" : T.Get("online.players.none");
            }
            OnlineNames.Visibility = OnlineNames.Text.Length > 0 ? Visibility.Visible : Visibility.Collapsed;

            // the map: the server's version against the installed one
            bool installed = inst != null && inst.HasInstalled();
            string mine = installed ? (s.InstalledName ?? s.InstalledTag) : T.Get("online.map.none");
            OnlineMapMine.Text = T.F("online.map.yours", mine);
            OnlineMapInstall.Visibility = Visibility.Collapsed;
            if (i == null || !i.Online) { OnlineMapServer.Text = "–"; OnlineMapText.Text = ""; }
            else if (i.MapVersion == null) { OnlineMapServer.Text = "?"; OnlineMapText.Text = T.Get("online.map.unknown"); OnlineMapText.Foreground = B("Muted"); }
            else
            {
                OnlineMapServer.Text = i.MapVersion;
                if (SameMapAsServer(i))
                {
                    OnlineMapText.Text = T.Get("online.map.same");
                    OnlineMapText.Foreground = B("Green");
                }
                else
                {
                    var r = ServerRelease(i);
                    // the server's map zips when GitHub has its release, else every mod of the server
                    string size = T.Size(r?.MapSize ?? i.ModsTotalSize);
                    OnlineMapText.Text = !installed ? T.F("online.map.notyet", i.MapVersion, size)
                        : r != null ? T.F("online.map.diff", i.MapVersion, mine, size)
                        : T.F("online.map.diff2", i.MapVersion, mine, size);
                    OnlineMapText.Foreground = B("Orange");
                    // the server's version is the stable one: installing it here makes the online map the player's own
                    if (r != null && releases != null && r == GitHub.Pick(releases, "stable") && download == null)
                    {
                        OnlineMapInstall.Content = T.F("online.map.install", r.ShortName ?? r.Tag);
                        OnlineMapInstall.Tag = r;
                        OnlineMapInstall.Visibility = Visibility.Visible;
                    }
                }
            }

            // BeamMP on this PC
            bool mp = onlineExe != null;
            OnlineMpMark.Text = mp ? "\uE73E" : onlineInstallPart != null ? "\uE896" : "\uE7BA";
            OnlineMpMark.Foreground = mp ? B("Green") : onlineInstallPart != null ? B("Blue") : B("Orange");
            OnlineMpText.Text = mp ? T.Get("online.beammp.found") + "   " + onlineExe : T.Get("online.beammp.missing");
            OnlineMpText.Foreground = mp ? B("Muted") : B("Ink");
            OnlineMpLinks.Visibility = mp || onlineInstallPart != null ? Visibility.Collapsed : Visibility.Visible;
            OnlineBar.Visibility = onlineInstallPart != null ? Visibility.Visible : Visibility.Collapsed;
            OnlineBar.IsIndeterminate = onlineInstallPart < 0;
            if (onlineInstallPart >= 0) OnlineBar.Value = onlineInstallPart.Value * 1000;
            OnlineAuto.IsEnabled = !onlineBusy;
            OnlinePlay.IsEnabled = !onlineBusy;
            OnlineHow.Text = T.F("online.how", !string.IsNullOrEmpty(i?.Name) ? i.Name : "Wintry BeamMP Server", BeamMP.Address);
        }

        void OnlineMsg(string text, bool error = false)
        {
            OnlineMessage.Text = text ?? "";
            OnlineMessage.Foreground = error ? B("Red") : B("Ink");
            OnlineMessage.Visibility = string.IsNullOrEmpty(text) ? Visibility.Collapsed : Visibility.Visible;
        }

        void OnlineCopy_Click(object sender, RoutedEventArgs e)
        {
            try { Clipboard.SetText(BeamMP.Address); OnlineMsg(T.Get("online.copied")); }
            catch (Exception x) { Log.Write("clipboard: " + x.Message); }
        }

        void OnlineGet_Click(object sender, RoutedEventArgs e) => OpenUrl(BeamMP.Download);

        void OnlinePick_Click(object sender, RoutedEventArgs e)
        {
            var d = new Microsoft.Win32.OpenFileDialog { Filter = "BeamMP-Launcher.exe|BeamMP-Launcher.exe;*.exe", CheckFileExists = true };
            if (d.ShowDialog(this) != true) return;
            if (!Path.GetFileName(d.FileName).StartsWith("BeamMP", StringComparison.OrdinalIgnoreCase)) { OnlineMsg(T.Get("online.beammp.bad"), true); return; }
            s.BeamMPExe = d.FileName;
            s.Save();
            onlineExe = BeamMP.FindLauncher(s);
            OnlineMsg(null);
            RenderOnline();
        }

        async void OnlineInstall_Click(object sender, RoutedEventArgs e)
        {
            try
            {
                if (!(OnlineMapInstall.Tag is Release r) || !GameThere()) return;
                Log.Write("online: installing the server's version " + r.Tag);
                ShowOnline(false);
                if (s.Channel != "stable") SetChannel("stable");
                StableTab.IsChecked = true;      // its card has the progress
                await Install(r);
            }
            catch (Exception x)
            {
                Log.Write("online: installing the server's version failed: " + x);
                try { MessageBox.Show(this, T.F("online.error", x.GetBaseException().Message), "MagliasinaNG", MessageBoxButton.OK, MessageBoxImage.Warning); }
                catch { /* the window is closing */ }
            }
        }

        /// <summary>Downloads BeamMP from BeamMP (Core/BeamMPJoin.cs) with the progress in the panel. Null when it failed
        /// (the message is in the panel).</summary>
        async Task<string> InstallBeamMP()
        {
            onlineInstallPart = -1;
            OnlineMsg(T.F("online.beammp.installing", ""));
            RenderOnline();
            try
            {
                var sw = System.Diagnostics.Stopwatch.StartNew();
                var speed = new Speed();
                string exe = await Task.Run(() => BeamMP.InstallLauncher(BeamMP.InstallDir, (done, total) =>
                {
                    speed.Track(done);
                    if (sw.ElapsedMilliseconds < 150 && done != total) return;
                    sw.Restart();
                    string left = total > 0 ? "  ·  " + speed.Text(total - done) : "";
                    Dispatcher.BeginInvoke(new Action(() =>
                    {
                        if (onlineInstallPart == null) return;
                        onlineInstallPart = total > 0 ? Math.Min(1, done / (double)total) : -1;
                        OnlineMsg(done == total ? T.Get("online.beammp.checking")
                            : T.F("online.beammp.installing", total > 0 ? T.Size(done) + " / " + T.Size(total) + left : T.Size(done)));
                        RenderOnline();
                    }));
                }, CancellationToken.None));
                Stats.Send(s, "beammp_install");
                OnlineMsg(T.Get("online.beammp.installed"));
                return exe;
            }
            catch (Exception x)
            {
                Log.Write("beammp install failed: " + x);
                OnlineMsg(T.F("online.beammp.failed", x.GetBaseException().Message), true);
                return null;
            }
            finally
            {
                onlineInstallPart = null;
                onlineExe = BeamMP.FindLauncher(s);
                RenderOnline();
            }
        }

        async void OnlineAuto_Click(object sender, RoutedEventArgs e)
        {
            if (onlineBusy) return;
            onlineBusy = true;
            try { await InstallBeamMP(); }
            catch (Exception x) { Log.Write("online: install: " + x); }
            finally { onlineBusy = false; RenderOnline(); }
        }

        /// <summary>«Play online» in one click: BeamMP when missing, the map into the BeamMP cache, the join request for our
        /// in-game extension, then the BeamMP Launcher (it starts the game; the extension joins the server).</summary>
        async void OnlinePlay_Click(object sender, RoutedEventArgs e)
        {
            if (onlineBusy) return;
            try
            {
                OnlineMsg(null);
                if (!SaveOnlineName()) { OnlineNameBox.Focus(); return; }
                if (!GameThere()) return;
                if (BeamMP.Running()) { OnlineMsg(T.Get("online.running")); return; }
                if (BeamNG.Running()) { OnlineMsg(T.Get("online.game.running"), true); return; }
                if (!await SafetyRead()) return;
                onlineExe = BeamMP.FindLauncher(s);
                Stats.Send(s, "online_play", new Dictionary<string, object> { ["same_map"] = SameMapAsServer(onlineInfo) ? 1 : 0, ["beammp"] = onlineExe != null ? 1 : 0 });
            }
            catch (Exception x)
            {
                Log.Write("online: play: " + x);
                OnlineMsg(T.F("online.error", x.GetBaseException().Message), true);
                return;
            }
            onlineBusy = true;
            RenderOnline();
            try
            {
                if (!await Checks.BeamMPAnswers()
                    && MessageBox.Show(this, T.Get("check.beammp"), T.Get("online.title"), MessageBoxButton.YesNo, MessageBoxImage.Warning) != MessageBoxResult.Yes) return;
                if (onlineExe == null && (onlineExe = await InstallBeamMP()) == null) return;
                // the installed map into the BeamMP cache, when it is the server's: no 2.5 GB download from the server
                string before = null;
                bool failed = false;
                if (onlineInfo?.Online == true && SameMapAsServer(onlineInfo))
                {
                    string cache = BeamMP.CacheDir(onlineExe);
                    var mods = onlineInfo.MapMods;
                    string m = inst.Mods;
                    // a copy of the list: the worker thread never reads or writes the settings themselves
                    var files = s.InstalledFiles.Select(i => new InstalledFile { Name = i.Name, Size = i.Size, Sha256 = i.Sha256 }).ToList();
                    try
                    {
                        var res = await Task.Run(() => BeamMP.PrepareCache(files, m, cache, mods,
                            (name, what, part) => Dispatcher.BeginInvoke(new Action(() =>
                                OnlineMsg(T.F(what == "copy" ? "online.preparing" : "online.checking.zip", name, (int)Math.Round(part * 100))))),
                            CancellationToken.None));
                        // back on the UI thread: store the hashes of zips installed without one (no race with other saves)
                        bool save = false;
                        foreach (var h in res.Hashed)
                        {
                            var f = s.InstalledFiles.FirstOrDefault(x => string.Equals(x.Name, h.Key, StringComparison.OrdinalIgnoreCase) && string.IsNullOrEmpty(x.Sha256));
                            if (f != null) { f.Sha256 = h.Value; save = true; }
                        }
                        if (save) s.Save();
                        before = res.Damaged.Count > 0 ? T.F("online.damaged", string.Join(", ", res.Damaged))
                               : res.Any ? T.Get("online.prepared") : null;
                        failed = res.Damaged.Count > 0;
                    }
                    catch (Exception x)
                    {
                        Log.Write("beammp cache: " + x);
                        before = T.F("online.prepare.failed", x.GetBaseException().Message);
                        failed = true;
                    }
                }
                // the one-shot join request and our in-game extension (a failure here leaves the join to the player)
                TicinoMods.Off(user);
                FastStart.RestoreIfIdle();     // BeamMP turns the other mods off and on by itself
                try { BeamMP.PrepareJoin(user, onlineInfo?.Name, s.OnlineName, s.OnlineGuest, T.Lang); }
                catch (Exception x) { Log.Write("online: join request: " + x); }
                BeamMP.Start(onlineExe);
                Log.Write("beammp launcher started: " + onlineExe);
                OnlineMsg((before == null ? "" : before + " ") + T.Get("online.started"), failed);
            }
            catch (Exception x)
            {
                Log.Write("beammp launcher: " + x);
                OnlineMsg(T.F("online.start.failed", x.GetBaseException().Message), true);
            }
            finally
            {
                onlineBusy = false;
                RenderOnline();
            }
        }

        /// <summary>For the build's screenshots: the panel with a made-up answer of the server (not the live one);
        /// installing: BeamMP being downloaded (62 %).</summary>
        public void ShotOnline(bool on, bool same = false, bool installing = false)
        {
            if (!on) { ShowOnline(false); onlineInfo = null; onlineInstallPart = null; return; }
            OnlinePanel.Visibility = Visibility.Visible;
            SettingsPanel.Visibility = Visibility.Collapsed;
            BoardPanel.Visibility = Visibility.Collapsed;
            ReportPanel.Visibility = Visibility.Collapsed;
            onlineAsk++;
            onlineInfo = BeamMP.ParseJson(SampleReply);
            onlineInfo.PingMs = 23;
            if (same && s.InstalledFiles.Count > 0)   // the server on the installed version
                onlineInfo.Mods = onlineInfo.Mods.Where(m => !m.StartsWith("magliaso_pura", StringComparison.OrdinalIgnoreCase))
                    .Concat(s.InstalledFiles.Select(f => Path.GetFileNameWithoutExtension(f.Name))).ToList();
            onlineExe = BeamMP.FindLauncher(s);
            ShowOnlineName();
            ShowCount(onlineInfo);
            OnlineMsg(null);
            if (installing)
            {
                onlineExe = null;
                onlineInstallPart = 0.62;
                OnlineMsg(T.F("online.beammp.installing", T.Size(6815744) + " / " + T.Size(10993664) + "  ·  " + Speed.Text(4 << 20, 4 << 20, 4177920)));
            }
            RenderOnline();
        }

        /// <summary>A reply of the official server (BeamMP-Server 3.9.3), also the parser's test in the build
        /// (--online-test).</summary>
        public const string SampleReply = "{\"clientversion\":\"2.7.0\",\"desc\":\"Malcantone, Ticino\",\"guests\":\"true\",\"map\":\"/levels/magliaso_pura/info.json\",\"maxplayers\":\"2000\",\"modlist\":\"/G_Class_modland;/MODOutlawRiderREDOoioioioo;/magliaso_pura_v3.1.1;/BMW_M4_modland;/outlaw;\",\"modstotal\":\"5\",\"modstotalsize\":\"1824148806\",\"name\":\"Wintry BeamMP Server\",\"players\":\"3\",\"playerslist\":\"michi;Pilota_Lugano;AgnoRacer;\",\"port\":\"30814\",\"private\":\"false\",\"tags\":\"Freeroam,Modded,Racing\",\"version\":\"3.9.3\"}";
    }
}
