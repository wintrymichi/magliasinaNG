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
            ChannelHint.Text = T.Get("crono.hint");
            CronoTitle.Text = T.Get("crono.title");
            CronoInfo.Text = T.Get("crono.info");
            CronoWeak.Text = T.Get("crono.weak");
            CronoRemoveText.Text = T.Get("crono.remove");
            CronoCancel.Content = T.Get("btn.cancel");

            var r = cronoRel;
            var a = Crono.Zip(r);
            bool busy = cronoDownload != null;
            bool installed = Crono.Installed(s, inst.Mods);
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
            else if (installed && (r == null || Crono.Current(s, r)))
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
            if (cronoDownload != null) return;
            if (game == null) { ShowNoGame(true); return; }
            if (cronoRel == null) await LoadCrono(true);
            bool installed = Crono.Installed(s, inst.Mods);
            if (!installed || (cronoRel != null && !Crono.Current(s, cronoRel)))
            {
                if (cronoRel == null || Crono.Zip(cronoRel) == null) { CronoMsg(T.Get("crono.none"), true); return; }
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
            try
            {
                await Crono.Install(s, user, cronoRel, (done, total) => Dispatcher.BeginInvoke(new Action(() =>
                {
                    cronoDone = total > 0 ? done / (double)total : 0;
                    cronoProgress = T.F("crono.progress", T.Size(done), T.Size(total));
                    CronoBar.Value = cronoDone;
                    CronoDetail.Text = cronoProgress;
                })), cronoDownload.Token);
                Stats.Send(s, "crono_install", new System.Collections.Generic.Dictionary<string, object>
                    { ["minutes"] = Math.Round((DateTime.UtcNow - started).TotalMinutes, 1) });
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

        void CronoPlay()
        {
            try
            {
                if (BeamNG.Running()) { CronoMsg(T.Get("game.starting")); return; }
                BeamMP.ClearJoinRequest(user);
                var p = Crono.Start(s, game, user);
                s.GameStartedAt = DateTime.UtcNow;
                s.Save();
                Watch(p);
                Stats.Send(s, "crono_start");
                CronoMsg(T.Get("crono.starting"));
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
            if (MessageBox.Show(this, T.Get("crono.remove.ask"), T.Get("crono.title"), MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes) return;
            try { Crono.Remove(s, user); CronoMsg(T.Get("crono.removed")); }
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
    }
}
