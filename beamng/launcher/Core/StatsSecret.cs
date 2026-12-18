namespace MagliasinaLauncher.Core
{
    /// <summary>The Measurement Protocol API secret of the GA4 stream. Empty in git: launcher.yml writes it here
    /// from the repository secret LAUNCHER_GA_SECRET before the build (no secret: no statistics).</summary>
    static class StatsSecret
    {
        public const string Value = "";
    }
}
