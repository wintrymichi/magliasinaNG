using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>The player's Discord status («Driving near Magliaso») through Discord's own app on this PC: its local
    /// pipe discord-ipc-0..9, frames of opcode + length (little endian, 4 bytes each) + JSON. The first frame (opcode 0)
    /// names our application, then SET_ACTIVITY (opcode 1). Discord takes the status away when the pipe closes. Discord
    /// not running, or refusing: no status, nothing shown to the player.</summary>
    public sealed class Discord : IDisposable
    {
        /// <summary>The «Application ID» of the MagliasinaNG application on discord.com/developers (public, not a
        /// secret). Empty: the feature is hidden. MAGLIASINA_DISCORD_ID replaces it in the build's tests.</summary>
        const string AppId = "1585568672301187207";
        public const string JoinPage = "https://wintrymichi.ch/online.html";
        const string Picture = "https://wintrymichi.ch/img/logo/apple-touch-icon.png";

        public static string Id => Environment.GetEnvironmentVariable("MAGLIASINA_DISCORD_ID") is string e && e.Length > 0 ? e : AppId;
        public static bool Ready => Id.Length > 0;
        static string PipeName => Environment.GetEnvironmentVariable("MAGLIASINA_DISCORD_PIPE") is string e && e.Length > 0 ? e : "discord-ipc-";

        NamedPipeClientStream pipe;
        string shown;                       // what Discord has now
        DateTime sentAt;
        DateTime tryAgain = DateTime.MinValue;
        int nonce;

        /// <summary>Discord has a status of ours now.</summary>
        public bool Showing => shown != null && pipe?.IsConnected == true;

        /// <summary>Shows a status, or takes it away (null). Safe to call often: only a change is sent, and once a minute the
        /// same status again (a pipe whose Discord was closed and opened again is only noticed when something is sent).</summary>
        public async Task Show(string details, string state, DateTime? since)
        {
            string key = details == null ? null : details + "|" + state + "|" + since;
            if (key == shown && (key == null || pipe?.IsConnected == true && (DateTime.UtcNow - sentAt).TotalSeconds < 60)) return;
            if (key == null) { Close(); return; }
            if (!Ready || pipe == null && DateTime.UtcNow < tryAgain) return;
            try
            {
                using (var limit = new CancellationTokenSource(4000))
                {
                    if (pipe == null || !pipe.IsConnected) await Connect(limit.Token);
                    var activity = new Dictionary<string, object>
                    {
                        ["details"] = Cut(details), ["assets"] = new Dictionary<string, object> { ["large_image"] = Picture, ["large_text"] = "MagliasinaNG" },
                        ["buttons"] = new object[] { new Dictionary<string, object> { ["label"] = Cut(T.Get("discord.join"), 31), ["url"] = JoinPage } },
                    };
                    if (!string.IsNullOrEmpty(state)) activity["state"] = Cut(state);
                    if (since is DateTime t)
                        activity["timestamps"] = new Dictionary<string, object> { ["start"] = new DateTimeOffset(DateTime.SpecifyKind(t, DateTimeKind.Utc)).ToUnixTimeMilliseconds() };
                    string answer = await Ask(1, new Dictionary<string, object>
                    {
                        ["cmd"] = "SET_ACTIVITY", ["nonce"] = (++nonce).ToString(),
                        ["args"] = new Dictionary<string, object> { ["pid"] = Process.GetCurrentProcess().Id, ["activity"] = activity },
                    }, limit.Token);
                    if (answer.Contains("\"evt\":\"ERROR\"")) throw new IOException(answer);
                }
                shown = key;
                sentAt = DateTime.UtcNow;
            }
            catch (Exception e)
            {
                if (tryAgain == DateTime.MinValue) Log.Write("discord: no status: " + e.Message);
                Close();
                tryAgain = DateTime.UtcNow.AddMinutes(1);
            }
        }

        static string Cut(string v, int most = 128) => v.Length <= most ? v : v.Substring(0, most - 1) + "…";

        async Task Connect(CancellationToken ct)
        {
            Close();
            for (int k = 0; k < 10; k++)
            {
                var p = new NamedPipeClientStream(".", PipeName + k, PipeDirection.InOut, PipeOptions.Asynchronous);
                try { p.Connect(0); pipe = p; break; }
                catch (Exception e) when (e is TimeoutException || e is IOException || e is UnauthorizedAccessException) { p.Dispose(); }
            }
            if (pipe == null) throw new IOException("Discord is not running");
            string hello = await Ask(0, new Dictionary<string, object> { ["v"] = 1, ["client_id"] = Id }, ct);
            if (!hello.Contains("\"READY\"")) throw new IOException(hello);
            Log.Write("discord: connected");
        }

        async Task<string> Ask(int opcode, Dictionary<string, object> message, CancellationToken ct)
        {
            // a pipe's own token is only looked at before the call in .NET Framework: closing it ends a read that waits
            var p = pipe;
            using (ct.Register(() => p.Dispose()))
            {
                var body = Encoding.UTF8.GetBytes(Settings.Json.Serialize(message));
                var frame = new byte[8 + body.Length];
                BitConverter.GetBytes(opcode).CopyTo(frame, 0);
                BitConverter.GetBytes(body.Length).CopyTo(frame, 4);
                body.CopyTo(frame, 8);
                await p.WriteAsync(frame, 0, frame.Length, ct);
                while (true)
                {
                    var head = await Read(p, 8, ct);
                    int op = BitConverter.ToInt32(head, 0), length = BitConverter.ToInt32(head, 4);
                    if (length < 0 || length > 1 << 20) throw new IOException("bad frame");
                    var data = await Read(p, length, ct);
                    if (op == 1) return Encoding.UTF8.GetString(data);
                    if (op == 2) throw new IOException("closed: " + Encoding.UTF8.GetString(data));
                    if (op == 3)            // ping: the same bytes back as a pong
                    {
                        BitConverter.GetBytes(4).CopyTo(head, 0);
                        await p.WriteAsync(head, 0, 8, ct);
                        await p.WriteAsync(data, 0, data.Length, ct);
                    }
                }
            }
        }

        static async Task<byte[]> Read(Stream s, int count, CancellationToken ct)
        {
            var b = new byte[count];
            for (int at = 0; at < count;)
            {
                int n = await s.ReadAsync(b, at, count - at, ct);
                if (n == 0) throw new IOException("Discord closed the pipe");
                at += n;
            }
            return b;
        }

        void Close()
        {
            pipe?.Dispose();
            pipe = null;
            shown = null;
        }

        public void Dispose() => Close();
    }
}
