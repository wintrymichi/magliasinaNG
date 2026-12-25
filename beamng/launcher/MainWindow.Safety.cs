using System;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Threading;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>The notice that this is a game and the real road is not (michi, 1.17.2): at the first start, before every
    /// start of a map (michi, 1.20) and from the line on the photo. The website has the same texts (web/i18n, safety.*).</summary>
    public partial class MainWindow
    {
        TaskCompletionSource<bool> safetyRead;      // a start that waits for «I understand»

        void ApplySafetyTexts()
        {
            SafetyTitle.Text = T.Get("safety.title");
            SafetyText.Text = T.Get("safety.text");
            SafetyText2.Text = T.Get("safety.text2");
            SafetyOk.Content = T.Get("safety.ok");
            SafetyShort.Text = T.Get("safety.short");
        }

        /// <summary>At the start, until «I understand» was pressed once on this PC.</summary>
        public void AskSafety()
        {
            if (!s.SafetySeen) ShowSafety(true);
        }

        public void ShowSafety(bool show) => SafetyPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;

        /// <summary>Before every start of a map: the notice, until «I understand» is pressed. False: another start waits for it
        /// already, or the game was started in the meantime.</summary>
        async Task<bool> SafetyRead()
        {
            if (safetyRead != null) return false;
            safetyRead = new TaskCompletionSource<bool>();
            ShowSafety(true);
            // the keyboard must not press the start button under the notice again
            _ = Dispatcher.BeginInvoke(DispatcherPriority.Input, new Action(() => SafetyOk.Focus()));
            try { await safetyRead.Task; }
            finally { safetyRead = null; }
            Log.Write("safety notice read before the start");
            return !BeamNG.Running();
        }

        void SafetyLink_Click(object sender, RoutedEventArgs e) => ShowSafety(true);

        void SafetyOk_Click(object sender, RoutedEventArgs e)
        {
            ShowSafety(false);
            if (!s.SafetySeen)
            {
                s.SafetySeen = true;
                s.Save();
                Log.Write("safety notice read");
                AskPerf();   // it waits while this notice is open
            }
            safetyRead?.TrySetResult(true);
        }
    }
}
