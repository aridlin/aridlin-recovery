using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

// Raw copy only. The two FAT32 volumes are appended after the ISO filesystem.
internal static class Hybrid
{
    internal const int Block = 1024 * 1024;
    // Unbuffered I/O must use whole logical sectors. Align buffer addresses
    // to the physical sector, also on 512-byte emulated USB devices.
    internal static bool SectorSupported(uint size) =>
        size >= 512 && size <= Block && (size & (size - 1)) == 0;

    internal static long AlignedAddress(long address, uint sector)
    {
        Require(SectorSupported(sector), "Unsupported USB physical sector size.");
        long mask = sector - 1;
        return (address + mask) & ~mask;
    }

    internal static void Require(bool ok, string error)
    {
        if (!ok) throw new InvalidDataException(error);
    }

    static byte[] Sector(Stream s, long sector)
    {
        var bytes = new byte[512];
        s.Position = sector * 512;
        Require(s.Read(bytes, 0, bytes.Length) == bytes.Length, "Incomplete image header.");
        return bytes;
    }

    internal static void Inspect(Stream s)
    {
        const string invalid = "Expected an Aridlin hybrid ISO with ARIDTOOLS and ARIDLOG.";
        var mbr = Sector(s, 0);
        Require(mbr[510] == 85 && mbr[511] == 170 && mbr[446] == 128, invalid);
        byte[] types = { 0x83, 0xef, 0x0c, 0x0c };
        long end = 0;
        // The EFI partition precedes the Linux partition in physical order.
        foreach (int i in new [] { 1, 0, 2, 3 }) {
            int at = 446 + i * 16;
            long start = BitConverter.ToUInt32(mbr, at + 8);
            long count = BitConverter.ToUInt32(mbr, at + 12);
            end = CheckedEnd(start, count, end, s.Length, mbr[at + 4] == types[i]);
            if (i < 2) continue;
            var fat = Sector(s, start);
            string label = i == 2 ? "ARIDTOOLS" : "ARIDLOG";
            Require(Encoding.ASCII.GetString(fat, 71, 11).TrimEnd() == label &&
                Encoding.ASCII.GetString(fat, 82, 8) == "FAT32   " &&
                BitConverter.ToUInt16(fat, 11) == 512 && BitConverter.ToUInt32(fat, 32) == count &&
                fat[510] == 85 && fat[511] == 170, invalid);
        }
        var pvd = Sector(s, 64);
        Require(end * 512 == s.Length && pvd[0] == 1 && pvd[6] == 1 &&
            Encoding.ASCII.GetString(pvd, 1, 5) == "CD001" &&
            Encoding.ASCII.GetString(pvd, 40, 32).TrimEnd() == "ARIDREC", invalid);
        s.Position = 0;
    }

    static long CheckedEnd(long start, long count, long previous, long size, bool type)
    {
        Require(type && start > 0 && start >= previous && count > 0 && (start + count) * 512 <= size,
            "Unexpected or overlapping partitions in the image.");
        return start + count;
    }

    internal static string Sidecar(string path)
    {
        string filename = path + ".sha256";
        try {
            var info = new FileInfo(filename);
            Require(info.Length <= 4096, "Unexpected checksum file size.");
            var match = Regex.Match(File.ReadAllText(filename).TrimEnd(), @"\A([0-9a-fA-F]{64})(?:[ \t]+\*?(.+))?\z");
            Require(match.Success && (!match.Groups[2].Success ||
                String.Equals(match.Groups[2].Value, Path.GetFileName(path), StringComparison.OrdinalIgnoreCase)),
                "Invalid SHA-256 file or different image name.");
            return match.Groups[1].Value.ToLowerInvariant();
        } catch (FileNotFoundException) { return null; }
    }

    internal static string Hash(long length, Func<byte[],int,int> read, Action<int> progress)
    {
        var data = new byte[Block];
        using (var hash = SHA256.Create()) {
            for (long pos = 0; pos < length;) {
                int n = (int)Math.Min(Block, length - pos);
                Require(read(data, n) == n, "Incomplete read. Check the image or USB connection.");
                hash.TransformBlock(data, 0, n, data, 0);
                pos += n;
                progress((int)(pos * 100 / length));
            }
            hash.TransformFinalBlock(data, 0, 0);
            return BitConverter.ToString(hash.Hash).Replace("-", "").ToLowerInvariant();
        }
    }

    internal static string Validate(Stream source, string expected, Action<int> progress)
    {
        Inspect(source);
        string digest = Hash(source.Length, (b,n) => source.Read(b,0,n), progress);
        Require(expected == null || digest == expected, "ISO checksum mismatch. No data was written.");
        source.Position = 0;
        return digest;
    }

    internal static void Copy(Stream source, long capacity, Action<byte[],int> write, Action rewind,
                              Func<byte[],int,int> read, string expected, Action<string,int> progress)
    {
        long size = source.Length;
        Require(size <= capacity && size > 0 && size % 512 == 0, "Invalid image size or insufficient USB capacity.");
        var data = new byte[Block];
        source.Position = 0;
        while (source.Position < size) {
            var n = (int)Math.Min(Block, size - source.Position);
            Require(source.Read(data, 0, n) == n, "Source read failed. The USB is incomplete.");
            write(data, n);
            progress("WRITING", (int)(source.Position * 100 / size));
        }
        rewind();
        string result = Hash(size, read, p => progress("VERIFYING", p));
        Require(result == expected, "USB verification failed. Do not boot from this drive.");
    }
}
