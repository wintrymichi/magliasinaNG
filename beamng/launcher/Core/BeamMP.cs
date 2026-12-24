using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Win32;

namespace MagliasinaLauncher.Core
{
    /// <summary>Multiplayer through BeamMP (launcher 1.6): the official server's state, the BeamMP Launcher on this PC,
    /// and its mod cache. Facts read in the BeamMP sources (Dec 2026, see docs/lezioni/launcher.md):
    /// - BeamMP-Server answers a TCP connection that sends the byte 'I' with a 4-byte little-endian length and the JSON
    ///   of its last heartbeat (name, players, playerslist "a;b;", maxplayers, modlist "/name;/name2;" without .zip...),
    ///   an empty JSON when the server's InformationPacket setting is off.
    /// - The BeamMP Launcher (BeamMP-Launcher.exe, by its installer in %APPDATA%\BeamMP-Launcher) keeps the server mods
    ///   in its CachingDirectory (Launcher.cfg beside the exe, default "./Resources", relative to the working folder) as
    ///   &lt;name&gt;-&lt;first 8 hex of sha256&gt;.zip; a file there whose full sha256 matches the server's is used and not
    ///   downloaded, then copied to &lt;user&gt;\mods\multiplayer for the session.
    /// - It has no option to join a server: «Gioca online» joins through a small in-game extension of ours (BeamMPJoin.cs).</summary>
    public static partial class BeamMP
    {
        public const string Host = "server.wintrymichi.ch";
        public const int Port = 30814;
        public static string Address => Host + ":" + Port;
        public const string Download = "https://beammp.com";
        public const string ExeName = "BeamMP-Launcher.exe";

        /// <summary>What the server tells about itself.</summary>
        public sealed class Info
        {
            public bool Online;
            public int PingMs;
            public string Error;
            public string Name, Version, ClientVersion, Description, Map, Tags;
            public int Players, MaxPlayers;
            public List<string> PlayerNames = new List<string>();
            public List<string> Mods = new List<string>();     // without "/" and ".zip"
            public long ModsTotalSize;

            /// <summary>The server's Magliaso zips (magliaso_pura_v3.4, magliaso_pura_v3.4_skin...).</summary>
            public List<string> MapMods => Mods.Where(m => m.StartsWith("magliaso_pura", StringComparison.OrdinalIgnoreCase)).ToList();

            /// <summary>The map version of the server ("v3.4", "v3.1.1"), or null when it has no Magliaso zip.</summary>
            public string MapVersion
            {
                get
                {
                    foreach (var m in MapMods)
                    {
                        var x = Regex.Match(m, @"^magliaso_pura_(v\d+(?:\.\d+)*)", RegexOptions.IgnoreCase);
                        if (x.Success) return x.Groups[1].Value;
                    }
                    return MapMods.Count > 0 ? MapMods[0] : null;
                }
            }
        }

        /// <summary>Reads the reply to 'I': 4-byte little-endian length + JSON. Throws on a broken reply.</summary>
        public static Info Parse(byte[] reply)
        {
            if (reply == null || reply.Length < 4) throw new FormatException("reply shorter than 4 bytes");
            int len = BitConverter.ToInt32(reply, 0);
            if (len < 0 || len > reply.Length - 4) throw new FormatException($"length {len}, {reply.Length - 4} bytes after it");
            return ParseJson(Encoding.UTF8.GetString(reply, 4, len));
        }

        public static Info ParseJson(string json)
        {
            var i = new Info { Online = true };
            if (string.IsNullOrWhiteSpace(json)) return i;    // InformationPacket off: online, nothing else
            var d = Settings.Json.DeserializeObject(json) as Dictionary<string, object>
                    ?? throw new FormatException("not a JSON object");
            string S(string k) => d.TryGetValue(k, out var v) && v != null ? Convert.ToString(v, System.Globalization.CultureInfo.InvariantCulture) : null;
            int N(string k) => int.TryParse(S(k), out int n) ? n : 0;
            i.Name = S("name");
            i.Version = S("version");
            i.ClientVersion = S("clientversion");
            i.Description = S("desc");
            i.Map = S("map");
            i.Tags = S("tags");
            i.Players = N("players");
            i.MaxPlayers = N("maxplayers");
            i.ModsTotalSize = long.TryParse(S("modstotalsize"), out long sz) ? sz : 0;
            i.PlayerNames = Split(S("playerslist")).ToList();
            i.Mods = Split(S("modlist")).Select(m => m.TrimStart('/'))
                .Select(m => m.EndsWith(".zip", StringComparison.OrdinalIgnoreCase) ? m.Substring(0, m.Length - 4) : m)
                .Where(m => m.Length > 0).ToList();
            return i;
        }

        static IEnumerable<string> Split(string s) =>
            (s ?? "").Split(';').Select(x => x.Trim()).Where(x => x.Length > 0);

        /// <summary>Asks the server (TCP, the 'I' packet). Never throws: an unreachable server comes back Online=false.</summary>
        public static async Task<Info> Query(string host = Host, int port = Port, int timeoutMs = 5000)
        {
            try
            {
                // the name first: the ping is the TCP connection alone
                var resolve = System.Net.Dns.GetHostAddressesAsync(host);
                if (await Task.WhenAny(resolve, Task.Delay(timeoutMs)) != resolve) throw new TimeoutException("name not resolved in " + timeoutMs / 1000 + " s");
                var addr = (await resolve).FirstOrDefault(a => a.AddressFamily == AddressFamily.InterNetwork) ?? (await resolve).First();
                using (var c = new TcpClient(addr.AddressFamily))
                {
                    var sw = Stopwatch.StartNew();
                    var connect = c.ConnectAsync(addr, port);
                    if (await Task.WhenAny(connect, Task.Delay(timeoutMs)) != connect) throw new TimeoutException("no answer in " + timeoutMs / 1000 + " s");
                    await connect;
                    int ping = (int)sw.ElapsedMilliseconds;
                    var st = c.GetStream();
                    st.ReadTimeout = timeoutMs;
                    await st.WriteAsync(new[] { (byte)'I' }, 0, 1);
                    var buf = new MemoryStream();
                    var chunk = new byte[8192];
                    using (var cts = new CancellationTokenSource(timeoutMs))
                    {
                        while (true)
                        {
                            var read = st.ReadAsync(chunk, 0, chunk.Length, cts.Token);
                            if (await Task.WhenAny(read, Task.Delay(timeoutMs)) != read) throw new TimeoutException("reply cut");
                            int n = await read;
                            if (n <= 0) break;
                            buf.Write(chunk, 0, n);
                            if (buf.Length >= 4)
                            {
                                int len = BitConverter.ToInt32(buf.GetBuffer(), 0);
                                if (len >= 0 && buf.Length >= 4 + len) break;
                            }
                            if (buf.Length > 1 << 20) throw new FormatException("reply over 1 MB");
                        }
                    }
                    var info = Parse(buf.ToArray());
                    info.PingMs = ping;
                    return info;
                }
            }
            catch (Exception e)
            {
                return new Info { Online = false, Error = e.GetBaseException().Message };
            }
        }

        // ------------------------------------------------------------------------------------------------ BeamMP Launcher

        /// <summary>BeamMP-Launcher.exe: the one set in the settings, the installer's folders, the uninstall entries.</summary>
        public static string FindLauncher(Settings s)
        {
            var tries = new List<string>();
            if (!string.IsNullOrWhiteSpace(s.BeamMPExe)) tries.Add(s.BeamMPExe);
            string roam = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string pf = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
            string pf86 = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86);
            foreach (var root in new[] { roam, local, pf, pf86 })
                foreach (var dir in new[] { "BeamMP-Launcher", "BeamMP Launcher", "BeamMP" })
                    if (!string.IsNullOrEmpty(root)) tries.Add(Path.Combine(root, dir, ExeName));
            tries.AddRange(FromUninstall());
            foreach (var t in tries)
            {
                try { if (File.Exists(t)) return Path.GetFullPath(t); } catch { /* bad path */ }
            }
            return null;
        }

        static IEnumerable<string> FromUninstall()
        {
            var list = new List<string>();
            var hives = new[] { Registry.CurrentUser, Registry.LocalMachine };
            foreach (var hive in hives)
                foreach (var path in new[] { @"Software\Microsoft\Windows\CurrentVersion\Uninstall", @"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall" })
                {
                    try
                    {
                        using (var k = hive.OpenSubKey(path))
                        {
                            if (k == null) continue;
                            foreach (var sub in k.GetSubKeyNames())
                                using (var e = k.OpenSubKey(sub))
                                {
                                    if (!((e?.GetValue("DisplayName") as string) ?? "").StartsWith("BeamMP", StringComparison.OrdinalIgnoreCase)) continue;
                                    if (e.GetValue("InstallLocation") is string loc && loc.Length > 0) list.Add(Path.Combine(loc.Trim('"'), ExeName));
                                    if (e.GetValue("DisplayIcon") is string icon && icon.Length > 0)
                                    {
                                        string p = icon.Split(',')[0].Trim('"');
                                        if (p.EndsWith(".exe", StringComparison.OrdinalIgnoreCase)) list.Add(Path.Combine(Path.GetDirectoryName(p) ?? "", ExeName));
                                    }
                                }
                        }
                    }
                    catch { /* no access */ }
                }
            return list;
        }

        /// <summary>The BeamMP Launcher's mod cache: CachingDirectory of Launcher.cfg beside the exe (relative to the exe's
        /// folder, which is its working folder when started from its shortcut or by this launcher), default Resources.</summary>
        public static string CacheDir(string exe)
        {
            string dir = Path.GetDirectoryName(exe);
            string cache = "./Resources";
            try
            {
                string cfg = Path.Combine(dir, "Launcher.cfg");
                if (File.Exists(cfg) && Settings.Json.DeserializeObject(File.ReadAllText(cfg)) is Dictionary<string, object> d
                    && d.TryGetValue("CachingDirectory", out var v) && v is string c && c.Trim().Length > 0)
                    cache = c.Trim();
            }
            catch (Exception e) { Log.Write("beammp: Launcher.cfg not read: " + e.Message); }
            return Path.GetFullPath(Path.IsPathRooted(cache) ? cache : Path.Combine(dir, cache));
        }

        /// <summary>The name the BeamMP Launcher gives a server mod in its cache: name-xxxxxxxx.zip (sha256's first 8).</summary>
        public static string CacheName(string zipName, string sha256) =>
            Path.GetFileNameWithoutExtension(zipName) + "-" + sha256.Substring(0, 8).ToLowerInvariant() + ".zip";

        public sealed class PrepareResult
        {
            public List<string> Copied = new List<string>(), Already = new List<string>(), Missing = new List<string>(),
                Damaged = new List<string>(), Removed = new List<string>();
            /// <summary>sha256 computed here for installed zips that had none stored (zip name -> hex): the caller stores
            /// them in the settings on the UI thread.</summary>
            public Dictionary<string, string> Hashed = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            public bool Any => Copied.Count + Already.Count > 0;
        }

        /// <summary>A cached Magliaso zip as the BeamMP Launcher names it: magliaso_pura...-xxxxxxxx.zip.</summary>
        static readonly Regex CachedMap = new Regex(@"^(magliaso_pura[^\\/]*)-[0-9a-f]{8}\.zip$", RegexOptions.IgnoreCase);

        public static bool IsCachedMap(string name) => CachedMap.IsMatch(name);

        /// <summary>Puts the installed Magliaso zips that the server uses into the BeamMP cache under the name the BeamMP
        /// Launcher looks for (name-sha8.zip), so it does not download them again from the server, and removes the cached
        /// Magliaso zips of versions the server no longer uses (only magliaso_pura* names, never other mods).
        /// A COPY, never a hard link: when the BeamMP Launcher finds a cached file whose sha256 is not the server's, it
        /// downloads the mod again INTO THE SAME PATH with `std::ofstream OutFile(PathToSaveTo, std::ios::binary |
        /// std::ios::trunc)` (BeamMP-Launcher src/Network/Resources.cpp, the download loop after "1. write downloaded file
        /// to disk", commit 92f41b6, Nov 2026). Through a hard link that truncates and rewrites the player's installed zip
        /// itself, and a cut download (a "Broken pipe" happened on the official server) leaves it broken. So the source is
        /// first hashed against the release's sha256 (a damaged zip is left out) and then copied to a temporary name and
        /// renamed. Hard links made by the first 1.6.0 builds are replaced by copies.
        /// Runs off the UI thread: it reads <paramref name="files"/> (a copy of the settings' list) and never touches the
        /// settings; progress gets (zip name, "check" or "copy", 0..1).</summary>
        public static PrepareResult PrepareCache(IList<InstalledFile> files, string mods, string cache, IEnumerable<string> serverMods,
                                                 Action<string, string, double> progress, CancellationToken ct)
        {
            var r = new PrepareResult();
            var want = serverMods.ToList();
            Directory.CreateDirectory(cache);
            foreach (var mod in want)
            {
                ct.ThrowIfCancellationRequested();
                var f = files.FirstOrDefault(x => string.Equals(Path.GetFileNameWithoutExtension(x.Name), mod, StringComparison.OrdinalIgnoreCase));
                string src = f == null ? null : Path.Combine(mods, f.Name);
                if (f == null || !File.Exists(src) || new FileInfo(src).Length != f.Size) { r.Missing.Add(mod); continue; }
                string sha = f.Sha256;
                bool known = !string.IsNullOrEmpty(sha) && sha.Length == 64;
                if (known)
                {
                    // already there as a copy: the BeamMP Launcher checks its full sha256 itself, and may rewrite a copy
                    string have = Path.Combine(cache, CacheName(f.Name, sha));
                    var hi = new FileInfo(have);
                    if (hi.Exists && hi.Length == f.Size && LinkCount(have) == 1) { r.Already.Add(hi.Name); continue; }
                }
                string got = Sha256(src, ct, n => progress?.Invoke(f.Name, "check", n / (double)Math.Max(1, f.Size)));
                if (!known) { r.Hashed[f.Name] = got; sha = got; }
                else if (!string.Equals(got, sha, StringComparison.OrdinalIgnoreCase))
                {
                    Log.Write($"beammp cache: {f.Name} has sha256 {got}, the release says {sha}: not put in the cache");
                    r.Damaged.Add(f.Name);
                    continue;
                }
                string dst = Path.Combine(cache, CacheName(f.Name, sha));
                var di = new FileInfo(dst);
                if (di.Exists && di.Length == f.Size && LinkCount(dst) == 1) { r.Already.Add(di.Name); continue; }
                long need = f.Size + (64L << 20);
                var free = new DriveInfo(Path.GetPathRoot(Path.GetFullPath(cache))).AvailableFreeSpace;
                if (free < need)
                    throw new IOException($"{T.Size(need)} free needed in {cache}, {T.Size(free)} free");
                string tmp = dst + ".mng_tmp";
                Copy(src, tmp, ct, n => progress?.Invoke(f.Name, "copy", n / (double)Math.Max(1, f.Size)));
                if (di.Exists) File.Delete(dst);      // a hard link of an earlier build: deletes only this name
                File.Move(tmp, dst);
                r.Copied.Add(di.Name);
            }
            // cached Magliaso versions the server no longer uses (the BeamMP Launcher itself drops only older copies of a
            // name the server still has, and only with its deleteDuplicateMods option)
            foreach (var path in Directory.GetFiles(cache))
            {
                string name = Path.GetFileName(path);
                var m = CachedMap.Match(name);
                bool tmp = name.StartsWith("magliaso_pura", StringComparison.OrdinalIgnoreCase) && name.EndsWith(".zip.mng_tmp", StringComparison.OrdinalIgnoreCase);
                if (!tmp && (!m.Success || want.Any(w => string.Equals(w, m.Groups[1].Value, StringComparison.OrdinalIgnoreCase)))) continue;
                try { File.Delete(path); r.Removed.Add(name); }
                catch (Exception e) { Log.Write($"beammp cache: {name} not removed: {e.Message}"); }
            }
            Log.Write($"beammp cache {cache}: copied {string.Join(", ", r.Copied)}; already {string.Join(", ", r.Already)}; " +
                      $"not installed {string.Join(", ", r.Missing)}; damaged {string.Join(", ", r.Damaged)}; removed {string.Join(", ", r.Removed)}");
            return r;
        }

        public static string Sha256(string path, CancellationToken ct, Action<long> progress = null)
        {
            using (var sha = SHA256.Create())
            using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
            {
                var buf = new byte[1 << 20];
                int n;
                long done = 0;
                while ((n = f.Read(buf, 0, buf.Length)) > 0)
                {
                    ct.ThrowIfCancellationRequested();
                    sha.TransformBlock(buf, 0, n, null, 0);
                    done += n;
                    if ((done & ((32L << 20) - 1)) < n) progress?.Invoke(done);
                }
                sha.TransformFinalBlock(buf, 0, 0);
                return string.Concat(sha.Hash.Select(b => b.ToString("x2")));
            }
        }

        static void Copy(string src, string dst, CancellationToken ct, Action<long> progress)
        {
            try
            {
                using (var i = new FileStream(src, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
                using (var o = new FileStream(dst, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 20))
                {
                    o.SetLength(i.Length);
                    var buf = new byte[1 << 20];
                    int n;
                    long done = 0;
                    while ((n = i.Read(buf, 0, buf.Length)) > 0)
                    {
                        ct.ThrowIfCancellationRequested();
                        o.Write(buf, 0, n);
                        done += n;
                        if ((done & ((32L << 20) - 1)) < n) progress?.Invoke(done);
                    }
                }
            }
            catch
            {
                try { File.Delete(dst); } catch { /* best effort */ }
                throw;
            }
        }

        [StructLayout(LayoutKind.Sequential)]
        struct ByHandleFileInformation
        {
            public uint Attributes;
            public System.Runtime.InteropServices.ComTypes.FILETIME Created, Accessed, Written;
            public uint VolumeSerial, SizeHigh, SizeLow, Links, IndexHigh, IndexLow;
        }

        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool GetFileInformationByHandle(Microsoft.Win32.SafeHandles.SafeFileHandle file, out ByHandleFileInformation info);

        /// <summary>How many names the file has (1 = no hard link); 1 when it cannot be read.</summary>
        public static int LinkCount(string path)
        {
            try
            {
                using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                    return GetFileInformationByHandle(f.SafeFileHandle, out var i) ? (int)i.Links : 1;
            }
            catch { return 1; }
        }

        /// <summary>Starts the BeamMP Launcher in its own folder (its Launcher.cfg and Resources are relative to it); it
        /// starts the game by itself.</summary>
        public static Process Start(string exe) =>
            Process.Start(new ProcessStartInfo(exe) { WorkingDirectory = Path.GetDirectoryName(exe), UseShellExecute = true });

        public static bool Running()
        {
            try { return Process.GetProcessesByName("BeamMP-Launcher").Length > 0; }
            catch { return false; }
        }
    }
}
