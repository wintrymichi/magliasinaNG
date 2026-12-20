using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Threading;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>
    /// MagliasinaNG.exe                 the launcher
    /// MagliasinaNG.exe --screenshots D [--shots a,b]   pictures of the window, then exit (launcher.yml)
    /// MagliasinaNG.exe --install stable|nightly        installs without a window, exit code 0 = done (launcher.yml)
    /// MagliasinaNG.exe --update-only                   the self-update without a window (launcher.yml)
    /// MagliasinaNG.exe --stats-check                   the statistics event against Google's validation endpoint
    /// MagliasinaNG.exe --graphics lowest|low|normal|ultra|ram16|restore   a graphics preset (launcher.yml)
    /// MagliasinaNG.exe --rollback                      back to the kept previous version (launcher.yml)
    /// MagliasinaNG.exe --spawn &lt;id&gt;                    lists the installed map's spawn points, sets one (launcher.yml)
    /// MagliasinaNG.exe --report &lt;folder&gt;               the problem report zip into the folder, no browser (launcher.yml)
    /// MagliasinaNG.exe --others-off                    turns the other mods that change the map off (launcher.yml)
    /// MagliasinaNG.exe --board-sync &lt;nickname&gt;          sets the nickname and sends the game's times (launcher.yml)
    /// </summary>
    public partial class App : Application
    {
        public static Version Version => typeof(App).Assembly.GetName().Version;
        public static bool ShotMode { get; private set; }
        Mutex single;

        protected override void OnStartup(StartupEventArgs e)
        {
            base.OnStartup(e);
            DispatcherUnhandledException += OnUnhandled;
            TaskScheduler.UnobservedTaskException += (_, a) => { Log.Write("task: " + a.Exception?.GetBaseException().Message); a.SetObserved(); };
            var args = e.Args;
            string Arg(string name) { int i = Array.IndexOf(args, name); return i >= 0 && i + 1 < args.Length ? args[i + 1] : null; }

            var settings = Settings.Load();
            T.Use(settings.Language);
            Log.Write($"MagliasinaNG launcher {SelfUpdate.Current} ({string.Join(" ", args)})");

            if (args.Contains("--after-update"))
            {
                SelfUpdate.CleanUp();
                Log.Write($"updated to {Version}");
                if (args.Contains("--exit") || Environment.GetEnvironmentVariable("MAGLIASINA_EXIT_AFTER_UPDATE") == "1") { Shutdown(0); return; }
            }
            else SelfUpdate.CleanUp();

            // the build's tests and screenshot runs count nothing
            if (Arg("--install") != null || args.Contains("--update-only") || Arg("--screenshots") != null || Arg("--graphics") != null
                || args.Contains("--rollback") || Arg("--spawn") != null || Arg("--report") != null || args.Contains("--others-off")
                || Arg("--board-sync") != null) Stats.Off = true;

            if (args.Contains("--stats-check"))
            {
                _ = Task.Run(async () =>
                {
                    bool ok = false;
                    try { ok = await Stats.Check(settings); } catch (Exception x) { Log.Write("stats check failed: " + x.Message); }
                    Dispatcher.Invoke(() => Shutdown(ok ? 0 : 1));
                });
                return;
            }

            // `--graphics lowest|restore`: the graphics settings of the user folder (the build workflow's test)
            if (Arg("--graphics") is string g)
            {
                int code = 0;
                try
                {
                    string game = BeamNG.FindGame(settings);
                    string user = BeamNG.FindUserFolder(settings, game);
                    var preset = Graphics.Presets.FirstOrDefault(p => string.Equals(p, g, StringComparison.OrdinalIgnoreCase));
                    if (g == "restore") Graphics.Restore(user);
                    else if (preset == "Lowest") Graphics.SetLowest(user, game);
                    else if (preset != null) Graphics.Apply(user, game, preset);
                    else throw new ArgumentException("unknown preset " + g);
                }
                catch (Exception x) { Log.Write("graphics " + g + " failed: " + x); code = 1; }
                Shutdown(code);
                return;
            }
            if (Arg("--install") is string ch) { _ = Headless.Install(settings, ch); return; }
            if (args.Contains("--rollback") || Arg("--spawn") != null || Arg("--report") != null || args.Contains("--others-off"))
            {
                int code = 0;
                try
                {
                    string game = BeamNG.FindGame(settings);
                    string user = BeamNG.FindUserFolder(settings, game);
                    var inst = new Installer(settings, user);
                    inst.Prune();
                    if (args.Contains("--rollback")) inst.Rollback();
                    if (args.Contains("--others-off")) Log.Write("others off: " + string.Join(", ", OtherMods.DisableAll(inst)));
                    if (Arg("--spawn") is string sp)
                    {
                        var list = Spawns.Read(inst);
                        Log.Write("spawn points: " + string.Join(", ", list.Select(p => p.Id + "=" + p.Label)));
                        if (list.Count == 0) code = 2;
                        else Spawns.Apply(user, sp == "last" ? list.Last().Id : sp);
                    }
                    if (Arg("--report") is string dir)
                    {
                        var r = Report.Make(settings, game, user, "test report from the build", true, dir);
                        Log.Write("report url: " + r.Url.Length + " characters");
                    }
                }
                catch (Exception x) { Log.Write("headless failed: " + x); code = 1; }
                Shutdown(code);
                return;
            }
            if (Arg("--board-sync") is string nick) { _ = BoardSync(settings, nick); return; }
            if (args.Contains("--update-only")) { _ = Headless.UpdateOnly(settings); return; }

            string shots = Arg("--screenshots");
            ShotMode = shots != null;
            if (!ShotMode)
            {
                single = new Mutex(true, @"Local\MagliasinaNG.Launcher", out bool first);
                if (!first)
                {
                    MessageBox.Show(T.Get("already.open"), "MagliasinaNG", MessageBoxButton.OK, MessageBoxImage.Information);
                    Shutdown();
                    return;
                }
            }

            var w = new MainWindow(settings);
            MainWindow = w;
            if (ShotMode)
            {
                _ = Screenshots.Run(w, shots, Arg("--shots"));
                return;
            }
            w.Show();
            _ = Start(w, settings);
        }

        /// <summary>First the launcher's own update (a few hundred KB, then a restart), then the map.</summary>
        /// <summary>`--board-sync nickname`: the leaderboard nickname and the times of the user folder, as the panel
        /// sends them; exit code 0 = no error. The build workflow runs it against the worker on the runner.</summary>
        async Task BoardSync(Settings settings, string nick)
        {
            int code = 0;
            try
            {
                string user = BeamNG.FindUserFolder(settings, BeamNG.FindGame(settings));
                string err = await Leaderboard.SetNickname(settings, nick);
                if (err != null) { Log.Write("board sync: nickname " + err); code = 2; }
                else
                {
                    settings.BoardSend = true;
                    var r = await Leaderboard.Sync(settings, user);
                    Log.Write($"board sync: sent {r.Sent}, kept {r.Kept}, refused {r.Refused} ({string.Join(", ", r.Reasons)}) error {r.Error ?? "none"}");
                    if (r.Error != null) code = 3;
                }
            }
            catch (Exception x) { Log.Write("board sync failed: " + x); code = 1; }
            Shutdown(code);
        }

        static async Task Start(MainWindow w, Settings s)
        {
            var upd = await SelfUpdate.Check(s, CancellationToken.None);
            if (upd != null && !BeamNG.Running())
            {
                w.ShowSelfUpdate(T.F("self.updating", upd.Item1.ToString(3)));
                try
                {
                    if (await SelfUpdate.Apply(s, upd.Item2, CancellationToken.None))
                    {
                        Current.Shutdown();
                        return;
                    }
                }
                catch (Exception e)
                {
                    Log.Write("self update: " + e);
                    w.ShowSelfUpdate(null);
                    MessageBox.Show(w, T.F("self.failed", e.Message), "MagliasinaNG", MessageBoxButton.OK, MessageBoxImage.Warning);
                }
                w.ShowSelfUpdate(null);
            }
            Stats.Send(s, "launcher_open");
            if (s.Stats && !s.StatsNoticeSeen) w.ShowStatsNotice(true);
            w.CheckCrashAtStart();
            await w.Refresh(afterStart: true);
        }

        void OnUnhandled(object sender, DispatcherUnhandledExceptionEventArgs e)
        {
            Log.Write("error: " + e.Exception);
            if (!ShotMode)
                MessageBox.Show(e.Exception.Message, "MagliasinaNG: " + T.Get("error"), MessageBoxButton.OK, MessageBoxImage.Error);
            e.Handled = true;
        }

        protected override void OnExit(ExitEventArgs e)
        {
            single?.Dispose();
            base.OnExit(e);
        }
    }

    /// <summary>The modes without a window, for the build workflow's tests on a real Windows runner.</summary>
    static class Headless
    {
        public static async Task Install(Settings s, string channel)
        {
            int code = 1;
            try
            {
                s.Channel = channel == "nightly" ? "nightly" : "stable";
                var gh = new GitHub(s.Repo);
                var r = GitHub.Pick(await gh.Releases(CancellationToken.None), s.Channel)
                        ?? throw new InvalidOperationException("no release for " + s.Channel);
                string game = BeamNG.FindGame(s);
                var inst = new Installer(s, BeamNG.FindUserFolder(s, game));
                inst.Prune();
                Log.Write($"headless install of {r.Tag} into {inst.Mods}");
                if (inst.Matches(r)) Log.Write("already installed: nothing to do");
                else if (await inst.Adopt(r, s.Channel == "nightly" ? Channel.Nightly : Channel.Stable, CancellationToken.None)) { }
                else
                {
                    int lastTenth = -1;
                    await inst.Install(r, s.Channel == "nightly" ? Channel.Nightly : Channel.Stable, p =>
                    {
                        int tenth = p.Total > 0 ? (int)(10 * p.Done / p.Total) : 0;
                        if (tenth != lastTenth || p.Phase != "download")
                        {
                            lastTenth = tenth;
                            Log.Write($"{p.Phase} {p.File}/{p.Files} {p.FileName} {p.Done}/{p.Total} {p.BytesPerSecond / 1048576:0.0} MB/s");
                        }
                    }, CancellationToken.None);
                }
                code = inst.Matches(r) ? 0 : 2;
                Log.Write($"headless install: {(code == 0 ? "done" : "NOT installed")}");
            }
            catch (Exception e) { Log.Write("headless install failed: " + e); }
            Application.Current.Shutdown(code);
        }

        public static async Task UpdateOnly(Settings s)
        {
            int code = 1;
            try
            {
                var upd = await SelfUpdate.Check(s, CancellationToken.None);
                if (upd == null) { Log.Write("no newer launcher"); code = 3; }
                else if (await SelfUpdate.Apply(s, upd.Item2, CancellationToken.None, "--after-update --exit")) code = 0;
            }
            catch (Exception e) { Log.Write("headless update failed: " + e); }
            Application.Current.Shutdown(code);
        }
    }
}
