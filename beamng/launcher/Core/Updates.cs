using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>Updates that download only what changed: finds a zip's update file on the release, keeps it in the
    /// launcher's folder, and builds the zip with ZipPatch. Everything here may fail without harm: the caller then
    /// downloads the zip whole, going on from what was built.</summary>
    public static class Updates
    {
        public const string Suffix = ".mngpatch";

        /// <summary>The update files of a zip, one for each old version: &lt;zip&gt;.&lt;sizes of the old zips&gt;.mngpatch.</summary>
        static IEnumerable<Asset> Files(Release r, Asset zip) => r.Assets.Where(x =>
            x.Name.StartsWith(zip.Name + ".", StringComparison.OrdinalIgnoreCase) && x.Name.EndsWith(Suffix, StringComparison.OrdinalIgnoreCase));

        public static bool Any(Release r, Asset zip) => r != null && Files(r, zip).Any();

        /// <summary>The files to try, best first: the one made from the version on the disk (its zips' sizes are there), else
        /// the smallest: it still tells which files have not changed.</summary>
        static List<Asset> Candidates(Release r, Asset zip, List<string> olds)
        {
            var sizes = new HashSet<long>(olds.Select(f => new FileInfo(f).Length));
            long There(Asset a) => a.Name.Substring(zip.Name.Length + 1, a.Name.Length - zip.Name.Length - 1 - Suffix.Length).Split('-')
                .Sum(x => long.TryParse(x, out long n) && sizes.Contains(n) ? n : 0);
            return Files(r, zip).Where(a => a.Sha256 != null && a.Size <= zip.Size / 2).OrderByDescending(There).ThenBy(a => a.Size).Take(3).ToList();
        }

        static string Folder => Path.Combine(Settings.Dir, "updates");

        static readonly SemaphoreSlim one = new SemaphoreSlim(1);

        /// <summary>The bytes of an update file: from the launcher's folder, else from the release.</summary>
        static async Task<byte[]> FetchFile(GitHub gh, Asset a, CancellationToken ct)
        {
            string file = Path.Combine(Folder, a.Sha256 + Suffix);
            byte[] bytes = null;
            if (File.Exists(file) && new FileInfo(file).Length == a.Size) bytes = File.ReadAllBytes(file);
            if (bytes == null || Hash(bytes) != a.Sha256)
            {
                using (var ranges = new Ranges(gh, a))
                using (var m = new MemoryStream((int)a.Size))
                {
                    for (long p = 0; p < a.Size; p += 4 << 20)
                    {
                        var b = await ranges.Get(p, Math.Min(a.Size, p + (4 << 20)), ct).ConfigureAwait(false);
                        m.Write(b, 0, b.Length);
                    }
                    bytes = m.ToArray();
                }
                if (Hash(bytes) != a.Sha256) throw new IOException("the update file is damaged");
                Directory.CreateDirectory(Folder);
                foreach (var old in new DirectoryInfo(Folder).GetFiles("*" + Suffix))
                    if ((DateTime.UtcNow - old.LastWriteTimeUtc).TotalDays > 14) try { old.Delete(); } catch (IOException) { }
                File.WriteAllBytes(file, bytes);
            }
            return bytes;
        }

        /// <summary>The update file ready to use, its old zips looked up, or null when there is none or it does not help.
        /// The caller closes it.</summary>
        static async Task<ZipPatch> Open(GitHub gh, Release r, Asset zip, List<string> olds, CancellationToken ct)
        {
            olds = olds.Where(File.Exists).ToList();
            if (zip.Sha256 == null || olds.Count == 0) return null;
            foreach (var a in Candidates(r, zip, olds))
            {
                byte[] bytes;
                await one.WaitAsync(ct).ConfigureAwait(false);     // the window looks up the size while an update starts
                try { bytes = await FetchFile(gh, a, ct).ConfigureAwait(false); }
                finally { one.Release(); }
                var p = await Task.Run(() => new ZipPatch(bytes), ct).ConfigureAwait(false);
                // while a new version goes up its update files are there before its zips
                if (p.Sha256 != zip.Sha256 || p.Size != zip.Size) { Log.Write($"update: {a.Name} is for another {zip.Name}"); continue; }
                try { await Task.Run(() => p.Plan(olds), ct).ConfigureAwait(false); }
                catch { p.Close(); throw; }
                return p;
            }
            return null;
        }

        static string Hash(byte[] b)
        {
            using (var sha = new SHA256CryptoServiceProvider()) return string.Concat(sha.ComputeHash(b).Select(x => x.ToString("x2")));
        }

        /// <summary>Bytes the update of this zip downloads (its update file included), or -1 when it cannot be told: whole.</summary>
        public static async Task<long> Cost(GitHub gh, Release r, Asset zip, IEnumerable<string> olds, CancellationToken ct)
        {
            ZipPatch p = null;
            try
            {
                p = await Open(gh, r, zip, olds.ToList(), ct).ConfigureAwait(false);
                return p == null ? -1 : p.ToDownload + p.FileSize;
            }
            catch (Exception e) when (!(e is OperationCanceledException)) { Log.Write($"update: {zip.Name}: {e.Message}"); return -1; }
            finally { p?.Close(); }
        }

        /// <summary>Builds the zip in `part`. report: bytes of the zip there, bytes downloaded, bytes to download. True:
        /// the zip is whole and its sha256 right. False: download it as before (what `part` holds is good).</summary>
        public static async Task<bool> Build(GitHub gh, Release r, Asset zip, IEnumerable<string> olds, string part,
            Action<long, long, long> report, CancellationToken ct)
        {
            ZipPatch p = null;
            var t0 = DateTime.UtcNow;
            try
            {
                p = await Open(gh, r, zip, olds.ToList(), ct).ConfigureAwait(false);
                if (p == null) return false;
                if (p.ToDownload > zip.Size * 0.9) { Log.Write($"update: nearly all of {zip.Name} is new"); return false; }
                long own = p.FileSize, all = p.ToDownload + own;
                using (var ranges = new Ranges(gh, zip))
                {
                    var last = DateTime.MinValue;
                    bool ok = await p.Build(part, ranges.Get, at =>
                    {
                        if ((DateTime.UtcNow - last).TotalMilliseconds < 150 && at < zip.Size) return;
                        last = DateTime.UtcNow;
                        long got = own + ranges.Bytes;
                        report(at, got, Math.Max(all, got));
                    }, ct).ConfigureAwait(false);
                    Log.Write($"update: {zip.Name} {(ok ? "built" : "WRONG sha256, downloading it whole")}: {own + ranges.Bytes} bytes downloaded instead of {zip.Size}, " +
                              $"{p.Rescued} files taken from the release again, {(DateTime.UtcNow - t0).TotalSeconds:0} s");
                    return ok;
                }
            }
            catch (Exception e) when (!(e is OperationCanceledException) || !ct.IsCancellationRequested)
            {
                Log.Write($"update: {zip.Name} not built, downloading it: {e.Message}");
                return false;
            }
            finally { p?.Close(); }
        }

        /// <summary>Pieces of an asset: at most six requests at a time, straight to the storage GitHub points to (its link is
        /// asked for again when it runs out).</summary>
        sealed class Ranges : IDisposable
        {
            readonly GitHub gh;
            readonly Asset a;
            readonly SemaphoreSlim slots = new SemaphoreSlim(6);
            volatile string link;
            long bytes;
            public long Bytes => Interlocked.Read(ref bytes);

            public Ranges(GitHub gh, Asset a) { this.gh = gh; this.a = a; }

            public async Task<byte[]> Get(long start, long end, CancellationToken ct)
            {
                await slots.WaitAsync(ct).ConfigureAwait(false);
                try
                {
                    for (int attempt = 0; ; attempt++)
                    {
                        string used = link;
                        using (var cts = CancellationTokenSource.CreateLinkedTokenSource(ct))
                        {
                            cts.CancelAfter(TimeSpan.FromSeconds(120));     // 4 MB: under 35 KB/s the connection is dead
                            try
                            {
                                using (var resp = await gh.OpenRange(a, used, start, end, cts.Token).ConfigureAwait(false))
                                {
                                    if (resp.StatusCode != HttpStatusCode.PartialContent && !(start == 0 && end == a.Size)) throw new IOException("the server does not give parts");
                                    link = resp.RequestMessage.RequestUri.ToString();
                                    var b = new byte[end - start];
                                    int have = 0, n;
                                    using (var s = await resp.Content.ReadAsStreamAsync().ConfigureAwait(false))
                                    using (cts.Token.Register(s.Dispose))   // .NET Framework's network streams do not stop for a token
                                        while (have < b.Length && (n = await s.ReadAsync(b, have, b.Length - have, cts.Token).ConfigureAwait(false)) > 0) have += n;
                                    if (have < b.Length) throw new IOException("the connection closed early");
                                    Interlocked.Add(ref bytes, have);
                                    return b;
                                }
                            }
                            catch (Exception e) when (!ct.IsCancellationRequested && attempt < 5)
                            {
                                if (used != null) link = null;
                                Log.Write($"update: {a.Name} at {start}: {e.Message}, try {attempt + 2}");
                            }
                        }
                        ct.ThrowIfCancellationRequested();
                        await Task.Delay(TimeSpan.FromSeconds(1 + attempt * 3), ct).ConfigureAwait(false);
                    }
                }
                finally { slots.Release(); }
            }

            public void Dispose() => slots.Dispose();
        }
    }
}
