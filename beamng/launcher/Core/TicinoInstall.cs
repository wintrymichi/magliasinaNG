using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>One run of the Ticino's installer (install_ticino.ps1) without a window (since launcher 1.10). Its lines go
    /// to the launcher's log and say which zip it is at; the bytes come from the size of that zip's .part in
    /// &lt;user&gt;\ticino_download, so it works with the installer already on the release.</summary>
    public sealed partial class TicinoInstall
    {
        public sealed class State
        {
            public string Phase = "prepare";    // prepare | patch | check | download | verify | retry | finish
            public long Done, Total;            // bytes of all the Ticino's zips
            public long Fetched;                // phase patch: bytes downloaded so far (Done counts what is built too)
            public long Left;                   // bytes still to download
            public double BytesPerSecond;       // now
            public double Mean;                 // over the last minutes, checks included: the time left comes from it
            public int File, Files;
            public string FileName = "";
        }

        public int ExitCode { get; private set; } = -1;
        /// <summary>What stopped the installer, in its own words, or null.</summary>
        public string Error { get; private set; }
        /// <summary>Zips it gave up on.</summary>
        public int Failed { get; private set; }

        const string ErrorMark = "MNG-ERROR: ";
        static readonly Regex Title = new Regex(@"^\[(\d+)/(\d+)\] (\S+\.zip) \([^)]*\)(.*)$");

        readonly object gate = new object();
        readonly State st = new State();
        readonly Dictionary<string, long> size = new Dictionary<string, long>(StringComparer.OrdinalIgnoreCase);
        readonly Dictionary<string, long> left = new Dictionary<string, long>(StringComparer.OrdinalIgnoreCase);
        readonly Speed now = new Speed(10), mean = new Speed(180);
        readonly string user, work;
        readonly string[] places;
        readonly List<string> zones;            // null: every zone
        readonly Release release;
        string current;
        bool finishing, started;

        public TicinoInstall(string user, string folder, Release r, List<string> zones = null)
        {
            this.user = user;
            this.zones = zones;
            release = r;
            work = Path.Combine(user, "ticino_download");
            ForgetParts();
            foreach (var a in Ticino.Zips(r, zones)) size[a.Name] = a.Size;
            st.Files = size.Count;
            st.Total = size.Values.Sum();
            places = Ticino.Places(user, folder);
            foreach (var z in size) if (!Ticino.There(places, z.Key, z.Value)) left[z.Key] = Math.Max(0, z.Value - Math.Max(0, PartLength(z.Key)));
            Count();
            now.Rebase(st.Done);
            mean.Rebase(st.Done);
        }

        /// <summary>The half download of the other channel's zip has the same name: going on from it would give a zip that
        /// fails its check after the whole download. tag.txt says which release the parts are of.</summary>
        void ForgetParts()
        {
            string mark = Path.Combine(work, "tag.txt");
            try
            {
                string was = File.Exists(mark) ? File.ReadAllText(mark).Trim() : Ticino.Read(user)?.Tag ?? Ticino.StableTag;
                Directory.CreateDirectory(work);
                if (was != release.Tag)
                    foreach (var f in Directory.GetFiles(work, "ticino_*.zip.part"))
                    {
                        File.Delete(f);
                        Log.Write($"ticino: {Path.GetFileName(f)} was of {was}, deleted");
                    }
                File.WriteAllText(mark, release.Tag);
            }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { Log.Write("ticino parts: " + e.Message); }
        }

        /// <summary>The game's cache of the level is of the other build. The installer clears it only when the first base
        /// zip is another one.</summary>
        void ForgetCache()
        {
            string was = Ticino.Read(user)?.Tag, cache = Path.Combine(user, "temp", "levels", "ticino");
            if (was == null || was == release.Tag || !Directory.Exists(cache)) return;
            try { Directory.Delete(cache, true); Log.Write($"ticino: the game's cache of {was} deleted"); }
            catch (Exception e) when (e is IOException || e is UnauthorizedAccessException) { Log.Write("ticino cache: " + e.Message); }
        }

        /// <summary>The .part's size through an open handle (a folder's own list lags behind while curl writes), -1 when
        /// it is not there. Shares everything: neither curl nor the move at the end is held up.</summary>
        long PartLength(string name)
        {
            try
            {
                string f = Path.Combine(work, name + ".part");
                if (!File.Exists(f)) return -1;
                using (var s = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete, 1)) return s.Length;
            }
            catch (IOException) { return -1; }
            catch (UnauthorizedAccessException) { return -1; }
        }

        void Count()
        {
            st.Left = left.Values.Sum();
            st.Done = st.Total - st.Left;
        }

        /// <summary>A line of the installer: which zip, and what it does with it.</summary>
        void Line(string line)
        {
            if (string.IsNullOrWhiteSpace(line)) return;
            Log.Write("ticino: " + line.TrimEnd());
            lock (gate)
            {
                if (line.StartsWith(ErrorMark)) { Error = line.Substring(ErrorMark.Length).Trim(); return; }
                if (finishing) return;
                var m = Title.Match(line);
                if (m.Success)
                {
                    st.File = int.Parse(m.Groups[1].Value);
                    st.Files = int.Parse(m.Groups[2].Value);
                    st.FileName = current = m.Groups[3].Value;
                    if (m.Groups[4].Value.StartsWith(" in place")) { ZipDone(); return; }
                    // a zip of the right size that did not pass its check is downloaded again
                    if (!left.ContainsKey(current)) left[current] = size.TryGetValue(current, out var b) ? b : 0;
                    st.Phase = "download";
                    Count();
                    now.Restart(st.Done);                           // the check of the zip before is not slow download
                    if (!started) mean.Restart(st.Done);
                    started = true;
                }
                else if (line.StartsWith("  checking the sha256 of ")) st.Phase = "check";
                else if (current == null) { }
                else if (line.StartsWith("  checking sha256")) st.Phase = "verify";
                else if (line.StartsWith("  curl error")) st.Phase = "retry";
                else if (line.StartsWith("  resuming") || line.StartsWith("  wrong sha256") || line.StartsWith("  size ")) st.Phase = "download";
                else if (line.StartsWith("  FAILED")) { Failed++; ZipDone(); }
                else if (line.TrimEnd() == "  ok") ZipDone();
            }
        }

        void ZipDone()
        {
            left.Remove(current);
            Count();
            // bytes no poll has seen: the end of a download, not a zip that was already there
            if (st.Phase == "verify" || st.Phase == "download") { now.Track(st.Done); mean.Track(st.Done); }
            else { now.Rebase(st.Done); mean.Rebase(st.Done); }
            st.Phase = "check";
            current = null;
            if (st.File == st.Files) { finishing = true; st.Phase = "finish"; }
        }

        State Poll()
        {
            lock (gate)
            {
                if (current != null && left.ContainsKey(current) && size.TryGetValue(current, out var all))
                {
                    long have = PartLength(current);
                    if (have >= 0)
                    {
                        left[current] = Math.Max(0, all - have);
                        if (st.Phase == "retry" && st.Done < st.Total - left.Values.Sum()) st.Phase = "download";
                    }
                }
                Count();
                now.Track(st.Done);
                mean.Track(st.Done);
                st.BytesPerSecond = st.Phase == "verify" ? 0 : now.BytesPerSecond;
                st.Mean = mean.BytesPerSecond;
                return Copy();
            }
        }

        State Copy() => new State
        {
            Phase = st.Phase, Done = st.Done, Total = st.Total, Left = st.Left, Fetched = st.Fetched, BytesPerSecond = st.BytesPerSecond, Mean = st.Mean,
            File = st.File, Files = st.Files, FileName = st.FileName,
        };

        static string Q(string v) => "'" + v.Replace("'", "''") + "'";

        /// <summary>Runs the installer to its end. Cancelling (or the launcher closing) stops it and its curl; the .part
        /// stays and the next run goes on from it. The last step (a few seconds) and a removal are never cut.</summary>
        public async Task Run(string ps1, string game, string folder, bool uninstall, Action<State> report, CancellationToken ct, GitHub gh = null)
        {
            if (!uninstall) await Task.Run(ForgetCache);
            if (!uninstall && gh != null)
            {
                try { await Task.Run(() => FromInstalled(gh, release, report, ct), ct); }
                catch (Exception e) when (!(e is OperationCanceledException)) { Log.Write("ticino update: " + e.Message + ": the installer goes on"); }
            }
            var args = new List<string> { "-Tag", Q(release.Tag), "-UserFolder", Q(user) };
            if (!string.IsNullOrEmpty(game)) { args.Add("-GameFolder"); args.Add(Q(game)); }
            if (uninstall) args.Add("-Uninstall");
            else
            {
                args.Add("-Mode"); args.Add("packs");
                if (zones != null) { args.Add("-Zones"); args.Add(Q(string.Join(",", zones))); }
                if (!string.IsNullOrEmpty(folder)) { args.Add("-DataFolder"); args.Add(Q(folder)); }
            }
            string cmd = "try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch { }; $global:LASTEXITCODE = 0; " +
                         "try { & " + Q(ps1) + " " + string.Join(" ", args) + "; exit $LASTEXITCODE } " +
                         "catch { Write-Host ('" + ErrorMark + "' + ($_.Exception.Message -replace '\\s+', ' ')); exit 2 }";
            var psi = new ProcessStartInfo("powershell.exe",
                "-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command \"" + cmd.Replace("\"", "\\\"") + "\"")
            {
                UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = Path.GetDirectoryName(ps1),
                RedirectStandardOutput = true, RedirectStandardError = true, StandardOutputEncoding = Encoding.UTF8,
            };
            psi.EnvironmentVariables.Remove("PSModulePath");      // PowerShell 7's, when the launcher was started from it: no Get-FileHash in 5.1
            using (var job = uninstall ? null : new Job())
            using (var p = new Process { StartInfo = psi })
            {
                p.OutputDataReceived += (_, e) => { if (e.Data != null) Line(e.Data); };
                // curl draws its bar here: read it (a full pipe would stop curl), keep only its errors
                p.ErrorDataReceived += (_, e) => { if (e.Data != null && e.Data.Contains("curl: (")) Log.Write("ticino: " + e.Data.Trim()); };
                Log.Write("ticino installer started: " + psi.Arguments);
                p.Start();
                job?.Add(p);
                p.BeginOutputReadLine();
                p.BeginErrorReadLine();
                bool free = false;
                while (!p.WaitForExit(0))
                {
                    var s = Poll();
                    if (s.Phase == "finish" && !free) { free = true; job?.KillOnClose(false); }
                    if (!uninstall && !free && ct.IsCancellationRequested)
                    {
                        job.Dispose();
                        try { if (!p.WaitForExit(3000)) p.Kill(); } catch (Exception e) { Log.Write("ticino installer: " + e.Message); }
                        Log.Write($"ticino installer stopped at {s.Done} of {s.Total} bytes: the part stays for next time");
                        throw new OperationCanceledException(ct);
                    }
                    report(s);
                    await Task.Delay(400);
                }
                await Task.Run(() => p.WaitForExit());      // the last lines too
                ExitCode = p.ExitCode;
                Log.Write("ticino installer ended: " + ExitCode);
            }
        }
    }
}
