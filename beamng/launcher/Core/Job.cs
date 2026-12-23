using System;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace MagliasinaLauncher.Core
{
    /// <summary>A Windows job object: a hidden program and everything it starts end together when the job is closed, also
    /// when the launcher itself dies (killing powershell.exe alone would leave its curl.exe downloading unseen).</summary>
    sealed class Job : IDisposable
    {
        IntPtr handle;

        public Job()
        {
            handle = CreateJobObject(IntPtr.Zero, null);
            KillOnClose(true);
        }

        public bool Add(Process p)
        {
            bool ok = handle != IntPtr.Zero && AssignProcessToJobObject(handle, p.Handle);
            if (!ok) Log.Write("job object: error " + Marshal.GetLastWin32Error());
            return ok;
        }

        /// <summary>False: the programs go on by themselves when the job is closed.</summary>
        public void KillOnClose(bool on)
        {
            if (handle == IntPtr.Zero) return;
            var i = new ExtendedLimit();
            i.Basic.LimitFlags = on ? 0x2000u : 0u;     // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if (!SetInformationJobObject(handle, 9, ref i, Marshal.SizeOf(typeof(ExtendedLimit))))
                Log.Write("job object limit: error " + Marshal.GetLastWin32Error());
        }

        public void Dispose()
        {
            if (handle != IntPtr.Zero) CloseHandle(handle);
            handle = IntPtr.Zero;
        }

        [StructLayout(LayoutKind.Sequential)]
        struct BasicLimit
        {
            public long PerProcessUserTimeLimit, PerJobUserTimeLimit;
            public uint LimitFlags;
            public UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize;
            public uint ActiveProcessLimit;
            public UIntPtr Affinity;
            public uint PriorityClass, SchedulingClass;
        }

        [StructLayout(LayoutKind.Sequential)]
        struct ExtendedLimit
        {
            public BasicLimit Basic;
            public ulong ReadOps, WriteOps, OtherOps, ReadBytes, WriteBytes, OtherBytes;
            public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
        }

        [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
        static extern IntPtr CreateJobObject(IntPtr attributes, string name);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool SetInformationJobObject(IntPtr job, int infoClass, ref ExtendedLimit info, int length);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
        [DllImport("kernel32.dll", SetLastError = true)]
        static extern bool CloseHandle(IntPtr h);
    }
}
