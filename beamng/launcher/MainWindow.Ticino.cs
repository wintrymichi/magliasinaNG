using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Media;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>The third tab: Ticino (experimental). The launcher only fetches and starts the Ticino's own installer
    /// (Core/Ticino.cs), which works in a console window of its own; the tab shows its state from install.json.</summary>
    public partial class MainWindow
    {
        Release ticinoRel;
        string ticinoError;
        bool ticinoLoading, ticinoBusy;

        bool TicinoShown => TicinoTab.IsChecked == true;

        async Task LoadTicino(bool force = false)
        {
            if (ticinoLoading || (ticinoRel != null && !force)) return;
            ticinoLoading = true;
            ticinoError = null;
            RenderTicino();
            try { ticinoRel = await new GitHub(s.Repo).ByTag(Ticino.Tag, CancellationToken.None); }
            catch (Exception e) { ticinoError = e.Message; Log.Write("ticino release: " + e.Message); }
            ticinoLoading = false;
            RenderTicino();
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

        /// <summary>The Ticino card instead of the map's; the notes below show the Ticino release's.</summary>
        void RenderTicino()
        {
            MapCard.Visibility = Visibility.Collapsed;
            CronoCard.Visibility = Visibility.Collapsed;
            TicinoCard.Visibility = Visibility.Visible;
            ChannelHint.Text = T.Get("ticino.hint");
            TicinoTitle.Text = T.Get("ticino");
            TicinoWarn.Text = T.Get("ticino.warn");
            TicinoPageText.Text = T.Get("ticino.page");
            TicinoRemoveText.Text = T.Get("ticino.remove");
            TicinoUpdateText.Text = T.Get("ticino.reinstall");
            string folder = s.TicinoFolder;
            TicinoFolderText.Text = T.F("ticino.folder", string.IsNullOrEmpty(folder) ? T.Get("ticino.folder.mods") : folder);

            var info = Ticino.Read(user);
            var r = ticinoRel;
            bool installed = info != null && File.Exists(Path.Combine(Ticino.Tools(user), "start_ticino.ps1"));
            TicinoRemoveLink.Visibility = installed && !ticinoBusy ? Visibility.Visible : Visibility.Collapsed;
            TicinoUpdateLink.Visibility = Visibility.Collapsed;
            TicinoPrimary.IsEnabled = !ticinoBusy;
            TicinoFolderLink.IsEnabled = !ticinoBusy;

            if (r != null)
            {
                long size = Ticino.Zips(r).Sum(a => a.Size);
                var date = Ticino.Zips(r).Select(a => a.Updated).DefaultIfEmpty(r.Published).Max();
                string where = string.IsNullOrEmpty(folder) ? inst.Mods : folder;
                long free = Ticino.Free(Directory.Exists(where) ? where : Path.GetPathRoot(where) ?? where);
                TicinoDetail.Text = T.F("ticino.detail", T.Date(date), Ticino.Zones(r), T.Size(size))
                    + (free >= 0 ? "  ·  " + T.F("ticino.free", T.Size(free)) : "");
                News.Document = Markdown.Render(r.Body ?? "", B("Ink"), B("Muted"), B("Blue"), (FontFamily)FindResource("Heading"));
            }
            else
            {
                TicinoDetail.Text = ticinoLoading ? T.Get("checking") : (ticinoError ?? T.Get("ticino.none"));
                News.Document = Markdown.Render("", B("Ink"), B("Muted"), B("Blue"), (FontFamily)FindResource("Heading"));
            }
            ShowGallery(null);

            if (ticinoBusy)
            {
                TicinoSetState(T.Get("ticino.state.busy"), "Orange");
                TicinoPrimary.Content = T.Get("ticino.btn.busy");
            }
            else if (installed && (r == null || Ticino.Current(info, r)))
            {
                TicinoSetState(T.Get("state.ok"), "Green");
                TicinoPrimary.Content = T.Get("btn.play");
                TicinoUpdateLink.Visibility = r != null ? Visibility.Visible : Visibility.Collapsed;
            }
            else if (installed)
            {
                TicinoSetState(T.Get("state.update"), "Orange");
                TicinoPrimary.Content = T.Get("btn.update");
                TicinoPrimary.IsEnabled = r != null;
            }
            else
            {
                TicinoSetState(T.Get("state.none"), "Grey");
                TicinoPrimary.Content = T.Get("btn.install");
                TicinoPrimary.IsEnabled = r != null;
            }
        }

        void ShowMapCard()
        {
            TicinoCard.Visibility = Visibility.Collapsed;
            CronoCard.Visibility = Visibility.Collapsed;
            MapCard.Visibility = Visibility.Visible;
        }

        void TicinoPrimary_Click(object sender, RoutedEventArgs e)
        {
            var info = Ticino.Read(user);
            bool installed = info != null && File.Exists(Path.Combine(Ticino.Tools(user), "start_ticino.ps1"));
            if (installed && (ticinoRel == null || Ticino.Current(info, ticinoRel))) { TicinoPlay(); return; }
            _ = TicinoRunInstaller(false);
        }

        void TicinoInstall_Click(object sender, RoutedEventArgs e) => _ = TicinoRunInstaller(false);

        void TicinoRemove_Click(object sender, RoutedEventArgs e)
        {
            if (MessageBox.Show(this, T.Get("ticino.remove.ask"), T.Get("ticino"), MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes) return;
            _ = TicinoRunInstaller(true);
        }

        void TicinoPlay()
        {
            try
            {
                if (BeamNG.Running()) { TicinoMsg(T.Get("game.starting")); return; }
                if (MessageBox.Show(this, T.Get("ticino.slow"), T.Get("ticino"), MessageBoxButton.OKCancel,
                        MessageBoxImage.Information) != MessageBoxResult.OK) return;
                Ticino.Start(user);
                s.GameStartedAt = DateTime.UtcNow;
                s.Save();
                Stats.Send(s, "ticino_start");
                TicinoMsg(T.Get("ticino.starting"));
            }
            catch (Exception x)
            {
                Log.Write("ticino start: " + x.Message);
                TicinoMsg(x is UserError ? x.Message : T.F("game.start.failed", x.Message), true);
            }
        }

        async Task TicinoRunInstaller(bool uninstall)
        {
            if (ticinoBusy) return;
            if (BeamNG.Running()) { TicinoMsg(T.Get("game.running"), true); return; }
            if (ticinoRel == null) { await LoadTicino(true); if (ticinoRel == null) return; }
            if (!uninstall && Ticino.Read(user) == null)
            {
                long size = Ticino.Zips(ticinoRel).Sum(a => a.Size);
                if (MessageBox.Show(this, T.F("ticino.install.ask", T.Size(size)), T.Get("ticino"), MessageBoxButton.OKCancel,
                        MessageBoxImage.Warning) != MessageBoxResult.OK) return;
            }
            ticinoBusy = true;
            TicinoMsg(T.Get(uninstall ? "ticino.removing" : "ticino.console"));
            RenderTicino();
            try
            {
                string ps1 = await Ticino.FetchInstaller(new GitHub(s.Repo), ticinoRel, CancellationToken.None);
                var p = Ticino.RunInstaller(ps1, user, game, s.TicinoFolder, uninstall);
                await Task.Run(() => p.WaitForExit());
                Log.Write("ticino installer ended: " + p.ExitCode);
                if (!uninstall) Stats.Send(s, "ticino_install");
                var info = Ticino.Read(user);
                TicinoMsg(uninstall ? T.Get("ticino.removed")
                    : info != null && Ticino.Current(info, ticinoRel) ? T.Get("ticino.done") : T.Get("ticino.notdone"),
                    !uninstall && (info == null || !Ticino.Current(info, ticinoRel)));
            }
            catch (Exception x)
            {
                Log.Write("ticino installer: " + x);
                TicinoMsg(x is UserError ? x.Message : T.F("dl.failed", x.Message), true);
            }
            finally
            {
                ticinoBusy = false;
                Locate();
                Render();
            }
        }

        void TicinoFolder_Click(object sender, RoutedEventArgs e)
        {
            string p = PickFolder(T.Get("ticino.folder.pick"), s.TicinoFolder ?? inst.Mods);
            if (p == null) return;
            // mods itself (or a folder in it) is the default: no junction needed
            if (p.TrimEnd('\\').StartsWith(inst.Mods.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase)) p = null;
            s.TicinoFolder = p;
            s.Save();
            RenderTicino();
        }

        /// <summary>Screenshots: the Ticino tab with its release read from GitHub.</summary>
        public async Task ShotTicino()
        {
            TicinoTab.IsChecked = true;
            for (int i = 0; i < 100 && ticinoLoading; i++) await Task.Delay(100);   // the tab's own load
            if (ticinoRel == null) await LoadTicino(true);
        }

        void TicinoPage_Click(object sender, RoutedEventArgs e) =>
            OpenUrl($"https://github.com/{s.Repo}/releases/tag/{Ticino.Tag}");
    }
}
