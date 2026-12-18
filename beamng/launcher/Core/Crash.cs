using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace MagliasinaLauncher.Core
{
    /// <summary>Did BeamNG.drive crash? Signs, read on DESKTOP-OUPOLOA with 0.41 (2026-12-18): the game the launcher
    /// started ended with an exit code other than 0; Windows wrote a dump %LOCALAPPDATA%\CrashDumps\BeamNG.drive.x64.exe.*.dmp
    /// (the game's own temp\crashReports was empty); or beamng.log was written to and does not end with the game's own
    /// shutdown ("engine::MainLoop::shutdown"). The last two also work when the game was started without the launcher.</summary>
    public static class Crash
    {
        /// <summary>What shows a crash after `since` (UTC), or null. Call it only while the game is not running.</summary>
        public static string Since(string user, string game, DateTime since)
        {
            try
            {
                string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                var dumps = Files(Path.Combine(local, "CrashDumps"), "BeamNG.drive*.dmp")
                    .Concat(user == null ? Enumerable.Empty<FileInfo>() : Files(Path.Combine(user, "temp", "crashReports"), "*", true))
                    .Where(f => f.LastWriteTimeUtc > since)
                    .OrderByDescending(f => f.LastWriteTimeUtc)
                    .FirstOrDefault();
                if (dumps != null) return dumps.FullName;

                if (user == null) return null;
                var log = new FileInfo(Path.Combine(user, "beamng.log"));
                if (log.Exists && log.LastWriteTimeUtc > since && log.Length > 0 && !EndsCleanly(log))
                    return log.FullName + " (no shutdown at its end)";
            }
            catch (Exception e) { Log.Write("crash signs not read: " + e.Message); }
            return null;
        }

        /// <summary>The last 16 KB of the log hold the game's own shutdown line after a normal exit.</summary>
        static bool EndsCleanly(FileInfo log)
        {
            using (var fs = new FileStream(log.FullName, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
            {
                long n = Math.Min(fs.Length, 16384);
                fs.Seek(-n, SeekOrigin.End);
                var b = new byte[n];
                int read = 0;
                while (read < n) { int r = fs.Read(b, read, (int)n - read); if (r <= 0) break; read += r; }
                string tail = System.Text.Encoding.UTF8.GetString(b, 0, read);
                return tail.Contains("MainLoop::shutdown") || tail.Contains("LUA.onExit");
            }
        }

        static IEnumerable<FileInfo> Files(string dir, string pattern, bool deep = false)
        {
            try
            {
                if (!Directory.Exists(dir)) return Enumerable.Empty<FileInfo>();
                return Directory.GetFiles(dir, pattern, deep ? SearchOption.AllDirectories : SearchOption.TopDirectoryOnly)
                    .Select(f => new FileInfo(f));
            }
            catch { return Enumerable.Empty<FileInfo>(); }
        }
    }
}
