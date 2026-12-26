using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Threading;
using System.Threading.Tasks;

namespace MagliasinaLauncher.Core
{
    public sealed class Asset
    {
        public string Name;
        public long Size;
        public string Sha256;          // lower-case hex from GitHub's digest, or null
        public string Url;             // public download link
        public string ApiUrl;          // API link (drafts, with a token)
        public DateTime Updated;
    }

    public sealed class Release
    {
        public string Tag;
        public string Name;
        public string Body;
        public bool Draft;
        public bool Prerelease;
        public DateTime Published;
        public List<Asset> Assets = new List<Asset>();

        /// <summary>The map zips: magliaso_pura*.zip, without the reports. A version can be one zip or more
        /// (nightly v3.2: the map and the _skin zip).</summary>
        public List<Asset> MapZips => Assets
            .Where(a => a.Name.StartsWith("magliaso_pura", StringComparison.OrdinalIgnoreCase)
                        && a.Name.EndsWith(".zip", StringComparison.OrdinalIgnoreCase)
                        && a.Name.IndexOf("report", StringComparison.OrdinalIgnoreCase) < 0)
            .OrderBy(a => a.Name.Length).ThenBy(a => a.Name, StringComparer.OrdinalIgnoreCase).ToList();

        public long MapSize => MapZips.Sum(a => a.Size);

        /// <summary>When the map zips were last put there: the nightly keeps its release (published once) and gets new
        /// zips under the same names.</summary>
        public DateTime Date => MapZips.Select(a => a.Updated).DefaultIfEmpty(Published).Max() > Published
            ? MapZips.Max(a => a.Updated) : Published;

        /// <summary>"v3.1.2" or "Nightly v3.2": the release title without "BeamNG.drive map Malcantone" around it.</summary>
        public string ShortName
        {
            get
            {
                string n = string.IsNullOrWhiteSpace(Name) ? Tag : Name;
                int p = n.IndexOf('(');
                if (p > 0) n = n.Substring(0, p);
                n = n.Replace("BeamNG.drive map Malcantone", "").Replace("BeamNG.drive map", "").Trim(' ', '-', ':');
                return n.Length == 0 ? Tag : n;
            }
        }
    }

    /// <summary>GitHub releases through the REST API (no account needed for public releases: 60 requests an hour per
    /// address, and the launcher asks 2-3 times per start). GH_TOKEN is used when set (the build workflow's tests).</summary>
    public sealed class GitHub
    {
        // the build's update test puts its draft release "update-test" here
        static readonly string testTag = Environment.GetEnvironmentVariable("MAGLIASINA_NIGHTLY_TAG");
        public static readonly string NightlyTag = string.IsNullOrEmpty(testTag) ? "nightly" : testTag;
        public const string LauncherTag = "launcher";

        public static readonly HttpClient Http = Make();

        static HttpClient Make()
        {
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
            var h = new HttpClient(new HttpClientHandler
            {
                AllowAutoRedirect = true,     // assets answer with a redirect to the storage; .NET drops the token there
                AutomaticDecompression = DecompressionMethods.None,
            })
            { Timeout = Timeout.InfiniteTimeSpan };
            h.DefaultRequestHeaders.UserAgent.ParseAdd("MagliasinaNG-Launcher/" + App.Version);
            return h;
        }

        static string Token => Environment.GetEnvironmentVariable("GH_TOKEN") is string t && t.Length > 0 ? t.Trim() : null;

        readonly string repo;

        public GitHub(string repo) { this.repo = repo; }

        HttpRequestMessage Req(string url, string accept)
        {
            var r = new HttpRequestMessage(HttpMethod.Get, url);
            r.Headers.Accept.ParseAdd(accept);
            if (Token != null && url.StartsWith("https://api.github.com/", StringComparison.Ordinal))
                r.Headers.Authorization = new AuthenticationHeaderValue("Bearer", Token);
            return r;
        }

        async Task<object> GetJson(string path, CancellationToken ct)
        {
            using (var r = await Http.SendAsync(Req("https://api.github.com/" + path, "application/vnd.github+json"), ct))
            {
                if (r.StatusCode == HttpStatusCode.NotFound) return null;
                if (r.StatusCode == HttpStatusCode.Forbidden || (int)r.StatusCode == 429)
                    throw new InvalidOperationException(T.Get("github.limit"));
                r.EnsureSuccessStatusCode();
                string text = await r.Content.ReadAsStringAsync();
                return Settings.Json.DeserializeObject(text);
            }
        }

        static Release ToRelease(IDictionary<string, object> d)
        {
            var rel = new Release
            {
                Tag = Str(d, "tag_name"),
                Name = Str(d, "name"),
                Body = Str(d, "body") ?? "",
                Draft = d.TryGetValue("draft", out var dr) && dr is bool b1 && b1,
                Prerelease = d.TryGetValue("prerelease", out var pr) && pr is bool b2 && b2,
                Published = Time(Str(d, "published_at") ?? Str(d, "created_at")),
            };
            if (d.TryGetValue("assets", out var a) && a is IEnumerable list)
                foreach (var o in list)
                    if (o is IDictionary<string, object> x)
                    {
                        string digest = Str(x, "digest");
                        rel.Assets.Add(new Asset
                        {
                            Name = Str(x, "name") ?? "",
                            Size = x.TryGetValue("size", out var s) ? Convert.ToInt64(s) : 0,
                            Sha256 = digest != null && digest.StartsWith("sha256:") ? digest.Substring(7).ToLowerInvariant() : null,
                            Url = Str(x, "browser_download_url"),
                            ApiUrl = Str(x, "url"),
                            Updated = Time(Str(x, "updated_at")),
                        });
                    }
            return rel;
        }

        static string Str(IDictionary<string, object> d, string k) => d.TryGetValue(k, out var v) ? v as string : null;

        static DateTime Time(string s) =>
            DateTime.TryParse(s, System.Globalization.CultureInfo.InvariantCulture,
                System.Globalization.DateTimeStyles.AdjustToUniversal | System.Globalization.DateTimeStyles.AssumeUniversal, out var t)
                ? t : DateTime.MinValue;

        /// <summary>All releases, 100 a page (a player's launcher sees about 40: one request), and the nightly by its tag if
        /// it is not there. With a token (the build's tests) the drafts count too and come first: since 2026-12-26 they fill
        /// the first page and every published release is on the second ("no release for stable").</summary>
        public async Task<List<Release>> Releases(CancellationToken ct)
        {
            var list = new List<Release>();
            for (int page = 1, got = 100; page <= 10 && got == 100; page++)
            {
                got = 0;
                if (await GetJson($"repos/{repo}/releases?per_page=100&page={page}", ct) is IEnumerable arr)
                    foreach (var o in arr)
                    {
                        got++;
                        if (o is IDictionary<string, object> d) list.Add(ToRelease(d));
                    }
            }
            if (!list.Any(r => r.Tag == NightlyTag)
                && await GetJson($"repos/{repo}/releases/tags/{NightlyTag}", ct) is IDictionary<string, object> n)
                list.Add(ToRelease(n));
            return list;
        }

        /// <summary>Stable: the newest published release that is not a pre-release and carries a map zip (GitHub's
        /// "latest" could one day be a release without the map). Nightly: the pre-release "nightly".</summary>
        public static Release Pick(List<Release> all, string channel)
        {
            if (channel == "nightly")
                return all.FirstOrDefault(r => (!r.Draft || r.Tag == testTag) && r.Tag == NightlyTag && r.MapZips.Count > 0);
            return all.Where(r => !r.Draft && !r.Prerelease && r.MapZips.Count > 0)
                      .OrderByDescending(r => r.Published).FirstOrDefault();
        }

        public async Task<Release> ByTag(string tag, CancellationToken ct)
        {
            var o = await GetJson($"repos/{repo}/releases/tags/{Uri.EscapeDataString(tag)}", ct);
            if (o is IDictionary<string, object> d) return ToRelease(d);
            // a draft is not found by its tag: only in the list, and only with a token (the build's tests)
            if (Token == null) return null;
            return (await Releases(ct)).FirstOrDefault(r => r.Tag == tag);
        }

        /// <summary>The asset's bytes from `from` on (a download that goes on after a stop).</summary>
        public async Task<HttpResponseMessage> Open(Asset a, long from, CancellationToken ct)
        {
            var req = Token != null && a.ApiUrl != null ? Req(a.ApiUrl, "application/octet-stream") : Req(a.Url, "application/octet-stream");
            if (from > 0) req.Headers.Range = new RangeHeaderValue(from, null);
            var r = await Http.SendAsync(req, HttpCompletionOption.ResponseHeadersRead, ct);
            if (r.StatusCode == HttpStatusCode.RequestedRangeNotSatisfiable)
            {
                r.Dispose();
                throw new IOException("range");
            }
            r.EnsureSuccessStatusCode();
            return r;
        }

        /// <summary>Bytes [start, end) of the asset; link: where an earlier answer came from (the storage's own signed
        /// address, no token there), or null.</summary>
        public async Task<HttpResponseMessage> OpenRange(Asset a, string link, long start, long end, CancellationToken ct)
        {
            var req = Req(link ?? (Token != null && a.ApiUrl != null ? a.ApiUrl : a.Url), "application/octet-stream");
            req.Headers.Range = new RangeHeaderValue(start, end - 1);
            var r = await Http.SendAsync(req, HttpCompletionOption.ResponseHeadersRead, ct).ConfigureAwait(false);
            if (r.IsSuccessStatusCode) return r;
            int code = (int)r.StatusCode;
            r.Dispose();
            throw new System.IO.IOException("answer " + code);
        }

        public async Task<string> Text(Asset a, CancellationToken ct)
        {
            using (var r = await Open(a, 0, ct)) return await r.Content.ReadAsStringAsync();
        }
    }
}
