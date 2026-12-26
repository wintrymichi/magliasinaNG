using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Documents;
using System.Windows.Media;
using System.Windows.Threading;
using MagliasinaLauncher.Core;

namespace MagliasinaLauncher
{
    /// <summary>1.15: free some space (Core/Cleanup.cs) and the check before playing (Core/Checks.cs).</summary>
    public partial class MainWindow
    {
        List<Problem> problems = new List<Problem>();
        readonly HashSet<string> playedAnyway = new HashSet<string>();     // serious problems the player said yes to, until the launcher closes
        DispatcherTimer checkTimer;
        List<CleanItem> cleanItems = new List<CleanItem>();
        readonly Dictionary<string, CheckBox> cleanBoxes = new Dictionary<string, CheckBox>();
        bool cleanBusy;

        void ApplyCareTexts()
        {
            CleanLabel.Text = CleanTitle.Text = T.Get("clean.title");
            CleanHint.Text = T.Get("clean.intro");
            CleanOpen.Content = T.Get("clean.open");
            CleanCloseText.Text = T.Get("settings.close");
            if (CleanPanel.Visibility == Visibility.Visible) RenderClean();
            if (checkTimer != null) RunChecks();
        }

        // ------------------------------------------------------------------------------------------------ the check

        /// <summary>At the start, when the window comes back to the front, and every 2 minutes.</summary>
        void StartChecks()
        {
            checkTimer = new DispatcherTimer { Interval = TimeSpan.FromMinutes(2) };
            checkTimer.Tick += (o, e) => { if (IsActive) RunChecks(); };
            checkTimer.Start();
            Activated += (o, e) => RunChecks();
            _ = FirstCheck();
        }

        async Task FirstCheck()
        {
            await LoadAdvice();        // the graphics card, read once in the background
            RunChecks();
        }

        void RunChecks()
        {
            if (App.ShotMode || BeamNG.Running()) return;       // with the game open the memory in use is the game's
            try { problems = Checks.Run(s, pc, user); }
            catch (Exception e) { Log.Write("check before playing: " + e.Message); problems = new List<Problem>(); }
            ShowChecks();
        }

        void ShowChecks()
        {
            CheckRows.Children.Clear();
            foreach (var p in problems)
            {
                var row = new DockPanel { Margin = new Thickness(0, 0, 0, 5) };
                var mark = new TextBlock { Text = "\uE7BA", FontFamily = new FontFamily("Segoe MDL2 Assets"), FontSize = 12, Foreground = B(p.Serious ? "Red" : "Orange"), Margin = new Thickness(0, 3, 7, 0) };
                DockPanel.SetDock(mark, Dock.Left);
                row.Children.Add(mark);
                var text = new TextBlock { FontSize = 12.5, Foreground = B("Muted"), TextWrapping = TextWrapping.Wrap };
                text.Inlines.Add(p.Text + " ");
                if (p.Key == "disk") text.Inlines.Add(LinkText(T.Get("clean.open"), () => ShowClean(true)));
                if (p.Link != null)
                {
                    text.Inlines.Add(LinkText(T.Get("check.driver.link"), () => OpenUrl(p.Link)));
                    text.Inlines.Add("   ");
                    text.Inlines.Add(LinkText(T.Get("check.hide"), () => { s.DriverSeen = Checks.DriverId(pc?.Best); s.Save(); RunChecks(); }));
                }
                row.Children.Add(text);
                CheckRows.Children.Add(row);
            }
            // only beside the «Play» of an installed map
            CheckRows.Visibility = problems.Count > 0 && ActionRow.Visibility == Visibility.Visible && inst.HasInstalled() ? Visibility.Visible : Visibility.Collapsed;
        }

        Hyperlink LinkText(string text, Action click)
        {
            var h = new Hyperlink(new Run(text)) { Foreground = B("Blue") };
            h.Click += (o, e) => click();
            return h;
        }

        /// <summary>«Play» was pressed: with a serious problem, one question; not again for the same one.</summary>
        bool ReadyToPlay()
        {
            if (BeamNG.Running()) return true;
            RunChecks();
            var serious = problems.Where(p => p.Serious && !playedAnyway.Contains(p.Key)).ToList();
            if (serious.Count == 0) return true;
            Log.Write("check before playing: " + string.Join(", ", serious.Select(p => p.Key)));
            if (MessageBox.Show(this, string.Join("\n\n", serious.Select(p => p.Text)) + "\n\n" + T.Get("check.ask"), T.Get("check.title"),
                    MessageBoxButton.YesNo, MessageBoxImage.Warning) != MessageBoxResult.Yes) return false;
            foreach (var p in serious) playedAnyway.Add(p.Key);
            return true;
        }

        // ------------------------------------------------------------------------------------------------ the clean-up

        void CleanOpen_Click(object sender, RoutedEventArgs e) => ShowClean(true);
        void CleanClose_Click(object sender, RoutedEventArgs e) => ShowClean(false);

        async void ShowClean(bool show)
        {
            CleanPanel.Visibility = show ? Visibility.Visible : Visibility.Collapsed;
            CleanMessage.Text = "";
            if (show) await LoadClean();
        }

        async Task LoadClean()
        {
            CleanRows.Children.Clear();
            cleanBoxes.Clear();
            CleanGo.IsEnabled = false;
            CleanFree.Text = T.Get("clean.looking");
            bool downloading = download != null || cronoProgress != null || ticinoBusy;
            var i = inst;
            string u = user;
            try { cleanItems = await Task.Run(() => Cleanup.Find(s, i, u, downloading)); }
            catch (Exception e) { Log.Write("clean-up: " + e); cleanItems = new List<CleanItem>(); }
            RenderClean();
        }

        void RenderClean()
        {
            var ticked = cleanBoxes.ToDictionary(x => x.Key, x => x.Value.IsChecked == true);
            CleanRows.Children.Clear();
            cleanBoxes.Clear();
            long free = Ticino.Free(user);
            CleanFree.Text = (cleanItems.Count == 0 ? T.Get("clean.nothing") : T.Get("clean.pick")) + (free >= 0 ? " " + T.F("clean.free", Path.GetPathRoot(user), T.Size(free)) : "");
            foreach (var i in cleanItems)
            {
                var box = new CheckBox { IsChecked = ticked.TryGetValue(i.Key, out bool on) ? on : i.Suggested, VerticalAlignment = VerticalAlignment.Center, IsEnabled = !cleanBusy };
                box.Checked += (o, e) => CountClean();
                box.Unchecked += (o, e) => CountClean();
                box.Content = new StackPanel
                {
                    Children =
                    {
                        new TextBlock { Text = T.F("clean." + i.Key, i.Detail), FontWeight = FontWeights.SemiBold, FontSize = 14 },
                        new TextBlock { Text = T.Get("clean." + i.Key + ".hint"), FontSize = 12.5, Foreground = B("Muted"), Margin = new Thickness(0, 2, 0, 0) },
                    },
                };
                cleanBoxes[i.Key] = box;
                var size = new TextBlock { Text = T.Size(i.Size), FontWeight = FontWeights.SemiBold, FontSize = 14, TextWrapping = TextWrapping.NoWrap, VerticalAlignment = VerticalAlignment.Center, Margin = new Thickness(18, 0, 0, 0) };
                DockPanel.SetDock(size, Dock.Right);
                CleanRows.Children.Add(new Border
                {
                    Background = B("Card"), BorderBrush = B("Rule"), BorderThickness = new Thickness(1), CornerRadius = new CornerRadius(10),
                    Padding = new Thickness(16, 11, 16, 12), Margin = new Thickness(0, 0, 0, 8),
                    Child = new DockPanel { Children = { size, box } },
                });
            }
            CountClean();
        }

        List<CleanItem> Ticked => cleanItems.Where(i => cleanBoxes.TryGetValue(i.Key, out var b) && b.IsChecked == true).ToList();

        void CountClean()
        {
            long sum = Ticked.Sum(i => i.Size);
            CleanGo.Content = sum > 0 ? T.F("clean.go", T.Size(sum)) : T.Get("clean.go.none");
            CleanGo.IsEnabled = sum > 0 && !cleanBusy;
        }

        async void CleanGo_Click(object sender, RoutedEventArgs e)
        {
            var chosen = Ticked;
            if (cleanBusy || chosen.Count == 0) return;
            if (BeamNG.Running() || BeamMP.Running()) { CleanMessage.Text = T.Get("clean.running"); return; }
            string list = string.Join("\n", chosen.Select(i => "• " + T.F("clean." + i.Key, i.Detail) + ": " + T.Size(i.Size)));
            if (MessageBox.Show(this, T.Get("clean.ask") + "\n\n" + list, T.Get("clean.title"), MessageBoxButton.YesNo, MessageBoxImage.Question) != MessageBoxResult.Yes) return;
            cleanBusy = true;
            RenderClean();
            CleanMessage.Text = T.Get("clean.working");
            var i0 = inst;
            string u = user, said;
            try
            {
                long freed = await Task.Run(() => Cleanup.Delete(chosen, s, i0, u));
                said = freed > 0 || chosen.All(i => i.Key != Cleanup.TicinoKey) ? T.F("clean.done", T.Size(freed)) : "";
            }
            catch (Exception x)
            {
                Log.Write("clean-up: " + x);
                said = x is UserError ? x.Message : T.F("photo.failed", x.Message);
            }
            cleanBusy = false;
            // the Ticino has its own remover, whose progress shows in its tab
            if (chosen.Any(i => i.Key == Cleanup.TicinoKey))
            {
                ShowClean(false);
                TicinoTab.IsChecked = true;
                _ = TicinoRunInstaller(true);
                return;
            }
            Locate();
            Render();
            RunChecks();
            await LoadClean();
            CleanMessage.Text = said;
        }

        // ------------------------------------------------------------------------------------------------ screenshots

        public void CareHide()
        {
            CleanPanel.Visibility = Visibility.Collapsed;
            problems = new List<Problem>();
            ShowChecks();
        }

        async Task ShotCare(string shot)
        {
            if (shot.StartsWith("checks"))
            {
                await LoadAdvice();
                problems = new List<Problem>
                {
                    new Problem { Key = "disk", Serious = true, Text = T.F("check.disk", T.Size(3L << 30), "C:\\") },
                    new Problem { Key = "ram", Serious = true, Text = T.F("check.ram", T.Size(4L << 30)) },
                    new Problem { Key = "driver", Text = T.F("check.driver", pc?.Best?.Name ?? "?", new DateTime(2024, 11, 5).ToString("MMMM yyyy", T.Culture)), Link = "https://www.nvidia.com/drivers/" },
                };
                ShowChecks();
                return;
            }
            CleanPanel.Visibility = Visibility.Visible;
            cleanItems = new List<CleanItem>
            {
                new CleanItem { Key = "parts", Suggested = true, Size = 1_340_000_000 },
                new CleanItem { Key = "cache", Suggested = true, Size = 2_900_000_000 },
                new CleanItem { Key = "prev", Detail = "v3.2", Size = 2_750_000_000 },
                new CleanItem { Key = "beammp", Size = 2_600_000_000 },
                new CleanItem { Key = "crono", Detail = "3", Size = 910_000_000 },
                new CleanItem { Key = "ticino", Size = 55_800_000_000 },
            };
            if (s.TicinoHidden) cleanItems.RemoveAll(i => i.Key == Cleanup.TicinoKey);
            RenderClean();
        }
    }
}
