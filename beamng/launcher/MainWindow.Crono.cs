using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Media;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>The tab «Cronoscalata»: the hill climb level (Core/Crono.cs). One button installs it (a zip of a few
    /// hundred MB in mods, beside the map) and starts the game in it, the car at the start of the time trial.</summary>
    public partial class MainWindow
    {
        Release cronoRel;
        string cronoError;
        bool cronoLoading;
        CancellationTokenSource cronoDownload;
        double cronoDone;
        string cronoProgress;

        bool CronoShown => CronoTab.IsChecked == true;
        CronoRace Race => Crono.Find(s.CronoRace);
        bool cronoFilling;

        void FillCronoRaces()
        {
            cronoFilling = true;
            CronoRaceBox.Items.Clear();
            foreach (var c in Crono.Races)
            {
                var a = Crono.Zip(c, cronoRel);
                string name = c.Name + (Crono.Installed(s, c, inst.Mods) ? "  ✓" : "");
                CronoRaceBox.Items.Add(new System.Windows.Controls.ComboBoxItem
                    { Content = name, Tag = c, IsEnabled = a != null || cronoRel == null || Crono.Installed(s, c, inst.Mods) });
            }
            CronoRaceBox.SelectedIndex = Array.IndexOf(Crono.Races, Race);
            cronoFilling = false;
        }

        void CronoRace_Changed(object sender, System.Windows.Controls.SelectionChangedEventArgs e)
        {
            if (cronoFilling) return;
            object tag = (CronoRaceBox.SelectedItem as System.Windows.Controls.ComboBoxItem)?.Tag;
            if (tag is TicinoRace t)
            {
                s.CronoTicinoRace = t.Id;
                s.Save();
                CronoMsg(null);
                RenderCrono();
                return;
            }
            if (!(tag is CronoRace c)) return;
            if (cronoDownload != null) { FillCronoRaces(); return; }      // not while a level downloads
            s.CronoRace = c.Id;
            s.Save();
            CronoMsg(null);
            RenderCrono();
        }

        async Task LoadCrono(bool force = false)
        {
            if (cronoLoading || (cronoRel != null && !force)) return;
            cronoLoading = true;
            cronoError = null;
            RenderCrono();
            try { cronoRel = await new GitHub(s.Repo).ByTag(Crono.Tag, CancellationToken.None); }
            catch (Exception e) { cronoError = e.Message; Log.Write("crono release: " + e.Message); }
            cronoLoading = false;
            RenderCrono();
        }

        void CronoMsg(string text, bool error = false)
        {
            CronoMessage.Visibility = string.IsNullOrEmpty(text) ? Visibility.Collapsed : Visibility.Visible;
            CronoMessage.Text = text ?? "";
            CronoMessage.Foreground = error ? B("Red") : B("Ink");
        }

        void CronoSetState(string text, string colour)
        {
            CronoState.Text = text;
            CronoDot.Fill = B(colour);
        }

        /// <summary>The hill climb card instead of the map's; the notes below are the hill climb release's.</summary>
        void RenderCrono()
        {
            MapCard.Visibility = Visibility.Collapsed;
            TicinoCard.Visibility = Visibility.Collapsed;
            CronoCard.Visibility = Visibility.Visible;
            CronoRaceLabel.Text = T.Get("crono.race");
            RenderCronoMaps();
            if (CronoOnTicino) { RenderCronoTicino(); return; }
            CronoNeed.Visibility = Visibility.Collapsed;
            ChannelHint.Text = T.Get("crono.hint");
            var c = Race;
            FillCronoRaces();
            CronoTitle.Text = c.Name;
            CronoInfo.Text = T.Get("crono.info");
            CronoWeak.Text = T.Get("crono.weak");
            CronoRemoveText.Text = T.Get("crono.remove");
            CronoCancel.Content = T.Get("btn.cancel");

            var r = cronoRel;
            var a = Crono.Zip(c, r);
            bool busy = cronoDownload != null;
            bool installed = Crono.Installed(s, c, inst.Mods);
            CronoRemoveLink.Visibility = installed && !busy ? Visibility.Visible : Visibility.Collapsed;
            CronoCancel.Visibility = busy ? Visibility.Visible : Visibility.Collapsed;
            CronoBar.Visibility = busy ? Visibility.Visible : Visibility.Collapsed;
            CronoBar.Value = cronoDone;
            CronoPrimary.IsEnabled = !busy;

            if (a != null)
            {
                CronoDetail.Text = busy && cronoProgress != null ? cronoProgress : T.F("crono.detail", T.Date(a.Updated), T.Size(a.Size));
                News.Document = Markdown.Render(r.Body ?? "", B("Ink"), B("Muted"), B("Blue"), (FontFamily)FindResource("Heading"));
            }
            else
            {
                CronoDetail.Text = cronoLoading ? T.Get("checking") : (cronoError ?? T.Get("crono.none"));
                News.Document = Markdown.Render("", B("Ink"), B("Muted"), B("Blue"), (FontFamily)FindResource("Heading"));
            }
            ShowGallery(null);

            if (busy)
            {
                CronoSetState(T.Get("ticino.state.busy"), "Orange");
                CronoPrimary.Content = T.Get("ticino.btn.busy");
            }
            else if (installed && (r == null || Crono.Current(s, c, r)))
            {
                CronoSetState(T.Get("state.ok"), "Green");
                CronoPrimary.Content = T.Get("btn.play");
            }
            else if (installed)
            {
                CronoSetState(T.Get("state.update"), "Orange");
                CronoPrimary.Content = T.Get("btn.update");
                CronoPrimary.IsEnabled = a != null;
            }
            else
            {
                CronoSetState(T.Get("state.none"), "Grey");
                CronoPrimary.Content = T.Get("crono.btn.install");
                CronoPrimary.IsEnabled = a != null;
            }
        }

        async void CronoPrimary_Click(object sender, RoutedEventArgs e)
        {
            if (CronoOnTicino) { CronoTicinoPrimary(); return; }
            if (cronoDownload != null) return;
            if (game == null) { ShowNoGame(true); return; }
            if (cronoRel == null) await LoadCrono(true);
            var c = Race;
            bool installed = Crono.Installed(s, c, inst.Mods);
            if (!installed || (cronoRel != null && !Crono.Current(s, c, cronoRel)))
            {
                if (cronoRel == null || Crono.Zip(c, cronoRel) == null) { CronoMsg(T.Get("crono.none"), true); return; }
                if (!await CronoInstall()) return;
            }
            CronoPlay();
        }

        async Task<bool> CronoInstall()
        {
            if (BeamNG.Running()) { CronoMsg(T.Get("game.running"), true); return false; }
            cronoDownload = new CancellationTokenSource();
            cronoDone = 0;
            cronoProgress = null;
            CronoMsg(null);
            RenderCrono();
            var started = DateTime.UtcNow;
            var speed = new Speed();
            try
            {
                await Crono.Install(s, Race, user, cronoRel, (done, total) => Dispatcher.BeginInvoke(new Action(() =>
                {
                    cronoDone = total > 0 ? done / (double)total : 0;
                    speed.Track(done);
                    cronoProgress = done < total ? T.F("crono.progress", T.Size(done), T.Size(total)) + "  ·  " + speed.Text(total - done) : T.Get("dl.verify");
                    if (CronoOnTicino) return;       // the level goes on downloading behind the Ticino's races
                    CronoBar.Value = cronoDone;
                    CronoDetail.Text = cronoProgress;
                })), cronoDownload.Token);
                Stats.Send(s, "crono_install", new System.Collections.Generic.Dictionary<string, object>
                    { ["minutes"] = Math.Round((DateTime.UtcNow - started).TotalMinutes, 1), ["race"] = Race.Id });
                CronoMsg(T.Get("crono.done"));
                return true;
            }
            catch (OperationCanceledException) { CronoMsg(T.Get("dl.cancelled")); return false; }
            catch (Exception x)
            {
                Log.Write("crono install: " + x);
                CronoMsg(x is UserError ? x.Message : T.F("dl.failed", x.Message), true);
                return false;
            }
            finally
            {
                cronoDownload = null;
                RenderCrono();
            }
        }

        async void CronoPlay()
        {
            try
            {
                if (BeamNG.Running()) { CronoMsg(T.Get("game.starting")); return; }
                if (!await SafetyRead()) return;
                BeamMP.ClearJoinRequest(user);
                TicinoMods.Off(user);
                Perf.Started(s, user, Race.Level);
                int off = FastOff();
                var p = StartFast(off, () => Crono.Start(s, Race, game, user));
                s.GameStartedAt = DateTime.UtcNow;
                s.Save();
                Watch(p);
                Stats.Send(s, "crono_start", new System.Collections.Generic.Dictionary<string, object> { ["race"] = Race.Id });
                CronoMsg(T.Get("crono.starting") + FastNote(off));
            }
            catch (Exception x)
            {
                Log.Write("crono start: " + x.Message);
                CronoMsg(x is UserError ? x.Message : T.F("game.start.failed", x.Message), true);
            }
        }

        void CronoCancel_Click(object sender, RoutedEventArgs e) => cronoDownload?.Cancel();

        void CronoRemove_Click(object sender, RoutedEventArgs e)
        {
            if (MessageBox.Show(this, T.Get("crono.remove.ask"), Race.Name, MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes) return;
            try { Crono.Remove(s, Race, user); CronoMsg(T.Get("crono.removed")); }
            catch (Exception x) { CronoMsg(x is UserError ? x.Message : x.Message, true); }
            RenderCrono();
        }

        /// <summary>Screenshots: the hill climb tab with its release read from GitHub.</summary>
        public async Task ShotCrono()
        {
            CronoTab.IsChecked = true;
            for (int i = 0; i < 100 && cronoLoading; i++) await Task.Delay(100);
            if (cronoRel == null) await LoadCrono(true);
        }

        /// <summary>Screenshots: a level in the middle of its download, with made-up numbers.</summary>
        public void ShotCronoProgress(bool on)
        {
            long total = Crono.Zip(Race, cronoRel)?.Size ?? 700_000_000;
            cronoDownload = on ? new CancellationTokenSource() : null;
            cronoDone = 0.37;
            cronoProgress = T.F("crono.progress", T.Size((long)(total * 0.37)), T.Size(total)) + "  ·  " + Speed.Text(21.4 * (1 << 20), 21.4 * (1 << 20), (long)(total * 0.63));
            if (CronoShown) RenderCrono();
        }
    }
}
