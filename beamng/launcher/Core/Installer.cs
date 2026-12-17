using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    public sealed class Progress
    {
        public string Phase = "";       // download | verify | finish
        public long Done, Total;
        public double BytesPerSecond;
        public int File, Files;
        public string FileName = "";
    }

    /// <summary>The map in the game's mods folder: which version is there, installing a release (download beside the
    /// zips as .part, resumable, sha256 checked, old Magliaso zips removed only once the new ones are complete),
    /// removing it, and mods\db.json (after a game update BeamNG turns every mod off).</summary>
    public sealed class Installer
    {
        readonly Settings settings;
        public string UserFolder { get; }
        public string Mods => BeamNG.Mods(UserFolder);

        public Installer(Settings settings, string userFolder)
        {
            this.settings = settings;
            UserFolder = userFolder;
        }

        static bool IsMapZip(string name) =>
            name.StartsWith("magliaso_pura", StringComparison.OrdinalIgnoreCase) && name.EndsWith(".zip", StringComparison.OrdinalIgnoreCase);

        /// <summary>Every Magliaso zip in mods (and mods\repo), whoever put it there.</summary>
        public List<FileInfo> LocalZips()
        {
            var list = new List<FileInfo>();
            foreach (var dir in new[] { Mods, Path.Combine(Mods, "repo") })
            {
                try
                {
                    if (Directory.Exists(dir))
                        list.AddRange(new DirectoryInfo(dir).GetFiles("*.zip").Where(f => IsMapZip(f.Name)));
                }
                catch (Exception e) { Log.Write("mods not read: " + e.Message); }
            }
            return list;
        }

        /// <summary>The version the launcher installed, if its files are still in mods with their size.</summary>
        public bool HasInstalled()
        {
            if (settings.InstalledFiles.Count == 0) return false;
            foreach (var f in settings.InstalledFiles)
            {
                var fi = new FileInfo(Path.Combine(Mods, f.Name));
                if (!fi.Exists || fi.Length != f.Size) return false;
            }
            return true;
        }

        /// <summary>Forgets an installed version whose files are gone (removed by hand).</summary>
        public void Prune()
        {
            if (settings.InstalledFiles.Count > 0 && !HasInstalled())
            {
                Log.Write($"installed {settings.InstalledTag} is no longer in mods: forgotten");
                Forget();
                settings.Save();
            }
        }

        void Forget()
        {
            settings.InstalledFiles.Clear();
            settings.InstalledTag = settings.InstalledName = settings.InstalledChannel = null;
            settings.InstalledPublished = null;
        }

        /// <summary>The release's zips are exactly what is installed (by sha256, else by size).</summary>
        public bool Matches(Release r)
        {
            if (r == null || !HasInstalled()) return false;
            var want = r.MapZips;
            if (want.Count != settings.InstalledFiles.Count) return false;
            foreach (var a in want)
            {
                var f = settings.InstalledFiles.FirstOrDefault(x => string.Equals(x.Name, a.Name, StringComparison.OrdinalIgnoreCase));
                if (f == null || f.Size != a.Size) return false;
                if (a.Sha256 != null && f.Sha256 != null && a.Sha256 != f.Sha256) return false;
            }
            return true;
        }

        /// <summary>The zips of the release are in mods already (put there by hand or by an older launcher): when their
        /// sha256 matches they count as installed, without a download. Only tried when every name and size fits.</summary>
        public async Task<bool> Adopt(Release r, Channel channel, CancellationToken ct)
        {
            if (r == null || HasInstalled()) return false;
            var want = r.MapZips;
            if (want.Count == 0 || want.Any(a => a.Sha256 == null)) return false;
            foreach (var a in want)
            {
                var fi = new FileInfo(Path.Combine(Mods, a.Name));
                if (!fi.Exists || fi.Length != a.Size) return false;
            }
            foreach (var a in want)
            {
                string got = await Task.Run(() => HashFile(Path.Combine(Mods, a.Name), ct), ct);
                if (got != a.Sha256) { Log.Write($"{a.Name} in mods is not the one of {r.Tag}"); return false; }
            }
            Record(r, channel);
            settings.Save();
            Log.Write($"{r.Tag} found already in mods: taken as installed");
            return true;
        }

        static string HashFile(string path, CancellationToken ct)
        {
            using (var sha = SHA256.Create())
            using (var f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
            {
                var buf = new byte[1 << 20];
                int n;
                while ((n = f.Read(buf, 0, buf.Length)) > 0)
                {
                    ct.ThrowIfCancellationRequested();
                    sha.TransformBlock(buf, 0, n, null, 0);
                }
                sha.TransformFinalBlock(buf, 0, 0);
                return Hex(sha.Hash);
            }
        }

        static string Hex(byte[] b) => string.Concat(b.Select(x => x.ToString("x2")));

        void Record(Release r, Channel channel)
        {
            settings.InstalledTag = r.Tag;
            settings.InstalledName = r.ShortName;
            settings.InstalledChannel = channel == Channel.Nightly ? "nightly" : "stable";
            settings.InstalledPublished = r.Published;
            settings.InstalledFiles = r.MapZips.Select(a => new InstalledFile { Name = a.Name, Sha256 = a.Sha256, Size = a.Size }).ToList();
        }

        /// <summary>Bytes still to download for the release (parts already there and installed zips with the same
        /// content count as done).</summary>
        public long Remaining(Release r)
        {
            long left = 0;
            foreach (var a in r.MapZips)
            {
                if (Reusable(a) != null) continue;
                var part = new FileInfo(PartPath(a));
                left += a.Size - (part.Exists && SameAsset(a) ? Math.Min(part.Length, a.Size) : 0);
            }
            return left;
        }

        /// <summary>An installed zip with the very bytes of this asset under another name (v3.2 stable = the v3.2
        /// nightly renamed): it is linked instead of downloaded again. Known by the sha256 recorded at its install.</summary>
        string Reusable(Asset a)
        {
            if (a.Sha256 == null || !HasInstalled()) return null;
            var f = settings.InstalledFiles.FirstOrDefault(x => x.Sha256 == a.Sha256 && x.Size == a.Size);
            if (f == null) return null;
            string path = Path.Combine(Mods, f.Name);
            return File.Exists(path) && new FileInfo(path).Length == a.Size ? path : null;
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern bool CreateHardLink(string newFile, string existing, IntPtr security);

        /// <summary>Puts the content of an installed zip into the asset's .part: a hard link (instant, no space),
        /// else a copy.</summary>
        void TakeFrom(string src, Asset a)
        {
            string part = PartPath(a);
            TryDelete(part);
            if (!CreateHardLink(part, src, IntPtr.Zero)) File.Copy(src, part);
            File.WriteAllText(PartInfoPath(a), Key(a));
            Log.Write($"{a.Name}: same content as {Path.GetFileName(src)} already in mods, taken from it");
        }

        string PartPath(Asset a) => Path.Combine(Mods, a.Name + ".part");
        string PartInfoPath(Asset a) => Path.Combine(Mods, a.Name + ".part.txt");
        static string Key(Asset a) => (a.Sha256 ?? a.Updated.ToString("o")) + "|" + a.Size;

        /// <summary>A .part belongs to this very asset (the nightly is replaced under the same name).</summary>
        bool SameAsset(Asset a)
        {
            try { return File.Exists(PartInfoPath(a)) && File.ReadAllText(PartInfoPath(a)).Trim() == Key(a); }
            catch { return false; }
        }

        public async Task Install(Release r, Channel channel, Action<Progress> report, CancellationToken ct)
        {
            if (BeamNG.Running()) throw new UserError(T.Get("game.running"));
            var zips = r.MapZips;
            if (zips.Count == 0) throw new InvalidOperationException("no map zip on " + r.Tag);
            Directory.CreateDirectory(Mods);

            long need = Remaining(r) + (200L << 20);
            long free = FreeSpace(Mods);
            if (free >= 0 && free < need) throw new UserError(T.F("dl.space", T.Size(need), T.Size(free)));

            var gh = new GitHub(settings.Repo);
            var p = new Progress { Phase = "download", Total = zips.Sum(a => a.Size), Files = zips.Count };
            Log.Write($"install of {r.Tag} into {Mods}: {zips.Count} zips, {Remaining(r)} bytes to download");
            long before = 0;
            try
            {
                for (int i = 0; i < zips.Count; i++)
                {
                    var a = zips[i];
                    p.File = i + 1;
                    p.FileName = a.Name;
                    if (Reusable(a) is string src && !(SameAsset(a) && File.Exists(PartPath(a)) && new FileInfo(PartPath(a)).Length == a.Size))
                        TakeFrom(src, a);
                    var t0 = DateTime.UtcNow;
                    await DownloadOne(gh, a, p, before, report, ct);
                    Log.Write($"{a.Name}: complete and checked ({(DateTime.UtcNow - t0).TotalSeconds:0} s)");
                    before += a.Size;
                }
            }
            catch (OperationCanceledException)
            {
                Log.Write($"install of {r.Tag} stopped at {p.Done} of {p.Total} bytes: the parts stay for next time");
                throw;
            }
            catch (Exception e)
            {
                Log.Write($"install of {r.Tag} failed: {e.Message}");
                throw;
            }

            p.Phase = "finish";
            report(p);
            if (BeamNG.Running()) throw new UserError(T.Get("game.running"));
            var names = new HashSet<string>(zips.Select(a => a.Name), StringComparer.OrdinalIgnoreCase);
            var removed = new List<string>();
            foreach (var f in LocalZips())
            {
                bool sameFolder = string.Equals(f.DirectoryName?.TrimEnd('\\'), Mods.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase);
                if (sameFolder && names.Contains(f.Name)) { f.Delete(); continue; }   // replaced just below
                f.Delete();
                removed.Add(f.Name);
                Log.Write($"old map zip removed: {f.FullName}");
            }
            foreach (var a in zips)
            {
                File.Move(PartPath(a), Path.Combine(Mods, a.Name));
                TryDelete(PartInfoPath(a));
            }
            ClearLevelCache();
            Record(r, channel);
            settings.Save();
            FixDb(removed);
            Log.Write($"installed {r.Tag} ({string.Join(", ", names)})");
        }

        async Task DownloadOne(GitHub gh, Asset a, Progress p, long before, Action<Progress> report, CancellationToken ct)
        {
            string part = PartPath(a);
            if (!SameAsset(a)) { TryDelete(part); File.WriteAllText(PartInfoPath(a), Key(a)); }
            long have = File.Exists(part) ? new FileInfo(part).Length : 0;
            if (have > a.Size) { TryDelete(part); have = 0; }
            if (have > 0) Log.Write($"{a.Name}: going on from {have} bytes");

            using (var sha = SHA256.Create())
            {
                var buf = new byte[1 << 20];
                // the part already there goes into the hash first
                if (have > 0)
                {
                    p.Done = before + have;
                    p.Phase = have == a.Size ? "verify" : "download";
                    report(p);
                }
                if (have > 0)
                    using (var f = new FileStream(part, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
                    {
                        int n;
                        while ((n = await f.ReadAsync(buf, 0, buf.Length, ct)) > 0) sha.TransformBlock(buf, 0, n, null, 0);
                    }

                var window = new Queue<KeyValuePair<DateTime, long>>();
                DateTime lastReport = DateTime.MinValue;
                for (int attempt = 0; have < a.Size; attempt++)
                {
                    try
                    {
                        using (var resp = await gh.Open(a, have, ct))
                        {
                            if (have > 0 && resp.StatusCode != HttpStatusCode.PartialContent)
                            {
                                // the server sent the whole file: start again from 0
                                have = 0;
                                sha.Initialize();
                                TryDelete(part);
                            }
                            using (var src = await resp.Content.ReadAsStreamAsync())
                            using (var dst = new FileStream(part, FileMode.Append, FileAccess.Write, FileShare.Read, 1 << 20))
                            {
                                int n;
                                while ((n = await ReadWithTimeout(src, buf, ct)) > 0)
                                {
                                    await dst.WriteAsync(buf, 0, n, ct);
                                    sha.TransformBlock(buf, 0, n, null, 0);
                                    have += n;
                                    var now = DateTime.UtcNow;
                                    window.Enqueue(new KeyValuePair<DateTime, long>(now, have));
                                    while (window.Count > 2 && (now - window.Peek().Key).TotalSeconds > 4) window.Dequeue();
                                    if ((now - lastReport).TotalMilliseconds > 150)
                                    {
                                        lastReport = now;
                                        var first = window.Peek();
                                        double s = (now - first.Key).TotalSeconds;
                                        p.BytesPerSecond = s > 0.5 ? (have - first.Value) / s : p.BytesPerSecond;
                                        p.Done = before + have;
                                        report(p);
                                    }
                                }
                            }
                        }
                        if (have < a.Size) throw new IOException("the connection closed early");
                    }
                    catch (Exception e) when (!(e is OperationCanceledException) && attempt < 5 && !(e is UnauthorizedAccessException))
                    {
                        Log.Write($"{a.Name}: {e.Message}, try {attempt + 2} at {have}");
                        await Task.Delay(TimeSpan.FromSeconds(2 + attempt * 3), ct);
                        have = File.Exists(part) ? new FileInfo(part).Length : 0;
                        // the hash must follow the file: hash the part again
                        sha.Initialize();
                        if (have > 0)
                            using (var f = new FileStream(part, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20))
                            {
                                int n;
                                while ((n = await f.ReadAsync(buf, 0, buf.Length, ct)) > 0) sha.TransformBlock(buf, 0, n, null, 0);
                            }
                    }
                }
                sha.TransformFinalBlock(buf, 0, 0);
                p.Done = before + a.Size;
                p.Phase = "verify";
                report(p);
                string got = Hex(sha.Hash);
                if (a.Sha256 != null && got != a.Sha256)
                {
                    TryDelete(part);
                    TryDelete(PartInfoPath(a));
                    Log.Write($"{a.Name}: sha256 {got}, the release says {a.Sha256}");
                    throw new UserError(T.Get("dl.badhash"));
                }
                p.Phase = "download";
            }
        }

        /// <summary>A read that gives up after 60 s without a byte (a dead connection never ends otherwise).</summary>
        static async Task<int> ReadWithTimeout(Stream s, byte[] buf, CancellationToken ct)
        {
            using (var cts = CancellationTokenSource.CreateLinkedTokenSource(ct))
            {
                var read = s.ReadAsync(buf, 0, buf.Length, cts.Token);
                var done = await Task.WhenAny(read, Task.Delay(TimeSpan.FromSeconds(60), cts.Token));
                if (done != read)
                {
                    ct.ThrowIfCancellationRequested();
                    throw new IOException("no data for 60 s");
                }
                cts.Cancel();
                return await read;
            }
        }

        static long FreeSpace(string folder)
        {
            try { return new DriveInfo(Path.GetPathRoot(Path.GetFullPath(folder))).AvailableFreeSpace; }
            catch { return -1; }
        }

        static void TryDelete(string path)
        {
            try { if (File.Exists(path)) File.Delete(path); } catch { /* in use */ }
        }

        /// <summary>The shapes and textures the game converted for the old zip (temp\levels\magliaso_pura): a new zip
        /// with older file dates would keep using them (the v3.1 missing materials).</summary>
        public void ClearLevelCache()
        {
            string cache = Path.Combine(UserFolder, "temp", "levels", BeamNG.Level);
            try
            {
                if (Directory.Exists(cache)) { Directory.Delete(cache, true); Log.Write("level cache cleared: " + cache); }
            }
            catch (Exception e) { Log.Write("level cache not cleared: " + e.Message); }
        }

        /// <summary>Takes every Magliaso zip out of mods (and the half downloads).</summary>
        public void Remove()
        {
            if (BeamNG.Running()) throw new UserError(T.Get("game.running"));
            var removed = new List<string>();
            foreach (var f in LocalZips()) { f.Delete(); removed.Add(f.Name); Log.Write("removed " + f.FullName); }
            try
            {
                if (Directory.Exists(Mods))
                    foreach (var f in Directory.GetFiles(Mods, "magliaso_pura*.zip.part*")) File.Delete(f);
            }
            catch { /* in use */ }
            ClearLevelCache();
            Forget();
            settings.Save();
            FixDb(removed);
        }

        /// <summary>mods\db.json: entries of removed zips go, the installed zips are turned on (BeamNG turns every mod
        /// off after a game update). Untouched when nothing changes or when it cannot be read; a copy is kept.</summary>
        public void FixDb(IEnumerable<string> removed = null)
        {
            string db = Path.Combine(Mods, "db.json");
            if (!File.Exists(db)) return;
            var gone = new HashSet<string>(removed ?? Enumerable.Empty<string>(), StringComparer.OrdinalIgnoreCase);
            var ours = new HashSet<string>(settings.InstalledFiles.Select(f => f.Name), StringComparer.OrdinalIgnoreCase);
            try
            {
                var root = Settings.Json.DeserializeObject(File.ReadAllText(db, Encoding.UTF8)) as Dictionary<string, object>;
                if (root == null || !(root.TryGetValue("mods", out var m) && m is Dictionary<string, object> mods)) return;
                int changed = 0;
                foreach (var key in mods.Keys.ToList())
                {
                    if (!(mods[key] is Dictionary<string, object> e)) continue;
                    string file = e.TryGetValue("filename", out var fn) && fn is string s && s.Length > 0 ? s : key + ".zip";
                    file = Path.GetFileName(file.Replace('/', '\\'));
                    if (gone.Contains(file) && !ours.Contains(file)) { mods.Remove(key); changed++; }
                    else if (ours.Contains(file) && !(e.TryGetValue("active", out var act) && act is bool on && on))
                    {
                        e["active"] = true;
                        changed++;
                    }
                }
                if (changed == 0) return;
                Directory.CreateDirectory(Settings.Dir);
                File.Copy(db, Path.Combine(Settings.Dir, "db.json.bak"), true);
                File.WriteAllText(db, Settings.Json.Serialize(root), new UTF8Encoding(false));
                Log.Write($"mods\\db.json: {changed} entries changed (copy in {Settings.Dir})");
            }
            catch (Exception e) { Log.Write("mods\\db.json not changed: " + e.Message); }
        }
    }

    public enum Channel { Stable, Nightly }

    /// <summary>An error whose message is written for the player (shown as it is).</summary>
    public sealed class UserError : Exception
    {
        public UserError(string message) : base(message) { }
    }
}
