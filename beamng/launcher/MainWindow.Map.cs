using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Shapes;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>1.17: the start points on a map. The drawing is the website's map without its names (Assets/map.png, made
    /// from web/map.svg); the points, their places and pictures are the installed level's own (Core/Spawns.cs).</summary>
    public partial class MainWindow
    {
        // web/tools/make_map.py: the level's coordinates at the drawing's top left corner, and its scale
        const double MapX0 = -6970.365, MapY1 = 7406.280, MapScale = 0.0756527, MapWidth = 900, MapHeight = 875;

        readonly Dictionary<string, Ellipse> mapDots = new Dictionary<string, Ellipse>();
        string mapWant, mapPictureOf;

        void ApplyMapTexts()
        {
            MapTitle.Text = T.Get("map.title");
            MapCloseText.Text = T.Get("settings.close");
            MapHint.Text = T.Get("map.hint");
            MapLinkText.Text = T.Get("map.link");
        }

        void MapLink_Click(object sender, RoutedEventArgs e) => ShowMap(true);
        void MapClose_Click(object sender, RoutedEventArgs e) => ShowMap(false);

        public void ShowMap(bool show)
        {
            MapPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            if (!show) return;
            Stats.Send(s, "map_open");
            mapWant = spawns.Any(p => p.Id == s.Spawn && p.X != null) ? s.Spawn : null;
            DrawMap(spawns);
        }

        void DrawMap(List<SpawnPoint> points)
        {
            while (MapCanvas.Children.Count > 1) MapCanvas.Children.RemoveAt(1);       // the drawing stays
            mapDots.Clear();
            var here = points.Where(p => p.X != null).Select(p => new { p, x = (p.X.Value - MapX0) * MapScale, y = (MapY1 - p.Y.Value) * MapScale }).ToList();
            var taken = here.Select(h => new Rect(h.x - 8, h.y - 8, 16, 16)).ToList();
            foreach (var h in here.OrderBy(h => points.IndexOf(h.p)))
            {
                var name = new TextBlock { Text = h.p.Label, FontSize = 16, FontWeight = FontWeights.SemiBold, Foreground = B("Ink"), Background = new SolidColorBrush(Color.FromArgb(0xC8, 0xF6, 0xF2, 0xE8)), Padding = new Thickness(3, 0, 3, 1) };
                name.Measure(new Size(double.PositiveInfinity, double.PositiveInfinity));
                double w = name.DesiredSize.Width, t = name.DesiredSize.Height;
                // right of the dot, left, above, below: the first that covers nothing; else the name comes on the mouse only
                var spots = new[] { new Point(h.x + 11, h.y - t / 2), new Point(h.x - 11 - w, h.y - t / 2), new Point(h.x - w / 2, h.y - 11 - t), new Point(h.x - w / 2, h.y + 11) };
                foreach (var at in spots)
                {
                    var r = new Rect(at, new Size(w, t));
                    if (r.Left < 0 || r.Right > MapWidth || r.Top < 0 || r.Bottom > MapHeight || taken.Any(o => o.IntersectsWith(r))) continue;
                    taken.Add(r);
                    Put(name, at.X, at.Y);
                    Wire(name, h.p);
                    break;
                }
                var dot = new Ellipse { Width = 17, Height = 17, Stroke = Brushes.White, StrokeThickness = 2.5, ToolTip = h.p.Label };
                mapDots[h.p.Id] = dot;
                Put(dot, h.x - 8.5, h.y - 8.5);
                Wire(dot, h.p);
            }
            MarkMap();
        }

        void Put(UIElement e, double x, double y)
        {
            Canvas.SetLeft(e, x);
            Canvas.SetTop(e, y);
            MapCanvas.Children.Add(e);
        }

        void Wire(FrameworkElement e, SpawnPoint p)
        {
            e.Cursor = Cursors.Hand;
            e.MouseEnter += (o, a) => _ = ShowPlace(p);
            e.MouseLeftButtonUp += (o, a) => { mapWant = p.Id; MarkMap(); };
        }

        void MarkMap()
        {
            foreach (var d in mapDots) d.Value.Fill = d.Key == mapWant ? B("Orange") : B("Blue");
            var p = spawns.FirstOrDefault(x => x.Id == mapWant);
            MapGo.IsEnabled = p != null;
            MapGo.Content = p == null ? T.Get("map.choose") : T.F("map.go", p.Label);
            if (p != null) _ = ShowPlace(p);
            else { MapPicture.Source = null; MapPlace.Text = ""; mapPictureOf = null; }
        }

        /// <summary>The picture of a start point, read from the level's zip.</summary>
        async Task ShowPlace(SpawnPoint p)
        {
            if (mapPictureOf == p.Id) return;
            mapPictureOf = p.Id;
            BitmapImage picture = null;
            try
            {
                var bytes = await Task.Run(() => Spawns.Picture(p));
                if (mapPictureOf != p.Id) return;
                if (bytes != null)
                {
                    picture = new BitmapImage();
                    picture.BeginInit();
                    picture.CacheOption = BitmapCacheOption.OnLoad;
                    picture.DecodePixelWidth = 560;
                    picture.StreamSource = new MemoryStream(bytes);
                    picture.EndInit();
                }
            }
            catch (Exception x) { Log.Write("map: picture of " + p.Id + ": " + x.Message); picture = null; }
            MapPicture.Source = picture;
            MapPlace.Text = p.Label;
        }

        void MapGo_Click(object sender, RoutedEventArgs e)
        {
            var it = SpawnBox.Items.OfType<ComboBoxItem>().FirstOrDefault(x => x.Tag as string == mapWant && mapWant != null);
            if (it == null) return;
            SpawnBox.SelectedItem = it;     // saves the choice
            ShowMap(false);
            Play();
        }

        /// <summary>Screenshots: the points of the released map (the build's zips are empty files).</summary>
        public void ShotMap(bool on)
        {
            MapPanel.Visibility = on ? Visibility.Visible : Visibility.Collapsed;
            if (!on) return;
            var keep = spawns;
            spawns = Spawns.Example();
            mapWant = "spawn_caslano";
            DrawMap(spawns);
            spawns = keep;
            string picture = Photos.List(user, 1).FirstOrDefault()?.FullName;
            if (picture != null) MapPicture.Source = new BitmapImage(new Uri(picture));
        }
    }
}
