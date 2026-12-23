using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>The launcher updates itself from the GitHub release "launcher" (launcher.yml puts MagliasinaNG.exe and
    /// launcher_version.txt there): a check reads the few bytes of the version file; a newer exe is downloaded, its
    /// sha256 checked, the running exe renamed to .old (Windows lets a running exe be renamed, not overwritten), the new
    /// one put in its place and started; it deletes the .old.</summary>
    public static class SelfUpdate
    {
        public const string ExeAsset = "MagliasinaNG.exe";
        public const string VersionAsset = "launcher_version.txt";

        /// <summary>The newer version and its exe on GitHub, or null.</summary>
        public static async Task<Tuple<Version, Asset>> Check(Settings s, CancellationToken ct)
        {
            try
            {
                var rel = await new GitHub(s.Repo).ByTag(Tag, ct);
                var vf = rel?.Assets.FirstOrDefault(a => a.Name == VersionAsset);
                var exe = rel?.Assets.FirstOrDefault(a => a.Name == ExeAsset);
                if (vf == null || exe == null) return null;
                string text = (await new GitHub(s.Repo).Text(vf, ct)).Trim();
                if (!Version.TryParse(text, out var v)) return null;
                Log.Write($"launcher on GitHub: {v}, this one: {Current}");
                return Three(v) > Current ? Tuple.Create(Three(v), exe) : null;
            }
            catch (Exception e) { Log.Write("launcher update check: " + e.Message); return null; }
        }

        /// <summary>The release the launcher updates from: "launcher"; MAGLIASINA_LAUNCHER_TAG for the build's tests.</summary>
        static string Tag => Environment.GetEnvironmentVariable("MAGLIASINA_LAUNCHER_TAG") is string t && t.Length > 0 ? t : GitHub.LauncherTag;

        /// <summary>This launcher's version; MAGLIASINA_PRETEND_VERSION makes it take itself for an older one (test).</summary>
        public static Version Current =>
            Environment.GetEnvironmentVariable("MAGLIASINA_PRETEND_VERSION") is string p && Version.TryParse(p, out var v) ? Three(v) : Three(App.Version);

        static Version Three(Version v) => new Version(v.Major, v.Minor, Math.Max(0, v.Build));

        /// <summary>Downloads and puts the new exe in place, then starts it. True: this process must close now.
        /// <paramref name="args"/>: what the new one is started with ("--after-update --exit" closes it at once: headless).</summary>
        public static async Task<bool> Apply(Settings s, Asset exe, CancellationToken ct, string args = "--after-update",
            Action<long, long> progress = null)
        {
            string me = Process.GetCurrentProcess().MainModule.FileName;
            string dir = Path.GetDirectoryName(me);
            string fresh = Path.Combine(dir, ExeAsset + ".new");
            string old = me + ".old";
            using (var r = await new GitHub(s.Repo).Open(exe, 0, ct))
            using (var src = await r.Content.ReadAsStreamAsync())
            using (var dst = File.Create(fresh))
            {
                var buf = new byte[1 << 16];
                long done = 0;
                int n;
                while ((n = await src.ReadAsync(buf, 0, buf.Length, ct)) > 0)
                {
                    await dst.WriteAsync(buf, 0, n, ct);
                    done += n;
                    progress?.Invoke(done, exe.Size);
                }
            }
            if (exe.Sha256 != null)
            {
                string got;
                using (var sha = SHA256.Create())
                using (var f = File.OpenRead(fresh))
                    got = string.Concat(sha.ComputeHash(f).Select(b => b.ToString("x2")));
                if (got != exe.Sha256)
                {
                    File.Delete(fresh);
                    throw new InvalidDataException("sha256");
                }
            }
            if (File.Exists(old)) File.Delete(old);
            File.Move(me, old);
            try { File.Move(fresh, me); }
            catch
            {
                File.Move(old, me);      // put the running one back
                throw;
            }
            var psi = new ProcessStartInfo(me, args) { UseShellExecute = false, WorkingDirectory = dir };
            psi.EnvironmentVariables.Remove("MAGLIASINA_PRETEND_VERSION");
            Process.Start(psi);
            Log.Write("launcher updated: the new one starts");
            return true;
        }

        /// <summary>At start: the exe left by the last update goes (it may still be closing for a moment).</summary>
        public static void CleanUp()
        {
            try
            {
                string me = Process.GetCurrentProcess().MainModule.FileName;
                foreach (var f in new[] { me + ".old", Path.Combine(Path.GetDirectoryName(me), ExeAsset + ".new") })
                    for (int i = 0; i < 10 && File.Exists(f); i++)
                    {
                        try { File.Delete(f); }
                        catch { Thread.Sleep(300); }
                    }
            }
            catch { /* next start */ }
        }
    }
}
