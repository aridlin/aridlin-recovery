// Local, interactive Windows clients only. Windows enforces elevation and account policy.
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Management;
using System.Runtime.InteropServices;
using System.Security.Principal;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: DefaultDllImportSearchPaths(DllImportSearchPath.System32)]

internal static class Windows
{
    [STAThread]
    static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        try {
            if (Environment.OSVersion.Platform != PlatformID.Win32NT || !Environment.UserInteractive)
                throw new InvalidOperationException("Run this companion from a signed-in Windows desktop.");
            using (var identity = WindowsIdentity.GetCurrent())
                if (identity.IsSystem || !new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator))
                    throw new InvalidOperationException("Approve the Windows administrator prompt to use these tools.");
            Directory.SetCurrentDirectory(Environment.SystemDirectory);
            Application.Run(new Recovery());
        } catch (Exception ex) {
            MessageBox.Show(ex.Message, "Aridlin Recovery", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    [DllImport("netapi32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    static extern int NetUserGetInfo(string server, string user, int level, out IntPtr buffer);
    [DllImport("netapi32.dll", ExactSpelling = true)]
    static extern int NetApiBufferFree(IntPtr buffer);
    [DllImport("netapi32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    static extern int NetUserSetInfo(string server, string user, int level, ref IntPtr password, IntPtr paramError);
    [DllImport("netapi32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    static extern int NetLocalGroupAddMembers(string server, string group, int level, ref IntPtr sid, int count);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool GetVolumeNameForVolumeMountPoint(string mount, StringBuilder name, int capacity);

    static void Check(int code)
    {
        if (code == 0) return;
        if (code == 1378) throw new InvalidOperationException("This account is already a local administrator.");
        if (code == 2245) throw new InvalidOperationException("Choose a password that meets the Windows password policy.");
        throw new Win32Exception(code, new Win32Exception(code).Message + "  (Windows " + code + ")");
    }

    static bool IsConnected(string name)
    {
        // USER_INFO_24 starts with BOOL usri24_internet_identity.
        IntPtr info;
        Check(NetUserGetInfo(null, name, 24, out info));
        try { return Marshal.ReadInt32(info) != 0; }
        finally { NetApiBufferFree(info); }
    }

    internal static List<Account> Accounts()
    {
        using (var query = new ManagementObjectSearcher("SELECT ProductType FROM Win32_OperatingSystem WHERE ProductType = 1"))
        using (var os = query.Get())
            if (os.Count != 1) throw new InvalidOperationException("Account tools require a Windows client PC.");

        var results = new List<Account>();
        const string queryText = "SELECT SID,Name FROM Win32_UserAccount WHERE LocalAccount = TRUE " +
                                 "AND Disabled = FALSE AND AccountType = 512 AND SIDType = 1";
        using (var query = new ManagementObjectSearcher(queryText))
        using (var users = query.Get())
            foreach (ManagementObject item in users)
                using (item) {
                    var sid = (string)item["SID"];
                    var name = (string)item["Name"];
                    if (Regex.IsMatch(sid, @"^S-1-5-21-\d+-\d+-\d+-[1-9]\d{3,}$") &&
                        !name.EndsWith("$", StringComparison.Ordinal) && !IsConnected(name))
                        results.Add(new Account(name, sid));
                }
        return results;
    }

    static void Revalidate(Account selected)
    {
        if (!Accounts().Any(a => a.Sid == selected.Sid && a.Name == selected.Name))
            throw new InvalidOperationException("The selected account changed. Refresh the list and try again.");
    }

    internal static void MakeAdmin(Account account)
    {
        Revalidate(account);
        var group = new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid, null)
                    .Translate(typeof(NTAccount)).Value.Split('\\').Last();
        var sid = new SecurityIdentifier(account.Sid);
        var bytes = new byte[sid.BinaryLength];
        sid.GetBinaryForm(bytes, 0);
        var handle = GCHandle.Alloc(bytes, GCHandleType.Pinned);
        try {
            IntPtr member = handle.AddrOfPinnedObject();
            Check(NetLocalGroupAddMembers(null, group, 0, ref member, 1));
        } finally { handle.Free(); }
    }

    internal static void Reset(Account account, IntPtr password)
    {
        Revalidate(account);
        // USER_INFO_1003 holds a single pointer to the new password.
        Check(NetUserSetInfo(null, account.Name, 1003, ref password, IntPtr.Zero));
    }

    internal static void Settings()
    {
        Process.Start(new ProcessStartInfo("ms-settings:recovery") { UseShellExecute = true });
    }

    internal static void RestartRecovery()
    {
        // A nonzero timeout would implicitly force applications to close.
        using (var process = Process.Start(new ProcessStartInfo {
            FileName = Path.Combine(Environment.SystemDirectory, "shutdown.exe"),
            Arguments = "/r /o /t 0",
            UseShellExecute = false, CreateNoWindow = true
        })) {
            process.WaitForExit();
            if (process.ExitCode != 0) throw new Win32Exception(process.ExitCode);
        }
    }

    internal static List<Volume> Volumes()
    {
        var results = new List<Volume>();
        foreach (var d in DriveInfo.GetDrives()) {
            try {
                if ((d.DriveType != DriveType.Fixed && d.DriveType != DriveType.Removable) || !d.IsReady)
                    continue;
                var fs = d.DriveFormat.ToUpperInvariant();
                if (fs != "NTFS" && fs != "FAT32" && fs != "FAT" && fs != "EXFAT") continue;
                var id = new StringBuilder(128);
                if (GetVolumeNameForVolumeMountPoint(d.Name, id, id.Capacity))
                    results.Add(new Volume(d.Name.Substring(0, 2), fs, d.VolumeLabel, id.ToString(),
                                           d.DriveType == DriveType.Fixed && fs == "NTFS"));
            } catch (IOException) { }
              catch (UnauthorizedAccessException) { }
        }
        return results;
    }

    internal static async Task<string> CheckDisk(Volume selected, bool schedule)
    {
        if (!Regex.IsMatch(selected.Drive, "^[A-Z]:$") ||
            !Volumes().Any(v => v.Id == selected.Id && v.Drive == selected.Drive &&
                                v.Format == selected.Format && (!schedule || v.CanSchedule)))
            throw new InvalidOperationException("Drive changed or disconnected. Refresh the list first.");

        var oem = Encoding.GetEncoding(CultureInfo.CurrentCulture.TextInfo.OEMCodePage);
        var info = new ProcessStartInfo {
            FileName = Path.Combine(Environment.SystemDirectory, schedule ? "chkntfs.exe" : "chkdsk.exe"),
            Arguments = (schedule ? "/c " : "") + selected.Drive,
            UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true,
            StandardOutputEncoding = oem, StandardErrorEncoding = oem
        };
        using (var process = Process.Start(info)) {
            process.StandardInput.Close();
            var output = process.StandardOutput.ReadToEndAsync();
            var error = process.StandardError.ReadToEndAsync();
            await Task.Run(() => process.WaitForExit());
            var detail = ((await output) + "\r\n" + (await error)).Trim();
            var summary = schedule && process.ExitCode == 0
                ? selected.Drive + " queued. Windows runs CHKDSK if the volume is marked dirty at restart."
                : Path.GetFileName(info.FileName) + " " + selected.Drive + "  /  Exit code " + process.ExitCode;
            return summary + "\r\n\r\n" + Regex.Replace(detail, @"\r(?!\n)", "\r\n");
        }
    }
}
