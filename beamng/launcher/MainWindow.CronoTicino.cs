using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Shapes;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>The tab «Cronoscalate», second map: the hill climbs and rally stages inside the Ticino (Core/TicinoRaces.cs).
    /// Nothing to download here: the race starts in the installed Ticino, and the Ticino tab gets what is missing.</summary>
    public partial class MainWindow
    {
        const double TrackW = 250, TrackH = 120;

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
            CronoTrack.Visibility = CronoOnTicino ? Visibility.Visible : Visibility.Collapsed;
            CronoRaceLabel.Visibility = s.TicinoHidden ? Visibility.Visible : Visibility.Collapsed;     // no room beside the maps
            CronoInfoBox.Visibility = Visibility.Visible;
            NewsArea.Visibility = CronoOnTicino ? Visibility.Collapsed : Visibility.Visible;      // no news of a race, and no room
            CronoWeak.Visibility = CronoOnTicino ? Visibility.Collapsed : Visibility.Visible;
        }

        static string Km(int m) => (m / 1000.0).ToString("0.0", T.Culture) + " km";
        static string Minutes(int sec) => sec / 60 + ":" + (sec % 60).ToString("00");

        void FillTicinoRaces()
        {
            cronoFilling = true;
            CronoRaceBox.Items.Clear();
            foreach (bool rally in new[] { false, true })
            {
                CronoRaceBox.Items.Add(new ComboBoxItem { Content = T.Get(rally ? "crono.rally" : "crono"), IsEnabled = false, FontWeight = FontWeights.Bold });
                foreach (var r in TicinoRaces.All.Where(x => x.Rally == rally))
                {
                    var it = new ComboBoxItem { Content = r.Name + "  ·  " + Km(r.Length), Tag = r };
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
            CronoTitle.Text = r.Name;
            CronoDetail.Text = (r.Rally ? "Rally del Ticino" : T.Get("crono.t.climb")) + "  ·  Ticino";
            CronoInfo.Text = T.Get("crono.t.info");
            CronoRemoveLink.Visibility = CronoCancel.Visibility = CronoBar.Visibility = Visibility.Collapsed;
            DrawTrack(r);
            News.Document = Markdown.Render("", B("Ink"), B("Muted"), B("Blue"), (FontFamily)FindResource("Heading"));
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
            CronoNeed.Text = need ?? "";
            CronoNeed.Visibility = need == null ? Visibility.Collapsed : Visibility.Visible;
            CronoInfoBox.Visibility = need == null ? Visibility.Visible : Visibility.Collapsed;
        }

        void CronoTicinoPrimary()
        {
            if (TicinoRaces.Of(TRace, user, s.TicinoFolder, out _) != TicinoRaces.State.Ready) { TicinoTab.IsChecked = true; return; }
            if (game == null) { ShowNoGame(true); return; }
            TicinoPlay(TRace);
        }

        /// <summary>The road from above (green: start, black: finish) and its heights.</summary>
        void DrawTrack(TicinoRace r)
        {
            var accent = r.Rally ? B("Blue") : B("Red");
            double x0 = r.Line.Min(p => p[0]), x1 = r.Line.Max(p => p[0]), y0 = r.Line.Min(p => p[1]), y1 = r.Line.Max(p => p[1]);
            double k = Math.Min((TrackW - 24) / Math.Max(x1 - x0, 1), (TrackH - 24) / Math.Max(y1 - y0, 1));
            Point At(double[] p) => new Point(TrackW / 2 + (p[0] - (x0 + x1) / 2) * k, TrackH / 2 - (p[1] - (y0 + y1) / 2) * k);
            var pts = new PointCollection(r.Line.Select(At));
            CronoTrackMap.Children.Clear();
            CronoTrackMap.Children.Add(new Polyline { Points = pts, Stroke = accent, StrokeThickness = 3, StrokeLineJoin = PenLineJoin.Round });
            void Dot(Point p, Brush b)
            {
                var d = new Ellipse { Width = 12, Height = 12, Fill = b, Stroke = Brushes.White, StrokeThickness = 2 };
                Canvas.SetLeft(d, p.X - 6);
                Canvas.SetTop(d, p.Y - 6);
                CronoTrackMap.Children.Add(d);
            }
            Dot(pts[pts.Count - 1], B("Ink"));
            Dot(pts[0], B("Green"));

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
