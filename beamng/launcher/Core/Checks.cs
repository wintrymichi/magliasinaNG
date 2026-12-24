using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    /// <summary>Something that can spoil the game, found before it starts.</summary>
    public sealed class Problem
    {
        public string Key, Text;
        public bool Serious;        // asked again when «Play» is pressed; the others are only shown
        public string Link;         // a page that helps, or null
    }

    /// <summary>The check before playing: room on the disk, free memory, the age of the graphics driver, BeamMP's own servers.
    /// The numbers of the map: v3.5 at Low in 1440p takes about 11 GB of RAM (its release notes).</summary>
    public static class Checks
    {
        const long GB = 1L << 30;
        public const long MinDisk = 5 * GB;          // the game writes converted textures and shaders there
        public const long MinRam = 6 * GB;           // Windows moves other programs out: less than the 11 GB is fine
        public const long MinCommit = 11 * GB;       // RAM and page file together: with less the game closes
        public const int OldDriverDays = 550;

        /// <summary>Test values: MAGLIASINA_PRETEND_FREE = "GB of disk|GB of RAM|GB of memory with the page file|age of the
        /// driver in days".</summary>
        static double[] Pretend()
        {
            string t = Environment.GetEnvironmentVariable("MAGLIASINA_PRETEND_FREE");
            return string.IsNullOrEmpty(t) ? null : Array.ConvertAll(t.Split('|'), x => double.Parse(x, System.Globalization.CultureInfo.InvariantCulture));
        }

        public static List<Problem> Run(Settings s, Pc pc, string user)
        {
            var list = new List<Problem>();
            var t = Pretend();
            long disk = t != null ? (long)(t[0] * GB) : Ticino.Free(user);
            if (disk >= 0 && disk < MinDisk)
                list.Add(new Problem { Key = "disk", Serious = true, Text = T.F("check.disk", T.Size(disk), Path.GetPathRoot(user)) });

            Report.FreeMemory(out long ram, out long commit);
            if (t != null) { ram = (long)(t[1] * GB); commit = (long)(t[2] * GB); }
            if (commit > 0 && commit < MinCommit) list.Add(new Problem { Key = "commit", Serious = true, Text = T.F("check.commit", T.Size(commit)) });
            else if (ram > 0 && ram < MinRam) list.Add(new Problem { Key = "ram", Serious = true, Text = T.F("check.ram", T.Size(ram)) });

            var card = pc?.Best;
            string site = card == null ? null : DriverPage(card.Name);
            var date = t != null && card != null ? DateTime.Now.AddDays(-t[3]) : card?.DriverDate;
            if (site != null && date.HasValue && (DateTime.Now - date.Value).TotalDays > OldDriverDays && s.DriverSeen != DriverId(card))
                list.Add(new Problem { Key = "driver", Text = T.F("check.driver", card.Name, date.Value.ToString("MMMM yyyy", T.Culture)), Link = site });
            return list;
        }

        /// <summary>The driver whose notice was closed: a newer one, or another card, is looked at again.</summary>
        public static string DriverId(Card c) => c == null ? null : c.Name + "|" + c.Driver;

        static string DriverPage(string card)
        {
            bool Has(string x) => card.IndexOf(x, StringComparison.OrdinalIgnoreCase) >= 0;
            if (Has("NVIDIA") || Has("GeForce")) return "https://www.nvidia.com/drivers/";
            if (Has("AMD") || Has("Radeon")) return "https://www.amd.com/en/support/download/drivers.html";
            if (Has("Intel")) return "https://www.intel.com/content/www/us/en/download-center/home.html";
            return null;
        }

        /// <summary>BeamMP's own service answers (the BeamMP Launcher asks it for its version at every start; without it
        /// nobody gets online, whatever our server does). Any answer but a server error counts.</summary>
        public static async Task<bool> BeamMPAnswers()
        {
            try
            {
                using (var http = new HttpClient { Timeout = TimeSpan.FromSeconds(8) })
                using (var r = await http.GetAsync(BeamMP.OfficialVersionUrl, HttpCompletionOption.ResponseHeadersRead, CancellationToken.None))
                    return (int)r.StatusCode < 500;
            }
            catch (Exception e) { Log.Write("beammp service: " + e.GetBaseException().Message); return false; }
        }
    }
}
