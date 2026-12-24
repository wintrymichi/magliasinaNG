using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Win32;

namespace MagliasinaLauncher.Core
{
    /// <summary>"Report a problem": a zip on the Desktop with what helps to find the cause (the launcher's log, the end
    /// of the game's beamng.log, its graphics settings, the list of mods, the PC, the newest screenshots of the game) and
    /// a new GitHub issue filled in with the player's text and a summary. GitHub takes no file through the link, so the
    /// zip is shown in Explorer to be dragged into the issue. Nothing is sent by the launcher itself.</summary>
    public static class Report
    {
        public const string IssuesUrl = "https://github.com/wintrymichi/magliasinaNG/issues/new";
        const long MaxZip = 20L << 20;          // GitHub takes up to 25 MB per file
        const int LogTail = 1 << 20;            // the last MB of beamng.log

        public sealed class Result
        {
            public string Zip;
            public string Url;
            public string Summary;
        }

        public static Result Make(Settings s, string game, string user, string text, bool screenshots, string outDir = null)
        {
            string stamp = DateTime.Now.ToString("yyyy-MM-dd_HHmm");
            if (string.IsNullOrEmpty(outDir))
            {
                outDir = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
                if (string.IsNullOrEmpty(outDir) || !Directory.Exists(outDir)) outDir = Settings.Dir;
            }
            Directory.CreateDirectory(outDir);
            string zip = Path.Combine(outDir, $"MagliasinaNG_report_{stamp}.zip");
            string summary = Summary(s, game, user);

            if (File.Exists(zip)) File.Delete(zip);
            using (var z = ZipFile.Open(zip, ZipArchiveMode.Create))
            {
                AddText(z, "descrizione.txt", (text ?? "").Trim() + "\r\n\r\n" + summary);
                AddFile(z, Log.FilePath, "launcher.log");
                if (user != null)
                {
                    AddTail(z, Path.Combine(user, "beamng.log"), "beamng.log");
                    AddFile(z, Graphics.File(user), "settings.json");
                    AddText(z, "mods.txt", ModList(user));
                }
                if (screenshots && user != null)
                {
                    long room = MaxZip - new FileInfo(zip).Length;
                    foreach (var f in Newest(Path.Combine(user, "screenshots"), 3))
                    {
                        if (f.Length > room / 2) continue;
                        z.CreateEntryFromFile(f.FullName, "screenshots/" + f.Name, CompressionLevel.NoCompression);
                        room -= f.Length;
                    }
                }
            }
            Log.Write($"problem report: {zip} ({new FileInfo(zip).Length} bytes)");
            return new Result { Zip = zip, Summary = summary, Url = IssueUrl(text, summary, Path.GetFileName(zip)) };
        }

        /// <summary>The issue link: title from the first line of the text, the body with the text, the summary and where
        /// the zip is. Kept under about 7,000 characters (GitHub refuses longer links).</summary>
        static string IssueUrl(string text, string summary, string zipName)
        {
            text = (text ?? "").Trim();
            string first = text.Split('\n').FirstOrDefault()?.Trim() ?? "";
            if (first.Length > 80) first = first.Substring(0, 77) + "...";
            string title = first.Length > 0 ? first : (T.Lang == "it" ? "Problema con la mappa" : "Problem with the map");
            string body = (T.Lang == "it" ? "**Cosa è successo**\n" : "**What happened**\n") + (text.Length > 0 ? text : "-") + "\n\n"
                        + (T.Lang == "it" ? $"**File allegato**: trascina qui `{zipName}` (è sul Desktop).\n\n"
                                          : $"**Attachment**: drag `{zipName}` here (it is on the Desktop).\n\n")
                        + "```\n" + summary.Trim() + "\n```\n";
            string Url(string b) => IssuesUrl + "?labels=bug&title=" + Uri.EscapeDataString(title) + "&body=" + Uri.EscapeDataString(b);
            string url = Url(body);
            while (url.Length > 7000 && body.Length > 200)
            {
                body = body.Substring(0, body.Length * 4 / 5) + "\n…\n```\n";
                url = Url(body);
            }
            return url;
        }

        /// <summary>The facts a bug report needs first, as plain lines.</summary>
        public static string Summary(Settings s, string game, string user)
        {
            var sb = new StringBuilder();
            sb.AppendLine("Launcher: " + SelfUpdate.Current.ToString(3));
            sb.AppendLine("Map: " + (s.InstalledName ?? "-") + " (" + (s.InstalledChannel ?? "-") + ")" + (s.HoldTag != null ? ", held" : ""));
            sb.AppendLine("Map zips: " + (s.InstalledFiles.Count == 0 ? "-" : string.Join(", ", s.InstalledFiles.Select(f => f.Name))));
            sb.AppendLine("Game: " + (GameVersion(user) ?? "?"));
            sb.AppendLine("Windows: " + WindowsName());
            sb.AppendLine("RAM: " + T.Size(TotalRam()));
            sb.AppendLine("GPU: " + string.Join(", ", Gpus()));
            if (user != null)
            {
                var gfx = GraphicsLine(user);
                if (gfx.Length > 0) sb.AppendLine("Graphics: " + gfx);
            }
            return sb.ToString();
        }

        static string GameVersion(string user)
        {
            // the first lines of beamng.log name the version ("Version: 0.41.0.0 ...")
            try
            {
                string f = user == null ? null : Path.Combine(user, "beamng.log");
                if (f == null || !File.Exists(f)) return null;
                using (var fs = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                using (var r = new StreamReader(fs))
                    for (int i = 0; i < 80; i++)
                    {
                        string line = r.ReadLine();
                        if (line == null) break;
                        // only the number: other "version" lines name paths with the user name in them
                        // (Version::saveStoredVersion| Saving version '0.41.0.0' to ini file 'C:\Users\...')
                        if (line.IndexOf("ersion", StringComparison.Ordinal) < 0) continue;
                        var m = System.Text.RegularExpressions.Regex.Match(line, @"\b\d+\.\d+\.\d+(\.\d+)?\b");
                        if (m.Success) return m.Value;
                    }
            }
            catch { /* not readable */ }
            return null;
        }

        static string WindowsName()
        {
            try
            {
                using (var k = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Microsoft\Windows NT\CurrentVersion"))
                {
                    string name = k?.GetValue("ProductName") as string;
                    string disp = k?.GetValue("DisplayVersion") as string;
                    string build = k?.GetValue("CurrentBuild") as string;
                    // Windows 11 still says "Windows 10" in ProductName: the build number tells
                    if (name != null && int.TryParse(build, out int b) && b >= 22000) name = name.Replace("Windows 10", "Windows 11");
                    return $"{name} {disp} (build {build})".Trim();
                }
            }
            catch { return Environment.OSVersion.VersionString; }
        }

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Auto)]
        class MemoryStatus
        {
            public uint Length = (uint)Marshal.SizeOf(typeof(MemoryStatus));
            public uint MemoryLoad;
            public ulong TotalPhys, AvailPhys, TotalPageFile, AvailPageFile, TotalVirtual, AvailVirtual, AvailExtendedVirtual;
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Auto, SetLastError = true)]
        [return: MarshalAs(UnmanagedType.Bool)]
        static extern bool GlobalMemoryStatusEx([In, Out] MemoryStatus buffer);

        public static long TotalRam()
        {
            var m = new MemoryStatus();
            return GlobalMemoryStatusEx(m) ? (long)m.TotalPhys : 0;
        }

        /// <summary>Free RAM, and what Windows can still give out with the page file; 0 when not known.</summary>
        public static void FreeMemory(out long ram, out long commit)
        {
            var m = new MemoryStatus();
            bool ok = GlobalMemoryStatusEx(m);
            ram = ok ? (long)m.AvailPhys : 0;
            commit = ok ? (long)m.AvailPageFile : 0;
        }

        /// <summary>Virtual and remote displays (virtual display drivers, Parsec, Microsoft Basic Display) are no GPU.</summary>
        internal static bool IsVirtual(string name) =>
            new[] { "Virtual", "Basic Display", "Basic Render", "Indirect", "Parsec", "Remote" }
                .Any(w => name.IndexOf(w, StringComparison.OrdinalIgnoreCase) >= 0);

        internal static List<string> Gpus()
        {
            var list = new List<string>();
            try
            {
                using (var q = new System.Management.ManagementObjectSearcher("SELECT Name, AdapterRAM, DriverVersion FROM Win32_VideoController"))
                    foreach (var o in q.Get())
                    {
                        string name = o["Name"] as string;
                        string drv = o["DriverVersion"] as string;
                        if (string.IsNullOrEmpty(name) || IsVirtual(name)) continue;
                        list.Add(name + (drv != null ? " (driver " + drv + ")" : ""));
                    }
            }
            catch (Exception e) { Log.Write("graphics card not read: " + e.Message); }
            return list.Count > 0 ? list : new List<string> { "?" };
        }

        static string GraphicsLine(string user)
        {
            try
            {
                string f = Graphics.File(user);
                if (!File.Exists(f) || !(Settings.Json.DeserializeObject(File.ReadAllText(f)) is Dictionary<string, object> d)) return "";
                var keys = new[] { "GraphicOverallQuality", "GraphicDisplayModes", "GraphicDisplayResolutions", "GraphicMeshQuality",
                                   "GraphicTextureQuality", "GraphicLightingQuality", "GraphicShadowsQuality", "GraphicGrassDensity", "GraphicDisplayDriver" };
                return string.Join(", ", keys.Where(d.ContainsKey).Select(k => k.Replace("Graphic", "") + "=" + d[k]));
            }
            catch { return ""; }
        }

        static string ModList(string user)
        {
            var sb = new StringBuilder();
            string mods = BeamNG.Mods(user);
            try
            {
                string db = Path.Combine(mods, "db.json");
                var active = new Dictionary<string, bool>(StringComparer.OrdinalIgnoreCase);
                if (File.Exists(db) && Settings.Json.DeserializeObject(File.ReadAllText(db)) is Dictionary<string, object> root
                    && root.TryGetValue("mods", out var m) && m is Dictionary<string, object> md)
                    foreach (var kv in md)
                        if (kv.Value is Dictionary<string, object> e)
                        {
                            string fn = e.TryGetValue("filename", out var x) && x is string xs && xs.Length > 0 ? Path.GetFileName(xs.Replace('/', '\\')) : kv.Key;
                            active[fn] = e.TryGetValue("active", out var a) && a is bool on && on;
                        }
                if (Directory.Exists(mods))
                {
                    foreach (var f in new DirectoryInfo(mods).GetFiles("*.zip").OrderBy(f => f.Name))
                        sb.AppendLine($"{(active.TryGetValue(f.Name, out bool on) ? (on ? "on " : "off") : "?  ")}  {f.Name}  {f.Length}");
                    string un = Path.Combine(mods, "unpacked");
                    if (Directory.Exists(un))
                        foreach (var d in new DirectoryInfo(un).GetDirectories()) sb.AppendLine("unpacked  " + d.Name);
                }
            }
            catch (Exception e) { sb.AppendLine("not read: " + e.Message); }
            return sb.ToString();
        }

        static IEnumerable<FileInfo> Newest(string dir, int n)
        {
            try
            {
                if (!Directory.Exists(dir)) return Enumerable.Empty<FileInfo>();
                return new DirectoryInfo(dir).GetFiles("*.*", SearchOption.AllDirectories)
                    .Where(f => f.Extension.Equals(".png", StringComparison.OrdinalIgnoreCase) || f.Extension.Equals(".jpg", StringComparison.OrdinalIgnoreCase))
                    .OrderByDescending(f => f.LastWriteTimeUtc).Take(n).ToList();
            }
            catch { return Enumerable.Empty<FileInfo>(); }
        }

        static void AddText(ZipArchive z, string name, string text)
        {
            using (var w = new StreamWriter(z.CreateEntry(name).Open(), new UTF8Encoding(false))) w.Write(text);
        }

        static void AddFile(ZipArchive z, string path, string name)
        {
            try
            {
                if (!File.Exists(path)) return;
                using (var src = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                using (var dst = z.CreateEntry(name).Open()) src.CopyTo(dst);
            }
            catch (Exception e) { Log.Write($"report: {name} not added: {e.Message}"); }
        }

        static void AddTail(ZipArchive z, string path, string name)
        {
            try
            {
                if (!File.Exists(path)) return;
                using (var src = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                {
                    if (src.Length > LogTail) src.Seek(-LogTail, SeekOrigin.End);
                    using (var dst = z.CreateEntry(name).Open()) src.CopyTo(dst);
                }
            }
            catch (Exception e) { Log.Write($"report: {name} not added: {e.Message}"); }
        }

        /// <summary>Opens the issue page and shows the zip in Explorer.</summary>
        public static void Open(Result r)
        {
            try { Process.Start(new ProcessStartInfo(r.Url) { UseShellExecute = true }); }
            catch (Exception e) { Log.Write("issue page not opened: " + e.Message); }
            try { Process.Start(new ProcessStartInfo("explorer.exe", "/select,\"" + r.Zip + "\"") { UseShellExecute = true }); }
            catch (Exception e) { Log.Write("explorer not opened: " + e.Message); }
        }
    }
}
