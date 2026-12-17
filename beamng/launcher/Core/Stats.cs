using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>Anonymous usage counts in Google Analytics 4 (the website's property), through the Measurement
    /// Protocol: one event when the launcher opens, when a map is installed and when the game is started. On by
    /// default with a notice at the first start; off in Settings (Settings.Stats). Sends a random id made at the
    /// first start (no name, no paths, nothing of the PC), the launcher version, the channel, the language and the
    /// installed map version. Never in the build's tests (screenshots, headless modes) or without a secret.</summary>
    public static class Stats
    {
        const string MeasurementId = "G-9TX18W9YN3";
        static readonly HttpClient Http = new HttpClient { Timeout = TimeSpan.FromSeconds(8) };
        static readonly long SessionId = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

        /// <summary>Off in the build's tests and screenshot runs, and when the build had no secret.</summary>
        public static bool Off { get; set; }

        static bool Enabled(Settings s) =>
            !Off && s.Stats && StatsSecret.Value.Length > 0 && Environment.GetEnvironmentVariable("MAGLIASINA_NO_STATS") != "1";

        /// <summary>Sends one event in the background; a failure (offline, blocked) is only logged.</summary>
        public static void Send(Settings s, string name, IDictionary<string, object> extra = null)
        {
            if (!Enabled(s)) return;
            if (string.IsNullOrEmpty(s.StatsId)) { s.StatsId = Guid.NewGuid().ToString("N"); s.Save(); }
            var p = new Dictionary<string, object>
            {
                ["launcher_version"] = SelfUpdate.Current.ToString(3),
                ["channel"] = s.Channel,
                ["language"] = T.Lang,
                ["map_version"] = s.InstalledTag ?? "none",
                ["session_id"] = SessionId,
                ["engagement_time_msec"] = 1,
            };
            if (extra != null) foreach (var kv in extra) p[kv.Key] = kv.Value;
            var body = new Dictionary<string, object>
            {
                ["client_id"] = s.StatsId,
                ["non_personalized_ads"] = true,
                ["events"] = new[] { new Dictionary<string, object> { ["name"] = name, ["params"] = p } },
            };
            string json = Settings.Json.Serialize(body);
            string url = $"https://www.google-analytics.com/mp/collect?measurement_id={MeasurementId}&api_secret={Uri.EscapeDataString(StatsSecret.Value)}";
            Task.Run(async () =>
            {
                try
                {
                    using (var r = await Http.PostAsync(url, new StringContent(json, Encoding.UTF8, "application/json")))
                        Log.Write($"stats {name}: {(int)r.StatusCode}");
                }
                catch (Exception e) { Log.Write($"stats {name} not sent: {e.GetBaseException().Message}"); }
            });
        }
    }
}
