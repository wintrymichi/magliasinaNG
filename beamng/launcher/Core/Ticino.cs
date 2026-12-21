using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>Ticino (experimental): all of Canton Ticino as one streamed level, the public pre-release
    /// "ticino-nightly" (ticino_publish.yml on branch ticino). Its own installer (installer_ticino.zip of that release:
    /// install_ticino.ps1, ~89 zips, ~52 GB, resumable, sha256 checked, helper, settings, desktop shortcut) does the
    /// work in a console window of its own; the launcher fetches it, starts it, and reads what it left in
    /// &lt;user&gt;\ticino_tools\install.json. Nothing of the Malcantone install is touched: the Ticino zips are ticino_*.zip.</summary>
    public static class Ticino
    {
        public const string Tag = "ticino-nightly";

        public sealed class Info
        {
            public string Tag, Base, Mode, Data, Installed;
        }

        public static string Tools(string user) => Path.Combine(user, "ticino_tools");

        /// <summary>What the Ticino installer wrote at its last full install, or null.</summary>
        public static Info Read(string user)
        {
            try
            {
                string f = Path.Combine(Tools(user), "install.json");
                if (!File.Exists(f)) return null;
                if (!(Settings.Json.DeserializeObject(File.ReadAllText(f)) is IDictionary<string, object> d)) return null;
                string S(string k) => d.TryGetValue(k, out var v) ? v as string : null;
                return new Info { Tag = S("tag"), Base = S("base"), Mode = S("mode"), Data = S("data"), Installed = S("installed") };
            }
            catch (Exception e) { Log.Write("ticino install.json: " + e.Message); return null; }
        }

        /// <summary>The level zips of the release (base and zones).</summary>
        public static List<Asset> Zips(Release r) => r.Assets
            .Where(a => a.Name.StartsWith("ticino_", StringComparison.OrdinalIgnoreCase) && a.Name.EndsWith(".zip", StringComparison.OrdinalIgnoreCase))
            .ToList();

        public static int Zones(Release r) => Zips(r)
            .Where(a => !a.Name.StartsWith("ticino_base_", StringComparison.OrdinalIgnoreCase))
            .Select(a => System.Text.RegularExpressions.Regex.Replace(a.Name, @"_\d+\.zip$", "", System.Text.RegularExpressions.RegexOptions.IgnoreCase))
            .Distinct(StringComparer.OrdinalIgnoreCase).Count();

        /// <summary>The installed base is the release's: install.json "base" is "&lt;name&gt;|&lt;sha256&gt;" of its first base zip.</summary>
        public static bool Current(Info i, Release r)
        {
            if (i == null || r == null || string.IsNullOrEmpty(i.Base)) return false;
            int bar = i.Base.IndexOf('|');
            if (bar < 0) return false;
            string name = i.Base.Substring(0, bar), sha = i.Base.Substring(bar + 1).ToLowerInvariant();
            var a = r.Assets.FirstOrDefault(x => string.Equals(x.Name, name, StringComparison.OrdinalIgnoreCase));
            return a != null && (a.Sha256 == null || a.Sha256 == sha);
        }

        static string InstallerDir => Path.Combine(Settings.Dir, "ticino_installer");

        /// <summary>Fetches installer_ticino.zip of the release and unpacks it; returns install_ticino.ps1.</summary>
        public static async Task<string> FetchInstaller(GitHub gh, Release r, CancellationToken ct)
        {
            var a = r.Assets.FirstOrDefault(x => x.Name == "installer_ticino.zip")
                    ?? throw new UserError(T.Get("ticino.noinstaller"));
            Directory.CreateDirectory(Settings.Dir);
            string zip = Path.Combine(Settings.Dir, "installer_ticino.zip");
            using (var resp = await gh.Open(a, 0, ct))
            using (var f = File.Create(zip))
                await resp.Content.CopyToAsync(f);
            if (Directory.Exists(InstallerDir)) Directory.Delete(InstallerDir, true);
            ZipFile.ExtractToDirectory(zip, InstallerDir);
            File.Delete(zip);
            string ps1 = Directory.GetFiles(InstallerDir, "install_ticino.ps1", SearchOption.AllDirectories).FirstOrDefault()
                         ?? throw new UserError(T.Get("ticino.noinstaller"));
            // the installer reads its release from release.txt beside it; -Tag below says the same
            Log.Write("ticino installer: " + ps1);
            return ps1;
        }

        static string Q(string v) => "'" + v.Replace("'", "''") + "'";

        /// <summary>Runs the installer in a console window of its own (it shows its own progress and can be stopped and
        /// started again: it goes on where it stopped). The window waits for Enter at the end so the player can read it.</summary>
        public static Process RunInstaller(string ps1, string user, string game, string folder, bool uninstall)
        {
            var args = new List<string> { "-Tag", Q(Tag), "-UserFolder", Q(user) };
            if (!string.IsNullOrEmpty(game)) { args.Add("-GameFolder"); args.Add(Q(game)); }
            if (uninstall) args.Add("-Uninstall");
            else
            {
                args.Add("-Mode"); args.Add("packs");
                if (!string.IsNullOrEmpty(folder)) { args.Add("-DataFolder"); args.Add(Q(folder)); }
            }
            string end = T.Get("ticino.console.end").Replace("'", "''");
            string cmd = "$host.UI.RawUI.WindowTitle = 'Ticino (experimental)'; try { & " + Q(ps1) + " " + string.Join(" ", args) +
                         " } catch { Write-Host $_ -ForegroundColor Red }; Write-Host ''; Read-Host '" + end + "'";
            var psi = new ProcessStartInfo("powershell.exe",
                "-NoProfile -ExecutionPolicy Bypass -Command \"" + cmd.Replace("\"", "\\\"") + "\"")
            { UseShellExecute = false, CreateNoWindow = false, WorkingDirectory = Path.GetDirectoryName(ps1) };
            Log.Write("ticino installer started: " + psi.Arguments);
            return Process.Start(psi);
        }

        /// <summary>The game in the Ticino with its streaming helper: the start_ticino.ps1 the installer put in
        /// &lt;user&gt;\ticino_tools (the same as the desktop shortcut "Start Ticino").</summary>
        public static Process Start(string user)
        {
            string ps1 = Path.Combine(Tools(user), "start_ticino.ps1");
            if (!File.Exists(ps1)) throw new UserError(T.Get("ticino.nostart"));
            var psi = new ProcessStartInfo("powershell.exe", "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + ps1 + "\"")
            { UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = Tools(user) };
            Log.Write("ticino started: " + ps1);
            return Process.Start(psi);
        }

        /// <summary>Free bytes on the disk of a folder (the first existing parent).</summary>
        public static long Free(string folder)
        {
            try
            {
                string root = Path.GetPathRoot(Path.GetFullPath(folder));
                return new DriveInfo(root).AvailableFreeSpace;
            }
            catch { return -1; }
        }
    }
}
