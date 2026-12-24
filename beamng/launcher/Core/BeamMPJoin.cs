using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net.Http;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>«Gioca online» in one click (launcher 1.6): the BeamMP Launcher downloaded from BeamMP when it is missing,
    /// the player's name, and the join request that our in-game extension (Online/magliasinaOnline.lua, written into
    /// mods\magliasina_online.zip) serves once. Facts and sources: docs/lezioni/launcher.md, "BeamMP / Online panel".</summary>
    public static partial class BeamMP
    {
        // ------------------------------------------------------------------------------------- installing BeamMP

        /// <summary>BeamMP's own update channel of its launcher, the URLs BeamMP-Launcher itself downloads its updates from
        /// (src/Startup.cpp CheckForUpdates, branch "default" of a new Launcher.cfg, no key for a player not logged in).
        /// beammp.com's download page gives an installer; this is the bare BeamMP-Launcher.exe the installer puts in
        /// %APPDATA%\BeamMP-Launcher, and it updates itself from the same URLs at every start.</summary>
        public const string OfficialBranch = "default";
        public static string OfficialExeUrl => "https://backend.beammp.com/builds/launcher?download=true&pk=&branch=" + OfficialBranch;
        public static string OfficialShaUrl => "https://backend.beammp.com/sha/launcher?branch=" + OfficialBranch + "&pk=";
        public static string OfficialVersionUrl => "https://backend.beammp.com/version/launcher?branch=" + OfficialBranch + "&pk=";

        /// <summary>BeamMP's code-signing certificate, pinned exactly as BeamMP-Launcher pins it for its own updates
        /// (src/Startup.cpp CheckThumbprint: SHA-256 of the certificate and of its public key). The certificate is
        /// self-signed: Windows answers CERT_E_UNTRUSTEDROOT for an intact signature, which BeamMP's own check expects.</summary>
        public const string CertSha256 = "937f055b713de69416926ed4651d65219a0a0e77d7a78c1932c007e14326da33";
        public const string PublicKeySha256 = "2afad4a5773b0ac449f48350ce0d09c372be0d5bcbaa6d01332ce000baffde99";

        /// <summary>Where BeamMP's installer puts the launcher, and where we put it.</summary>
        public static string InstallDir => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "BeamMP-Launcher");

        /// <summary>Downloads BeamMP-Launcher.exe from BeamMP into <paramref name="dir"/> and checks it the way BeamMP's own
        /// updater does: sha256 given by BeamMP's backend, Authenticode signature intact, BeamMP's pinned certificate.
        /// Anything else is deleted and an exception is thrown; nothing is run here. Returns the exe's path.
        /// progress: (bytes, total or -1).</summary>
        public static async Task<string> InstallLauncher(string dir, Action<long, long> progress, CancellationToken ct)
        {
            Directory.CreateDirectory(dir);
            string sha, version;
            using (var t = CancellationTokenSource.CreateLinkedTokenSource(ct))
            {
                t.CancelAfter(TimeSpan.FromSeconds(30));
                sha = (await GetText(OfficialShaUrl, t.Token)).Trim().ToLowerInvariant();
                try { version = (await GetText(OfficialVersionUrl, t.Token)).Trim(); } catch { version = "?"; }
            }
            if (!Regex.IsMatch(sha, "^[0-9a-f]{64}$")) throw new IOException("BeamMP did not give a valid sha256 of its launcher");
            if (version.Length > 40) version = version.Substring(0, 40);
            string part = Path.Combine(dir, ExeName + ".mng_part");
            string exe = Path.Combine(dir, ExeName);
            try
            {
                using (var r = await GitHub.Http.GetAsync(OfficialExeUrl, HttpCompletionOption.ResponseHeadersRead, ct))
                {
                    r.EnsureSuccessStatusCode();
                    long total = r.Content.Headers.ContentLength ?? -1;
                    if (total > MaxExe) throw new IOException($"BeamMP's launcher would be {T.Size(total)}: refused");
                    using (var i = await r.Content.ReadAsStreamAsync())
                    using (var o = new FileStream(part, FileMode.Create, FileAccess.Write, FileShare.None, 1 << 16))
                    {
                        var buf = new byte[1 << 16];
                        long done = 0;
                        int n;
                        while ((n = await i.ReadAsync(buf, 0, buf.Length, ct)) > 0)
                        {
                            o.Write(buf, 0, n);
                            done += n;
                            if (done > MaxExe) throw new IOException("BeamMP's launcher is too large: refused");
                            progress?.Invoke(done, total);
                        }
                    }
                }
                string why = CheckLauncherFile(part, sha);
                if (why != null) throw new IOException("BeamMP's launcher did not pass the checks: " + why);
                if (File.Exists(exe)) File.Delete(exe);
                File.Move(part, exe);
                Log.Write($"beammp launcher {version} installed: {exe} ({new FileInfo(exe).Length} bytes, sha256 {sha}, signed by BeamMP)");
                return exe;
            }
            finally
            {
                try { if (File.Exists(part)) File.Delete(part); } catch { /* best effort */ }
            }
        }

        const long MaxExe = 200L << 20;

        static async Task<string> GetText(string url, CancellationToken ct)
        {
            using (var r = await GitHub.Http.GetAsync(url, ct))
            {
                r.EnsureSuccessStatusCode();
                return await r.Content.ReadAsStringAsync();
            }
        }

        /// <summary>Null when <paramref name="path"/> is BeamMP's launcher with the sha256 <paramref name="sha"/> (null: not
        /// compared), else why not. Public for the build's test.</summary>
        public static string CheckLauncherFile(string path, string sha)
        {
            var fi = new FileInfo(path);
            if (!fi.Exists) return "no file";
            if (fi.Length < 256 * 1024) return $"only {fi.Length} bytes";
            using (var f = File.OpenRead(path))
                if (f.ReadByte() != 'M' || f.ReadByte() != 'Z') return "not a Windows program (no MZ header)";
            if (sha != null)
            {
                string got = Sha256(path, CancellationToken.None);
                if (!string.Equals(got, sha, StringComparison.OrdinalIgnoreCase)) return $"sha256 {got}, BeamMP says {sha}";
            }
            int trust = WinTrust(path);
            if (trust != 0 && trust != CERT_E_UNTRUSTEDROOT) return $"signature not valid (WinVerifyTrust 0x{trust:x8})";
            try
            {
                var c = new X509Certificate2(X509Certificate.CreateFromSignedFile(path));
                string thumb, key;
                using (var h = SHA256.Create())
                {
                    thumb = Hex(h.ComputeHash(c.RawData));
                    key = Hex(h.ComputeHash(c.GetPublicKey()));
                }
                if (thumb != CertSha256 || key != PublicKeySha256)
                    return $"signed by \"{c.Subject}\" (certificate {thumb}, key {key}), not by BeamMP's certificate";
            }
            catch (CryptographicException e) { return "no signature: " + e.Message; }
            return null;
        }

        static string Hex(byte[] b) => string.Concat(b.Select(x => x.ToString("x2")));

        // WinVerifyTrust, as BeamMP-Launcher's VerifySignature calls it (WINTRUST_ACTION_GENERIC_VERIFY_V2, no UI)
        const int CERT_E_UNTRUSTEDROOT = unchecked((int)0x800B0109);
        static readonly Guid GenericVerifyV2 = new Guid("00AAC56B-CD44-11d0-8CC2-00C04FC295EE");

        [StructLayout(LayoutKind.Sequential)]
        struct WinTrustFileInfo
        {
            public uint cbStruct;
            public IntPtr pcwszFilePath, hFile, pgKnownSubject;
        }

        [StructLayout(LayoutKind.Sequential)]
        struct WinTrustData
        {
            public uint cbStruct;
            public IntPtr pPolicyCallbackData, pSIPClientData;
            public uint dwUIChoice, fdwRevocationChecks, dwUnionChoice;
            public IntPtr pFile;
            public uint dwStateAction;
            public IntPtr hWVTStateData, pwszURLReference;
            public uint dwProvFlags, dwUIContext;
            public IntPtr pSignatureSettings;
        }

        [DllImport("wintrust.dll", CharSet = CharSet.Unicode)]
        static extern int WinVerifyTrust(IntPtr hwnd, ref Guid action, ref WinTrustData data);

        static int WinTrust(string path)
        {
            IntPtr name = Marshal.StringToCoTaskMemUni(path);
            IntPtr file = Marshal.AllocHGlobal(Marshal.SizeOf(typeof(WinTrustFileInfo)));
            try
            {
                Marshal.StructureToPtr(new WinTrustFileInfo { cbStruct = (uint)Marshal.SizeOf(typeof(WinTrustFileInfo)), pcwszFilePath = name }, file, false);
                var d = new WinTrustData
                {
                    cbStruct = (uint)Marshal.SizeOf(typeof(WinTrustData)),
                    dwUIChoice = 2,            // WTD_UI_NONE
                    dwUnionChoice = 1,         // WTD_CHOICE_FILE
                    pFile = file,
                    dwStateAction = 1,         // WTD_STATEACTION_VERIFY
                };
                var g = GenericVerifyV2;
                int r = WinVerifyTrust(IntPtr.Zero, ref g, ref d);
                d.dwStateAction = 2;           // WTD_STATEACTION_CLOSE
                WinVerifyTrust(IntPtr.Zero, ref g, ref d);
                return r;
            }
            finally
            {
                Marshal.FreeHGlobal(file);
                Marshal.FreeCoTaskMem(name);
            }
        }

        // ------------------------------------------------------------------------------------- the player's name

        /// <summary>Null when the name is good, else the text key of the problem. 3-20 letters, digits, space, _ - .</summary>
        public static string NameProblem(string name)
        {
            string n = name ?? "";
            if (n.Trim().Length == 0) return "online.name.empty";
            if (n != n.Trim() || n.Contains("  ")) return "online.name.spaces";
            if (n.Length < 3 || n.Length > 20) return "online.name.length";
            if (!Regex.IsMatch(n, @"^[\p{L}\p{Nd}_\-\. ]+$")) return "online.name.chars";
            return null;
        }

        // ------------------------------------------------------------------------------------- the in-game join

        /// <summary>Our mod with the in-game extension, in the player's mods folder (not mods\multiplayer, which the BeamMP
        /// Launcher empties). Its name in mods\db.json is "magliasina_online".</summary>
        public const string JoinModZip = "magliasina_online.zip";

        /// <summary>The request the extension reads (as /settings/magliasina/online_request.json) and removes.</summary>
        public static string RequestPath(string userFolder) => Path.Combine(userFolder, "settings", "magliasina", "online_request.json");

        /// <summary>Writes the one-shot join request; the extension accepts it for 20 minutes.</summary>
        public static string WriteJoinRequest(string userFolder, string serverName, string player, bool guest, string lang)
        {
            string p = RequestPath(userFolder);
            Directory.CreateDirectory(Path.GetDirectoryName(p));
            var d = new Dictionary<string, object>
            {
                ["version"] = 1,
                ["host"] = Host,
                ["port"] = Port,
                ["name"] = string.IsNullOrWhiteSpace(serverName) ? Host : serverName,
                ["player"] = player ?? "",
                ["guest"] = guest,
                ["lang"] = lang == "it" ? "it" : "en",      // the extension in the game speaks these two
                ["created"] = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                ["id"] = Guid.NewGuid().ToString("N"),
            };
            string tmp = p + ".tmp";
            File.WriteAllText(tmp, Settings.Json.Serialize(d), new UTF8Encoding(false));
            if (File.Exists(p)) File.Delete(p);
            File.Move(tmp, p);
            return p;
        }

        /// <summary>Removes a request left over (a «Gioca online» whose game never started): a normal «Play» must not join.</summary>
        public static void ClearJoinRequest(string userFolder)
        {
            try
            {
                if (string.IsNullOrEmpty(userFolder)) return;
                string p = RequestPath(userFolder);
                if (File.Exists(p)) { File.Delete(p); Log.Write("online: an unused join request removed"); }
            }
            catch (Exception e) { Log.Write("online: join request not removed: " + e.Message); }
        }

        /// <summary>The zip's bytes: the two Lua files embedded in the exe, fixed dates, so the same launcher writes the
        /// same bytes and the zip is rewritten only when the Lua changed.</summary>
        public static byte[] JoinModBytes()
        {
            var asm = typeof(BeamMP).Assembly;
            byte[] Res(string name)
            {
                using (var s = asm.GetManifestResourceStream("MagliasinaLauncher.Online." + name)
                               ?? throw new InvalidOperationException("resource missing: " + name))
                using (var m = new MemoryStream()) { s.CopyTo(m); return m.ToArray(); }
            }
            using (var mem = new MemoryStream())
            {
                using (var z = new ZipArchive(mem, ZipArchiveMode.Create, true))
                {
                    foreach (var e in new[] { ("lua/ge/extensions/magliasinaOnline.lua", "magliasinaOnline.lua"), ("scripts/magliasina_online/modScript.lua", "modScript.lua") })
                    {
                        var entry = z.CreateEntry(e.Item1, CompressionLevel.Optimal);
                        entry.LastWriteTime = new DateTimeOffset(2026, 12, 22, 0, 0, 0, TimeSpan.Zero);
                        var b = Res(e.Item2);
                        using (var w = entry.Open()) w.Write(b, 0, b.Length);
                    }
                }
                return mem.ToArray();
            }
        }

        /// <summary>Puts mods\magliasina_online.zip in place (only when its bytes differ) and turns it on in mods\db.json
        /// (BeamMP turns it off in every session). Returns what was done, for the log.</summary>
        public static string PrepareJoinMod(string mods)
        {
            Directory.CreateDirectory(mods);
            string zip = Path.Combine(mods, JoinModZip);
            var want = JoinModBytes();
            string did;
            if (File.Exists(zip) && File.ReadAllBytes(zip).SequenceEqual(want)) did = "zip unchanged";
            else
            {
                string tmp = zip + ".mng_tmp";
                File.WriteAllBytes(tmp, want);
                if (File.Exists(zip)) File.Delete(zip);
                File.Move(tmp, zip);
                did = "zip written";
            }
            return did + ", " + ActivateInDb(mods, JoinModZip);
        }

        /// <summary>Sets active = true on the db.json entry of <paramref name="zipName"/>; a zip with no entry yet is added by
        /// the game at its next start, active.</summary>
        public static string ActivateInDb(string mods, string zipName)
        {
            string db = Path.Combine(mods, "db.json");
            if (!File.Exists(db)) return "no db.json";
            try
            {
                var root = Settings.Json.DeserializeObject(File.ReadAllText(db, Encoding.UTF8)) as Dictionary<string, object>;
                if (root == null || !(root.TryGetValue("mods", out var m) && m is Dictionary<string, object> list)) return "db.json without mods";
                string stem = Path.GetFileNameWithoutExtension(zipName);
                foreach (var kv in list)
                {
                    if (!(kv.Value is Dictionary<string, object> e)) continue;
                    string file = e.TryGetValue("filename", out var fn) && fn is string s && s.Length > 0 ? Path.GetFileName(s.Replace('/', '\\')) : kv.Key + ".zip";
                    string dir = e.TryGetValue("dirname", out var dn) && dn is string ds ? ds : "/mods/";
                    if (!string.Equals(file, zipName, StringComparison.OrdinalIgnoreCase) && !string.Equals(kv.Key, stem, StringComparison.OrdinalIgnoreCase)) continue;
                    if (dir.IndexOf("/multiplayer/", StringComparison.OrdinalIgnoreCase) >= 0) continue;
                    if (e.TryGetValue("active", out var a) && a is bool on && on) return "already on";
                    e["active"] = true;
                    File.WriteAllText(db, Settings.Json.Serialize(root), new UTF8Encoding(false));
                    return "turned on in db.json";
                }
                return "not in db.json yet";
            }
            catch (Exception e) { return "db.json not changed: " + e.Message; }
        }

        /// <summary>Starts the BeamMP Launcher for «Gioca online»: the request, the mod, then the launcher.</summary>
        public static void PrepareJoin(string userFolder, string serverName, string player, bool guest, string lang)
        {
            string did = PrepareJoinMod(BeamNG.Mods(userFolder));
            string p = WriteJoinRequest(userFolder, serverName, player, guest, lang);
            Log.Write($"online: join mod {did}; request {p} (guest {guest})");
        }
    }
}
