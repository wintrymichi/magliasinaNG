using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Windows;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>1.12: the graphics recommended for this PC (Core/Advice.cs) and fast start (Core/FastStart.cs).</summary>
    public partial class MainWindow
    {
        Pc pc;
        string advised;
        Task<Pc> pcRead;
        int fastCount;

        void ApplyExtraTexts()
        {
            AdviceUse.Content = T.Get("advice.use");
            AdviceClose.Content = T.Get("advice.close");
            FastHint.Text = T.Get("fast.hint");
            RenderAdvice();
        }

        static string PresetName(string preset)
        {
            switch (preset)
            {
                case "Lowest": case "Low": case "Normal": case "Ultra": case "Ram16": return T.Get("gfx.p." + preset.ToLowerInvariant());
                default: return preset;
            }
        }

        // ------------------------------------------------------------------------------------------------ graphics

        /// <summary>Reads the PC once (Windows takes a moment to answer) and shows the recommended preset in Settings.</summary>
        async Task LoadAdvice()
        {
            if (pc == null)
            {
                try { pc = await (pcRead ?? (pcRead = Task.Run(() => Pc.Read()))); }
                catch (Exception e) { Log.Write("this PC not read: " + e.Message); return; }
                if (advised == null)
                {
                    advised = Advice.For(pc);
                    Log.Write($"this PC: {pc.Best?.Name ?? "no graphics card"}, {Pc.Gb(pc.Best?.Vram ?? 0)}, RAM {Pc.Gb(pc.Ram)}: recommended {advised ?? "nothing"}");
                }
            }
            RenderAdvice();
        }

        string AdviceWhy() => T.F("advice.pc", pc.Best.Name, Pc.Gb(pc.Best.Vram), Pc.Gb(pc.Ram)) + " " + T.Get("advice.why." + advised.ToLowerInvariant());

        void RenderAdvice()
        {
            if (pc == null) return;
            GfxAdvice.Visibility = Visibility.Visible;
            GfxAdviceUse.Visibility = advised != null ? Visibility.Visible : Visibility.Collapsed;
            GfxAdviceTitle.Visibility = GfxAdviceUse.Visibility;
            if (advised == null) { GfxAdviceText.Text = T.Get("advice.none"); return; }
            // "PC with 16 GB of RAM" is the player's own mix for the game ("Custom"): never shown as already set
            bool set = Graphics.Current(user) == advised;
            GfxAdviceTitle.Text = T.F("advice.title", PresetName(advised));
            GfxAdviceText.Text = AdviceWhy();
            GfxAdviceUse.Content = T.Get(set ? "advice.is" : "advice.use");
            GfxAdviceUse.IsEnabled = !set;
        }

        bool UseAdvice(Action<string> say)
        {
            try
            {
                Graphics.Apply(user, game, advised);
                Stats.Send(s, "graphics_preset", new Dictionary<string, object> { ["preset"] = advised, ["recommended"] = 1 });
                say(T.F("gfx.preset.done", PresetName(advised)));
                AdviceAnswered();
                return true;
            }
            catch (Exception x)
            {
                Log.Write("recommended graphics: " + x.Message);
                say(x is InvalidOperationException ? x.Message : T.F("gfx.failed", x.Message));
                return false;
            }
        }

        void GfxAdviceUse_Click(object sender, RoutedEventArgs e)
        {
            UseAdvice(m => SettingsMessage.Text = m);
            RenderGfx();
        }

        /// <summary>After the start: one notice, when the game is set heavier than this PC should take. Never over another
        /// notice, and not again once answered.</summary>
        public async void OfferAdvice()
        {
            if (s.AdviceSeen || !inst.HasInstalled()) return;
            await LoadAdvice();
            if (pc == null || !Advice.TooHeavy(Graphics.Current(user), advised)) return;
            if (StatsNotice.Visibility == Visibility.Visible || CrashNotice.Visibility == Visibility.Visible) return;
            ShowAdvice(true);
        }

        public void ShowAdvice(bool show)
        {
            if (show)
            {
                AdviceTitle.Text = T.F("advice.title", PresetName(advised));
                AdviceText.Text = T.F("advice.notice", PresetName(Graphics.Current(user)), AdviceWhy());
            }
            AdviceNotice.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
        }

        void AdviceAnswered()
        {
            s.AdviceSeen = true;
            s.Save();
            ShowAdvice(false);
        }

        void AdviceUse_Click(object sender, RoutedEventArgs e) => UseAdvice(m => Message(m));

        void AdviceClose_Click(object sender, RoutedEventArgs e) => AdviceAnswered();

        // ------------------------------------------------------------------------------------------------ fast start

        void CountFast() => fastCount = FastStart.Count(s, user);

        void ShowFast()
        {
            FastPanel.Visibility = game != null && fastCount > 0 ? Visibility.Visible : Visibility.Collapsed;
            FastBox.Content = T.F("fast.box", fastCount);
            FastHint.Visibility = s.FastStart ? Visibility.Visible : Visibility.Collapsed;
            bool was = settingUp;
            settingUp = true;
            FastBox.IsChecked = s.FastStart;
            settingUp = was;
        }

        void Fast_Changed(object sender, RoutedEventArgs e)
        {
            if (settingUp) return;
            s.FastStart = FastBox.IsChecked == true;
            s.Save();
            Log.Write("fast start " + (s.FastStart ? "on" : "off"));
            ShowFast();
        }

        /// <summary>Before a start of the map: the other mods off when the player wants it, else any left off back on.</summary>
        int FastOff()
        {
            // without the game folder Steam starts the game: there is no process to wait for
            if (s.FastStart && game != null) return FastStart.Off(s, user);
            FastStart.RestoreIfIdle();
            return 0;
        }

        /// <summary>Starts the game and the process that turns the mods on again after it; at once when it does not start.</summary>
        static Process StartFast(int off, Func<Process> start)
        {
            if (off == 0) return start();
            try
            {
                var p = start();
                FastStart.StartWatch(p);
                return p;
            }
            catch
            {
                FastStart.Restore();
                throw;
            }
        }

        static string FastNote(int off) => off > 0 ? T.F("fast.note", off) : "";

        // ------------------------------------------------------------------------------------------------ screenshots

        public async Task ShotExtras(string shot)
        {
            if (shot.StartsWith("photos")) { await ShowPhotos(true); if (shot == "photos_viewer") OpenPhoto(1); return; }
            if (shot.StartsWith("beaten"))
            {
                ShowBeaten(new List<Notices.Beaten> { new Notices.Beaten { Nickname = "AgnoRacer", TimeMs = 172_310, MineMs = 174_880,
                    Route = new Leaderboard.Route { Id = "001-Magliaso_Pura", Dir = "fwd", Name = "Cronoscalata Magliaso - Pura" } } });
                return;
            }
            if (shot == "map" || shot == "map_en") { ShotMap(true); return; }
            if (shot.StartsWith("diary")) { ShotDiary(true); return; }
            if (shot.StartsWith("checks") || shot.StartsWith("cleanup")) { await ShotCare(shot); return; }
            if (!shot.StartsWith("advice")) return;
            await LoadAdvice();
            if (shot.StartsWith("advice_settings")) { UpdateLayout(); GfxLabel.BringIntoView(new Rect(0, 0, 10, 520)); }
            else ShowAdvice(true);
        }
    }
}
