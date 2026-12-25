using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;

namespace MagliasinaLauncher.Core
{
    /// <summary>One line of the clean-up: files that can go, what they take.</summary>
    public sealed class CleanItem
    {
        public string Key;                       // text "clean.<key>" and "clean.<key>.hint"
        public string Detail = "";               // a version or a number shown in the name
        public long Size;
        public bool Suggested;                   // ticked when the list opens: nothing the player would miss
        internal List<string> Files = new List<string>(), Folders = new List<string>();
    }

    /// <summary>What the launcher and the game leave on the disk and can be deleted: old and half-downloaded zips, the kept
    /// previous version, the game's converted copies of the maps, the copy of the map for BeamMP, the time trial levels, the
    /// Ticino (its own installer removes it, MainWindow.Care.cs). Links to other folders are never followed.</summary>
    public static class Cleanup
    {
        public const string TicinoKey = "ticino", PreviousKey = "prev", RacesKey = "crono";
        static readonly Regex OurPart = new Regex(@"^(magliaso_pura|magliasina_|ticino_).*\.zip\.part(\.txt)?$", RegexOptions.IgnoreCase);
        static readonly Regex OldGame = new Regex(@"^0\.\d+$");

        public static List<CleanItem> Find(Settings s, Installer inst, string user, bool downloading)
        {
            var list = new List<CleanItem>();
            void Add(CleanItem i)
            {
                i.Size = i.Files.Sum(FileSize) + i.Folders.Sum(FolderSize);
                if (i.Size > 0) list.Add(i);
            }

            // other versions of the map in mods, beside the one the launcher installed
            if (inst.HasInstalled())
            {
                var ours = new HashSet<string>(s.InstalledFiles.Select(f => Path.Combine(inst.Mods, f.Name)), StringComparer.OrdinalIgnoreCase);
                Add(new CleanItem { Key = "old", Suggested = true, Files = inst.LocalZips().Select(f => f.FullName).Where(f => !ours.Contains(f)).ToList() });
            }
            if (!downloading)
                Add(new CleanItem { Key = "parts", Suggested = true, Files = Files(inst.Mods).Where(f => OurPart.IsMatch(Path.GetFileName(f))).ToList() });
            Add(new CleanItem { Key = "cache", Suggested = true, Folders = { Path.Combine(user, "temp", "levels") } });
            Add(new CleanItem { Key = "oldgame", Suggested = true, Folders = OldGameTemps(user).ToList() });
            Add(new CleanItem { Key = PreviousKey, Detail = s.PreviousName ?? s.PreviousTag ?? "", Files = Files(inst.PreviousDir).ToList() });
            string exe = BeamMP.FindLauncher(s);
            if (exe != null) Add(new CleanItem { Key = "beammp", Files = Files(BeamMP.CacheDir(exe)).Where(f => BeamMP.IsCachedMap(Path.GetFileName(f))).ToList() });
            var races = Crono.Races.Where(c => Crono.Installed(s, c, inst.Mods)).ToList();
            Add(new CleanItem { Key = RacesKey, Detail = races.Count.ToString(), Files = races.SelectMany(c => Crono.Local(c, inst.Mods)).Select(f => f.FullName).Distinct().ToList() });
            if (!s.TicinoHidden && TicinoMods.Installed(user))
            {
                var t = new CleanItem { Key = TicinoKey, Files = TicinoMods.Files(user) };
                string data = Ticino.Read(user)?.Data;
                if (!string.IsNullOrEmpty(data)) t.Files.AddRange(Files(data).Where(f => Path.GetFileName(f).StartsWith("ticino_", StringComparison.OrdinalIgnoreCase)));
                t.Files = t.Files.Distinct(StringComparer.OrdinalIgnoreCase).ToList();
                Add(t);
            }
            return list;
        }

        /// <summary>Deletes the items (all but the Ticino); returns the bytes that are gone. A file in use stays.</summary>
        public static long Delete(IEnumerable<CleanItem> items, Settings s, Installer inst, string user)
        {
            if (BeamNG.Running() || BeamMP.Running()) throw new UserError(T.Get("clean.running"));
            long freed = 0;
            var zips = new List<string>();
            foreach (var i in items.Where(x => x.Key != TicinoKey))
            {
                long before = i.Size;
                if (i.Key == PreviousKey) inst.DropPrevious();
                else if (i.Key == RacesKey)
                    foreach (var c in Crono.Races.Where(c => Crono.Installed(s, c, inst.Mods))) Crono.Remove(s, c, user);
                else
                {
                    foreach (var f in i.Files)
                        try { File.Delete(f); if (i.Key == "old") zips.Add(Path.GetFileName(f)); }
                        catch (Exception e) { Log.Write($"clean-up: {f} stays: {e.Message}"); }
                    foreach (var d in i.Folders) DeleteFolder(d);
                }
                long gone = before - i.Files.Sum(FileSize) - i.Folders.Sum(FolderSize);
                Log.Write($"clean-up: {i.Key}: {T.Size(gone)} of {T.Size(before)} deleted");
                freed += gone;
            }
            if (zips.Count > 0) inst.FixDb(zips);
            s.Save();
            return freed;
        }

        /// <summary>The temp folders of older versions of the game (…\BeamNG.drive\0.36\temp): their mods, saves and settings
        /// are left alone, and so is the folder in use.</summary>
        static IEnumerable<string> OldGameTemps(string user)
        {
            string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            foreach (var root in new[] { Path.Combine(local, "BeamNG.drive"), Path.Combine(local, "BeamNG", "BeamNG.drive") })
            {
                string[] versions;
                try { versions = Directory.Exists(root) ? Directory.GetDirectories(root) : new string[0]; }
                catch { continue; }
                foreach (var v in versions.Where(d => OldGame.IsMatch(Path.GetFileName(d)) && !IsLink(new DirectoryInfo(d))
                             && !string.Equals(Path.GetFullPath(d), Path.GetFullPath(user).TrimEnd('\\'), StringComparison.OrdinalIgnoreCase)))
                    yield return Path.Combine(v, "temp");
            }
        }

        static bool IsLink(FileSystemInfo f) => (f.Attributes & FileAttributes.ReparsePoint) != 0;

        static IEnumerable<string> Files(string folder)
        {
            try { return Directory.Exists(folder) ? Directory.GetFiles(folder) : new string[0]; }
            catch (Exception e) { Log.Write("clean-up: " + e.Message); return new string[0]; }
        }

        static long FileSize(string file) { try { var f = new FileInfo(file); return f.Exists ? f.Length : 0; } catch { return 0; } }

        static long FolderSize(string folder)
        {
            try
            {
                var d = new DirectoryInfo(folder);
                if (!d.Exists || IsLink(d)) return 0;
                return d.GetFiles().Sum(f => f.Length) + d.GetDirectories().Sum(x => FolderSize(x.FullName));
            }
            catch { return 0; }      // no access, or a path too long
        }

        static void DeleteFolder(string folder)
        {
            var d = new DirectoryInfo(folder);
            if (!d.Exists || IsLink(d)) return;
            try
            {
                foreach (var x in d.GetDirectories()) DeleteFolder(x.FullName);
                foreach (var f in d.GetFiles())
                    try { f.IsReadOnly = false; f.Delete(); }
                    catch (Exception e) { Log.Write($"clean-up: {f.FullName} stays: {e.Message}"); }
                if (!d.EnumerateFileSystemInfos().Any()) d.Delete();
            }
            catch (Exception e) { Log.Write($"clean-up: {folder} stays: {e.Message}"); }
        }
    }
}
