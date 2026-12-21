using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using Microsoft.Win32;

namespace MagliasinaLauncher.Core
{
    /// <summary>Where BeamNG.drive and its user folder are, whether it runs, and how to start it.</summary>
    public static class BeamNG
    {
        public const string SteamAppId = "284160";
        /// <summary>The game's page on the Steam store (the browser opens it; Steam, when installed, offers to open it there).</summary>
        public const string StoreUrl = "https://store.steampowered.com/app/" + SteamAppId + "/BeamNGdrive/";
        public const string Level = "magliaso_pura";
        public const string ProcessName = "BeamNG.drive.x64";

        public static bool Running()
        {
            try { return Process.GetProcessesByName(ProcessName).Length > 0 || Process.GetProcessesByName("BeamNG.drive").Length > 0; }
            catch { return false; }
        }

        public static string GameExe(string folder)
        {
            if (string.IsNullOrWhiteSpace(folder)) return null;
            string exe = Path.Combine(folder, "Bin64", "BeamNG.drive.x64.exe");
            return File.Exists(exe) ? exe : null;
        }

        /// <summary>The game folder: the one set in the settings, else the Steam libraries (registry + libraryfolders.vdf).</summary>
        public static string FindGame(Settings s)
        {
            if (GameExe(s.GameFolder) != null) return s.GameFolder;
            foreach (var lib in SteamLibraries())
            {
                string g = Path.Combine(lib, "steamapps", "common", "BeamNG.drive");
                if (GameExe(g) != null) return g;
            }
            return null;
        }

        static IEnumerable<string> SteamLibraries()
        {
            var roots = new List<string>();
            void Add(string p) { if (!string.IsNullOrWhiteSpace(p) && Directory.Exists(p) && !roots.Contains(p, StringComparer.OrdinalIgnoreCase)) roots.Add(p); }
            try
            {
                using (var k = Registry.CurrentUser.OpenSubKey(@"Software\Valve\Steam"))
                    Add((k?.GetValue("SteamPath") as string)?.Replace('/', '\\'));
                using (var k = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\WOW6432Node\Valve\Steam"))
                    Add(k?.GetValue("InstallPath") as string);
            }
            catch { /* no Steam */ }
            Add(@"C:\Program Files (x86)\Steam");
            var libs = new List<string>(roots);
            foreach (var r in roots)
            {
                string vdf = Path.Combine(r, "steamapps", "libraryfolders.vdf");
                try
                {
                    if (File.Exists(vdf))
                        foreach (Match m in Regex.Matches(File.ReadAllText(vdf), "\"path\"\\s+\"([^\"]+)\""))
                        {
                            string p = m.Groups[1].Value.Replace(@"\\", @"\");
                            if (!libs.Contains(p, StringComparer.OrdinalIgnoreCase)) libs.Add(p);
                        }
                }
                catch { /* unreadable */ }
            }
            return libs;
        }

        /// <summary>The user folder (mods, settings, temp): the one set in the launcher; else the one the game's
        /// startup.ini names (a folder moved with the game's own launcher); else %LOCALAPPDATA%\BeamNG\BeamNG.drive\current
        /// (the default since 0.37); else the newest numbered folder of older versions (%LOCALAPPDATA%\BeamNG.drive\0.xx).</summary>
        public static string FindUserFolder(Settings s, string game)
        {
            if (!string.IsNullOrWhiteSpace(s.UserFolder)) return s.UserFolder;
            string fromIni = StartupIniUserPath(game);
            if (fromIni != null && Directory.Exists(fromIni)) return Current(fromIni);
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string modern = Path.Combine(local, "BeamNG", "BeamNG.drive", "current");
            if (Directory.Exists(modern)) return modern;
            string old = Path.Combine(local, "BeamNG.drive");
            try
            {
                if (Directory.Exists(old))
                {
                    var best = Directory.GetDirectories(old)
                        .Select(d => new { d, v = Version.TryParse(Path.GetFileName(d), out var v) ? v : null })
                        .Where(x => x.v != null).OrderByDescending(x => x.v).FirstOrDefault();
                    if (best != null) return best.d;
                    if (Directory.Exists(Path.Combine(old, "current"))) return Path.Combine(old, "current");
                }
            }
            catch { /* unreadable */ }
            // not created yet (the game never started): the default, made when the map is installed
            return modern;
        }

        /// <summary>A user path set in startup.ini may be the parent of the version folders: take its "current".</summary>
        static string Current(string p)
        {
            string c = Path.Combine(p, "current");
            if (!Directory.Exists(Path.Combine(p, "mods")) && Directory.Exists(c)) return c;
            string c2 = Path.Combine(p, "BeamNG.drive", "current");
            if (!Directory.Exists(Path.Combine(p, "mods")) && Directory.Exists(c2)) return c2;
            return p;
        }

        static string StartupIniUserPath(string game)
        {
            if (game == null) return null;
            try
            {
                string ini = Path.Combine(game, "startup.ini");
                if (!File.Exists(ini)) return null;
                foreach (var line in File.ReadAllLines(ini))
                {
                    var m = Regex.Match(line, @"^\s*UserPath\s*=\s*(.+?)\s*$", RegexOptions.IgnoreCase);
                    if (m.Success)
                        return Environment.ExpandEnvironmentVariables(m.Groups[1].Value.Trim('"'));
                }
            }
            catch { /* unreadable */ }
            return null;
        }

        public static string Mods(string user) => Path.Combine(user, "mods");

        /// <summary>Starts the game: straight into the map (the game's exe with -level, as the in-game tests do), or
        /// through Steam when the game folder is not known.</summary>
        public static Process Start(Settings s, string game)
        {
            string exe = GameExe(game);
            if (exe == null)
            {
                Process.Start(new ProcessStartInfo("steam://rungameid/" + SteamAppId) { UseShellExecute = true });
                Log.Write("game started through Steam (game folder not known)");
                return null;
            }
            var psi = new ProcessStartInfo(exe) { WorkingDirectory = game, UseShellExecute = false };
            if (s.OpenMap) psi.Arguments = "-level " + Level + "/main.level.json";
            var p = Process.Start(psi);
            Log.Write($"game started: {exe} {psi.Arguments}");
            return p;
        }
    }
}
