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
    /// MagliasinaNG.exe --graphics lowest|low|normal|ultra|ram16|recommended|restore   a graphics preset (launcher.yml)
    /// MagliasinaNG.exe --rollback                      back to the kept previous version (launcher.yml)
    /// MagliasinaNG.exe --spawn &lt;id&gt;                    lists the installed map's spawn points, sets one (launcher.yml)
    /// MagliasinaNG.exe --report &lt;folder&gt;               the problem report zip into the folder, no browser (launcher.yml)
    /// MagliasinaNG.exe --others-off                    turns the other mods that change the map off (launcher.yml)
    /// MagliasinaNG.exe --board-sync &lt;nickname&gt;          sets the nickname and sends the game's times (launcher.yml)
    /// MagliasinaNG.exe --online-test [cache folder]    the BeamMP reply parser, the live server (log only), the cache (launcher.yml)
    /// MagliasinaNG.exe --ticino-tab on|off             shows or hides the Ticino on this PC (Settings.TicinoHidden), then exits
    /// MagliasinaNG.exe --ticino-play                   the Ticino with its mods on, as the tab's Play (launcher.yml)
    /// MagliasinaNG.exe --ticino-watch &lt;pid&gt;            waits for that game to end, turns the Ticino mods off (TicinoMods.cs)
    /// MagliasinaNG.exe --ticino-spawn &lt;id&gt;|default    where the Ticino starts, as the box beside Play (launcher.yml)
    /// MagliasinaNG.exe --ticino-off                    the Ticino mods off, as at every start (launcher.yml)
    /// MagliasinaNG.exe --perf-sync | --perf-off        the performance data: the mod in place and what waits sent; the no (launcher.yml)
    /// MagliasinaNG.exe --fast-play                     the map with the other mods off, as «Play» with fast start (launcher.yml)
    /// MagliasinaNG.exe --mods-watch &lt;pid&gt;              waits for that game to end, turns those mods on again (FastStart.cs)
    /// MagliasinaNG.exe --mods-restore                  turns them on again, as at every start (launcher.yml)
    /// MagliasinaNG.exe --beaten-check                  logs who beat the player's times since the last look (launcher.yml)
    /// MagliasinaNG.exe --photo-card &lt;picture&gt;          the pictures for Instagram (launcher.yml)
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
                || Arg("--board-sync") != null || args.Contains("--online-test") || args.Any(a => a.StartsWith("--ticino-") || a.StartsWith("--mods-") || a.StartsWith("--perf-")) || args.Contains("--fast-play")
                || args.Contains("--beaten-check") || args.Contains("--diary-check") || Arg("--photo-card") != null || Arg("--cleanup") != null) Stats.Off = true;

            if (Arg("--ticino-tab") is string tab)
            {
                settings.TicinoHidden = tab == "off";
                settings.Save();
                Log.Write("ticino tab: " + (settings.TicinoHidden ? "hidden" : "shown"));
                Shutdown(0);
                return;
            }

            if (args.Contains("--ticino-play") || args.Contains("--ticino-off") || Arg("--ticino-watch") != null || Arg("--ticino-spawn") != null)
            {
                int code = 0;
                try
                {
                    string user = BeamNG.FindUserFolder(settings, BeamNG.FindGame(settings));
                    if (Arg("--ticino-watch") is string pid) TicinoMods.Watch(user, int.Parse(pid));
                    else if (Arg("--ticino-spawn") is string at)
                    {
                        settings.TicinoSpawn = at == "default" ? null : at;
                        settings.Save();
                        var list = TicinoSpawns.Read(Ticino.Places(user, settings.TicinoFolder));
                        Log.Write($"ticino start: {list.Pick(at)?.Id ?? "none"} = {list.Pick(at)?.Label}");
                        TicinoSpawns.Apply(user, list, at);
                    }
                    else if (args.Contains("--ticino-play")) TicinoMods.Play(user);
                    else TicinoMods.Off(user);
                }
                catch (Exception x) { Log.Write("ticino mods failed: " + x); code = 1; }
                Shutdown(code);
                return;
            }

            if (args.Contains("--fast-play") || args.Contains("--mods-restore") || Arg("--mods-watch") != null)
            {
                int code = 0;
                try
                {
                    if (Arg("--mods-watch") is string pid) FastStart.Watch(int.Parse(pid));
                    else if (args.Contains("--mods-restore")) FastStart.RestoreIfIdle();
                    else
                    {
                        string game = BeamNG.FindGame(settings);
                        FastStart.Off(settings, BeamNG.FindUserFolder(settings, game));
                        FastStart.StartWatch(BeamNG.Start(settings, game));
                    }
                }
                catch (Exception x) { Log.Write("fast start failed: " + x); code = 1; }
                Shutdown(code);
                return;
            }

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
                    if (g == "recommended")
                    {
                        var pc = Pc.Read();
                        g = Advice.For(pc) ?? throw new InvalidOperationException("no advice for this PC");
                        Log.Write($"recommended graphics for {pc.Best.Name}, {Pc.Gb(pc.Best.Vram)}, RAM {Pc.Gb(pc.Ram)}: {g}");
                    }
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
            // `--cleanup list|<keys with commas>`: what the clean-up finds, or deletes those (the build's test)
            if (Arg("--cleanup") is string keys)
            {
                int code = 0;
                try
                {
                    string user = BeamNG.FindUserFolder(settings, BeamNG.FindGame(settings));
                    var inst = new Installer(settings, user);
                    var found = Cleanup.Find(settings, inst, user, false);
                    foreach (var i in found) Log.Write($"clean-up found {i.Key}: {i.Size} bytes{(i.Suggested ? ", suggested" : "")}");
                    if (keys != "list") Log.Write($"clean-up freed {Cleanup.Delete(found.Where(i => keys.Split(',').Contains(i.Key)), settings, inst, user)} bytes");
                    foreach (var p in Checks.Run(settings, Pc.Read(), user)) Log.Write($"check: {p.Key}{(p.Serious ? ", serious" : "")}: {p.Text}");
                }
                catch (Exception x) { Log.Write("clean-up failed: " + x); code = 1; }
                Shutdown(code);
                return;
            }
            if (Arg("--photo-card") is string pic)
            {
                int code = 0;
                try { Photos.ForInstagram(pic, 1350); Photos.ForInstagram(pic, 1920); }
                catch (Exception x) { Log.Write("photo card failed: " + x); code = 1; }
                Shutdown(code);
                return;
            }
            if (args.Contains("--beaten-check"))
            {
                _ = Task.Run(async () =>
                {
                    int code = 0;
                    try { Log.Write("beaten check: " + (await Notices.Check(settings, BeamNG.FindUserFolder(settings, BeamNG.FindGame(settings)))).Count); }
                    catch (Exception x) { Log.Write("beaten check failed: " + x); code = 1; }
                    Dispatcher.Invoke(() => Shutdown(code));
                });
                return;
            }
            if (args.Contains("--diary-check")) { _ = DiaryCheck(settings); return; }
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
                        if (list.Count > 0) Log.Write("spawn picture: " + (Spawns.Picture(list.Last())?.Length ?? 0) + " bytes");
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
            if (args.Contains("--perf-sync") || args.Contains("--perf-off")) { _ = PerfRun(settings, args.Contains("--perf-off")); return; }
            if (args.Contains("--online-test")) { _ = OnlineTest.Run(settings, Arg("--online-test")); return; }
            if (Arg("--ticino-zones") is string towns) { _ = Headless.TicinoZones(settings, towns); return; }
            if (Arg("--ticino-install") is string stop) { _ = Headless.TicinoInstall(settings, stop); return; }
            if (args.Contains("--update-only")) { _ = Headless.UpdateOnly(settings); return; }

            string shots = Arg("--screenshots");
            ShotMode = shots != null;
            if (!ShotMode)
            {
                single = new Mutex(true, @"Local\MagliasinaNG.Launcher", out bool first);
                if (!first && args.Any(Link.Is))
                {
                    Link.ToRunning();
                    Shutdown();
                    return;
                }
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
            Link.Register();
            Link.Listen(() => Dispatcher.BeginInvoke(new Action(w.OpenOnline)));
            if (args.Any(Link.Is)) w.OpenOnline();
            _ = Start(w, settings);
        }

        /// <summary>`--perf-sync`: the mod in place, the sessions of the game's file sent, as the window's timer does;
        /// `--perf-off`: what a no does. Exit code 0 = nothing left to send.</summary>
        async Task PerfRun(Settings settings, bool off)
        {
            int code = 0;
            try
            {
                string game = BeamNG.FindGame(settings), user = BeamNG.FindUserFolder(settings, game);
                if (off) Perf.Answer(settings, user, false);
                else
                {
                    Perf.Prepare(settings, user);
                    Perf.Collect(settings, user, game);
                    code = await Perf.Send(settings) ? 0 : 3;
                }
            }
            catch (Exception x) { Log.Write("perf run failed: " + x); code = 1; }
            Shutdown(code);
        }

        /// <summary>`--diary-check`: what the diary of the user folder says, in the log, and the Discord status it gives, for
        /// 2 seconds (the build's test plays Discord).</summary>
        async Task DiaryCheck(Settings settings)
        {
            int code = 0;
            try
            {
                string user = BeamNG.FindUserFolder(settings, BeamNG.FindGame(settings));
                Diary.Prepare(settings, user);
                var now = Diary.Driving(user);
                Log.Write("diary now: " + (now == null ? "nothing" : now.Level + ", " + now.Place));
                var t = Diary.Statistics(user, DateTime.Today);
                Log.Write($"diary totals: {t.Seconds:0} s, {t.Metres:0} m, {t.TopKmh:0} km/h, {t.Days} days, today {t.Last[13] * 3600:0} s");
                foreach (var m in Diary.Marks(user))
                {
                    Log.Write($"diary mark {m.Id}: picture {m.Picture != null}, link {Diary.IssueUrl(settings, m, "test").Length} characters");
                    Log.Write(Diary.Facts(settings, m));
                }
                if (now != null && settings.DiscordStatus)
                    using (var d = new Discord())
                    {
                        await d.Show(T.F("discord.near", now.Place), MagliasinaLauncher.MainWindow.LevelName(now.Level), DateTime.UtcNow);
                        await d.Show(T.F("discord.near", now.Place + " 2"), MagliasinaLauncher.MainWindow.LevelName(now.Level), DateTime.UtcNow);
                        await Task.Delay(500);
                    }
                if (Diary.Marks(user).FirstOrDefault() is Diary.Mark last) { Diary.Remove(user, last); Log.Write("diary marks left: " + Diary.Marks(user).Count); }
            }
            catch (Exception x) { Log.Write("diary check failed: " + x); code = 1; }
            Shutdown(code);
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
            w.AskSafety();
            var upd = await SelfUpdate.Check(s, CancellationToken.None);
            if (upd != null && !BeamNG.Running())
            {
                w.ShowSelfUpdate(T.F("self.updating", upd.Item1.ToString(3)));
                try
                {
                    var speed = new Speed();
                    if (await SelfUpdate.Apply(s, upd.Item2, CancellationToken.None, progress: (done, total) =>
                        {
                            speed.Track(done);
                            w.ShowSelfUpdateProgress(done, total, speed);
                        }))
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
            w.AskPerf();
            await w.Refresh(afterStart: true);
            w.OfferAdvice();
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

        /// <summary>`--ticino-zones lugano,locarno`: which zones and how many bytes that choice is, in the log.</summary>
        public static async Task TicinoZones(Settings s, string towns)
        {
            int code = 1;
            try
            {
                string user = BeamNG.FindUserFolder(s, BeamNG.FindGame(s));
                var r = await new GitHub(s.Repo).ByTag(Ticino.TagFor(s), CancellationToken.None) ?? throw new InvalidOperationException("no release " + Ticino.TagFor(s));
                var places = Ticino.Places(user, s.TicinoFolder);
                var zones = Ticino.ZonesFor(r, towns, places);
                var zips = Ticino.Zips(r, zones);
                Log.Write($"ticino zones: {(zones == null ? "all" : string.Join(",", zones))}");
                Log.Write($"ticino zips: {zips.Count}, {zips.Sum(a => a.Size)} bytes, missing {zips.Where(a => !Ticino.There(places, a.Name, a.Size)).Sum(a => a.Size)}");
                Log.Write($"ticino release: {r.Tag}, installed {Ticino.Read(user)?.Tag ?? "none"}, current {Ticino.Current(Ticino.Read(user), r, user, s.TicinoFolder)}");
                code = 0;
            }
            catch (Exception e) { Log.Write("ticino zones: " + e.Message); }
            Application.Current.Shutdown(code);
        }

        /// <summary>`--ticino-install 0|seconds`: the Ticino's installer without a window, stopped after that many
        /// seconds (0: to its end). Exit code 0 done, 5 stopped.</summary>
        public static async Task TicinoInstall(Settings s, string stopAfter)
        {
            int code = 1;
            try
            {
                string game = BeamNG.FindGame(s), user = BeamNG.FindUserFolder(s, game);
                var gh = new GitHub(s.Repo);
                var r = await gh.ByTag(Ticino.TagFor(s), CancellationToken.None) ?? throw new InvalidOperationException("no release " + Ticino.TagFor(s));
                string ps1 = await Ticino.FetchInstaller(gh, r, CancellationToken.None);
                var run = new TicinoInstall(user, s.TicinoFolder, r,
                    Ticino.CanChoose(ps1) ? Ticino.ZonesFor(r, s.TicinoTowns, Ticino.Places(user, s.TicinoFolder)) : null);
                var stop = new CancellationTokenSource();
                if (int.TryParse(stopAfter, out int sec) && sec > 0) stop.CancelAfter(TimeSpan.FromSeconds(sec));
                string last = "";
                int tick = 0;
                await run.Run(ps1, game, s.TicinoFolder, false, p =>
                {
                    string key = p.Phase + p.File;
                    if (key == last && ++tick % 5 != 0) return;
                    last = key;
                    Log.Write($"ticino progress: {p.Phase} {p.File}/{p.Files} {p.FileName} {p.Done}/{p.Total} left {p.Left} | {Speed.Text(p.BytesPerSecond, p.Mean, p.Left)}");
                }, stop.Token, gh);
                Log.Write($"ticino: exit {run.ExitCode}, failed {run.Failed}, error {run.Error ?? "none"}, current {Ticino.Current(Ticino.Read(user), r, user, s.TicinoFolder)}");
                code = run.ExitCode == 0 && Ticino.Current(Ticino.Read(user), r, user, s.TicinoFolder) ? 0 : 2;
            }
            catch (OperationCanceledException) { code = 5; }
            catch (Exception e) { Log.Write("headless ticino failed: " + e); }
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

    /// <summary>`--online-test [cache folder]`: the parser of the BeamMP server's reply with a canned answer, the cache
    /// names, the live official server (logged only: it may be off), and with a folder the BeamMP cache prepared from the
    /// installed zips of launcher.json, twice. Exit code 0 = every check passed.</summary>
    static class OnlineTest
    {
        public static async Task Run(Settings s, string cache)
        {
            var bad = new System.Collections.Generic.List<string>();
            void Check(bool ok, string what) { if (!ok) bad.Add(what); }
            try
            {
                var json = System.Text.Encoding.UTF8.GetBytes(MainWindow.SampleReply);
                var reply = BitConverter.GetBytes(json.Length).Concat(json).ToArray();
                var i = BeamMP.Parse(reply);
                Check(i.Online && i.Name == "Wintry BeamMP Server", "name: " + i.Name);
                Check(i.Players == 3 && i.MaxPlayers == 2000, $"players {i.Players}/{i.MaxPlayers}");
                Check(string.Join(",", i.PlayerNames) == "michi,Pilota_Lugano,AgnoRacer", "player names: " + string.Join(",", i.PlayerNames));
                Check(i.Mods.Count == 5 && i.Mods[0] == "G_Class_modland", "mods: " + string.Join(",", i.Mods));
                Check(i.MapMods.Count == 1 && i.MapMods[0] == "magliaso_pura_v3.1.1", "map mods: " + string.Join(",", i.MapMods));
                Check(i.MapVersion == "v3.1.1", "map version: " + i.MapVersion);
                Check(i.Version == "3.9.3" && i.ModsTotalSize == 1824148806, $"version {i.Version} size {i.ModsTotalSize}");
                var two = BeamMP.ParseJson("{\"modlist\":\"/magliaso_pura_v3.4;/magliaso_pura_v3.4_skin;\",\"players\":\"0\",\"playerslist\":\"\"}");
                Check(two.MapVersion == "v3.4" && two.MapMods.Count == 2 && two.PlayerNames.Count == 0, "v3.4 + skin: " + two.MapVersion + " " + two.MapMods.Count);
                Check(BeamMP.Parse(new byte[] { 0, 0, 0, 0 }).Online, "empty reply (information packet off)");
                bool threw = false;
                try { BeamMP.Parse(new byte[] { 50, 0, 0, 0, 123 }); } catch (FormatException) { threw = true; }
                Check(threw, "a cut reply was not refused");
                Check(BeamMP.CacheName("magliaso_pura_v3.4.zip", "ABCDEF0123456789") == "magliaso_pura_v3.4-abcdef01.zip", "cache name");
                Log.Write("online test: parser " + (bad.Count == 0 ? "ok" : "FAILED"));

                // the player's name
                foreach (var good in new[] { "michi", "Pilota_Lugano", "Agno-Racer.7", "Zoë 42", "abc", new string('x', 20) })
                    Check(BeamMP.NameProblem(good) == null, "name refused: " + good);
                foreach (var nope in new[] { "", "   ", "ab", new string('x', 21), " michi", "michi ", "mi  chi", "mi;chi", "<b>", "a\"b", "x/y" })
                    Check(BeamMP.NameProblem(nope) != null, "name accepted: [" + nope + "]");

                // the join request and our in-game mod, in a made-up user folder
                string usr = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "mng_online_" + Guid.NewGuid().ToString("N").Substring(0, 8));
                string mods2 = System.IO.Path.Combine(usr, "mods");
                System.IO.Directory.CreateDirectory(mods2);
                System.IO.File.WriteAllText(System.IO.Path.Combine(mods2, "db.json"),
                    "{\"header\":{\"version\":1},\"mods\":{\"magliasina_online\":{\"active\":false,\"dirname\":\"/mods/\",\"filename\":\"magliasina_online.zip\",\"modname\":\"magliasina_online\"},"
                    + "\"multiplayermagliasina_online\":{\"active\":false,\"dirname\":\"/mods/multiplayer/\",\"filename\":\"magliasina_online.zip\"}}}");
                BeamMP.PrepareJoin(usr, "Wintry BeamMP Server", "michi", true, "it");
                string rq = BeamMP.RequestPath(usr);
                Check(rq.EndsWith(@"settings\magliasina\online_request.json"), "request path: " + rq);
                var d = System.IO.File.Exists(rq) ? Settings.Json.DeserializeObject(System.IO.File.ReadAllText(rq)) as System.Collections.Generic.Dictionary<string, object> : null;
                Check(d != null, "no request written");
                if (d != null)
                {
                    long age = DateTimeOffset.UtcNow.ToUnixTimeSeconds() - Convert.ToInt64(d["created"]);
                    Check(Convert.ToInt32(d["version"]) == 1 && (string)d["host"] == BeamMP.Host && Convert.ToInt32(d["port"]) == BeamMP.Port
                          && (string)d["player"] == "michi" && (bool)d["guest"] && (string)d["lang"] == "it" && age >= 0 && age < 60,
                          "request content: " + System.IO.File.ReadAllText(rq));
                }
                string zip = System.IO.Path.Combine(mods2, BeamMP.JoinModZip);
                using (var z = System.IO.Compression.ZipFile.OpenRead(zip))
                {
                    var names = z.Entries.Select(x => x.FullName).OrderBy(x => x).ToList();
                    Check(string.Join(",", names) == "lua/ge/extensions/magliasinaOnline.lua,scripts/magliasina_online/modScript.lua", "mod entries: " + string.Join(",", names));
                    string lua = new System.IO.StreamReader(z.GetEntry("lua/ge/extensions/magliasinaOnline.lua").Open()).ReadToEnd();
                    Check(lua.Contains("MPCoreNetwork.connectToServer(") && lua.Contains("/settings/magliasina/online_request.json"), "the Lua in the mod is not the join extension");
                    string ms = new System.IO.StreamReader(z.GetEntry("scripts/magliasina_online/modScript.lua").Open()).ReadToEnd();
                    Check(ms.Contains("load(\"magliasinaOnline\")"), "modScript does not load the extension");
                }
                string db = System.IO.File.ReadAllText(System.IO.Path.Combine(mods2, "db.json"));
                Check(db.Contains("\"magliasina_online\":{\"active\":true"), "mod not turned on in db.json: " + db);
                Check(db.Contains("\"multiplayermagliasina_online\":{\"active\":false"), "a BeamMP session copy was turned on: " + db);
                var stamp = System.IO.File.GetLastWriteTimeUtc(zip);
                System.Threading.Thread.Sleep(1100);
                string again = BeamMP.PrepareJoinMod(mods2);
                Check(again.StartsWith("zip unchanged") && again.EndsWith("already on") && System.IO.File.GetLastWriteTimeUtc(zip) == stamp, "second prepare: " + again);
                // a normal «Play» removes a request that was never used
                BeamMP.ClearJoinRequest(usr);
                Check(!System.IO.File.Exists(rq), "request not removed");
                try { System.IO.Directory.Delete(usr, true); } catch { /* temp */ }
                Log.Write("online test: name, join request and mod " + (bad.Count == 0 ? "ok" : "FAILED"));

                // files that are not BeamMP's launcher are refused (this unsigned exe, a text file)
                string me = System.Reflection.Assembly.GetExecutingAssembly().Location;
                string why = BeamMP.CheckLauncherFile(me, null);
                Check(why != null, "this launcher passed as BeamMP's");
                Log.Write("online test: this exe as BeamMP's launcher: " + why);
                string txt = System.IO.Path.Combine(System.IO.Path.GetTempPath(), "mng_not_an_exe.exe");
                System.IO.File.WriteAllText(txt, new string('x', 300000));
                Check(BeamMP.CheckLauncherFile(txt, null) != null, "a text file passed as BeamMP's launcher");
                System.IO.File.Delete(txt);

                // BeamMP's launcher from BeamMP's own update channel: downloaded and checked (sha256, signature, BeamMP's
                // certificate). Not reached: logged only. Reached but refused: a failure.
                if (Environment.GetEnvironmentVariable("MAGLIASINA_BEAMMP_INSTALL") is string idir && idir.Length > 0)
                {
                    try
                    {
                        long last = 0;
                        string exe = await BeamMP.InstallLauncher(idir, (n, t) => last = n, CancellationToken.None);
                        Check(System.IO.File.Exists(exe) && BeamMP.CheckLauncherFile(exe, null) == null, "installed launcher does not check: " + exe);
                        Log.Write($"online test: BeamMP launcher installed from {BeamMP.OfficialExeUrl}: {exe}, {last} bytes");
                    }
                    catch (System.Net.Http.HttpRequestException x) { Log.Write("online test: BeamMP's site not reached (" + x.GetBaseException().Message + ")"); }
                    catch (TaskCanceledException) { Log.Write("online test: BeamMP's site did not answer in time"); }
                    catch (Exception x) { bad.Add("BeamMP launcher install: " + x.Message); }
                }

                // the live server: only logged (it may be off, or this PC may not reach it)
                var live = await BeamMP.Query();
                Log.Write(live.Online
                    ? $"online test: live server {BeamMP.Address} online, {live.PingMs} ms, \"{live.Name}\", BeamMP-Server {live.Version}, players {live.Players}/{live.MaxPlayers} ({string.Join(", ", live.PlayerNames)}), mods {string.Join(", ", live.Mods)}, map {live.MapVersion ?? "none"}"
                    : $"online test: live server {BeamMP.Address} offline ({live.Error})");

                if (!string.IsNullOrEmpty(cache))
                {
                    string user = BeamNG.FindUserFolder(s, BeamNG.FindGame(s));
                    string mods = BeamNG.Mods(user);
                    var names = s.InstalledFiles.Select(f => System.IO.Path.GetFileNameWithoutExtension(f.Name)).ToList();
                    // the zips whose bytes are the release's (the workflow installs one with a wrong sha256 on purpose)
                    var good = s.InstalledFiles.Where(f => BeamMP.Sha256(System.IO.Path.Combine(mods, f.Name), CancellationToken.None) == f.Sha256).ToList();
                    Check(good.Count > 0 && good.Count < names.Count, $"test data: {good.Count} intact zips of {names.Count}");
                    // a stale version of the map in the cache goes, another mod with the same name pattern stays
                    string stale = System.IO.Path.Combine(cache, "magliaso_pura_v0.1-deadbeef.zip");
                    string other = System.IO.Path.Combine(cache, "othermod-12345678.zip");
                    System.IO.Directory.CreateDirectory(cache);
                    System.IO.File.WriteAllText(stale, "old");
                    System.IO.File.WriteAllText(other, "other");
                    var files = s.InstalledFiles.Select(f => new InstalledFile { Name = f.Name, Size = f.Size, Sha256 = f.Sha256 }).ToList();
                    var r1 = BeamMP.PrepareCache(files, mods, cache, names.Concat(new[] { "magliaso_pura_v0.0" }), null, CancellationToken.None);
                    Check(r1.Copied.Count == good.Count, $"first prepare: copied {r1.Copied.Count} of {good.Count} (already {r1.Already.Count})");
                    Check(r1.Damaged.Count == names.Count - good.Count, $"damaged zips not left out: {string.Join(", ", r1.Damaged)}");
                    Check(r1.Missing.Count == 1, "a version not installed was not left out");
                    Check(!System.IO.File.Exists(stale) && r1.Removed.Contains("magliaso_pura_v0.1-deadbeef.zip"), "the stale map version was not removed");
                    Check(System.IO.File.Exists(other), "another mod was removed");
                    foreach (var f in s.InstalledFiles)
                    {
                        string c = System.IO.Path.Combine(cache, BeamMP.CacheName(f.Name, f.Sha256));
                        var ci = new System.IO.FileInfo(c);
                        if (good.Contains(f))
                        {
                            Check(ci.Exists && ci.Length == f.Size, "not in the cache: " + ci.Name);
                            Check(BeamMP.LinkCount(c) == 1, "a hard link, not a copy: " + ci.Name);
                        }
                        else Check(!ci.Exists, "a damaged zip went into the cache: " + ci.Name);
                    }
                    var r2 = BeamMP.PrepareCache(files, mods, cache, names, null, CancellationToken.None);
                    Check(r2.Already.Count == good.Count && r2.Copied.Count == 0, $"second prepare: already {r2.Already.Count}, copied {r2.Copied.Count}");
                    // the cache copy is not the installed zip: writing into it leaves the installed one as it was
                    var g = good[0];
                    string gc = System.IO.Path.Combine(cache, BeamMP.CacheName(g.Name, g.Sha256));
                    using (var w = new System.IO.FileStream(gc, System.IO.FileMode.Truncate)) w.WriteByte(1);
                    Check(new System.IO.FileInfo(System.IO.Path.Combine(mods, g.Name)).Length == g.Size, "truncating the cached copy truncated the installed zip");
                    var r3 = BeamMP.PrepareCache(files, mods, cache, names, null, CancellationToken.None);
                    Check(r3.Copied.Contains(BeamMP.CacheName(g.Name, g.Sha256)), "a cut cache entry was not copied again");
                }
            }
            catch (Exception x) { bad.Add("exception: " + x); }
            foreach (var b in bad) Log.Write("online test FAIL: " + b);
            Log.Write("online test: " + (bad.Count == 0 ? "ok" : bad.Count + " failures"));
            Application.Current.Shutdown(bad.Count == 0 ? 0 : 1);
        }
    }
}
