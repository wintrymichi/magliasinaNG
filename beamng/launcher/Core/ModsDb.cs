using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading;

namespace MagliasinaLauncher.Core
{
    /// <summary>Changes to mods\db.json, the game's list of mods. The launcher and its processes without a window
    /// (--ticino-watch, --mods-watch) may change it at the same moment: one at a time, and the file is replaced whole
    /// (a half db.json would make the game turn every mod on). A copy of the old file is kept beside launcher.json.</summary>
    public static class ModsDb
    {
        const string LockName = @"Local\MagliasinaNG.ModsDb";

        public static string Path(string user) => System.IO.Path.Combine(BeamNG.Mods(user), "db.json");

        /// <summary>Runs <paramref name="change"/> on the entries of the list; it returns how many it changed (0: nothing is
        /// written). True also when there is no db.json yet. False when it could not be read or written.</summary>
        public static bool Edit(string user, string who, Func<Dictionary<string, object>, int> change)
        {
            string db = Path(user);
            if (!File.Exists(db)) return true;
            using (var m = new Mutex(false, LockName))
            {
                bool mine;
                try { mine = m.WaitOne(TimeSpan.FromSeconds(10)); }
                catch (AbandonedMutexException) { mine = true; }
                if (!mine) { Log.Write(who + ": db.json is busy"); return false; }
                try
                {
                    var list = Read(db, out var root);
                    if (list == null) { Log.Write(who + ": db.json without mods"); return false; }
                    if (change(list) == 0) return true;
                    Directory.CreateDirectory(Settings.Dir);
                    File.Copy(db, System.IO.Path.Combine(Settings.Dir, "db.json.bak"), true);
                    string tmp = db + ".mng_tmp";
                    File.WriteAllText(tmp, Settings.Json.Serialize(root), new UTF8Encoding(false));
                    File.Replace(tmp, db, null);
                    return true;
                }
                catch (Exception e) { Log.Write(who + ": db.json not changed: " + e.Message); return false; }
                finally { m.ReleaseMutex(); }
            }
        }

        static Dictionary<string, object> Read(string db, out Dictionary<string, object> root)
        {
            root = Settings.Json.DeserializeObject(File.ReadAllText(db, Encoding.UTF8)) as Dictionary<string, object>;
            return root != null && root.TryGetValue("mods", out var m) ? m as Dictionary<string, object> : null;
        }

        /// <summary>The entries of the list, or none when it cannot be read.</summary>
        public static Dictionary<string, object> Entries(string user)
        {
            try
            {
                string db = Path(user);
                if (File.Exists(db)) return Read(db, out _) ?? new Dictionary<string, object>();
            }
            catch (Exception e) { Log.Write("db.json not read: " + e.Message); }
            return new Dictionary<string, object>();
        }

        static string Text(Dictionary<string, object> e, string key) => ((e.TryGetValue(key, out var v) ? v as string : null) ?? "").Replace('\\', '/');

        /// <summary>"/mods/repo/Car.zip": the game's path of the mod (also of a folder in mods/unpacked).</summary>
        public static string FullPath(Dictionary<string, object> e)
        {
            string full = Text(e, "fullpath").TrimEnd('/');
            return full.Length > 0 ? full : Text(e, "dirname") + Text(e, "filename");
        }

        /// <summary>Would the game load it? (an entry without the key counts as on, as the game takes it)</summary>
        public static bool IsOn(Dictionary<string, object> e) => !(e.TryGetValue("active", out var a) && a is bool on && !on);
    }
}
