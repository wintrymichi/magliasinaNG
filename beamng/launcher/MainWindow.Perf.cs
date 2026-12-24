using System;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Threading;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>The question about the anonymous performance data at the start, its switch in Settings, and the timer that
    /// sends the sessions once the game is closed (Core/Perf.cs).</summary>
    public partial class MainWindow
    {
        DispatcherTimer perfTimer;
        int perfClosed;         // checks in a row that found the game closed
        bool perfBusy;

        void ApplyPerfTexts()
        {
            PerfBox.Content = T.Get("settings.perf");
            PerfWhat.Content = T.Get("perf.what");
            PerfBox.Visibility = PerfWhat.Visibility = Perf.Open || App.ShotMode ? Visibility.Visible : Visibility.Collapsed;
            PerfTitle.Text = T.Get("perf.title");
            PerfText.Text = T.Get("perf.text");
            PerfYesList.Text = T.Get("perf.yes.list");
            PerfNoList.Text = T.Get("perf.no.list");
            PerfChange.Text = T.Get("perf.change");
            PerfYes.Content = T.Get("perf.yes");
            PerfNo.Content = T.Get("perf.no");
            PerfShow.Content = T.Get("perf.show");
        }

        /// <summary>At the start, until it is answered; not on a PC without the game, where there is nothing to measure.</summary>
        public void AskPerf()
        {
            if (SafetyPanel.Visibility == Visibility.Visible) return;   // one question at a time: SafetyOk_Click asks
            if (!s.PerfAsked && Perf.Open && game != null) ShowPerf(true);
        }

        void ShowPerf(bool show)
        {
            PerfData.Visibility = Visibility.Collapsed;
            PerfShow.Content = T.Get("perf.show");
            PerfPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
        }

        void PerfAnswer(bool yes)
        {
            Perf.Answer(s, user, yes);
            settingUp = true;
            PerfBox.IsChecked = yes;
            settingUp = false;
            ShowPerf(false);
        }

        void PerfYes_Click(object sender, RoutedEventArgs e) => PerfAnswer(true);
        void PerfNo_Click(object sender, RoutedEventArgs e) => PerfAnswer(false);
        void PerfWhat_Click(object sender, RoutedEventArgs e) => ShowPerf(true);
        void Perf_Changed(object sender, RoutedEventArgs e) { if (!settingUp) Perf.Answer(s, user, PerfBox.IsChecked == true); }

        void PerfShow_Click(object sender, RoutedEventArgs e)
        {
            bool show = PerfData.Visibility != Visibility.Visible;
            if (show)
            {
                PerfJson.Text = Perf.Preview(s, user, out bool example);
                PerfDataLabel.Text = T.Get(example ? "perf.data.example" : "perf.data.last");
            }
            PerfData.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            PerfShow.Content = T.Get(show ? "perf.hide" : "perf.show");
        }

        /// <summary>Every 20 s: with the game closed twice in a row (Steam may close it right after the start and open it
        /// again) the sessions are taken and sent; after a no the mod goes as soon as the game lets go of it.</summary>
        void StartPerfWatch()
        {
            if (Stats.Off) return;
            perfTimer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(20) };
            perfTimer.Tick += async (o, e) => await PerfTick();
            perfTimer.Start();
        }

        async Task PerfTick()
        {
            if (perfBusy) return;
            if (BeamNG.Running()) { perfClosed = 0; return; }
            if (++perfClosed < 2) return;
            perfBusy = true;
            try
            {
                if (!s.PerfSend) { if (perfClosed == 2) Perf.Drop(user); return; }
                // what waits is sent at the first check with the game closed, then only when there is something new
                if (Perf.Collect(s, user, game) > 0 || perfClosed == 2) await Perf.Send(s);
            }
            catch (Exception x) { Log.Write("performance data: " + x.Message); }
            finally { perfBusy = false; }
        }

        /// <summary>Screenshots: the question, with or without the exact data open.</summary>
        public void ShotPerf(bool on, bool openData)
        {
            ShowPerf(on);
            if (on && openData) PerfShow_Click(null, null);
        }
    }
}
