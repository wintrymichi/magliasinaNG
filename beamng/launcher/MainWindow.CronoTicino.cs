using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>The tab «Cronoscalate», second map: the hill climbs and rally stages inside the Ticino (Core/TicinoRaces.cs).
    /// Nothing to download here: the race starts in the installed Ticino, and the Ticino tab gets what is missing.</summary>
    public partial class MainWindow
    {
        bool CronoOnTicino => !s.TicinoHidden && s.CronoMap == "ticino";
        TicinoRace TRace => TicinoRaces.Find(s.CronoTicinoRace) ?? TicinoRaces.All[0];

        void CronoMap_Checked(object sender, RoutedEventArgs e)
        {
            if (cronoFilling || !IsLoaded) return;
            s.CronoMap = CronoTicinoMap.IsChecked == true ? "ticino" : null;
            s.Save();
            CronoMsg(null);
            RenderCrono();
        }

        void RenderCronoMaps()
        {
            CronoMaps.Visibility = s.TicinoHidden ? Visibility.Collapsed : Visibility.Visible;
            cronoFilling = true;
            CronoTicinoMap.IsChecked = CronoOnTicino;
            CronoMalcantoneMap.IsChecked = !CronoOnTicino;
            cronoFilling = false;
            CronoRaceLabel.Visibility = s.TicinoHidden ? Visibility.Visible : Visibility.Collapsed;     // no room beside the maps
            NewsArea.Visibility = Visibility.Collapsed;      // the race's picture takes the room of the news
        }

        static string Km(int m) => (m / 1000.0).ToString("0.0", T.Culture) + " km";
        static string Minutes(int sec) => sec / 60 + ":" + (sec % 60).ToString("00");

        void FillTicinoRaces()
        {
            cronoFilling = true;
            CronoRaceBox.Items.Clear();
            foreach (var g in TicinoRaces.All.GroupBy(x => x.Shared ? "Malcantone" : T.Get(x.Rally ? "crono.rally" : "crono")))
            {
                CronoRaceBox.Items.Add(new ComboBoxItem { Content = g.Key, IsEnabled = false, FontWeight = FontWeights.Bold });
                foreach (var r in g)
                {
                    var it = new ComboBoxItem { Content = r.Title + "  ·  " + Km(r.Length), Tag = r };
                    CronoRaceBox.Items.Add(it);
                    if (r == TRace) CronoRaceBox.SelectedItem = it;
                }
            }
            cronoFilling = false;
        }

        void RenderCronoTicino()
        {
            var r = TRace;
            FillTicinoRaces();
            ChannelHint.Text = T.Get("crono.t.hint");
            CronoTitle.Text = r.Title;
            CronoDetail.Text = (r.Shared ? "Malcantone" : r.Rally ? "Rally del Ticino" : T.Get("crono.t.climb")) + "  ·  Ticino";
            CronoRemoveLink.Visibility = CronoCancel.Visibility = CronoBar.Visibility = Visibility.Collapsed;
            DrawTrack(r);
            ShowGallery(null);

            var state = TicinoRaces.Of(r, user, s.TicinoFolder, out var missing);
            if (App.ShotMode) Log.Write($"ticino race {r.Id} {state}");
            CronoPrimary.IsEnabled = !ticinoBusy;
            CronoPrimary.Content = T.Get(state == TicinoRaces.State.Ready ? "btn.play" : "crono.t.open");
            string need = null;
            switch (state)
            {
                case TicinoRaces.State.Ready: CronoSetState(T.Get("crono.t.ready"), "Green"); break;
                case TicinoRaces.State.Old: CronoSetState(T.Get("state.update"), "Orange"); need = T.Get("crono.t.old"); break;
                case TicinoRaces.State.Zones:
                    CronoSetState(T.Get("crono.t.incomplete"), "Orange");
                    need = T.F("crono.t.zones", TicinoRaces.TownOf(r)?.Name ?? string.Join(", ", missing));
                    break;
                default: CronoSetState(T.Get("state.none"), "Grey"); need = T.Get("crono.t.none"); break;
            }
            CronoNote(need ?? T.Get("crono.t.info"), need != null);
        }

        /// <summary>The words beside the button; strong: something is missing.</summary>
        void CronoNote(string text, bool strong = false)
        {
            CronoInfo.Text = text;
            CronoInfo.FontWeight = strong ? FontWeights.SemiBold : FontWeights.Normal;
        }

        void CronoTicinoPrimary()
        {
            if (TicinoRaces.Of(TRace, user, s.TicinoFolder, out _) != TicinoRaces.State.Ready) { TicinoTab.IsChecked = true; return; }
            if (game == null) { ShowNoGame(true); return; }
            TicinoPlay(TRace);
        }

        static string PictureOf(TicinoRace r) => "pack://application:,,,/Assets/races/" + r.Id + ".jpg";
        TicinoRace shownRace;

        /// <summary>A race of either map: its picture (green: start, black: finish; beamng/ticino/race_maps.py), numbers and heights.</summary>
        void DrawTrack(TicinoRace r)
        {
            CronoTrack.Visibility = r == null ? Visibility.Collapsed : Visibility.Visible;
            if (r == null || r == shownRace && CronoLengthLabel.Text == T.Get("crono.t.length")) return;
            shownRace = r;
            var accent = r.Rally ? B("Blue") : B("Red");
            try
            {
                var bi = new BitmapImage();
                bi.BeginInit();
                bi.UriSource = new Uri(PictureOf(r));
                bi.CacheOption = BitmapCacheOption.OnLoad;
                bi.EndInit();
                var brush = new ImageBrush(bi) { Stretch = Stretch.UniformToFill };
                RenderOptions.SetBitmapScalingMode(brush, BitmapScalingMode.HighQuality);
                CronoPhoto.Background = brush;
            }
            catch (Exception e) { Log.Write("race picture: " + e.Message); CronoPhoto.Background = null; }

            // the box of the area is always 0..1 by 0..1 (two invisible corners), so Stretch keeps the foot at the bottom
            double low = r.Low, span = Math.Max(r.High - r.Low, 60);
            var geo = new StreamGeometry();
            using (var g = geo.Open())
            {
                int n = r.Profile.Length;
                Point H(int i) => new Point(i * 1000.0 / (n - 1), 100 - 88 * (r.Profile[i] - low) / span);
                g.BeginFigure(new Point(0, 110), true, true);
                for (int i = 0; i < n; i++) g.LineTo(H(i), true, true);
                g.LineTo(new Point(1000, 110), true, true);
                g.BeginFigure(new Point(0, 0), false, false);
                g.LineTo(new Point(0, 0.01), false, false);
            }
            geo.Freeze();
            CronoTrackHeights.Data = geo;
            CronoTrackHeights.Fill = accent;

            CronoLengthLabel.Text = T.Get("crono.t.length");
            CronoLength.Text = Km(r.Length) + (r.Laps > 1 ? "  (" + r.Laps + "×)" : "");
            CronoClimbLabel.Text = T.Get("crono.t.up");
            CronoClimb.Text = "+" + r.Climb.ToString("N0", T.Culture) + " m";
            CronoHeightLabel.Text = T.Get("crono.t.height");
            CronoHeight.Text = r.From + " → " + r.To + " m";
            CronoGoldLabel.Text = T.Get("crono.t.gold");
            CronoGold.Text = Minutes(r.Gold);
        }

        /// <summary>The picture big; the arrows go through the races of the same map.</summary>
        void CronoPhoto_Click(object sender, MouseButtonEventArgs e)
        {
            if (shownRace == null) return;
            var all = CronoOnTicino ? TicinoRaces.All : TicinoRaces.Malcantone;
            viewerPhotos = null;
            pictures = all.Select(r => new KeyValuePair<string, string>((CronoOnTicino ? r.Title : Crono.Find(r.Id).Name) + "  ·  " + Km(r.Length), PictureOf(r))).ToList();
            galleryFor = null;
            OpenViewer(all.IndexOf(shownRace));
        }

        public void ShotCronoBig() => CronoPhoto_Click(null, null);

        /// <summary>Screenshots: "crono_ticino" (the first race), "crono_ticino_pass", "crono_ticino_rally"; other shots: the Malcantone.</summary>
        public void ShotCronoTicino(string shot)
        {
            bool on = shot.StartsWith("crono_ticino");
            if (!on && s.CronoMap == null) return;
            s.CronoMap = on ? "ticino" : null;
            s.CronoTicinoRace = shot.StartsWith("crono_ticino_pass") ? "111-Tremola" : shot.StartsWith("crono_ticino_rally") ? "201-Valcolla" : null;
            if (CronoShown) RenderCrono();
        }
    }
}
