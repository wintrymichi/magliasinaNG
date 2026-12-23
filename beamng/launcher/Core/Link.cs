using System;
using System.Reflection;
using System.Threading;
using Microsoft.Win32;

namespace MagliasinaLauncher.Core
{
    /// <summary>The address magliasinang://online, for the «Join the server» button of the Discord status: the button opens
    /// wintrymichi.ch/online.html, which calls this address. It opens the Online panel and nothing else, whatever comes
    /// after the name: a web page must not be able to start the game or change anything.</summary>
    public static class Link
    {
        const string Name = "magliasinang", Signal = @"Local\MagliasinaNG.OpenOnline";
        static EventWaitHandle wake;

        public static bool Is(string arg) => arg.StartsWith(Name + ":", StringComparison.OrdinalIgnoreCase);

        /// <summary>For this Windows user, no administrator needed; written again when the exe was moved.</summary>
        public static void Register()
        {
            if (Environment.GetEnvironmentVariable("MAGLIASINA_LAUNCHER_DIR") is string d && d.Length > 0) return;     // a test
            try
            {
                string command = "\"" + Assembly.GetExecutingAssembly().Location + "\" \"%1\"";
                using (var k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\" + Name))
                using (var c = k.CreateSubKey(@"shell\open\command"))
                {
                    if (c.GetValue(null) as string == command) return;
                    k.SetValue(null, "URL:MagliasinaNG");
                    k.SetValue("URL Protocol", "");
                    c.SetValue(null, command);
                }
            }
            catch (Exception e) { Log.Write("link: " + e.Message); }
        }

        /// <summary>The launcher that is already open shows its panel.</summary>
        public static void ToRunning()
        {
            try { if (EventWaitHandle.TryOpenExisting(Signal, out var w)) using (w) w.Set(); }
            catch (Exception e) { Log.Write("link: " + e.Message); }
        }

        public static void Listen(Action open)
        {
            try
            {
                wake = new EventWaitHandle(false, EventResetMode.AutoReset, Signal);
                ThreadPool.RegisterWaitForSingleObject(wake, (o, late) => open(), null, Timeout.Infinite, false);
            }
            catch (Exception e) { Log.Write("link: " + e.Message); }
        }
    }
}
