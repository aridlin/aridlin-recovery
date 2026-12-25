using System;
using System.IO;
using System.Collections.Generic;
using System.Linq;
using System.Management;
using System.Runtime.InteropServices;
using System.Text;
using System.ComponentModel;
using Microsoft.Win32.SafeHandles;
using static Hybrid;

[assembly: DefaultDllImportSearchPaths(DllImportSearchPath.System32)]

internal sealed class Usb
{
    internal uint Number, Partitions, PhysicalSectorSize;
    internal string Model, Id, Path, Serial;
    internal long Capacity;
    internal string Challenge => "ERASE USB " + Number;
    public override string ToString() => $"Disk {Number}   /   {Model}   /   {Capacity / 1073741824.0:0.0} GiB   /   {Serial}";

    const string Storage = @"\\.\root\Microsoft\Windows\Storage";
    static bool Safe(ManagementObject obj) =>
        false.Equals(obj["IsSystem"]) && false.Equals(obj["IsBoot"]) &&
        false.Equals(obj["IsReadOnly"]) && false.Equals(obj["IsOffline"]);

    internal static List<Usb> List()
    {
        var devices = new List<Usb>();
        using (var query = new ManagementObjectSearcher(Storage, "SELECT * FROM MSFT_Disk WHERE BusType=7"))
        using (var rows = query.Get())
            foreach (ManagementObject d in rows)
                using (d) {
                    if (!Safe(d) || !false.Equals(d["IsClustered"]) || true.Equals(d["BootFromDisk"]) ||
                        !((uint)512).Equals(d["LogicalSectorSize"]) || !(d["Number"] is uint number) ||
                        !(d["PhysicalSectorSize"] is uint physical) || !SectorSupported(physical) ||
                        !(d["NumberOfPartitions"] is uint parts) || !(d["Size"] is ulong bytes) ||
                        bytes == 0 || bytes > long.MaxValue || !(d["PartitionStyle"] is ushort style) ||
                        (parts == 0 && style != 0)) continue;
                    var device = new Usb {
                        Number = number, Partitions = parts, PhysicalSectorSize = physical, Capacity = (long)bytes, Serial = Convert.ToString(d["SerialNumber"]).Trim(),
                        Id = Convert.ToString(d["UniqueId"]), Model = Convert.ToString(d["FriendlyName"]), Path = Convert.ToString(d["Path"])
                    };
                    if (!String.IsNullOrWhiteSpace(device.Id) && !String.IsNullOrWhiteSpace(device.Path) &&
                        !String.IsNullOrWhiteSpace(device.Serial)) devices.Add(device);
                }
        return devices.Where(d => devices.Count(other => other.Id == d.Id) == 1).ToList();
    }

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern SafeFileHandle CreateFile(string name, uint access, uint share, IntPtr security, uint mode, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool DeviceIoControl(SafeFileHandle h, uint code, IntPtr input, int insize,
        [Out] byte[] output, int outsize, out int returned, IntPtr overlapped);
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern uint GetFinalPathNameByHandle(SafeFileHandle h, StringBuilder name, uint capacity, uint flags);
    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool FlushFileBuffers(SafeFileHandle h);
    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool SetFilePointerEx(SafeFileHandle h, long offset, out long position, uint method);
    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool WriteFile(SafeFileHandle h, IntPtr bytes, int size, out int count, IntPtr overlapped);
    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool ReadFile(SafeFileHandle h, IntPtr bytes, int size, out int count, IntPtr overlapped);

    static void Check(bool success, string stage)
    {
        if (!success) throw new IOException(stage + "   /   " + new Win32Exception(Marshal.GetLastWin32Error()).Message);
    }

    static SafeFileHandle Open(string target, bool writable, bool raw = false)
    {
        var h = CreateFile(target, writable ? 0xc0000000U : 0U, 3, IntPtr.Zero, 3,
                           raw ? 0xa0000000U : 0U, IntPtr.Zero); // write-through, unbuffered
        Check(!h.IsInvalid, "Cannot open " + target);
        return h;
    }

    static byte[] Control(SafeFileHandle h, uint code, string stage, int length = 0)
    {
        byte[] data = length == 0 ? null : new byte[length];
        Check(DeviceIoControl(h, code, IntPtr.Zero, 0, data, length, out int returned, IntPtr.Zero), stage);
        Require(returned >= length, stage + " returned incomplete data.");
        return data;
    }

    static uint DiskNumber(SafeFileHandle volume)
    {
        var extents = Control(volume, 0x560000, "Cannot identify volume disk", 32); // VOLUME_DISK_EXTENTS, x64
        Require(BitConverter.ToUInt32(extents, 0) == 1, "Spanned volumes are unsupported.");
        return BitConverter.ToUInt32(extents, 8);
    }

    void ExcludeSource(FileStream file)
    {
        var path = new StringBuilder(32768);
        uint n = GetFinalPathNameByHandle(file.SafeFileHandle, path, (uint)path.Capacity, 1);
        int end = path.ToString().IndexOf('}');
        Require(n > 0 && n < path.Capacity && end > 0 && path.ToString().StartsWith(@"\\?\Volume{"),
            "Open the image and writer from a local disk.");
        using (var src = Open(path.ToString(0, end + 1), false))
            Require(DiskNumber(src) != Number, "The image and writer must be on another disk.");
    }

    void Revalidate(SafeFileHandle h)
    {
        var current = List().SingleOrDefault(d => d.Number == Number);
        Require(current != null && current.Id == Id && current.Serial == Serial && current.Path == Path &&
                current.Model == Model && current.Partitions == Partitions && current.Capacity == Capacity &&
                current.PhysicalSectorSize == PhysicalSectorSize,
                "USB identity changed. Rescan and select the target again.");
        byte[] dev = Control(h, 0x2d1080, "Device number", 12);
        Require(BitConverter.ToUInt32(dev, 0) == 7 && // FILE_DEVICE_DISK
                BitConverter.ToUInt32(dev, 4) == Number && BitConverter.ToUInt32(dev, 8) == 0 &&
                BitConverter.ToInt64(Control(h, 0x7405c, "Disk capacity", 8), 0) == Capacity,
                "Physical disk identity or size mismatch.");
    }

    void LockVolumes(List<SafeFileHandle> locks)
    {
        using (var query = new ManagementObjectSearcher(Storage, "SELECT * FROM MSFT_Partition WHERE DiskNumber=" + Number))
        using (var rows = query.Get()) {
            Require(rows.Count == Partitions, "USB partition layout changed.");
            foreach (ManagementObject p in rows)
                using (p) {
                    Require(Safe(p) && false.Equals(p["IsShadowCopy"]), "Protected partition detected.");
                    var paths = p["AccessPaths"] as string[];
                    string guid = paths?.SingleOrDefault(a => a.StartsWith(@"\\?\Volume{") && a.EndsWith(@"}\"));
                    Require(guid != null, "Cannot lock every partition on this USB. Select another drive.");
                    var h = Open(guid.TrimEnd('\\'), true);
                    locks.Add(h);
                    Require(DiskNumber(h) == Number, "Volume no longer belongs to the selected disk.");
                    Control(h, 0x90018, "Close all files and windows on this USB"); // FSCTL_LOCK_VOLUME
                }
        }
        foreach (var h in locks)
            Control(h, 0x90020, "Cannot dismount the locked volume");
    }

    internal void Flash(FileStream image, string digest, Action<string,int> progress)
    {
        Require(image.Length <= Capacity, "The USB is too small.");
        ExcludeSource(image);
        using (var exe = File.OpenRead(System.Reflection.Assembly.GetExecutingAssembly().Location)) ExcludeSource(exe);
        using (var disk = Open(@"\\.\PhysicalDrive" + Number, true, true)) {
            Revalidate(disk);
            var locks = new List<SafeFileHandle>();
            IntPtr buffer = Marshal.AllocHGlobal(Block + (int)PhysicalSectorSize - 1);
            IntPtr aligned = new IntPtr(AlignedAddress(buffer.ToInt64(), PhysicalSectorSize));
            try {
                LockVolumes(locks);
                Copy(image, Capacity, (bytes, n) => {
                    Marshal.Copy(bytes, 0, aligned, n);
                    Check(WriteFile(disk, aligned, n, out int written, IntPtr.Zero), "Write failed");
                    Require(written == n, "Incomplete USB write.");
                }, () => {
                    Check(FlushFileBuffers(disk), "Cannot flush USB writes");
                    Check(SetFilePointerEx(disk, 0, out long pos, 0) && pos == 0, "Cannot rewind USB");
                }, (bytes,n) => {
                    Check(ReadFile(disk, aligned, n, out int read, IntPtr.Zero), "USB readback failed");
                    Marshal.Copy(aligned, bytes, 0, read);
                    return read;
                }, digest, progress);
            } finally {
                foreach (var h in locks) h.Dispose();
                Marshal.FreeHGlobal(buffer);
            }
            Control(disk, 0x70140, "Bytes verified. Reconnect USB to refresh partitions");
        }
    }
}
