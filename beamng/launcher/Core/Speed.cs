using System;
using System.Collections.Generic;

namespace MagliasinaLauncher.Core
{
    /// <summary>The speed of a download over its last seconds, and the time left from it. Track takes the bytes there so
    /// far; Rebase takes a jump that was not downloaded now (a part of an earlier try, a zip already there).</summary>
    public sealed class Speed
    {
        readonly double window;
        readonly Queue<KeyValuePair<DateTime, long>> samples = new Queue<KeyValuePair<DateTime, long>>();
        long last = -1, got;
        DateTime lastSample = DateTime.MinValue;

        public Speed(double windowSeconds = 10) { window = windowSeconds; }

        public void Rebase(long done) { last = done; Sample(); }

        /// <summary>Measures from here on: the time before (a check, a pause) does not count.</summary>
        public void Restart(long done)
        {
            samples.Clear();
            lastSample = DateTime.MinValue;
            Rebase(done);
        }

        public void Track(long done)
        {
            if (last >= 0 && done > last) got += done - last;
            last = done;
            Sample();
        }

        void Sample()
        {
            var now = DateTime.UtcNow;
            if ((now - lastSample).TotalMilliseconds < 200) return;
            lastSample = now;
            samples.Enqueue(new KeyValuePair<DateTime, long>(now, got));
            while (samples.Count > 2 && (now - samples.Peek().Key).TotalSeconds > window) samples.Dequeue();
        }

        /// <summary>0 until there are two seconds to measure. Falls by itself while nothing arrives.</summary>
        public double BytesPerSecond
        {
            get
            {
                if (samples.Count < 2) return 0;
                var first = samples.Peek();
                double s = (DateTime.UtcNow - first.Key).TotalSeconds;
                return s < 2 ? 0 : (got - first.Value) / s;
            }
        }

        /// <summary>"38 MB/s · 2 min left", or "working out the time left…" while there is no speed yet.</summary>
        public string Text(long left) => Text(BytesPerSecond, BytesPerSecond, left);

        /// <summary>"2 min left" alone: while a zip is built from the old one, bytes a second are not a download.</summary>
        public static string Time(double mean, long left) =>
            mean < 1024 ? T.Get("dl.estimating") : T.F("dl.timeleft", T.Duration(TimeSpan.FromSeconds(Math.Min(Math.Max(0, left) / mean, 359999))));

        /// <param name="shown">the speed to show (0, not measured yet: the mean)</param>
        /// <param name="mean">the speed the time left comes from</param>
        /// <param name="left">bytes still to download</param>
        public static string Text(double shown, double mean, long left)
        {
            if (mean < 1024) return T.Get("dl.estimating");
            if (shown < 1024) shown = mean;
            double s = Math.Min(Math.Max(0, left) / mean, 359999);
            return T.F("dl.speed", T.Size((long)shown), T.Duration(TimeSpan.FromSeconds(s)));
        }
    }
}
