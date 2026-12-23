using System.Diagnostics;
using System.Threading;

namespace MagliasinaLauncher.Core
{
    /// <summary>Waits for a game the launcher started to come and to end (for the processes without a window).</summary>
    public static class GameWatch
    {
        /// <summary><paramref name="starter"/>: the game itself, or the program that starts it. False when no game came.</summary>
        public static bool WaitForEnd(int starter)
        {
            bool Starting() { try { using (var p = Process.GetProcessById(starter)) return !p.HasExited; } catch { return false; } }

            // the game comes while its starter runs (start_ticino.ps1 waits up to 90 s), or a few seconds after
            var clock = Stopwatch.StartNew();
            var gone = Stopwatch.StartNew();
            while (!BeamNG.Running() && clock.Elapsed.TotalMinutes < 5)
            {
                if (Starting()) gone.Restart();
                else if (gone.Elapsed.TotalSeconds > 10) break;
                Thread.Sleep(500);
            }
            bool came = BeamNG.Running();
            clock.Restart();
            gone.Restart();
            while (came)
            {
                if (BeamNG.Running()) gone.Restart();
                // Steam may close the game right after the start and open it again
                else if (!Starting() && gone.Elapsed.TotalSeconds > (clock.Elapsed.TotalSeconds < 120 ? 20 : 3)) break;
                Thread.Sleep(1000);
            }
            return came;
        }
    }
}
