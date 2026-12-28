using System;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>`MagliasinaNG.exe --screenshots folder [--shots stable,nightly,...]`: the window in several states as PNG
    /// (twice the pixels, for a sharp look), then exit. The build workflow runs it with the real releases of GitHub.</summary>
    static class Screenshots
    {
        static Task Idle() => Application.Current.Dispatcher.InvokeAsync(() => { }, DispatcherPriority.ApplicationIdle).Task;

        public static async Task Run(MainWindow w, string folder, string list)
        {
            int code = 0;
            try
            {
                Directory.CreateDirectory(folder);
                w.WindowStartupLocation = WindowStartupLocation.Manual;
                w.Left = 0;
                w.Top = 0;
                w.Show();
                await Idle();
                await w.Refresh();
                var shots = (list ?? "stable,nightly,progress,settings,en").Split(',').Select(x => x.Trim()).Where(x => x.Length > 0);
                foreach (var file in shots)
                {
                    // "stable_de": the shot "stable" in German; English has its own names ("boards_en")
                    var other = System.Text.RegularExpressions.Regex.Match(file, "^(.+)_(de|fr|es|pt|pl|ru|uk)$");
                    string shot = other.Success ? other.Groups[1].Value : file;
                    w.SetLanguage(other.Success ? other.Groups[2].Value : shot == "en" || shot.EndsWith("_en") ? "en" : "it");
                    w.SetChannel(shot.StartsWith("nightly") ? "nightly" : "stable");
                    if (shot.StartsWith("ticino")) await w.ShotTicino(shot.StartsWith("ticino_nightly"));   // the Ticino comes from GitHub
                    w.ShotCronoTicino(shot);
                    if (shot.StartsWith("crono")) await w.ShotCrono();     // the hill climb release comes from GitHub
                    w.ShowSettings(shot == "settings" || shot == "settings2" || shot.StartsWith("advice_settings"));
                    if (shot == "settings2") { await Idle(); w.ScrollSettingsEnd(); }
                    w.ShowReport(shot == "report");
                    w.ShotBoards(shot == "boards" || shot == "boards_en");
                    w.ShotOnline(shot.StartsWith("online"), shot == "online_same", shot == "online_install");
                    if (shot == "stable" || shot == "viewer") await Task.Delay(2500);   // the screenshots of the notes come from GitHub
                    w.ShotViewer(shot == "viewer");
                    if (shot.StartsWith("crono_big")) w.ShotCronoBig();
                    if (shot == "viewer") await Task.Delay(2500);
                    if (shot == "nightly_update") await Task.Delay(6000);       // what the update really downloads: its small update files
                    w.FakeDownload(shot == "progress" || shot == "nightly_patch", shot == "nightly_patch");
                    w.ShotTicinoTowns(shot.StartsWith("ticino_towns"));
                    w.ShotTicinoProgress(shot.StartsWith("ticino_progress"));
                    w.ShotCronoProgress(shot.StartsWith("crono_progress"));
                    w.ShowStatsNotice(shot == "stats");
                    w.ShowCrashNotice(shot == "crash");
                    w.ShotPerf(shot.StartsWith("perf"), shot.StartsWith("perf_data"));
                    w.ShowSafety(shot.StartsWith("safety"));
                    w.ShowNoGame(shot == "nogame" || shot == "nogame_en");
                    await w.ShotExtras(shot);
                    if (shot == "playing") w.ShotMessage(T.Get("game.starting"));
                    await Task.Delay(400);
                    await Idle();
                    if (w.TopBarCut) throw new InvalidOperationException(file + ": the buttons do not fit beside the tabs");
                    Save(w, Path.Combine(folder, file + ".png"));
                    w.ShotMessage(null);
                    w.FakeDownload(false);
                    w.ShotTicinoTowns(false);
                    w.ShotTicinoProgress(false);
                    w.ShotCronoProgress(false);
                    w.ShowStatsNotice(false);
                    w.ShowCrashNotice(false);
                    w.ShotPerf(false, false);
                    w.ShowSafety(false);
                    w.ShowNoGame(false);
                    w.ShowAdvice(false);
                    w.BeatenHide();
                    await w.ShowPhotos(false);
                    w.CareHide();
                    w.ShotDiary(false);
                    w.ShotMap(false);
                    w.ShowReport(false);
                    w.ShotBoards(false);
                    w.ShotOnline(false);
                    w.ShotViewer(false);
                }
            }
            catch (Exception e)
            {
                File.WriteAllText(Path.Combine(folder, "error.txt"), e.ToString());
                code = 1;
            }
            Application.Current.Shutdown(code);
        }

        static void Save(Window w, string path)
        {
            var root = (FrameworkElement)w.Content;
            double scale = 2;
            var bmp = new RenderTargetBitmap((int)(root.ActualWidth * scale), (int)(root.ActualHeight * scale), 96 * scale, 96 * scale, PixelFormats.Pbgra32);
            // the window's background is not part of its content: draw it first. The content itself is rendered as
            // it is: through a VisualBrush it was stretched to its bounds (the photo overflows its clip) and the right
            // edge of the window came out cut (first screenshots).
            var dv = new DrawingVisual();
            using (var dc = dv.RenderOpen())
                dc.DrawRectangle(w.Background, null, new Rect(0, 0, root.ActualWidth, root.ActualHeight));
            bmp.Render(dv);
            bmp.Render(root);
            var enc = new PngBitmapEncoder();
            enc.Frames.Add(BitmapFrame.Create(bmp));
            using (var f = File.Create(path)) enc.Save(f);
            Log.Write("screenshot " + path);
        }
    }
}
