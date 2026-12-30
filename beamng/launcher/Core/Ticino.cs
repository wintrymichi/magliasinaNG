using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>Ticino (experimental): all of Canton Ticino as one streamed level, the public pre-release
    /// "ticino-nightly" (ticino_publish.yml on branch ticino), or, when the player asks for the Ticino's nightly in Settings,
    /// the untested build on the pre-release "ticino-next" (1.24). Its own installer (installer_ticino.zip of that release:
    /// install_ticino.ps1, ~89 zips, ~52 GB, resumable, sha256 checked, helper, settings, desktop shortcut) does the
    /// work without a window (TicinoInstall.cs shows its progress); the launcher fetches it, starts it, and reads what it left in
    /// &lt;user&gt;\ticino_tools\install.json. Nothing of the Malcantone install is touched: the Ticino zips are ticino_*.zip.</summary>
    public static class Ticino
    {
        /// <summary>What every player gets: the tag's name is older than the two channels.</summary>
        public static readonly string StableTag = TagOr("MAGLIASINA_TICINO_TAG", "ticino-nightly");
        /// <summary>The untested build. There may be none: then the release is not found.</summary>
        public static readonly string NightlyTag = TagOr("MAGLIASINA_TICINO_NIGHTLY_TAG", "ticino-next");

        // the build's tests have drafts of their own
        static string TagOr(string variable, string tag) => Environment.GetEnvironmentVariable(variable) is string t && t.Length > 0 ? t : tag;

        public static string TagFor(Settings s) => s.TicinoChannel == "nightly" ? NightlyTag : StableTag;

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

        public static int Zones(Release r) => Zones(Zips(r));

        public static int Zones(IEnumerable<Asset> zips) => zips.Select(a => ZoneOf(a.Name)).Where(z => z != "base")
            .Distinct(StringComparer.OrdinalIgnoreCase).Count();

        static readonly Regex ZipName = new Regex(@"^ticino_(.+)_\d+\.zip$", RegexOptions.IgnoreCase);

        /// <summary>"ti_1_0" of ticino_ti_1_0_2.zip, "base" of ticino_base_1.zip.</summary>
        internal static string ZoneOf(string zip)
        {
            var m = ZipName.Match(zip);
            return m.Success ? m.Groups[1].Value.ToLowerInvariant() : zip.ToLowerInvariant();
        }

        /// <summary>A town the player can choose and the zones it lies in (column, row; a zone is 7.7 km wide).</summary>
        public sealed class Town
        {
            public readonly string Key, Name;
            public readonly int[][] At;
            public Town(string key, string name, params int[][] at) { Key = key; Name = name; At = at; }
        }

        static int[] Z(int column, int row) => new[] { column, row };

        /// <summary>From the level's own spawn points (spawn_names.json of the release), south to north.</summary>
        public static readonly Town[] Towns =
        {
            new Town("chiasso", "Chiasso", Z(2, -3)),
            new Town("mendrisio", "Mendrisio", Z(1, -2)),
            new Town("malcantone", "Agno, Ponte Tresa", Z(0, 0), Z(0, -1)),
            new Town("lugano", "Lugano", Z(1, 0)),
            new Town("locarno", "Locarno, Ascona", Z(-1, 2)),
            new Town("bellinzona", "Bellinzona", Z(1, 3)),
            new Town("cevio", "Cevio", Z(-3, 4)),
            new Town("biasca", "Biasca", Z(1, 5)),
            new Town("faido", "Faido", Z(-1, 7)),
            new Town("olivone", "Olivone", Z(0, 7)),
            new Town("airolo", "Airolo", Z(-3, 7)),
        };

        /// <summary>The towns of a saved choice ("lugano,locarno"); none of them known: an empty list, everything.</summary>
        public static List<Town> Chosen(string towns)
        {
            var keys = (towns ?? "").Split(',').Select(k => k.Trim()).ToList();
            return Towns.Where(t => keys.Contains(t.Key, StringComparer.OrdinalIgnoreCase)).ToList();
        }

        internal static string Zone(int column, int row) => "ti_" + N(column) + "_" + N(row);

        static string N(int v) => v < 0 ? "m" + -v : v.ToString();

        /// <summary>The zones of a choice that the release has, or null for everything. Each town comes with the zones round
        /// it: the ground and the far view of a zone are in its own zips, so without them the map ends in a hole. The zones
        /// already on the disk stay in: the game loads them, so an update must not leave them behind the base.</summary>
        public static List<string> ZonesFor(Release r, string towns, string[] places)
        {
            var picked = Chosen(towns);
            if (picked.Count == 0) return null;
            var want = new HashSet<string>(Present(places));
            foreach (var t in picked) want.UnionWith(Around(t));
            return Zips(r).Select(a => ZoneOf(a.Name)).Distinct().Where(want.Contains).OrderBy(z => z, StringComparer.Ordinal).ToList();
        }

        /// <summary>A town's zones and the ones round them.</summary>
        internal static HashSet<string> Around(Town t)
        {
            var zones = new HashSet<string>();
            foreach (var at in t.At)
                for (int c = -1; c <= 1; c++)
                    for (int w = -1; w <= 1; w++) zones.Add(Zone(at[0] + c, at[1] + w));
            return zones;
        }

        internal static IEnumerable<string> Present(string[] places)
        {
            var found = new List<string>();
            foreach (var p in places)
                try { if (Directory.Exists(p)) found.AddRange(Directory.GetFiles(p, "ticino_ti_*.zip").Select(f => ZoneOf(Path.GetFileName(f)))); }
                catch (Exception e) { Log.Write("ticino zones: " + e.Message); }
            return found;
        }

        /// <summary>The zips of a choice: the base and its zones (null: every zip).</summary>
        public static List<Asset> Zips(Release r, List<string> zones) =>
            zones == null ? Zips(r) : Zips(r).Where(a => ZoneOf(a.Name) == "base" || zones.Contains(ZoneOf(a.Name))).ToList();

        /// <summary>Where the installer looks for a zip: mods, the folders of mods, the data folders.</summary>
        public static string[] Places(string user, string folder)
        {
            string mods = BeamNG.Mods(user);
            var d = new List<string> { mods, Path.Combine(user, "ticino_data") };
            if (!string.IsNullOrEmpty(folder)) d.Add(folder);
            if (Read(user)?.Data is string data && data.Length > 0) d.Add(data);
            try { if (Directory.Exists(mods)) d.AddRange(Directory.GetDirectories(mods)); }
            catch (Exception e) { Log.Write("ticino: " + e.Message); }
            return d.ToArray();
        }

        public static bool There(string[] places, string name, long bytes)
        {
            foreach (var p in places)
                try { var f = new FileInfo(Path.Combine(p, name)); if (f.Exists && f.Length == bytes) return true; }
                catch { /* a folder that cannot be read */ }
            return false;
        }

        /// <summary>The installer knows -Zones (since 2026-12-23): an older one on the release always takes everything.</summary>
        public static bool CanChoose(string ps1)
        {
            try { return Regex.IsMatch(File.ReadAllText(ps1), @"\[string\]\s*\$Zones\b", RegexOptions.IgnoreCase); }
            catch (Exception e) { Log.Write("ticino installer: " + e.Message); return false; }
        }

        /// <summary>The installed Ticino is the release's: its base (BaseCurrent), and no zip on the disk is of another build.
        /// The two channels have the same file names, and a change of channel stopped halfway leaves the old install.json
        /// over new zips: going back must not call that installed.</summary>
        public static bool Current(Info i, Release r, string user, string folder) => BaseCurrent(i, r) && !Mixed(r, user, folder);

        static bool Mixed(Release r, string user, string folder)
        {
            string mods = BeamNG.Mods(user).TrimEnd('\\');
            bool InMods(string p) => p.TrimEnd('\\').Equals(mods, StringComparison.OrdinalIgnoreCase) || p.StartsWith(mods + "\\", StringComparison.OrdinalIgnoreCase);
            var want = new Dictionary<string, Asset>(StringComparer.OrdinalIgnoreCase);
            foreach (var a in Zips(r)) want[a.Name] = a;
            var zones = new HashSet<string>(want.Keys.Select(ZoneOf));
            var marks = TicinoInstall.ReadChecked(user);
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            // the installer's own order: mods, its folders, the data folder; the first zip of a name is the one that counts
            foreach (var p in Places(user, folder).OrderBy(p => InMods(p) ? 0 : 1))
                try
                {
                    if (!Directory.Exists(p)) continue;
                    foreach (var f in new DirectoryInfo(p).GetFiles("ticino_*.zip"))
                    {
                        if (!f.Extension.Equals(".zip", StringComparison.OrdinalIgnoreCase) || !seen.Add(f.Name)) continue;
                        if (!want.TryGetValue(f.Name, out var a))
                        {
                            // one zip more of a zone than the release has: the other build's
                            if (!InMods(p) || !zones.Contains(ZoneOf(f.Name))) continue;
                        }
                        else if (f.Length == a.Size && !(a.Sha256 != null && marks.TryGetValue(f.Name, out var m)
                                 && m.EndsWith("|" + f.Length + "|" + f.LastWriteTimeUtc.Ticks, StringComparison.Ordinal)
                                 && !m.StartsWith(a.Sha256 + "|", StringComparison.OrdinalIgnoreCase))) continue;
                        return true;
                    }
                }
                catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { Log.Write("ticino zips: " + e.Message); }
            return false;
        }

        /// <summary>install.json "base" is "&lt;name&gt;|&lt;sha256&gt;" of the first base zip.</summary>
        static bool BaseCurrent(Info i, Release r)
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

        /// <summary>The game in the Ticino with its streaming helper: the start_ticino.ps1 the installer put in
        /// &lt;user&gt;\ticino_tools (the same as the desktop shortcut "Start Ticino").</summary>
        public static Process Start(string user)
        {
            string ps1 = Path.Combine(Tools(user), "start_ticino.ps1");
            if (!File.Exists(ps1)) throw new UserError(T.Get("ticino.nostart"));
            var psi = new ProcessStartInfo("powershell.exe", "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + ps1 + "\"")
            { UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = Tools(user) };
            psi.EnvironmentVariables.Remove("PSModulePath");      // as in TicinoInstall.cs
            Log.Write("ticino started: " + ps1);
            return Process.Start(psi);
        }

        /// <summary>start_ticino.ps1 runs in a hidden window and writes what it does here.</summary>
        public static string StartLog(string user) => Path.Combine(Tools(user), "start_log.txt");

        /// <summary>The last lines of the start log that say what went wrong, or its last line.</summary>
        public static string StartError(string user)
        {
            try
            {
                var lines = File.ReadAllLines(StartLog(user)).Where(l => l.Trim().Length > 0).ToList();
                var bad = lines.Where(l => l.Contains("FAILED") || l.Contains("WARNING")).ToList();
                return bad.Count > 0 ? string.Join("\n", bad.Skip(Math.Max(0, bad.Count - 3))) : lines.LastOrDefault() ?? "?";
            }
            catch (Exception e) { return e.Message; }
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
