using System;
using System.Drawing;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class Account
{
    internal readonly string Name, Sid;
    internal Account(string name, string sid) { Name = name; Sid = sid; }
    public override string ToString() { return Name; }
}

internal sealed class Volume
{
    internal readonly string Drive, Format, Id;
    internal readonly bool CanSchedule;
    readonly string label;
    internal Volume(string drive, string format, string name, string id, bool schedule)
    { Drive = drive; Format = format; label = name; Id = id; CanSchedule = schedule; }
    public override string ToString() { return Drive + "  " + label + "  /  " + Format; }
}

internal class PressForm : Form
{
    protected static readonly Color Ink = ColorTranslator.FromHtml("#031c10"), Paper = ColorTranslator.FromHtml("#f4f1d9"),
        Green = ColorTranslator.FromHtml("#86ee76"), PanelColor = ColorTranslator.FromHtml("#0a311e"),
        Line = ColorTranslator.FromHtml("#216c41"), Muted = ColorTranslator.FromHtml("#abcbab");
    protected static readonly Font Mono = new Font("Consolas", 11f), Strong = new Font("Consolas", 11f, FontStyle.Bold);
    protected PressForm(string caption, int width, int height)
    {
        AutoScaleMode = AutoScaleMode.None;
        ClientSize = new Size(width, height);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        StartPosition = FormStartPosition.CenterScreen;
        MaximizeBox = false;
        Font = new Font("Segoe UI", 11f);
        Text = caption;
        ShowIcon = false;
        BackColor = Ink;
        ForeColor = Paper;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        Press.Frame(e.Graphics, ClientSize);
    }

    protected T Place<T>(T c, int x, int y, int w, int h) where T : Control
    {
        c.SetBounds(x, y, w, h);
        Controls.Add(c);
        return c;
    }

    protected Label LabelAt(string text, int x, int y, int w, int h, Font font, Color color)
    {
        return Place(new Label { Text = text, Font = font, ForeColor = color, UseMnemonic = false,
                    TextAlign = ContentAlignment.MiddleLeft }, x, y, w, h);
    }

    protected Button ActionAt(string icon, string title, int x, int y, int w, bool primary = false)
    {
        var b = new PressButton(icon) { Text = title, Font = Strong, FlatStyle = FlatStyle.Flat, Cursor = Cursors.Hand,
                             BackColor = primary ? Green : PanelColor, ForeColor = primary ? Ink : Paper };
        b.FlatAppearance.BorderColor = primary ? Green : Line;
        b.FlatAppearance.MouseOverBackColor = primary ? Paper : Line;
        return Place(b, x, y, w, 42);
    }
}

internal sealed class PasswordDialog : PressForm
{
    readonly TextBox first, second;
    readonly Account user;

    internal PasswordDialog(Account target) : base("Reset local password", 510, 338)
    {
        user = target;
        MinimizeBox = false;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent;
        LabelAt("RESET PASSWORD   /   " + target.Name, 23, 12, 465, 30, Strong, Green);
        LabelAt("Resetting a password may permanently block access to encrypted files, personal certificates and saved passwords. Back up recovery keys first.",
                23, 46, 462, 80, Font, Paper);
        LabelAt("New password", 23, 143, 166, 30, Mono, Muted);
        LabelAt("Confirm password", 23, 194, 166, 30, Mono, Muted);
        first = Field(144);
        second = Field(195);
        var cancel = ActionAt("close", "CANCEL", 23, 267, 171);
        cancel.DialogResult = DialogResult.Cancel;
        CancelButton = cancel;
        ActionAt("key", "RESET PASSWORD", 204, 267, 282).Click += Save;
    }

    TextBox Field(int y)
    {
        return Place(new TextBox { UseSystemPasswordChar = true, BorderStyle = BorderStyle.FixedSingle,
                      MaxLength = 256, BackColor = PanelColor, ForeColor = Paper, Font = Mono }, 192, y, 294, 28);
    }

    // Read the two masked controls into short-lived unmanaged buffers only.
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    static extern int GetWindowText(IntPtr control, IntPtr target, int capacity);

    void Save(object sender, EventArgs args)
    {
        const int cap = 257;
        IntPtr a = Marshal.AllocHGlobal(cap * 2), b = Marshal.AllocHGlobal(cap * 2);
        try {
            int length = GetWindowText(first.Handle, a, cap);
            bool match = length == GetWindowText(second.Handle, b, cap) && length > 0;
            for (int i = 0; i < length && match; ++i)
                match = Marshal.ReadInt16(a, i * 2) == Marshal.ReadInt16(b, i * 2);
            if (!match) throw new InvalidOperationException("Enter the same nonempty password twice.");
            Windows.Reset(user, a);
            DialogResult = DialogResult.OK;
        } catch (Exception ex) {
            MessageBox.Show(this, ex.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        } finally {
            for (int i = 0; i < cap * 2; i += 2) {
                Marshal.WriteInt16(a, i, 0);
                Marshal.WriteInt16(b, i, 0);
            }
            Marshal.FreeHGlobal(a);
            Marshal.FreeHGlobal(b);
            first.Clear();
            second.Clear();
        }
    }
}

internal sealed class Recovery : PressForm
{
    readonly ComboBox disks, users;
    readonly Button scan, schedule, reset, admin, reload, restart;
    readonly TextBox log;
    readonly Label state;
    readonly Button disableSsh;
    readonly Label server, startup;
    readonly Timer sshTimer = new Timer { Interval = 5000 };
    Task<SshServer.Status> sshRead;
    bool disablingSsh;
    bool busy;

    internal Recovery() : base("Aridlin Recovery  /  Windows", 812, 558)
    {
        LabelAt("ARIDLIN    /    WINDOWS", 26, 14, 415, 24, Strong, Green);
        LabelAt("RECOVERY", 22, 32, 438, 62, new Font("Arial Black", 32f), Paper);
        var mast = Assembly.GetExecutingAssembly().GetManifestResourceStream("press_mast.png");
        Place(new PictureBox { Image = Image.FromStream(mast) }, 498, 19, 288, 72);
        server = LabelAt("OPENSSH SERVER   /   CHECKING", 42, 105, 350, 24, Strong, Paper);
        startup = LabelAt("Windows service", 42, 130, 350, 22, Mono, Muted);
        server.BackColor = startup.BackColor = PanelColor;
        disableSsh = ActionAt("stop", "DISABLE SSH PERMANENTLY", 418, 99, 368, true);
        disableSsh.Height = 60;
        disableSsh.Enabled = false;
        disableSsh.Click += async (s,e) => await DisableSsh();
        sshTimer.Tick += async (s,e) => await RefreshSsh();
        Shown += async (s,e) => { sshTimer.Start(); await RefreshSsh(); };
        Disposed += (s,e) => sshTimer.Dispose();
        LabelAt("01   DISK CHECK", 25, 166, 368, 28, Strong, Green);
        LabelAt("02   LOCAL ACCOUNT", 417, 166, 368, 28, Strong, Green);

        disks = Picker(26, "Volume");
        scan = ActionAt("disc", "RUN READ-ONLY CHKDSK", 26, 234, 368, true);
        schedule = ActionAt("clock", "CHECK ON RESTART...", 26, 284, 368);
        users = Picker(418, "Local account");
        reset = ActionAt("key", "RESET PASSWORD...", 418, 234, 368);
        admin = ActionAt("user", "MAKE ADMINISTRATOR...", 418, 284, 368);

        state = LabelAt("LOADING", 25, 334, 760, 29, Strong, Green);
        log = Place(new TextBox { ReadOnly = true, Multiline = true, WordWrap = true, Font = Mono,
                    ScrollBars = ScrollBars.Vertical, BackColor = PanelColor, ForeColor = Paper,
                    BorderStyle = BorderStyle.FixedSingle, AccessibleName = "Results" }, 26, 368, 760, 103);

        reload = ActionAt("refresh", "REFRESH", 26, 489, 142);
        var options = ActionAt("settings", "WINDOWS RECOVERY SETTINGS", 178, 489, 306);
        restart = ActionAt("launch", "RESTART TO RECOVERY...", 494, 489, 292);
        reload.Click += async (s,e) => await Task.WhenAll(RefreshSsh(), RefreshLists());
        options.Click += (s,e) => { try { Windows.Settings(); } catch (Exception ex) { Error(ex); } };
        restart.Click += async (s,e) => await RestartRecovery();
        scan.Click += async (s,e) => await DiskCheck(false);
        schedule.Click += async (s,e) => await DiskCheck(true);
        reset.Click += (s,e) => {
            var target = (Account)users.SelectedItem;
            using (var dialog = new PasswordDialog(target))
                if (dialog.ShowDialog(this) == DialogResult.OK)
                    Report("PASSWORD RESET", "Windows accepted the new local password for " + target.Name + ".");
        };
        admin.Click += async (s,e) => {
            var target = (Account)users.SelectedItem;
            if (!Confirm("Give " + target.Name + " full administrator access to this PC? This allows system-wide changes.")) return;
            SetBusy(true);
            try {
                await Task.Run(() => Windows.MakeAdmin(target));
                Report("ACCOUNT UPDATED", target.Name + " is now a local administrator. Sign out and back in to apply the change.");
            } catch (Exception ex) { Error(ex); }
            finally { SetBusy(false); }
        };
        disks.SelectedIndexChanged += (s,e) => UpdateControls();
        users.SelectedIndexChanged += (s,e) => UpdateControls();
        FormClosing += (s,e) => { if ((busy || disablingSsh) && e.CloseReason == CloseReason.UserClosing) e.Cancel = true; };
        Shown += async (s,e) => await RefreshLists();
        UpdateControls();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        Press.Screen(e.Graphics, Green, 422, 18, 75, 74, true);
        using (var fill = new SolidBrush(PanelColor))
        using (var edge = new Pen(Line))
        using (var accent = new Pen(server == null ? Paper : server.ForeColor, 3)) {
            e.Graphics.FillRectangle(fill, 26, 100, 380, 58);
            e.Graphics.DrawRectangle(edge, 26, 100, 380, 58);
            e.Graphics.DrawLine(accent, 27, 109, 27, 149);
            Press.Screen(e.Graphics, Line, 392, 103, 12, 52, true);
        }
    }

    ComboBox Picker(int x, string name)
    {
        return Place(new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, FlatStyle = FlatStyle.Flat,
                      Font = Mono, BackColor = PanelColor, ForeColor = Paper, AccessibleName = name,
                      DropDownWidth = 390 }, x, 196, 368, 32);
    }

    void ShowSsh(SshServer.Status status)
    {
        server.Text = "OPENSSH SERVER  /  " + status.State.ToUpperInvariant();
        server.ForeColor = status.Running ? Green : Paper;
        startup.Text = status.Installed ? "Startup  /  " +
            (status.StartMode == "Auto" ? "Automatic" : status.StartMode) : "No Windows SSH service to disable";
        startup.AccessibleDescription = null;
        disableSsh.Enabled = status.CanDisable;
        Invalidate();
    }

    async Task RefreshSsh()
    {
        if (IsDisposed || sshRead != null || disablingSsh) return;
        var read = sshRead = Task.Run(SshServer.Read);
        try {
            var status = await read;
            if (!IsDisposed && sshRead == read) ShowSsh(status);
        } catch (Exception ex) {
            if (IsDisposed || sshRead != read) return;
            server.Text = "OPENSSH SERVER  /  UNKNOWN";
            server.ForeColor = Paper;
            startup.Text = "Check Windows Services or retry";
            startup.AccessibleDescription = ex.Message;
            disableSsh.Enabled = false;
            Invalidate();
        } finally { if (sshRead == read) sshRead = null; }
    }

    async Task DisableSsh()
    {
        if (disablingSsh || !Confirm("Stop Windows OpenSSH Server on this PC and disable it across restarts? " +
            "This affects all users and may interrupt remote access. An administrator can re-enable it later.")) return;
        disablingSsh = true;
        UpdateControls();
        sshRead = null;  // Ignore any delayed poll from before the disable request.
        disableSsh.Enabled = false;
        server.Text = "OPENSSH SERVER  /  DISABLING";
        startup.Text = "Checking service and startup mode…";
        try {
            var status = await Task.Run(SshServer.Disable);
            if (!IsDisposed) ShowSsh(status);
        } catch (Exception ex) {
            if (IsDisposed) return;
            MessageBox.Show(this, ex.Message, "Could not verify SSH shutdown", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        } finally {
            disablingSsh = false;
            if (!IsDisposed) UpdateControls();
            await RefreshSsh();
        }
    }

    async Task RestartRecovery()
    {
        if (busy || disablingSsh || !Confirm("Restart this PC now into Windows Recovery (Advanced startup)?\r\n\r\n" +
            "Save your work first. If the drive is encrypted, have your BitLocker recovery key ready.")) return;
        SetBusy(true);
        Enabled = false;
        try {
            await Task.Run(Windows.RestartRecovery);
            if (!IsDisposed) Report("RESTART REQUESTED", "Choose Troubleshoot in Windows Advanced startup.");
        } catch (Exception ex) {
            if (!IsDisposed) Error(ex);
        } finally {
            if (!IsDisposed) { Enabled = true; SetBusy(false); }
        }
    }

    bool Confirm(string message)
    {
        return MessageBox.Show(this, message, Text, MessageBoxButtons.YesNo,
                               MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2) == DialogResult.Yes;
    }
    void Report(string headline, string detail) { state.Text = headline; log.Text = detail; }
    void Error(Exception ex) { Report("ACTION FAILED", ex.Message); }
    void SetBusy(bool value) { busy = value; UseWaitCursor = value; UpdateControls(); }
    void UpdateControls()
    {
        reload.Enabled = !busy;
        restart.Enabled = !busy && !disablingSsh;
        disks.Enabled = !busy && disks.Items.Count > 0;
        users.Enabled = !busy && users.Items.Count > 0;
        scan.Enabled = !busy && disks.SelectedItem is Volume;
        schedule.Enabled = scan.Enabled && ((Volume)disks.SelectedItem).CanSchedule;
        admin.Enabled = reset.Enabled = !busy && users.SelectedItem is Account;
    }

    async Task RefreshLists()
    {
        SetBusy(true);
        Report("LOADING", "Checking local volumes and accounts...");
        users.Items.Clear();
        disks.Items.Clear();
        string notes = "";
        try {
            try {
                foreach (var item in await Task.Run(Windows.Volumes)) disks.Items.Add(item);
                if (disks.Items.Count != 0) disks.SelectedIndex = 0;
                else notes += "No mounted NTFS, FAT or exFAT volumes found.\r\n";
            } catch (Exception ex) { notes += "Volumes unavailable. " + ex.Message + "\r\n"; }
            try {
                foreach (var item in await Task.Run(Windows.Accounts)) users.Items.Add(item);
                if (users.Items.Count == 0) notes += "No eligible local users found.\r\n";
            } catch (Exception ex) { notes += "Accounts unavailable. " + ex.Message + "\r\n"; }
            Report("READY", notes + "CHKDSK reports file system errors without repairing them.\r\n" +
                    "Restart checks are available on fixed NTFS volumes.");
        } finally { SetBusy(false); }
    }

    async Task DiskCheck(bool atBoot)
    {
        var volume = (Volume)disks.SelectedItem;
        if (atBoot && !Confirm("Check " + volume.Drive + " at the next Windows startup? Windows runs CHKDSK if this drive is marked dirty. A repair can modify files. Back up important data first.")) return;
        SetBusy(true);
        Report(atBoot ? "SCHEDULING" : "CHECKING " + volume.Drive,
               atBoot ? "Waiting for Windows..." : "Keep the drive connected. Results appear when CHKDSK finishes.");
        try {
            string result = await Task.Run(() => Windows.CheckDisk(volume, atBoot));
            Report(atBoot ? "STARTUP CHECK RESULT" : "CHKDSK RESULT", result);
        } catch (Exception ex) { Error(ex); }
        finally { SetBusy(false); }
    }
}
