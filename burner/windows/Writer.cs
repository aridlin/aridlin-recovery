using System;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Security.Principal;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class Writer : Form
{
    static readonly Color Ink = C("#031c10"), Paper = C("#f4f1d9"), Mint = C("#abcbab"),
        Dark = C("#092c1a"), Green = C("#86ee76"), Line = C("#216c41");
    static readonly Font Mono = new Font("Consolas", 11f, FontStyle.Bold);
    static Color C(string value) => ColorTranslator.FromHtml(value);
    readonly Label image, check, status, question;
    readonly Button browse, rescan, burn;
    readonly ComboBox devices;
    readonly TextBox phrase;
    FileStream source;
    string digest;
    bool busy;
    int percent;
    readonly bool preview;
    readonly Image mast;

    Writer(bool sample)
    {
        preview = sample;
        BackColor = Ink;
        ForeColor = Paper;
        Font = Mono;
        Text = "Aridlin USB Writer";
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.FixedSingle;
        StartPosition = FormStartPosition.CenterScreen;
        MaximizeBox = false;
        DoubleBuffered = true;
        ClientSize = new Size(850, 575);
        mast = Image.FromStream(Assembly.GetExecutingAssembly().GetManifestResourceStream("press_mast.png"));
        Caption(sample ? "ARIDLIN   /   WINDOWS PREVIEW" : "ARIDLIN   /   WINDOWS", 20, Green);
        Caption("USB WRITER", 39, Paper, 56, new Font("Arial Black", 25f, FontStyle.Bold), 352);
        Caption("01    RECOVERY IMAGE", 110, Green);
        image = Caption("Choose the complete Aridlin ISO.", 141, Paper, 34, Mono, 630);
        image.BackColor = Dark;
        browse = ButtonAt("disc","OPEN ISO", 675, 139, 144);
        check = Caption("", 180, Mint);
        Caption("02    USB DESTINATION", 219, Green);
        devices = Place(new ComboBox { BackColor=Dark, ForeColor=Paper, DropDownStyle=ComboBoxStyle.DropDownList },30,255,630,32);
        rescan = ButtonAt("refresh","RESCAN", 675, 248, 144);
        question = Caption("Select a USB drive. All existing data on it will be erased.", 305, Paper);
        phrase = Place(new TextBox { BackColor=Dark, ForeColor=Paper, ShortcutsEnabled=false,
                       BorderStyle=BorderStyle.FixedSingle, MaxLength=40 },30,348,396,32);
        burn = ButtonAt("usb","WRITE  +  VERIFY",442,341,377);
        burn.BackColor = Green;
        burn.ForeColor = Ink;
        burn.FlatAppearance.MouseOverBackColor = Paper;
        status = Caption("", 399, Paper, 60);
        Caption("MBR    /    EFI    /    ARIDTOOLS    /    ARIDLOG", 520, Mint);
        devices.SelectedIndexChanged += (_,__) => Selection();
        phrase.TextChanged += (_,__) => Ready();
        browse.Click += async (_,__) => await Choose();
        rescan.Click += async (_,__) => await Scan();
        burn.Click += async (_,__) => await Write();
        FormClosing += (_, e) => { if (busy) e.Cancel = true; };
        FormClosed += (_,__) => { source?.Dispose(); mast.Dispose(); };
        if (sample) {
            devices.Items.Add(new Usb { Number=3, Model="Workshop USB", Capacity=16000000000, Serial="DEMO" });
            devices.SelectedIndex = 0;
            image.Text = "  Aridlin-Recovery-x86_64.iso";
            check.Text = "SHA-256 MATCH    /    4 PARTITIONS";
            status.Text = "VERIFYING   /   73%";
            percent = 73;
            phrase.Text = "ERASE USB 3";
        } else Shown += async (_,__) => await Scan();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g=e.Graphics;
        Press.Frame(g,ClientSize);
        g.DrawImageUnscaled(mast,531,16);
        using (var green = new SolidBrush(Green))
        using (var muted = new SolidBrush(Line)) {
            for (int x=0; x<850; x+=4)
                for (int y=0; y<575; y+=4) {
                    int dx=x+(y%8==0 ? 2 : 0);
                    if (x>14 && x<836 && y>=472 && y<=490)
                        g.FillRectangle((x<percent*8.5) ? green : muted,dx,y,2,2);
                    if (x>352 && x<530 && y>=16 && y<=84) {
                        int d=(x-352)/52;
                        g.FillRectangle(green,dx,y,d,d);
                    }
                }
            g.FillRectangle(muted,30,96,789,1);
            g.FillRectangle(green,30,95,170,3);
            for (int i=0;i<5;i++)
                g.FillPolygon(green,new [] {new Point(744+i*14,547),new Point(753+i*14,523),
                          new Point(760+i*14,523),new Point(751+i*14,547)});
        }
    }

    T Place<T>(T c,int x,int y,int w,int h) where T:Control
    {
        c.SetBounds(x,y,w,h);
        Controls.Add(c);
        return c;
    }

    Label Caption(string text,int y,Color color,int h=26,Font font=null,int w=788) =>
        Place(new Label { Text=text, ForeColor=color, Font=font??Mono, TextAlign=ContentAlignment.MiddleLeft,
              UseMnemonic=false, AutoEllipsis=true, BackColor=Color.Transparent },30,y,w,h);

    Button ButtonAt(string icon,string label,int x,int y,int w)
    {
        var b=Place(new PressButton(icon) { Text=label, BackColor=Dark, FlatStyle=FlatStyle.Flat, Cursor=Cursors.Hand },x,y,w,39);
        b.FlatAppearance.BorderColor=Line;
        b.FlatAppearance.MouseOverBackColor=Line;
        return b;
    }

    Usb Selected => devices.SelectedItem as Usb;

    void Selection()
    {
        phrase.Clear();
        question.Text = Selected == null ? "Select a USB drive. All existing data on it will be erased." :
            "All data on this drive will be lost. Type  " + Selected.Challenge + "  to confirm.";
        Ready();
    }

    void Ready()
    {
        burn.Enabled = !preview && !busy && Selected != null && digest != null &&
            source.Length <= Selected.Capacity && phrase.Text == Selected.Challenge;
    }

    void Busy(bool on)
    {
        busy = on;
        devices.Enabled = browse.Enabled = rescan.Enabled = phrase.Enabled = !on;
        Ready();
    }

    void ShowProgress(string title, int value)
    {
        percent = value;
        status.Text = title + "   /   " + value + "%";
        Invalidate(new Rectangle(0,470,850,24));
    }

    IProgress<Tuple<string,int>> Progress() =>
        new Progress<Tuple<string,int>>(p=>ShowProgress(p.Item1,p.Item2));

    async Task Scan()
    {
        Busy(true);
        devices.Items.Clear();
        Selection();
        status.Text="Looking for eligible USB drives...";
        percent=0;
        Invalidate();
        try {
            var list=await Task.Run(Usb.List);
            devices.Items.AddRange(list.ToArray());
            status.Text = list.Count == 0 ? "No eligible USB drive found. Connect a writable USB stick and rescan." :
                "Check the disk number, model, size and serial before writing.";
        } catch (Exception ex) { status.Text=ex.Message; }
        finally { Busy(false); }
    }

    async Task Choose()
    {
        using (var dialog = new OpenFileDialog { Filter="Aridlin ISO|*.iso", RestoreDirectory=true }) {
            if (dialog.ShowDialog(this)!=DialogResult.OK) return;
            Busy(true);
            phrase.Clear();
            digest=null;
            source?.Dispose();
            source=null;
            image.Text="  "+Path.GetFileName(dialog.FileName);
            check.Text="";
            try {
                string path=dialog.FileName, expected=Hybrid.Sidecar(path);
                source=File.Open(path,FileMode.Open,FileAccess.Read,FileShare.Read);
                var progress=Progress();
                int last=-1;
                digest=await Task.Run(()=>Hybrid.Validate(source,expected,p=>{
                    if (last!=p) progress.Report(Tuple.Create("CHECKING ISO",last=p));
                }));
                check.Text=(expected==null ? "NO .sha256 FILE   /   " : "SHA-256 MATCH   /   ") +
                    $"{source.Length/1048576.0:0.0} MiB   /   4 PARTITIONS";
                status.Text="SHA-256   "+digest;
            } catch (Exception ex) {
                source?.Dispose();
                source=null;
                status.Text=ex.Message;
            } finally { Busy(false); }
        }
    }

    async Task Write()
    {
        if (!burn.Enabled || preview || busy) return;
        Usb target=Selected;
        Busy(true);
        phrase.Clear();
        var progress=Progress();
        int last=-1;
        try {
            ShowProgress("LOCKING USB",0);
            await Task.Run(()=>target.Flash(source,digest,(stage,p)=>{
                if (p!=last) progress.Report(Tuple.Create(stage,last=p));
            }));
            status.Text="USB VERIFIED   /   Use Safely Remove Hardware before unplugging.";
        } catch (Exception ex) { status.Text="STOPPED   /   "+ex.Message; }
        finally {
            devices.Items.Clear();
            Selection();
            Busy(false);
        }
    }

    [STAThread]
    static void Main(string[] args)
    {
        bool preview=args.Length==1 && args[0]=="--preview";
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        try {
            if (!preview) {
                if (Environment.OSVersion.Platform!=PlatformID.Win32NT || !Environment.UserInteractive)
                    throw new InvalidOperationException("Run the writer on a Windows desktop.");
                using (var id=WindowsIdentity.GetCurrent())
                    if (id.IsSystem || !new WindowsPrincipal(id).IsInRole(WindowsBuiltInRole.Administrator))
                        throw new InvalidOperationException("Approve the Windows administrator prompt.");
                Directory.SetCurrentDirectory(Environment.SystemDirectory);
            }
            using (var form=new Writer(preview)) {
                if (preview && Environment.OSVersion.Platform == PlatformID.Unix) form.Shown += (_,__) => {
                    using (var shot=new Bitmap(form.ClientSize.Width,form.ClientSize.Height)) {
                        form.DrawToBitmap(shot,form.ClientRectangle);
                        shot.Save("burner-windows.png");
                    }
                    form.BeginInvoke((Action)form.Close);
                };
                Application.Run(form);
            }
        } catch (Exception ex) { MessageBox.Show(ex.Message, "Aridlin USB Writer"); }
    }
}
