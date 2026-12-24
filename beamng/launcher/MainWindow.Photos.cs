using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>1.13: the player's own photos (Core/Photos.cs) and the notices (Core/Notices.cs): somebody beat a time,
    /// there are players online.</summary>
    public partial class MainWindow
    {
        const int MaxPhotos = 60;
        List<FileInfo> photos = new List<FileInfo>();
        int photoLoad;

        Border[] Panels => new[] { SettingsPanel, ReportPanel, BoardPanel, OnlinePanel, PhotoPanel, CleanPanel, DiaryPanel, MapPanel };

        /// <summary>One panel over the right side at a time, whoever opens it.</summary>
        void LinkPanels()
        {
            foreach (var p in Panels)
                p.IsVisibleChanged += (o, e) =>
                {
                    if (!(bool)e.NewValue) return;
                    foreach (var q in Panels) if (q != o && q.Visibility == Visibility.Visible) q.Visibility = Visibility.Collapsed;
                };
        }

        void ApplyPhotoTexts()
        {
            PhotoTitle.Text = T.Get("photo.title");
            PhotoCloseText.Text = T.Get("settings.close");
            PhotoFolder.Content = T.Get("photo.folder");
            ViewerCopy.Content = T.Get("photo.copy");
            ViewerPost.Content = T.Get("photo.post");
            ViewerStory.Content = T.Get("photo.story");
            ViewerShow.Content = T.Get("photo.show");
            NotifyBeatenBox.Content = T.Get("notice.beaten.box");
            NotifyOnlineBox.Content = T.Get("notice.online.box");
            NotifyHint.Text = T.Get("notice.hint");
            BeatenSee.Content = T.Get("notice.see");
            BeatenClose.Content = T.Get("crash.close");
            settingUp = true;
            NotifyBeatenBox.IsChecked = s.NotifyBeaten;
            NotifyOnlineBox.IsChecked = s.NotifyOnline;
            settingUp = false;
            CountPhotos();
        }

        async void CountPhotos()
        {
            string u = user;
            if (u == null) return;
            int n = await Task.Run(() => Photos.List(u, MaxPhotos).Count);
            PhotosText.Text = T.Get("photo.link") + (n == 0 ? "" : n < MaxPhotos ? " (" + n + ")" : " (" + MaxPhotos + "+)");
        }

        void Photos_Click(object sender, RoutedEventArgs e) => _ = ShowPhotos(PhotoPanel.Visibility != Visibility.Visible);
        void PhotoClose_Click(object sender, RoutedEventArgs e) => _ = ShowPhotos(false);

        public async Task ShowPhotos(bool show)
        {
            PhotoPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            if (!show) return;
            Stats.Send(s, "photos_open");
            int run = ++photoLoad;
            string u = user;
            photos = await Task.Run(() => Photos.List(u, MaxPhotos));
            if (run != photoLoad) return;
            PhotoGrid.Children.Clear();
            PhotoHint.Text = photos.Count == 0 ? T.F("photo.none", Photos.Folder(user)) : T.Get("photo.hint");
            CountPhotos();
            // a copy: a photo that cannot be read is left out, the others keep their place in the viewer
            foreach (var f in photos.ToList())
            {
                BitmapSource thumb = null;
                try { thumb = await Task.Run(() => Photos.Load(f.FullName, 360)); }
                catch (Exception e) { Log.Write($"photo {f.Name} not read: {e.Message}"); }
                if (run != photoLoad) return;
                if (thumb == null) { photos.Remove(f); continue; }
                var b = new Border
                {
                    Width = 176, Height = 99, Margin = new Thickness(0, 0, 10, 10), CornerRadius = new CornerRadius(8), Cursor = Cursors.Hand,
                    Background = new ImageBrush(thumb) { Stretch = Stretch.UniformToFill }, ToolTip = f.LastWriteTime.ToString("g", T.Culture),
                };
                b.MouseLeftButtonUp += (o, e) => OpenPhoto(photos.IndexOf(f));
                PhotoGrid.Children.Add(b);
            }
        }

        void OpenPhoto(int at)
        {
            viewerPhotos = photos.Select(f => new KeyValuePair<string, string>(f.LastWriteTime.ToString("g", T.Culture), f.FullName)).ToList();
            OpenViewer(at);
        }

        FileInfo Photo => viewerPhotos != null && viewerAt < photos.Count ? photos[viewerAt] : null;

        void ViewerSay(string text) => ViewerMessage.Text = text ?? "";

        void ViewerCopy_Click(object sender, RoutedEventArgs e)
        {
            if (Photo == null) return;
            try
            {
                // the picture for chats, the file for Explorer and mail
                var d = new DataObject();
                d.SetImage(Photos.Load(Photo.FullName));
                d.SetFileDropList(new System.Collections.Specialized.StringCollection { Photo.FullName });
                Clipboard.SetDataObject(d, true);
                ViewerSay(T.Get("photo.copied"));
            }
            catch (Exception x) { Log.Write("photo not copied: " + x.Message); ViewerSay(T.F("photo.failed", x.Message)); }
        }

        void ViewerPost_Click(object sender, RoutedEventArgs e) => MakePicture(1350);
        void ViewerStory_Click(object sender, RoutedEventArgs e) => MakePicture(1920);

        void MakePicture(int height)
        {
            if (Photo == null) return;
            try
            {
                string to = Photos.ForInstagram(Photo.FullName, height);
                Stats.Send(s, "photo_share");
                ViewerSay(T.F("photo.saved", Path.GetFileName(to)));
                ShowInExplorer(to);
            }
            catch (Exception x) { Log.Write("photo not made: " + x); ViewerSay(T.F("photo.failed", x.Message)); }
        }

        void ViewerShow_Click(object sender, RoutedEventArgs e) { if (Photo != null) ShowInExplorer(Photo.FullName); }

        void PhotoFolder_Click(object sender, RoutedEventArgs e)
        {
            string dir = Photos.Folder(user);
            try { Directory.CreateDirectory(dir); Process.Start(new ProcessStartInfo(dir) { UseShellExecute = true }); }
            catch (Exception x) { Log.Write("photo folder: " + x.Message); }
        }

        static void ShowInExplorer(string file)
        {
            try { Process.Start(new ProcessStartInfo("explorer.exe", "/select,\"" + file + "\"") { UseShellExecute = true }); }
            catch (Exception x) { Log.Write("explorer not opened: " + x.Message); }
        }

        // ------------------------------------------------------------------------------------------------ notices

        DispatcherTimer beatenTimer;
        bool beatenAsking;
        Notices.Beaten beaten;
        int lastPlayers = -1;
        DateTime lastOnlineNotice;
        System.Windows.Forms.NotifyIcon tray;
        Action trayClick;

        void Notify_Changed(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            s.NotifyBeaten = NotifyBeatenBox.IsChecked == true;
            s.NotifyOnline = NotifyOnlineBox.IsChecked == true;
            s.Save();
        }

        /// <summary>The boards a few seconds after the start (the player's own new times are sent first), then every 10 minutes.</summary>
        void StartBeatenWatch()
        {
            if (App.ShotMode) return;
            beatenTimer = new DispatcherTimer { Interval = TimeSpan.FromMinutes(10) };
            beatenTimer.Tick += async (o, e) => await AskBeaten();
            beatenTimer.Start();
            Dispatcher.BeginInvoke(new Action(async () => { await Task.Delay(12000); await AskBeaten(); }));
        }

        async Task AskBeaten()
        {
            // not over a running game: the next look after it finds the same
            if (beatenAsking || !s.NotifyBeaten || !s.BoardSend || BeamNG.Running()) return;
            beatenAsking = true;
            try { ShowBeaten(await Notices.Check(s, user)); }
            catch (Exception x) { Log.Write("notices: " + x.GetBaseException().Message); }
            finally { beatenAsking = false; }
        }

        public void ShowBeaten(List<Notices.Beaten> list)
        {
            if (list == null || list.Count == 0) return;
            beaten = list.OrderBy(b => b.TimeMs - b.MineMs).First();
            BeatenTitle.Text = T.F("notice.beaten.title", beaten.Nickname);
            BeatenText.Text = T.F("notice.beaten.text", beaten.Route.Title + " · " + T.Get(beaten.Route.Dir == "rev" ? "board.rev" : "board.fwd"),
                                  Leaderboard.Time(beaten.TimeMs), Leaderboard.Time(beaten.MineMs))
                              + (list.Count > 1 ? " " + T.F("notice.beaten.more", list.Count - 1) : "");
            BeatenNotice.Visibility = Visibility.Visible;
            Stats.Send(s, "notice_beaten");
            if (!IsActive) Balloon(BeatenTitle.Text, BeatenText.Text, () => BeatenSee_Click(null, null));
        }

        void BeatenSee_Click(object sender, RoutedEventArgs e)
        {
            BeatenNotice.Visibility = Visibility.Collapsed;
            if (beaten != null) boardWant = beaten.Route.Id + beaten.Route.Dir;
            ShowBoards(true);
        }

        public void BeatenHide() => BeatenNotice.Visibility = Visibility.Collapsed;
        void BeatenClose_Click(object sender, RoutedEventArgs e) => BeatenHide();

        /// <summary>The first players on the empty server, with the launcher behind other windows (in front, the card on the
        /// photo says it): one Windows notice, at most every hour.</summary>
        void NoticeOnline(BeamMP.Info i)
        {
            if (App.ShotMode || i == null || !i.Online) return;
            int before = lastPlayers;
            lastPlayers = i.Players;
            if (before != 0 || i.Players == 0 || !s.NotifyOnline || IsActive || BeamNG.Running()) return;
            if ((DateTime.UtcNow - lastOnlineNotice).TotalMinutes < 60) return;
            lastOnlineNotice = DateTime.UtcNow;
            Balloon(T.F(i.Players == 1 ? "online.strip.players1" : "online.strip.players", i.Players),
                    string.Join(", ", i.PlayerNames.Take(5)) + "\n" + T.Get("notice.online.text"), () => ShowOnline(true));
        }

        /// <summary>A Windows notice; a click brings the launcher to the front. The icon is in the tray only meanwhile.</summary>
        void Balloon(string title, string text, Action click)
        {
            try
            {
                if (tray == null)
                {
                    using (var ico = Application.GetResourceStream(new Uri("pack://application:,,,/Assets/app.ico")).Stream)
                        tray = new System.Windows.Forms.NotifyIcon { Icon = new System.Drawing.Icon(ico), Text = "MagliasinaNG" };
                    tray.BalloonTipClicked += (o, e) => Dispatcher.BeginInvoke(new Action(() =>
                    {
                        tray.Visible = false;
                        if (WindowState == WindowState.Minimized) WindowState = WindowState.Normal;
                        Activate();
                        trayClick?.Invoke();
                    }));
                    tray.BalloonTipClosed += (o, e) => tray.Visible = false;
                    Closed += (o, e) => tray.Dispose();
                }
                trayClick = click;
                tray.Visible = true;
                tray.ShowBalloonTip(10000, title, text, System.Windows.Forms.ToolTipIcon.None);
                Log.Write("notice: " + title);
            }
            catch (Exception e) { Log.Write("notice not shown: " + e.Message); }
        }
    }
}
