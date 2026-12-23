using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;

namespace MagliasinaLauncher.Core
{
    /// <summary>The player's own screenshots (&lt;user&gt;\screenshots, where the game puts them) and the pictures made from
    /// them for Instagram: the whole photo over a blurred copy of itself, with the MagliasinaNG sign.</summary>
    public static class Photos
    {
        public static string Folder(string user) => Path.Combine(user, "screenshots");

        /// <summary>Newest first.</summary>
        public static List<FileInfo> List(string user, int max)
        {
            try
            {
                string dir = Folder(user);
                if (!Directory.Exists(dir)) return new List<FileInfo>();
                return new DirectoryInfo(dir).EnumerateFiles("*.*", SearchOption.AllDirectories)
                    .Where(f => f.Length > 0 && new[] { ".png", ".jpg", ".jpeg" }.Contains(f.Extension.ToLowerInvariant()))
                    .OrderByDescending(f => f.LastWriteTimeUtc).Take(max).ToList();
            }
            catch (Exception e) { Log.Write("photos not read: " + e.Message); return new List<FileInfo>(); }
        }

        /// <summary>The picture, decoded that wide (0: whole); the file is not kept open.</summary>
        public static BitmapSource Load(string path, int width = 0)
        {
            using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
            {
                var b = new BitmapImage();
                b.BeginInit();
                b.StreamSource = f;
                if (width > 0) b.DecodePixelWidth = width;
                b.CacheOption = BitmapCacheOption.OnLoad;
                b.CreateOptions = BitmapCreateOptions.IgnoreColorProfile;
                b.EndInit();
                b.Freeze();
                return b;
            }
        }

        public static string OutFolder => Environment.GetEnvironmentVariable("MAGLIASINA_PHOTO_DIR") is string d && d.Length > 0
            ? d : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyPictures), "MagliasinaNG");

        /// <summary>A 1080 px wide JPEG, <paramref name="height"/> 1350 (post, 4:5) or 1920 (story, 9:16). Returns its path.</summary>
        public static string ForInstagram(string photo, int height)
        {
            const int W = 1080;
            var src = Load(photo, 0);
            var tiny = Load(photo, 24);         // enlarged again it is the blurred background
            double ratio = (double)src.PixelWidth / src.PixelHeight;
            var dv = new DrawingVisual();
            RenderOptions.SetBitmapScalingMode(dv, BitmapScalingMode.HighQuality);
            using (var dc = dv.RenderOpen())
            {
                double bw = Math.Max(W, height * ratio), bh = bw / ratio;
                dc.PushClip(new RectangleGeometry(new Rect(0, 0, W, height)));
                dc.DrawImage(tiny, new Rect((W - bw) / 2, (height - bh) / 2, bw, bh));
                dc.DrawRectangle(new SolidColorBrush(Color.FromArgb(0x59, 0x0B, 0x16, 0x20)), null, new Rect(0, 0, W, height));
                double w = W, h = W / ratio;
                if (h > height) { h = height; w = h * ratio; }
                dc.DrawImage(src, new Rect((W - w) / 2, (height - h) / 2, w, h));
                var sign = new BitmapImage(new Uri("pack://application:,,,/Assets/logo_sign.png"));
                double sw = 330, sh = sw * sign.PixelHeight / sign.PixelWidth;
                // under the photo; over its lower edge when it fills the picture; stories keep the last 250 px for the app's own bar
                double y = Math.Min((height + h) / 2 + 40, height - sh - (height > 1500 ? 250 : 40));
                dc.DrawImage(sign, new Rect((W - sw) / 2, y, sw, sh));
                dc.Pop();
            }
            var bmp = new RenderTargetBitmap(W, height, 96, 96, PixelFormats.Pbgra32);
            bmp.Render(dv);
            var enc = new JpegBitmapEncoder { QualityLevel = 92 };
            enc.Frames.Add(BitmapFrame.Create(bmp));
            Directory.CreateDirectory(OutFolder);
            string to = Path.Combine(OutFolder, Path.GetFileNameWithoutExtension(photo) + (height > 1500 ? "_storia.jpg" : "_post.jpg"));
            using (var o = File.Create(to)) enc.Save(o);
            Log.Write("picture for Instagram: " + to);
            return to;
        }
    }
}
