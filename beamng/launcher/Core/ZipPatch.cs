using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>Builds the new zip of a release from the zips already on the disk (michi, 2026-12-24: "si aggiorna solo quello
    /// che è stato cambiato"). The release has a small update file beside each zip (&lt;zip&gt;.&lt;old version&gt;.mngpatch, written by
    /// beamng/release/zip_patch.py, which describes the format): members the old zips have are copied, changed ones are
    /// made from the old ones and deflated again, the rest is downloaded out of the new zip by ranges. The result is
    /// the release's zip byte for byte. It is written from the start to the end, so a stopped build is a valid first part
    /// of the zip: this class or a plain download goes on from it.</summary>
    public sealed class ZipPatch
    {
        /// <summary>Bytes [start, end) of the new zip on the release.</summary>
        public delegate Task<byte[]> Fetch(long start, long end, CancellationToken ct);

        const int Chunk = 4 << 20;              // one request
        const int Gap = 64 << 10;               // a hole this small between two downloads is downloaded too
        const long Window = 256L << 20;         // bytes being made or waiting to be written

        enum Kind { Copy, Make, Get }

        struct Steps { public uint Crc; public long Full; public int At, Length; }

        sealed class Member
        {
            public byte[] Head;
            public long Data;                   // place of the packed data in the new zip
            public bool Deflated, Again;
            public uint Crc;
            public long Packed, Full;
            public ulong Check;
            public List<Steps> Steps;
            public Kind Kind;
            public Old From;
            public Steps With;                  // Kind.Make: Length 0 = the old content as it is
        }

        /// <summary>A member of a zip on the disk.</summary>
        sealed class Old
        {
            public Source Zip;
            public long Header, Packed, Full;
            public int Method;
            public uint Crc;
        }

        sealed class Source : IDisposable
        {
            public readonly string Path;
            readonly FileStream f;
            public Source(string path) { Path = path; f = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete, 4096); }
            public long Length => f.Length;

            public byte[] Read(long at, long n)
            {
                var b = new byte[n];
                lock (f)
                {
                    f.Position = at;
                    int have = 0;
                    while (have < b.Length)
                    {
                        int k = f.Read(b, have, b.Length - have);
                        if (k <= 0) throw new EndOfStreamException(Path);
                        have += k;
                    }
                }
                return b;
            }

            public void Dispose() => f.Dispose();
        }

        sealed class Piece
        {
            public long At, Length, Weight;
            public Func<CancellationToken, Task<byte[]>> Make;
        }

        readonly byte[] payload;
        readonly List<Member> members = new List<Member>();
        readonly byte[] tail;
        List<Source> sources = new List<Source>();

        public long Size { get; }
        public string Sha256 { get; }
        /// <summary>Bytes of the update file itself.</summary>
        public long FileSize { get; }
        /// <summary>Bytes of the new zip that no old zip gives, after Plan.</summary>
        public long ToDownload { get; private set; }
        /// <summary>Members that had to be downloaded although the plan had them on the disk (a damaged old zip).</summary>
        public int Rescued => rescued;
        int rescued;

        public ZipPatch(byte[] file)
        {
            FileSize = file.Length;
            if (file.Length < 12 || System.Text.Encoding.ASCII.GetString(file, 0, 8) != "MNGPATCH") throw new InvalidDataException("not an update file");
            if (BitConverter.ToUInt32(file, 8) != 1) throw new InvalidDataException("an update file of a newer kind");
            using (var g = new GZipStream(new MemoryStream(file, 12, file.Length - 12), CompressionMode.Decompress))
            using (var m = new MemoryStream())
            {
                g.CopyTo(m);
                payload = m.ToArray();
            }
            int at = 0;
            Func<uint> U32 = () => { uint v = BitConverter.ToUInt32(payload, at); at += 4; return v; };
            Func<int, byte[]> Take = n => { var b = new byte[n]; Buffer.BlockCopy(payload, at, b, 0, n); at += n; return b; };
            Size = (long)BitConverter.ToUInt64(payload, 0);
            at = 8;
            Sha256 = Hex(Take(32));
            int count = (int)U32();
            long place = 0;
            for (int i = 0; i < count; i++)
            {
                var e = new Member();
                int head = BitConverter.ToUInt16(payload, at);
                at += 2;
                e.Head = Take(head);
                e.Deflated = payload[at++] == 8;
                e.Again = payload[at++] != 0;
                e.Crc = U32();
                e.Packed = U32();
                e.Full = U32();
                e.Check = BitConverter.ToUInt64(payload, at);
                at += 8;
                int lists = payload[at++];
                e.Steps = new List<Steps>(lists);
                for (int k = 0; k < lists; k++)
                {
                    var s = new Steps { Crc = U32(), Full = U32(), Length = (int)U32(), At = at };
                    at += s.Length;
                    e.Steps.Add(s);
                }
                e.Data = place + head;
                place = e.Data + e.Packed;
                members.Add(e);
            }
            tail = Take((int)U32());
            if (place + tail.Length != Size) throw new InvalidDataException("a damaged update file");
            ToDownload = Size;
        }

        static string Hex(byte[] b) => string.Concat(b.Select(x => x.ToString("x2")));

        // ------------------------------------------------------------------------------------------------ plan

        /// <summary>Looks which old zips give what. The zips stay open until Close.</summary>
        public void Plan(IEnumerable<string> zips)
        {
            Close();
            var exact = new Dictionary<string, Old>();
            var content = new Dictionary<string, Old>();
            foreach (var path in zips)
            {
                try
                {
                    var z = new Source(path);
                    sources.Add(z);
                    foreach (var o in Directory(z))
                    {
                        string c = o.Crc + "|" + o.Full;
                        if (!content.ContainsKey(c)) content[c] = o;
                        string x = c + "|" + o.Packed + "|" + o.Method;
                        if (!exact.ContainsKey(x)) exact[x] = o;
                    }
                }
                catch (Exception e) when (e is IOException || e is UnauthorizedAccessException || e is InvalidDataException)
                {
                    Log.Write("update: " + System.IO.Path.GetFileName(path) + " not used: " + e.Message);
                }
            }
            foreach (var m in members)
            {
                string c = m.Crc + "|" + m.Full;
                Old o;
                m.Kind = Kind.Get;
                m.From = null;
                m.With = default(Steps);
                if (m.Packed == 0) m.Kind = Kind.Copy;
                else if (exact.TryGetValue(c + "|" + m.Packed + "|" + (m.Deflated ? 8 : 0), out o)) { m.Kind = Kind.Copy; m.From = o; }
                else if (m.Again || !m.Deflated)
                {
                    if (content.TryGetValue(c, out o)) { m.Kind = Kind.Make; m.From = o; }
                    else
                        foreach (var s in m.Steps)
                            if (content.TryGetValue(s.Crc + "|" + s.Full, out o)) { m.Kind = Kind.Make; m.From = o; m.With = s; break; }
                }
            }
            // small holes between downloads: one request instead of two
            int last = -1;
            for (int i = 0; i < members.Count; i++)
            {
                if (members[i].Kind != Kind.Get) continue;
                if (last >= 0 && i > last + 1 && members[i].Data - (members[last].Data + members[last].Packed) <= Gap)
                    for (int k = last + 1; k < i; k++) members[k].Kind = Kind.Get;
                last = i;
            }
            ToDownload = members.Where(m => m.Kind == Kind.Get).Sum(m => m.Packed);
        }

        public void Close()
        {
            foreach (var s in sources) s.Dispose();
            sources = new List<Source>();
        }

        /// <summary>The members of a zip, from its directory at the end.</summary>
        static List<Old> Directory(Source z)
        {
            int n = (int)Math.Min(z.Length, 66000);
            var t = z.Read(z.Length - n, n);
            int e = n - 22;
            while (e >= 0 && BitConverter.ToUInt32(t, e) != 0x06054b50) e--;
            if (e < 0) throw new InvalidDataException("no zip directory");
            long size = BitConverter.ToUInt32(t, e + 12), at = BitConverter.ToUInt32(t, e + 16);
            if (at == uint.MaxValue || at + size > z.Length) throw new InvalidDataException("a zip of over 4 GB");
            var d = z.Read(at, size);
            var list = new List<Old>();
            for (int p = 0; p + 46 <= d.Length && BitConverter.ToUInt32(d, p) == 0x02014b50;)
            {
                list.Add(new Old
                {
                    Zip = z, Method = BitConverter.ToUInt16(d, p + 10), Crc = BitConverter.ToUInt32(d, p + 16),
                    Packed = BitConverter.ToUInt32(d, p + 20), Full = BitConverter.ToUInt32(d, p + 24), Header = BitConverter.ToUInt32(d, p + 42),
                });
                p += 46 + BitConverter.ToUInt16(d, p + 28) + BitConverter.ToUInt16(d, p + 30) + BitConverter.ToUInt16(d, p + 32);
            }
            return list;
        }

        // ------------------------------------------------------------------------------------------------ build

        static byte[] Packed(Old o)
        {
            var h = o.Zip.Read(o.Header, 30);
            if (BitConverter.ToUInt32(h, 0) != 0x04034b50) throw new InvalidDataException("no member at " + o.Header);
            return o.Zip.Read(o.Header + 30 + BitConverter.ToUInt16(h, 26) + BitConverter.ToUInt16(h, 28), o.Packed);
        }

        static byte[] Content(Old o)
        {
            var raw = Packed(o);
            if (o.Method == 0) return raw;
            if (o.Method != 8) throw new InvalidDataException("packed with method " + o.Method);
            var b = new byte[o.Full];
            using (var d = new DeflateStream(new MemoryStream(raw), CompressionMode.Decompress))
            {
                int have = 0, k;
                while (have < b.Length && (k = d.Read(b, have, b.Length - have)) > 0) have += k;
                if (have != b.Length) throw new InvalidDataException("a short member");
            }
            return b;
        }

        /// <summary>What Python's zlib writes at level 6 (.NET Framework's own zlib; another result is noticed by the check
        /// and that member downloaded).</summary>
        static byte[] Deflate(byte[] b)
        {
            using (var m = new MemoryStream(b.Length / 2 + 64))
            {
                using (var d = new DeflateStream(m, CompressionLevel.Optimal, true)) d.Write(b, 0, b.Length);
                return m.ToArray();
            }
        }

        /// <summary>The new content from the old one and its steps (zip_delta.c).</summary>
        byte[] Apply(byte[] old, Steps s, long full)
        {
            var b = new byte[full];
            int at = s.At, end = s.At + s.Length;
            long to = 0, side = 0;
            Func<long> Num = () =>
            {
                long v = 0;
                for (int shift = 0; ; shift += 7)
                {
                    if (at >= end || shift > 56) throw new InvalidDataException("steps cut short");
                    byte x = payload[at++];
                    v |= (long)(x & 127) << shift;
                    if (x < 128) return v;
                }
            };
            while (to < full)
            {
                long n = Num();
                if (n > end - at || n > full - to) throw new InvalidDataException("steps too long");
                Buffer.BlockCopy(payload, at, b, (int)to, (int)n);
                at += (int)n;
                to += n;
                side += n;
                if (to >= full) break;
                n = Num();
                long d = Num();
                side += (d & 1) != 0 ? -((d + 1) >> 1) : d >> 1;
                if (side < 0 || side + n > old.Length || n > full - to) throw new InvalidDataException("a step outside the old file");
                Array.Copy(old, side, b, to, n);
                to += n;
                side += n;
            }
            return b;
        }

        static bool Checks(Member m, byte[] packed)
        {
            if (packed.Length != m.Packed) return false;
            using (var sha = new SHA256CryptoServiceProvider()) return BitConverter.ToUInt64(sha.ComputeHash(packed), 0) == m.Check;
        }

        async Task<byte[]> Local(Member m, Fetch fetch, SemaphoreSlim work, CancellationToken ct)
        {
            byte[] data = null;
            if (m.Packed == 0) data = new byte[0];
            else
            {
                await work.WaitAsync(ct).ConfigureAwait(false);
                try
                {
                    data = await Task.Run(() =>
                    {
                        if (m.Kind == Kind.Copy)
                        {
                            var same = Packed(m.From);
                            // the same content and even the same length, but packed by another program
                            return !m.Deflated || Checks(m, same) ? same : Deflate(Content(m.From));
                        }
                        var c = Content(m.From);
                        if (m.With.Length > 0) c = Apply(c, m.With, m.Full);
                        return m.Deflated ? Deflate(c) : c;
                    }, ct).ConfigureAwait(false);
                    if (!Checks(m, data)) data = null;
                }
                catch (Exception e) when (e is IOException || e is InvalidDataException || e is UnauthorizedAccessException)
                {
                    Log.Write("update: a file of the old zip could not be used: " + e.Message);
                    data = null;
                }
                finally { work.Release(); }
            }
            if (data == null)
            {
                Interlocked.Increment(ref rescued);
                using (var all = new MemoryStream((int)m.Packed))
                {
                    for (long p = m.Data; p < m.Data + m.Packed; p += Chunk)
                    {
                        var part = await fetch(p, Math.Min(p + Chunk, m.Data + m.Packed), ct).ConfigureAwait(false);
                        all.Write(part, 0, part.Length);
                    }
                    data = all.ToArray();
                }
            }
            var b = new byte[m.Head.Length + data.Length];
            Buffer.BlockCopy(m.Head, 0, b, 0, m.Head.Length);
            Buffer.BlockCopy(data, 0, b, m.Head.Length, data.Length);
            return b;
        }

        List<Piece> Pieces(Fetch fetch, SemaphoreSlim work)
        {
            var list = new List<Piece>();
            Action<long, byte[]> Known = (at, b) => list.Add(new Piece { At = at, Length = b.Length, Make = _ => Task.FromResult(b) });
            for (int i = 0; i < members.Count; i++)
            {
                var m = members[i];
                if (m.Kind != Kind.Get)
                {
                    list.Add(new Piece { At = m.Data - m.Head.Length, Length = m.Head.Length + m.Packed, Weight = m.Packed + (m.Kind == Kind.Make ? 2 * m.Full : 0),
                                         Make = ct => Local(m, fetch, work, ct) });
                    continue;
                }
                Known(m.Data - m.Head.Length, m.Head);
                int k = i;
                while (k + 1 < members.Count && members[k + 1].Kind == Kind.Get) k++;
                long end = members[k].Data + members[k].Packed;
                for (long p = m.Data; p < end; p += Chunk)
                {
                    long from = p, to = Math.Min(p + Chunk, end);
                    list.Add(new Piece { At = from, Length = to - from, Weight = to - from, Make = ct => fetch(from, to, ct) });
                }
                i = k;
            }
            Known(Size - tail.Length, tail);
            return list;
        }

        /// <summary>Writes the new zip to `part` (going on from what is there), after Plan. False: the sha256 is not the
        /// release's (the file is deleted). An exception leaves a valid first part of the zip.</summary>
        public async Task<bool> Build(string part, Fetch fetch, Action<long> written, CancellationToken stop)
        {
            using (var cts = CancellationTokenSource.CreateLinkedTokenSource(stop))
            using (var work = new SemaphoreSlim(Math.Max(1, Math.Min(6, Environment.ProcessorCount - 1))))
            using (var sha = new SHA256CryptoServiceProvider())
            {
                var pieces = Pieces(fetch, work);
                var running = new Queue<KeyValuePair<Piece, Task<byte[]>>>();
                bool right;
                try
                {
                    using (var f = new FileStream(part, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.Read, 1 << 20))
                    {
                        int next = 0;
                        while (next < pieces.Count && pieces[next].At + pieces[next].Length <= f.Length) next++;
                        long at = next < pieces.Count ? pieces[next].At : Size;
                        f.SetLength(at);
                        var buf = new byte[1 << 20];
                        int n;
                        while ((n = await f.ReadAsync(buf, 0, buf.Length, stop).ConfigureAwait(false)) > 0) sha.TransformBlock(buf, 0, n, null, 0);
                        written(at);
                        long weight = 0;
                        while (next < pieces.Count || running.Count > 0)
                        {
                            while (next < pieces.Count && running.Count < 64 && (running.Count == 0 || weight + pieces[next].Weight <= Window))
                            {
                                var p = pieces[next++];
                                weight += p.Weight;
                                running.Enqueue(new KeyValuePair<Piece, Task<byte[]>>(p, p.Make(cts.Token)));
                            }
                            var first = running.Peek();
                            var b = await first.Value.ConfigureAwait(false);
                            running.Dequeue();
                            weight -= first.Key.Weight;
                            if (b.Length != first.Key.Length) throw new IOException("a part of the wrong length");
                            sha.TransformBlock(b, 0, b.Length, null, 0);
                            await f.WriteAsync(b, 0, b.Length, stop).ConfigureAwait(false);
                            at += b.Length;
                            written(at);
                        }
                        sha.TransformFinalBlock(buf, 0, 0);
                        right = at == Size && Hex(sha.Hash) == Sha256;
                    }
                }
                finally
                {
                    cts.Cancel();
                    // the others end before the zips are closed; their errors do not matter any more
                    foreach (var t in running) try { await t.Value.ConfigureAwait(false); } catch { }
                }
                if (!right) File.Delete(part);
                return right;
            }
        }
    }
}
