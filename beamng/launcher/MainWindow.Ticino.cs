using System;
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
    /// <summary>The first tab, the main map: Ticino (experimental). The launcher only fetches and starts the Ticino's own installer
    /// (Core/Ticino.cs), which runs without a window: the tab shows its progress (Core/TicinoInstall.cs) and, when it is
    /// done, its state from install.json.</summary>
    public partial class MainWindow
    {
        Release ticinoRel;
        string ticinoError;
        bool ticinoLoading, ticinoBusy;
        bool ticinoAsked;                       // GitHub was asked once: before that nothing is "not found"
        bool ticinoChoose;                      // the release's installer can take only some zones
        bool ticinoTownsFilling;
        CancellationTokenSource ticinoStop;     // an install is running (null while it removes)

        bool TicinoShown => TicinoTab.IsChecked == true;

        async Task LoadTicino(bool force = false)
        {
            if (ticinoLoading || (ticinoRel != null && !force)) return;
            string tag = Ticino.TagFor(s);
            ticinoLoading = ticinoAsked = true;
            ticinoError = null;
            RenderTicino();
            try
            {
                var gh = new GitHub(s.Repo);
                // the list read at the start has it: no second request (GitHub gives 60 an hour to an address)
                var r = (force ? null : releases?.FirstOrDefault(x => x.Tag == tag && !x.Draft)) ?? await gh.ByTag(tag, CancellationToken.None);
                try { if (r != null && !ticinoBusy) ticinoChoose = Ticino.CanChoose(await Ticino.FetchInstaller(gh, r, CancellationToken.None)); }
                catch (Exception e) { Log.Write("ticino installer: " + e.Message); }
                ticinoRel = r;                  // only now: Install fetches the same file
            }
            catch (Exception e)
            {
                ticinoError = e is System.Net.Http.HttpRequestException || e.InnerException is System.Net.WebException ? T.Get("offline") : e.Message;
                Log.Write("ticino release: " + e.Message);
            }
            ticinoLoading = false;
            if (tag != Ticino.TagFor(s)) { ticinoRel = null; await LoadTicino(); return; }    // the channel changed meanwhile
            if (TicinoShown) RenderTicino();
        }

        bool TicinoNightly => s.TicinoChannel == "nightly";

        /// <summary>The channel an installed Ticino came from, or null (a test build put there by hand).</summary>
        static string TicinoChannelOf(Ticino.Info i) =>
            i?.Tag == Ticino.StableTag ? "stable" : i?.Tag == Ticino.NightlyTag ? "nightly" : null;

        /// <summary>Settings: the Ticino's nightly (ticino-next) instead of the version of all players.</summary>
        void TicinoNightly_Changed(object sender, RoutedEventArgs e)
        {
            if (settingUp || ticinoBusy) return;
            string ch = TicinoNightlyBox.IsChecked == true ? "nightly" : "stable";
            if (ch == s.TicinoChannel) return;
            Log.Write("ticino channel from Settings: " + ch);
            SetTicinoChannel(ch);
            s.Save();
        }

        void SetTicinoChannel(string ch)
        {
            if (ch == s.TicinoChannel) return;
            s.TicinoChannel = ch;
            settingUp = true;
            TicinoNightlyBox.IsChecked = TicinoNightly;
            settingUp = false;
            ticinoRel = null;
            ticinoError = null;
            ticinoChoose = false;
            TicinoMsg(null);
            if (TicinoShown) _ = LoadTicino();
        }

        void TicinoMsg(string text, bool error = false)
        {
            TicinoMessage.Visibility = string.IsNullOrEmpty(text) ? Visibility.Collapsed : Visibility.Visible;
            TicinoMessage.Text = text ?? "";
            TicinoMessage.Foreground = error ? B("Red") : B("Ink");
        }

        void TicinoSetState(string text, string colour)
        {
            TicinoState.Text = text;
            TicinoDot.Fill = B(colour);
        }

        /// <summary>The whole Ticino, as big as the release is now.</summary>
        string TicinoSize => T.Size(ticinoRel == null ? 55L << 30 : Ticino.Zips(ticinoRel).Sum(a => a.Size));

        /// <summary>The Ticino card instead of the map's; the notes below show the Ticino release's.</summary>
        void RenderTicino()
        {
            MapCard.Visibility = Visibility.Collapsed;
            CronoCard.Visibility = Visibility.Collapsed;
            TicinoCard.Visibility = Visibility.Visible;
            ChannelHint.Text = T.Get(TicinoNightly ? "nightly.hint" : "ticino.hint");
            TicinoTitle.Text = TicinoNightly ? "Ticino  ·  " + T.Get("nightly") : T.Get("ticino");
            TicinoWarn.Text = T.F("ticino.warn", TicinoSize);
            TicinoPageText.Text = T.Get("ticino.page");
            TicinoRemoveText.Text = T.Get("ticino.remove");
            TicinoUpdateText.Text = T.Get("ticino.reinstall");
            string folder = s.TicinoFolder;
            TicinoFolderText.Text = T.F("ticino.folder", string.IsNullOrEmpty(folder) ? T.Get("ticino.folder.mods") : folder);

            var info = Ticino.Read(user);
            var r = ticinoRel;
            long missing = 0;                   // bytes of the choice that are not on the disk
            TicinoTownsPanel.Visibility = Visibility.Collapsed;
            bool installed = TicinoMods.Installed(user);
            TicinoRemoveLink.Visibility = installed && !ticinoBusy ? Visibility.Visible : Visibility.Collapsed;
            TicinoUpdateLink.Visibility = Visibility.Collapsed;
            TicinoSpawnPanel.Visibility = Visibility.Collapsed;
            TicinoPrimary.IsEnabled = !ticinoBusy;
            TicinoFolderLink.IsEnabled = !ticinoBusy;
            TicinoProgressPanel.Visibility = ticinoStop != null ? Visibility.Visible : Visibility.Collapsed;
            TicinoPrimary.Visibility = ticinoStop != null ? Visibility.Collapsed : Visibility.Visible;
            TicinoCancel.Content = T.Get("btn.cancel");
            TicinoToMalcantone.Content = T.Get("ticino.play.malcantone");
            TicinoToMalcantone.Visibility = !installed && !ticinoBusy && download == null && adopting == null && inst.HasInstalled()
                ? Visibility.Visible : Visibility.Collapsed;

            if (r != null)
            {
                var places = Ticino.Places(user, folder);
                var zones = TicinoZones(r, places);
                var zips = Ticino.Zips(r, zones);
                long size = zips.Sum(a => a.Size);
                missing = zips.Where(a => !Ticino.There(places, a.Name, a.Size)).Sum(a => a.Size);
                RenderTicinoTowns(zones != null);
                var date = Ticino.Zips(r).Select(a => a.Updated).DefaultIfEmpty(r.Published).Max();
                string where = string.IsNullOrEmpty(folder) ? inst.Mods : folder;
                long free = Ticino.Free(Directory.Exists(where) ? where : Path.GetPathRoot(where) ?? where);
                TicinoDetail.Text = T.F("ticino.detail", T.Date(date), Ticino.Zones(zips), T.Size(size))
                    + (free >= 0 ? "  ·  " + T.F("ticino.free", T.Size(free)) : "");
                News.Document = Markdown.Render(r.Body ?? "", B("Ink"), B("Muted"), B("Blue"), (FontFamily)FindResource("Heading"));
            }
            else
            {
                TicinoDetail.Text = ticinoLoading || !ticinoAsked ? T.Get("checking") : (ticinoError ?? T.Get(TicinoNightly ? "ticino.none" : "ticino.none.stable"));
                News.Document = Markdown.Render("", B("Ink"), B("Muted"), B("Blue"), (FontFamily)FindResource("Heading"));
            }
            ShowGallery(null);

            if (ticinoBusy)
            {
                TicinoSetState(T.Get("ticino.state.busy"), "Orange");
                TicinoPrimary.Content = T.Get("ticino.btn.busy");
            }
            else if (installed && (r == null || Ticino.Current(info, r, user, folder)))
            {
                // no nightly on GitHub, or no connection: what is there can still be played
                string has = TicinoChannelOf(info);
                if (r == null && has != null && has != s.TicinoChannel) TicinoSetState(T.F("state.other", T.Get(has)), "Grey");
                else TicinoSetState(T.Get("state.ok"), "Green");
                TicinoPrimary.Content = T.Get("btn.play");
                TicinoSpawnLabel.Text = T.Get("spawn.label");
                TicinoSpawnPanel.Visibility = TicinoSpawnBox.Items.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
                _ = LoadTicinoSpawns();
                TicinoUpdateLink.Visibility = r != null ? Visibility.Visible : Visibility.Collapsed;
                if (ticinoChoose && missing > 0) TicinoUpdateText.Text = T.F("ticino.towns.get", T.Size(missing));
            }
            else if (installed)
            {
                string has = TicinoChannelOf(info);
                bool other = has != null && has != s.TicinoChannel;
                TicinoSetState(other ? T.F("state.other", T.Get(has)) : T.Get("state.update"), other ? "Grey" : "Orange");
                TicinoPrimary.Content = T.Get(other ? "btn.switch" : "btn.update");
                TicinoPrimary.IsEnabled = r != null;
            }
            else
            {
                TicinoSetState(T.Get("state.none"), "Grey");
                bool retry = r == null && ticinoError != null && !ticinoLoading;
                TicinoPrimary.Content = T.Get(retry ? "retry" : "btn.install");
                TicinoPrimary.IsEnabled = r != null || retry;
            }
        }

        TicinoSpawns.List ticinoSpawns = new TicinoSpawns.List();
        string ticinoSpawnsKey;
        Task ticinoSpawnsRead = Task.CompletedTask;

        /// <summary>The start places of the installed Ticino, read in the background once per base, zones and language.</summary>
        Task LoadTicinoSpawns()
        {
            var places = Ticino.Places(user, s.TicinoFolder);
            string key = TicinoSpawns.Key(places) + "|" + T.Lang;
            if (key != ticinoSpawnsKey)
            {
                ticinoSpawnsKey = key;
                ticinoSpawnsRead = ReadTicinoSpawns(places, key);
            }
            return ticinoSpawnsRead;
        }

        async Task ReadTicinoSpawns(string[] places, string key)
        {
            var list = await Task.Run(() => TicinoSpawns.Read(places));
            if (key != ticinoSpawnsKey) return;
            ticinoSpawns = list;
            var chosen = list.Pick(s.TicinoSpawn);
            settingUp = true;
            TicinoSpawnBox.Items.Clear();
            void Add(string title, System.Collections.Generic.List<SpawnPoint> some)
            {
                if (some.Count == 0) return;
                TicinoSpawnBox.Items.Add(new ComboBoxItem { Content = T.Get(title), IsEnabled = false, FontWeight = FontWeights.SemiBold });
                foreach (var p in some)
                {
                    var it = new ComboBoxItem { Content = p.Id == list.Default ? T.F("spawn.default", p.Label) : p.Label, Tag = p.Id };
                    TicinoSpawnBox.Items.Add(it);
                    if (p == chosen) TicinoSpawnBox.SelectedItem = it;
                }
            }
            Add("spawn.sights", list.Sights);
            Add("spawn.villages", list.Villages);
            settingUp = false;
            if (TicinoShown) RenderTicino();
        }

        void TicinoSpawn_Changed(object sender, SelectionChangedEventArgs e)
        {
            if (settingUp || !(TicinoSpawnBox.SelectedItem is ComboBoxItem it) || !(it.Tag is string id)) return;
            s.TicinoSpawn = id == ticinoSpawns.Default ? null : id;
            s.Save();
        }

        /// <summary>The zones to download, null for everything (nothing chosen, or an installer that cannot choose).</summary>
        System.Collections.Generic.List<string> TicinoZones(Release r, string[] places) =>
            ticinoChoose ? Ticino.ZonesFor(r, s.TicinoTowns, places) : null;

        void RenderTicinoTowns(bool some)
        {
            if (!ticinoChoose) return;
            TicinoTownsPanel.Visibility = Visibility.Visible;
            TicinoTownsTitle.Text = T.Get("ticino.towns");
            TicinoTownsNote.Text = T.Get(some ? "ticino.towns.some" : "ticino.towns.all");
            ticinoTownsFilling = true;
            if (TicinoTownsList.Children.Count == 0)
                foreach (var t in Ticino.Towns)
                {
                    var box = new CheckBox { Content = t.Name, Tag = t.Key, Margin = new Thickness(0, 0, 18, 8) };
                    box.Checked += TicinoTown_Changed;
                    box.Unchecked += TicinoTown_Changed;
                    TicinoTownsList.Children.Add(box);
                }
            var chosen = Ticino.Chosen(s.TicinoTowns).Select(t => t.Key).ToList();
            foreach (CheckBox box in TicinoTownsList.Children)
            {
                box.IsChecked = chosen.Contains((string)box.Tag);
                box.IsEnabled = !ticinoBusy;
            }
            ticinoTownsFilling = false;
        }

        void TicinoTown_Changed(object sender, RoutedEventArgs e)
        {
            if (ticinoTownsFilling) return;
            string towns = string.Join(",", TicinoTownsList.Children.Cast<CheckBox>().Where(b => b.IsChecked == true).Select(b => (string)b.Tag));
            s.TicinoTowns = towns.Length > 0 ? towns : null;
            s.Save();
            RenderTicino();
        }

        /// <summary>Screenshots: two towns chosen, as if the release's installer could already do it.</summary>
        public void ShotTicinoTowns(bool on)
        {
            if (!TicinoShown || !on && !ticinoShotTowns) return;
            ticinoShotTowns = on;
            ticinoChoose = on;
            s.TicinoTowns = on ? "lugano,bellinzona" : null;
            RenderTicino();
        }

        bool ticinoShotTowns;

        void ShowMapCard()
        {
            TicinoCard.Visibility = Visibility.Collapsed;
            CronoCard.Visibility = Visibility.Collapsed;
            MapCard.Visibility = Visibility.Visible;
        }

        async void TicinoPrimary_Click(object sender, RoutedEventArgs e)
        {
            // without the game nothing is downloaded, as for the Malcantone
            if (!GameThere()) return;
            var info = Ticino.Read(user);
            bool installed = TicinoMods.Installed(user);
            if (installed && (ticinoRel == null || Ticino.Current(info, ticinoRel, user, s.TicinoFolder))) { TicinoPlay(); return; }
            if (ticinoRel == null && ticinoError != null)
            {
                if (releases == null) await Refresh();      // it asks for the Ticino too
                else await LoadTicino();
                return;
            }
            _ = TicinoRunInstaller(false);
        }

        void TicinoInstall_Click(object sender, RoutedEventArgs e) { if (GameThere()) _ = TicinoRunInstaller(false); }

        void TicinoRemove_Click(object sender, RoutedEventArgs e)
        {
            if (MessageBox.Show(this, T.Get("ticino.remove.ask"), T.Get("ticino"), MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes) return;
            _ = TicinoRunInstaller(true);
        }

        /// <summary>The Ticino; race: from its start (the tab Cronoscalate, which then shows the messages).</summary>
        async void TicinoPlay(TicinoRace race = null)
        {
            void Say(string text, bool error = false) { if (race != null) CronoMsg(text, error); else TicinoMsg(text, error); }
            try
            {
                if (BeamNG.Running() || TicinoMods.Watching()) { Say(T.Get("game.starting")); return; }
                if (MessageBox.Show(this, T.Get("ticino.slow"), T.Get("ticino"), MessageBoxButton.OKCancel,
                        MessageBoxImage.Information) != MessageBoxResult.OK) return;
                if (!await SafetyRead()) return;
                BeamMP.ClearJoinRequest(user);
                Perf.Started(s, user, "ticino");
                FastStart.RestoreIfIdle();
                if (race != null) Spawns.Apply(user, race.Spawn, "ticino");
                else { await LoadTicinoSpawns(); TicinoSpawns.Apply(user, ticinoSpawns, s.TicinoSpawn); }
                var start = TicinoMods.Play(user);     // its mods on, and off again when the game ends
                s.GameStartedAt = DateTime.UtcNow;
                s.Save();
                if (race != null) Stats.Send(s, "crono_start", new System.Collections.Generic.Dictionary<string, object> { ["race"] = race.Id });
                Stats.Send(s, "ticino_start");
                Say(T.Get("ticino.starting"));
                string u = user;
                if (await Task.Run(() => start.WaitForExit(180000)) && start.ExitCode != 0)
                {
                    string why = Ticino.StartError(u);
                    Log.Write($"ticino start failed ({start.ExitCode}): {why}");
                    Say(T.F("ticino.start.failed", why, Ticino.StartLog(u)), true);
                }
            }
            catch (Exception x)
            {
                Log.Write("ticino start: " + x.Message);
                Say(x is UserError ? x.Message : T.F("game.start.failed", x.Message), true);
            }
        }

        async Task TicinoRunInstaller(bool uninstall)
        {
            if (ticinoBusy) return;
            if (BeamNG.Running()) { TicinoMsg(T.Get("game.running"), true); return; }
            if (ticinoRel == null) await LoadTicino(true);
            var rel = ticinoRel;
            if (rel == null && uninstall)
                // no nightly on GitHub: the other version's installer removes it as well
                try { rel = await new GitHub(s.Repo).ByTag(Ticino.StableTag, CancellationToken.None); }
                catch (Exception x) { Log.Write("ticino release: " + x.Message); }
            if (rel == null) return;
            var old = Ticino.Read(user);
            string has = TicinoChannelOf(old);
            bool change = has != null && has != s.TicinoChannel && !Ticino.Current(old, rel, user, s.TicinoFolder);
            if (!uninstall && (old == null || change))
            {
                var places = Ticino.Places(user, s.TicinoFolder);
                var zips = Ticino.Zips(rel, TicinoZones(rel, places));
                long size = zips.Where(a => !change || !Ticino.There(places, a.Name, a.Size)).Sum(a => a.Size);
                if (MessageBox.Show(this, T.F(change ? "ticino.switch.ask" : "ticino.install.ask", T.Size(size)), T.Get("ticino"), MessageBoxButton.OKCancel,
                        MessageBoxImage.Warning) != MessageBoxResult.OK) return;
            }
            ticinoBusy = true;
            ticinoStop = uninstall ? null : new CancellationTokenSource();
            TicinoMsg(uninstall ? T.Get("ticino.removing") : null);
            ShowTicinoProgress(new TicinoInstall.State());
            RenderTicino();
            try
            {
                string ps1 = await Ticino.FetchInstaller(new GitHub(s.Repo), rel, CancellationToken.None);
                ticinoChoose = Ticino.CanChoose(ps1);
                var run = new TicinoInstall(user, s.TicinoFolder, rel, TicinoZones(rel, Ticino.Places(user, s.TicinoFolder)));
                await run.Run(ps1, game, s.TicinoFolder, uninstall, p => Dispatcher.BeginInvoke(new Action(() => ShowTicinoProgress(p))),
                    ticinoStop?.Token ?? CancellationToken.None, new GitHub(s.Repo));
                if (!uninstall) Stats.Send(s, "ticino_install");
                bool ok = run.ExitCode == 0 && (uninstall || Ticino.Current(Ticino.Read(user), rel, user, s.TicinoFolder));
                TicinoMsg(ok ? T.Get(uninstall ? "ticino.removed" : "ticino.done")
                    : run.Error != null ? T.F("ticino.failed", run.Error) : T.Get("ticino.notdone"), !ok);
            }
            catch (OperationCanceledException) { TicinoMsg(T.Get("dl.cancelled")); }
            catch (Exception x)
            {
                Log.Write("ticino installer: " + x);
                TicinoMsg(x is UserError ? x.Message : T.F("dl.failed", x.Message), true);
            }
            finally
            {
                ticinoBusy = false;
                ticinoStop = null;
                TicinoMods.Off(user);     // the installer turns them on
                Locate();
                Render();
            }
        }

        void ShowTicinoProgress(TicinoInstall.State p)
        {
            TicinoBar.Value = p.Total > 0 ? 1000.0 * p.Done / p.Total : 0;
            string done = T.Size(p.Done), total = T.Size(p.Total);
            TicinoProgressText.Text = p.Phase == "download" ? T.F("dl.progress", done, total)
                : p.Phase == "patch" ? T.F("ticino.dl.patch", T.Size(p.Fetched))
                : p.Phase == "verify" ? T.F("ticino.dl.verify", done, total)
                : p.Phase == "retry" ? T.F("ticino.dl.retry", done, total)
                : T.Get("ticino.dl." + p.Phase);
            TicinoProgressSpeed.Text = p.Left > 0 && (p.Phase == "download" || p.Phase == "verify")
                ? Speed.Text(p.BytesPerSecond, p.Mean, p.Left) : p.Phase == "patch" ? Speed.Time(p.Mean, p.Left) : "";
            TicinoProgressFile.Text = p.File > 0 ? T.F("dl.file", p.File, p.Files, p.FileName) : "";
            TicinoCancel.IsEnabled = p.Phase != "finish";      // seconds, and never left half done
        }

        void TicinoCancel_Click(object sender, RoutedEventArgs e)
        {
            if (ticinoStop == null) return;
            Log.Write("ticino download cancelled by the player");
            TicinoCancel.IsEnabled = false;
            ticinoStop.Cancel();
        }

        void TicinoFolder_Click(object sender, RoutedEventArgs e)
        {
            string p = PickFolder(T.F("ticino.folder.pick", TicinoSize), s.TicinoFolder ?? inst.Mods);
            if (p == null) return;
            // mods itself (or a folder in it) is the default: no junction needed
            if (p.TrimEnd('\\').StartsWith(inst.Mods.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase)) p = null;
            s.TicinoFolder = p;
            s.Save();
            RenderTicino();
        }

        /// <summary>Screenshots: the Ticino tab with its release read from GitHub.</summary>
        public async Task ShotTicino(bool nightly = false)
        {
            SetTicinoChannel(nightly ? "nightly" : "stable");
            TicinoTab.IsChecked = true;
            for (int i = 0; i < 100 && ticinoLoading; i++) await Task.Delay(100);   // the tab's own load
            if (ticinoRel == null) await LoadTicino(true);
        }

        /// <summary>Screenshots: the Ticino in the middle of its download, with made-up numbers.</summary>
        public void ShotTicinoProgress(bool on)
        {
            ticinoBusy = on;
            ticinoStop = on ? new CancellationTokenSource() : null;
            if (!TicinoShown) return;
            var z = ticinoRel == null ? null : Ticino.Zips(ticinoRel);
            long total = z?.Sum(a => a.Size) ?? 52L << 30;
            ShowTicinoProgress(new TicinoInstall.State
            {
                Phase = "download", Total = total, Done = (long)(total * 0.42), Left = (long)(total * 0.58),
                BytesPerSecond = 38.5 * (1 << 20), Mean = 34.0 * (1 << 20), File = 37, Files = z?.Count ?? 89,
                FileName = z?.OrderBy(a => a.Name).Skip(36).FirstOrDefault()?.Name ?? "",
            });
            RenderTicino();
        }

        void TicinoPage_Click(object sender, RoutedEventArgs e) =>
            OpenUrl($"https://github.com/{s.Repo}/releases/tag/{Ticino.TagFor(s)}");
    }
}
