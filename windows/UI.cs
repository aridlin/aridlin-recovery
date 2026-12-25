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
    readonly Button scan, schedule, reset, admin, reload;
    readonly TextBox log;
    readonly Label state;
    bool busy;

    internal Recovery() : base("Aridlin Recovery  /  Windows", 812, 558)
    {
        LabelAt("ARIDLIN    /    WINDOWS", 26, 14, 415, 24, Strong, Green);
        LabelAt("RECOVERY", 22, 32, 438, 62, new Font("Arial Black", 32f), Paper);
        var mast = Assembly.GetExecutingAssembly().GetManifestResourceStream("press_mast.png");
        Place(new PictureBox { Image = Image.FromStream(mast) }, 498, 19, 288, 72);
        Place(new Panel { BackColor = Line }, 26, 108, 760, 1);
        LabelAt("01   DISK CHECK", 25, 122, 368, 28, Strong, Green);
        LabelAt("02   LOCAL ACCOUNT", 417, 122, 368, 28, Strong, Green);

        disks = Picker(26, "Volume");
        scan = ActionAt("disc", "RUN READ-ONLY CHKDSK", 26, 202, 368, true);
        schedule = ActionAt("clock", "CHECK ON RESTART...", 26, 252, 368);
        users = Picker(418, "Local account");
        reset = ActionAt("key", "RESET PASSWORD...", 418, 202, 368);
        admin = ActionAt("user", "MAKE ADMINISTRATOR...", 418, 252, 368);

        state = LabelAt("LOADING", 25, 307, 760, 29, Strong, Green);
        log = Place(new TextBox { ReadOnly = true, Multiline = true, WordWrap = true, Font = Mono,
                    ScrollBars = ScrollBars.Vertical, BackColor = PanelColor, ForeColor = Paper,
                    BorderStyle = BorderStyle.FixedSingle, AccessibleName = "Results" }, 26, 344, 760, 123);

        reload = ActionAt("refresh", "REFRESH", 26, 489, 169);
        var options = ActionAt("settings", "WINDOWS RECOVERY SETTINGS", 418, 489, 368);
        reload.Click += async (s,e) => await RefreshLists();
        options.Click += (s,e) => { try { Windows.Settings(); } catch (Exception ex) { Error(ex); } };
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
        FormClosing += (s,e) => { if (busy && e.CloseReason == CloseReason.UserClosing) e.Cancel = true; };
        Shown += async (s,e) => await RefreshLists();
        UpdateControls();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        Press.Screen(e.Graphics, Green, 422, 18, 75, 74, true);
        Press.Screen(e.Graphics, Line, 217, 496, 179, 29, true);
    }

    ComboBox Picker(int x, string name)
    {
        return Place(new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, FlatStyle = FlatStyle.Flat,
                      Font = Mono, BackColor = PanelColor, ForeColor = Paper, AccessibleName = name,
                      DropDownWidth = 390 }, x, 159, 368, 32);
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
