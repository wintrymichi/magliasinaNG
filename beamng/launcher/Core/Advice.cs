using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using Microsoft.Win32;

namespace MagliasinaLauncher.Core
{
    /// <summary>A graphics card of this PC.</summary>
    public sealed class Card
    {
        public string Name, Driver;
        public long Vram;                // its own memory, 0 = not known
        public DateTime? DriverDate;
    }

    /// <summary>What this PC has: RAM and graphics cards. Windows' own Win32_VideoController.AdapterRAM stops at 4 GB, so the
    /// memory comes from the driver's registry key (HardwareInformation.qwMemorySize).
    /// MAGLIASINA_PRETEND_PC = "name|GB of video memory|GB of RAM" makes one up (the build's tests).</summary>
    public sealed class Pc
    {
        public long Ram;
        public List<Card> Cards = new List<Card>();
        /// <summary>The card with the most memory: a laptop has the processor's own beside it.</summary>
        public Card Best => Cards.OrderByDescending(c => c.Vram).FirstOrDefault();

        const string DisplayClass = @"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}";

        public static Pc Read()
        {
            if (Environment.GetEnvironmentVariable("MAGLIASINA_PRETEND_PC") is string t && t.Split('|') is string[] a && a.Length == 3)
            {
                long Gb(string x) => (long)(double.Parse(x, CultureInfo.InvariantCulture) * (1L << 30));
                return new Pc { Ram = Gb(a[2]), Cards = { new Card { Name = a[0], Vram = Gb(a[1]) } } };
            }
            var pc = new Pc { Ram = Report.TotalRam() };
            try
            {
                using (var q = new System.Management.ManagementObjectSearcher("SELECT Name, AdapterRAM, DriverVersion, DriverDate FROM Win32_VideoController"))
                    foreach (var o in q.Get())
                    {
                        string name = o["Name"] as string;
                        if (string.IsNullOrEmpty(name) || Report.IsVirtual(name)) continue;
                        var c = new Card { Name = name.Trim(), Driver = o["DriverVersion"] as string, Vram = o["AdapterRAM"] is uint m ? m : 0 };
                        try { if (o["DriverDate"] is string d) c.DriverDate = System.Management.ManagementDateTimeConverter.ToDateTime(d); }
                        catch { /* no date */ }
                        pc.Cards.Add(c);
                    }
            }
            catch (Exception e) { Log.Write("graphics card not read: " + e.Message); }
            try
            {
                using (var k = Registry.LocalMachine.OpenSubKey(DisplayClass))
                    foreach (var sub in k?.GetSubKeyNames().Where(n => n.Length == 4 && n.All(char.IsDigit)) ?? Enumerable.Empty<string>())
                        using (var e = k.OpenSubKey(sub))
                        {
                            // old cards leave their key behind: only those Windows lists now count
                            string name = (e?.GetValue("DriverDesc") as string)?.Trim();
                            long mem = Bytes(e?.GetValue("HardwareInformation.qwMemorySize"));
                            foreach (var c in pc.Cards.Where(x => string.Equals(x.Name, name, StringComparison.OrdinalIgnoreCase)))
                                c.Vram = Math.Max(c.Vram, mem);
                        }
            }
            catch (Exception e) { Log.Write("graphics memory not read: " + e.Message); }
            return pc;
        }

        static long Bytes(object v) =>
            v is long l ? l : v is int i ? (uint)i : v is byte[] b && b.Length >= 8 ? BitConverter.ToInt64(b, 0) : v is byte[] c && c.Length == 4 ? BitConverter.ToUInt32(c, 0) : 0;

        /// <summary>"16 GB": Windows shows a little less than what is built in.</summary>
        public static string Gb(long bytes) => Math.Round(bytes / (double)(1L << 30)).ToString(T.Culture) + " GB";
    }

    /// <summary>The graphics preset for a PC. The numbers come from the map measured in the game: v3.2 at Medium, 1920x1080,
    /// used 7.2 GB of video memory and 20.7 GB of RAM; v3.1.1 at Ultra, 2560x1440, 6.5 and 20 GB, with 61-89 fps on a card
    /// with 12 GB. It knows how much memory there is, not how fast the card is.</summary>
    public static class Advice
    {
        const double GB = 1L << 30;

        /// <summary>A name of Graphics.Presets, or null when the graphics card or its memory could not be read.</summary>
        public static string For(Pc pc)
        {
            double vram = (pc.Best?.Vram ?? 0) / GB, ram = pc.Ram / GB;
            if (vram <= 0 || ram <= 0) return null;
            if (vram < 3.5) return "Lowest";       // also the graphics inside the processor
            if (ram < 20) return "Ram16";
            if (vram < 7.5) return "Low";
            return vram >= 10 && ram >= 28 ? "Ultra" : "Normal";
        }

        /// <summary>How much a preset asks of the PC; -1 for one that is not known (the player's own mix).</summary>
        static double Weight(string preset)
        {
            switch (preset)
            {
                case "Lowest": return 0;
                case "Ram16": return 0.5;
                case "Low": return 1;
                case "Normal": return 2;
                case "High": return 3;
                case "Ultra": return 4;
                default: return -1;
            }
        }

        /// <summary>The game is set heavier than advised: worth a notice. Lighter is the player's choice.</summary>
        public static bool TooHeavy(string current, string advised) => advised != null && Weight(current) > Weight(advised);
    }
}
