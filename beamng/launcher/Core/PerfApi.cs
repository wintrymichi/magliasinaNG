namespace MagliasinaLauncher.Core
{
    /// <summary>The address of the performance data server. Empty in git: launcher.yml writes it here before the build
    /// from beamng/prestazioni/deployed.json. Empty: the launcher does not ask and measures nothing.</summary>
    static class PerfApi
    {
        public const string Url = "";
    }
}
