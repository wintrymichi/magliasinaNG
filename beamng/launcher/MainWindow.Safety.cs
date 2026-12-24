using System.Windows;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>The notice that this is a game and the real road is not (michi, 1.17.2): once at the first start, then
    /// from the line on the photo. The website has the same texts (web/i18n, safety.*).</summary>
    public partial class MainWindow
    {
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

        void SafetyLink_Click(object sender, RoutedEventArgs e) => ShowSafety(true);

        void SafetyOk_Click(object sender, RoutedEventArgs e)
        {
            ShowSafety(false);
            if (s.SafetySeen) return;
            s.SafetySeen = true;
            s.Save();
            Log.Write("safety notice read");
            AskPerf();   // it waits while this notice is open
        }
    }
}
