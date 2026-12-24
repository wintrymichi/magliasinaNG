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
        public string Phase = "";       // download | patch | verify | finish
        public long Done, Total;
        public double BytesPerSecond;
        internal readonly Speed Speed = new Speed();
        public int File, Files;
        public string FileName = "";
        /// <summary>Phase patch (only what changed): bytes downloaded and to download for this zip.</summary>
        public long Fetched, ToFetch;
    }

    /// <summary>The map in the game's mods folder: which version is there, installing a release (download beside the
    /// zips as .part, resumable, sha256 checked, old Magliaso zips removed only once the new ones are complete),
    /// removing it, and mods\db.json (after a game update BeamNG turns every mod off).</summary>
    public sealed class Installer
    {
        readonly Settings settings;
        public string UserFolder { get; }
        public string Mods => BeamNG.Mods(UserFolder);

        /// <summary>The zip names of the installed version.</summary>
        public IEnumerable<string> InstalledNames => settings.InstalledFiles.Select(f => f.Name);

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

        /// <summary>The installed zips are damaged: forget them, so «Install» downloads them again.</summary>
        public void ForgetInstalled()
        {
            Log.Write($"installed {settings.InstalledTag} forgotten (damaged files)");
            Forget();
            settings.Save();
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

        internal static string HashFile(string path, CancellationToken ct, Action<long> progress = null)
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
                    if ((done & ((64L << 20) - 1)) < n) progress?.Invoke(done);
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
                    await DownloadOne(gh, r, a, p, before, report, ct);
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
            // the version installed so far goes to PreviousDir (a rename on the same disk: no copy, no download to go
            // back), unless the player turned that off or it is the very same version
            bool keep = settings.KeepPrevious && HasInstalled() && !Matches(r);
            var kept = keep ? KeepAsPrevious() : new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var f in LocalZips())
            {
                bool sameFolder = string.Equals(f.DirectoryName?.TrimEnd('\\'), Mods.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase);
                if (sameFolder && names.Contains(f.Name)) { f.Delete(); continue; }   // replaced just below
                f.Delete();
                removed.Add(f.Name);
                Log.Write($"old map zip removed: {f.FullName}");
            }
            removed.AddRange(kept.Where(n => !names.Contains(n)));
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
            DisabledOthers = OtherMods.DisableAll(this);
        }

        /// <summary>The other mods that change the map (test overlays zz_mng_*, other zips with the level inside) turned
        /// off by the last install: shown to the player.</summary>
        public List<string> DisabledOthers { get; private set; } = new List<string>();

        // ------------------------------------------------------------------------------------------------ previous version

        /// <summary>Where the version installed before the current one waits (outside mods: the game does not load it).</summary>
        public string PreviousDir => Path.Combine(UserFolder, "magliasina_previous");

        /// <summary>The previous version is there, every zip with its size.</summary>
        public bool HasPrevious()
        {
            if (settings.PreviousFiles.Count == 0 || settings.PreviousTag == null) return false;
            return settings.PreviousFiles.All(f => { var fi = new FileInfo(Path.Combine(PreviousDir, f.Name)); return fi.Exists && fi.Length == f.Size; });
        }

        public long PreviousSize => settings.PreviousFiles.Sum(f => f.Size);

        /// <summary>Moves the installed zips to PreviousDir (what was there before goes) and records them as the previous
        /// version. Returns the names moved.</summary>
        HashSet<string> KeepAsPrevious()
        {
            var moved = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            try
            {
                DropPrevious();
                Directory.CreateDirectory(PreviousDir);
                foreach (var f in settings.InstalledFiles)
                {
                    File.Move(Path.Combine(Mods, f.Name), Path.Combine(PreviousDir, f.Name));
                    moved.Add(f.Name);
                }
                settings.PreviousTag = settings.InstalledTag;
                settings.PreviousName = settings.InstalledName;
                settings.PreviousChannel = settings.InstalledChannel;
                settings.PreviousPublished = settings.InstalledPublished;
                settings.PreviousFiles = settings.InstalledFiles.Select(f => new InstalledFile { Name = f.Name, Sha256 = f.Sha256, Size = f.Size }).ToList();
                Log.Write($"{settings.InstalledTag} kept as the previous version in {PreviousDir}");
            }
            catch (Exception e)
            {
                // not kept: the old zips are removed as before
                Log.Write("previous version not kept: " + e.Message);
                foreach (var n in moved.ToList())
                    try { File.Move(Path.Combine(PreviousDir, n), Path.Combine(Mods, n)); moved.Remove(n); } catch { }
                ForgetPrevious();
            }
            return moved;
        }

        /// <summary>Deletes the kept previous version (to free the space, or before keeping a newer one).</summary>
        public void DropPrevious()
        {
            try
            {
                if (Directory.Exists(PreviousDir))
                    foreach (var f in Directory.GetFiles(PreviousDir)) File.Delete(f);
            }
            catch (Exception e) { Log.Write("previous version not deleted: " + e.Message); }
            ForgetPrevious();
        }

        void ForgetPrevious()
        {
            settings.PreviousTag = settings.PreviousName = settings.PreviousChannel = null;
            settings.PreviousPublished = null;
            settings.PreviousFiles = new List<InstalledFile>();
        }

        /// <summary>Puts the previous version back into mods and the current one in its place (so the swap can be undone),
        /// clears the level cache, fixes db.json and holds the version (no automatic update away from it).</summary>
        public void Rollback()
        {
            if (BeamNG.Running()) throw new UserError(T.Get("game.running"));
            if (!HasPrevious()) throw new UserError(T.Get("prev.none"));
            string swap = Path.Combine(UserFolder, "magliasina_swap");
            Directory.CreateDirectory(swap);
            var cur = settings.InstalledFiles.Where(f => File.Exists(Path.Combine(Mods, f.Name))).ToList();
            foreach (var f in cur) File.Move(Path.Combine(Mods, f.Name), Path.Combine(swap, f.Name));
            foreach (var f in settings.PreviousFiles)
            {
                string dst = Path.Combine(Mods, f.Name);
                if (File.Exists(dst)) File.Delete(dst);   // a stray copy of the same name
                File.Move(Path.Combine(PreviousDir, f.Name), dst);
            }
            foreach (var f in cur) File.Move(Path.Combine(swap, f.Name), Path.Combine(PreviousDir, f.Name));
            try { Directory.Delete(swap); } catch { }

            var removed = cur.Select(f => f.Name).Where(n => !settings.PreviousFiles.Any(p => string.Equals(p.Name, n, StringComparison.OrdinalIgnoreCase))).ToList();
            var t = (settings.InstalledTag, settings.InstalledName, settings.InstalledChannel, settings.InstalledPublished, settings.InstalledFiles);
            settings.InstalledTag = settings.PreviousTag;
            settings.InstalledName = settings.PreviousName;
            settings.InstalledChannel = settings.PreviousChannel;
            settings.InstalledPublished = settings.PreviousPublished;
            settings.InstalledFiles = settings.PreviousFiles;
            settings.PreviousTag = t.Item1;
            settings.PreviousName = t.Item2;
            settings.PreviousChannel = t.Item3;
            settings.PreviousPublished = t.Item4;
            settings.PreviousFiles = cur.Count == t.Item5.Count ? t.Item5 : new List<InstalledFile>();
            settings.HoldTag = settings.InstalledTag;
            ClearLevelCache();
            settings.Save();
            FixDb(removed);
            Log.Write($"back to {settings.InstalledTag} (held); {settings.PreviousTag} kept as the previous version");
        }

        /// <summary>Hashes the installed zips again: false (and the name) when one is damaged or changed.</summary>
        public async Task<string> VerifyInstalled(Action<double> progress, CancellationToken ct)
        {
            long total = settings.InstalledFiles.Sum(f => f.Size), done = 0;
            foreach (var f in settings.InstalledFiles)
            {
                string path = Path.Combine(Mods, f.Name);
                if (!File.Exists(path) || new FileInfo(path).Length != f.Size) return f.Name;
                if (f.Sha256 == null) { done += f.Size; continue; }
                long start = done;
                string got = await Task.Run(() => HashFile(path, ct, n => progress?.Invoke((start + n) / (double)Math.Max(1, total))), ct);
                done += f.Size;
                if (got != f.Sha256) { Log.Write($"verify: {f.Name} has sha256 {got}, installed as {f.Sha256}"); return f.Name; }
            }
            Log.Write("verify: every installed zip is intact");
            return null;
        }

        /// <summary>The Magliaso zips an update can be built from: in mods, and the version kept before.</summary>
        List<string> OldZips()
        {
            var list = LocalZips().Select(f => f.FullName).ToList();
            try { if (Directory.Exists(PreviousDir)) list.AddRange(Directory.GetFiles(PreviousDir, "*.zip").Where(f => IsMapZip(Path.GetFileName(f)))); }
            catch (Exception e) { Log.Write("previous version not read: " + e.Message); }
            return list;
        }

        /// <summary>Bytes the update to this release really downloads, or -1: nothing here to build it from.</summary>
        public async Task<long> UpdateCost(Release r, CancellationToken ct)
        {
            var gh = new GitHub(settings.Repo);
            var olds = OldZips();
            long sum = 0;
            bool less = false;
            foreach (var a in r.MapZips)
            {
                if (Reusable(a) != null) { less = true; continue; }
                long c = await Updates.Cost(gh, r, a, olds, ct);
                if (c >= 0 && c < a.Size) { less = true; sum += c; } else sum += a.Size;
            }
            return less ? sum : -1;
        }

        /// <summary>Builds the zip from the installed ones, downloading only what changed.</summary>
        Task<bool> FromInstalled(GitHub gh, Release r, Asset a, Progress p, long before, Action<Progress> report, CancellationToken ct)
        {
            bool first = true;
            return Updates.Build(gh, r, a, OldZips(), PartPath(a), (at, got, all) =>
            {
                if (first) { p.Speed.Restart(before + at); first = false; }
                p.Speed.Track(before + at);
                p.Phase = at < a.Size ? "patch" : "verify";
                p.BytesPerSecond = p.Speed.BytesPerSecond;
                p.Done = before + at;
                p.Fetched = got;
                p.ToFetch = all;
                report(p);
            }, ct);
        }

        async Task DownloadOne(GitHub gh, Release r, Asset a, Progress p, long before, Action<Progress> report, CancellationToken ct)
        {
            string part = PartPath(a);
            if (!SameAsset(a)) { TryDelete(part); File.WriteAllText(PartInfoPath(a), Key(a)); }
            long have = File.Exists(part) ? new FileInfo(part).Length : 0;
            if (have > a.Size) { TryDelete(part); have = 0; }
            if (have > 0) Log.Write($"{a.Name}: going on from {have} bytes");
            if (have < a.Size && await FromInstalled(gh, r, a, p, before, report, ct)) return;
            have = File.Exists(part) ? new FileInfo(part).Length : 0;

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

                if (have < a.Size) p.Phase = "download";
                p.Speed.Rebase(before + have);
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
                                    p.Speed.Track(before + have);
                                    if ((now - lastReport).TotalMilliseconds > 150)
                                    {
                                        lastReport = now;
                                        p.BytesPerSecond = p.Speed.BytesPerSecond;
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
                        p.Speed.Rebase(before + have);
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
            DropPrevious();
            Forget();
            settings.HoldTag = null;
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
                    // BeamMP's session copies (mods\multiplayer\magliaso_pura_vX.zip, key "multiplayermagliaso_pura_vX")
                    // have our zips' file names: never turned on here, the map would load twice
                    if ((e.TryGetValue("fullpath", out var fp) && fp is string fps && fps.IndexOf("/multiplayer/", StringComparison.OrdinalIgnoreCase) >= 0)
                        || (e.TryGetValue("dirname", out var dn) && dn is string dns && dns.IndexOf("/multiplayer/", StringComparison.OrdinalIgnoreCase) >= 0)) continue;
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
