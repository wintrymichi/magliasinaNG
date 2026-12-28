using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>The Ticino's zips built from the installed ones before its installer runs (Updates.cs: only what changed is
    /// downloaded). The installer then finds them in place; what could not be built it downloads as always. One zone after
    /// the other: the new zips of a zone lie beside the old ones as .part and take their place together, because a file may
    /// have moved from one zip of the zone to the next. So the disk needs room for one zone, not for the whole Ticino.</summary>
    public sealed partial class TicinoInstall
    {
        async Task FromInstalled(GitHub gh, Release r, Action<State> report, CancellationToken ct)
        {
            var groups = Ticino.Zips(r, zones).Where(a => a.Sha256 != null).GroupBy(a => Ticino.ZoneOf(a.Name)).ToList();
            if (!groups.SelectMany(g => g).Any(a => Updates.Any(r, a))) return;
            if (BeamNG.Running()) return;                       // the installer says it
            StopTools();
            var known = ReadChecked(user);
            int file = 0;
            foreach (var g in groups.OrderBy(g => g.Key == "base" ? 0 : 1).ThenBy(g => g.Key, StringComparer.Ordinal))
            {
                var olds = Installed(g.Key);
                if (olds.Count == 0) { file += g.Count(); continue; }
                var todo = new List<Asset>();
                foreach (var a in g)
                {
                    ct.ThrowIfCancellationRequested();
                    file++;
                    if (!Updates.Any(r, a)) continue;
                    string here = olds.FirstOrDefault(f => string.Equals(Path.GetFileName(f), a.Name, StringComparison.OrdinalIgnoreCase));
                    if (here != null && new FileInfo(here).Length == a.Size)
                    {
                        if (known.TryGetValue(a.Name, out var k) && k == Mark(a, here)) continue;
                        Show("check", a, file, report);
                        if (await Task.Run(() => Installer.HashFile(here, ct), ct) == a.Sha256) { known[a.Name] = Mark(a, here); WriteChecked(known); continue; }
                    }
                    todo.Add(a);
                }
                if (todo.Count == 0) continue;
                string folder = Path.GetDirectoryName(olds[0]);
                long free = Ticino.Free(folder);
                if (free >= 0 && free < todo.Sum(a => a.Size) + (2L << 30)) { Log.Write($"ticino update: not enough space for {g.Key} beside its old zips"); continue; }

                var built = new List<Asset>();
                foreach (var a in todo)
                {
                    string part = Path.Combine(folder, a.Name + ".part"), info = part + ".txt";
                    if (!File.Exists(info) || File.ReadAllText(info) != a.Sha256) { File.Delete(part); File.WriteAllText(info, a.Sha256); }
                    Show("patch", a, file - g.Count() + g.ToList().IndexOf(a) + 1, report);
                    lock (gate) { left[a.Name] = a.Size; Count(); now.Restart(st.Done); if (!started) mean.Restart(st.Done); started = true; }
                    long fetchedBefore = st.Fetched, got = 0;
                    bool ok = await Updates.Build(gh, r, a, olds, part, (at, n, all) =>
                    {
                        lock (gate)
                        {
                            got = n;
                            left[a.Name] = a.Size - at;
                            Count();
                            st.Fetched = fetchedBefore + n;
                            now.Track(st.Done);
                            mean.Track(st.Done);
                            st.BytesPerSecond = now.BytesPerSecond;
                            st.Mean = mean.BytesPerSecond;
                            report(Copy());
                        }
                    }, ct);
                    if (ok) built.Add(a);
                    else { File.Delete(part); File.Delete(info); lock (gate) { left[a.Name] = a.Size; Count(); } }
                }
                // from here to the end of the zone nothing is cut
                foreach (var a in built)
                {
                    string part = Path.Combine(folder, a.Name + ".part");
                    string to = olds.FirstOrDefault(f => string.Equals(Path.GetFileName(f), a.Name, StringComparison.OrdinalIgnoreCase)) ?? Path.Combine(folder, a.Name);
                    File.Delete(to);
                    File.Move(part, to);
                    File.Delete(part + ".txt");
                    known[a.Name] = Mark(a, to);
                    WriteChecked(known);
                    lock (gate) { left.Remove(a.Name); Count(); }
                    Log.Write("ticino update: " + a.Name + " in place");
                }
            }
            lock (gate) { st.Phase = "prepare"; st.FileName = ""; now.Rebase(st.Done); mean.Rebase(st.Done); report(Copy()); }
        }

        void Show(string phase, Asset a, int file, Action<State> report)
        {
            lock (gate) { st.Phase = phase; st.File = file; st.FileName = a.Name; report(Copy()); }
        }

        /// <summary>The zips of a zone in the places the installer looks at.</summary>
        List<string> Installed(string zone)
        {
            var list = new List<string>();
            var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var p in places)
                try
                {
                    if (!Directory.Exists(p)) continue;
                    foreach (var f in Directory.GetFiles(p, "ticino_*.zip"))
                        // a folder can be reached twice (the junction in mods and the folder itself)
                        if (f.EndsWith(".zip", StringComparison.OrdinalIgnoreCase) && Ticino.ZoneOf(Path.GetFileName(f)) == zone && names.Add(Path.GetFileName(f))) list.Add(f);
                }
                catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { Log.Write("ticino update: " + e.Message); }
            return list;
        }

        /// <summary>The helper and the server hold zips open; with the game closed they have nothing to do (the installer
        /// stops them too).</summary>
        static void StopTools()
        {
            foreach (var p in Process.GetProcessesByName("ticino_helper").Concat(Process.GetProcessesByName("ticino_server")))
                using (p)
                    try { p.Kill(); p.WaitForExit(3000); } catch (Exception e) { Log.Write("ticino helper: " + e.Message); }
        }

        // the installer's own list of zips it has checked (ticino_download\checked.json, install_ticino.ps1 Test-Installed)
        static string CheckedOf(string user) => Path.Combine(user, "ticino_download", "checked.json");

        static string Mark(Asset a, string f)
        {
            var i = new FileInfo(f);
            return a.Sha256 + "|" + i.Length + "|" + i.LastWriteTimeUtc.Ticks;
        }

        /// <summary>Zip name -> Mark() of the zips that passed their sha256.</summary>
        internal static Dictionary<string, string> ReadChecked(string user)
        {
            string file = CheckedOf(user);
            var known = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            try
            {
                if (File.Exists(file) && Settings.Json.DeserializeObject(File.ReadAllText(file)) is IDictionary<string, object> d)
                    foreach (var k in d) if (k.Value is string v) known[k.Key] = v;
            }
            catch (Exception e) { Log.Write("ticino checked.json: " + e.Message); }
            return known;
        }

        void WriteChecked(Dictionary<string, string> known)
        {
            Directory.CreateDirectory(work);
            File.WriteAllText(CheckedOf(user), Settings.Json.Serialize(known), Encoding.ASCII);     // names and numbers only
        }
    }
}
