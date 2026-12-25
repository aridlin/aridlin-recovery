using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using System.Windows.Forms;

internal static class Print {
    public static readonly Color Ink=ColorTranslator.FromHtml("#031c10"), Paper=ColorTranslator.FromHtml("#f4f1d9"),
        Green=ColorTranslator.FromHtml("#86ee76"), Panel=ColorTranslator.FromHtml("#0a311e"),
        Line=ColorTranslator.FromHtml("#216c41"), Muted=ColorTranslator.FromHtml("#abcbab");
    public static readonly Font Mono=new Font("Consolas",10f), Strong=new Font("Consolas",11f,FontStyle.Bold),
        Heavy=new Font("Arial Black",15f), Title=new Font("Arial Black",28f);
    public static void Text(Graphics g,string value,Font font,Color color,int x,int y,int w,int h) {
        TextRenderer.DrawText(g,value,font,new Rectangle(x,y,w,h),color,TextFormatFlags.NoPadding |
            TextFormatFlags.NoPrefix | TextFormatFlags.SingleLine | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis);
    }
    public static void Icon(Graphics g,string name,Color color) {
        using(var p=new Pen(color,2.4f){LineJoin=LineJoin.Round,StartCap=LineCap.Round,EndCap=LineCap.Round}) {
            switch(name) {
                case "7-Zip":
                    g.DrawRectangle(p,4,4,30,8); g.DrawLines(p,new[]{new Point(7,13),new Point(7,34),new Point(31,34),new Point(31,13)});
                    g.DrawLine(p,15,19,23,19); g.DrawLine(p,19,19,19,24); break;
                case "Firefox":
                    g.DrawEllipse(p,3,3,32,32); g.DrawEllipse(p,12,3,14,32);
                    g.DrawLine(p,4,14,34,14); g.DrawLine(p,4,24,34,24); break;
                case "VLC":
                    g.DrawRectangle(p,2,6,34,26);
                    g.DrawPolygon(p,new[]{new Point(15,13),new Point(25,19),new Point(15,25)}); break;
                case "Notepad++":
                    g.DrawLines(p,new[]{new Point(29,6),new Point(29,3),new Point(4,3),new Point(4,34),new Point(29,34),new Point(29,27)});
                    g.DrawLine(p,10,10,20,10);g.DrawLine(p,10,16,15,16);
                    g.DrawPolygon(p,new[]{new Point(33,9),new Point(37,13),new Point(23,27),new Point(17,29),new Point(19,23)}); break;
                case "SumatraPDF":
                    g.DrawPolygon(p,new[]{new Point(6,2),new Point(23,2),new Point(32,11),new Point(32,35),new Point(6,35)});
                    g.DrawLines(p,new[]{new Point(22,3),new Point(22,12),new Point(31,12)});
                    g.DrawLine(p,12,20,26,20);g.DrawLine(p,12,26,22,26); break;
                case "Everything":
                    g.DrawEllipse(p,3,3,24,24); g.DrawLine(p,24,24,35,35);
                    g.DrawArc(p,9,9,12,12,183,85); break;
            }
        }
    }
}

internal sealed class Choice : CheckBox {
    public readonly Package App;
    bool hover;
    public Choice(Package app) {
        App=app; Cursor=Cursors.Hand; AutoSize=false; DoubleBuffered=true;
        AccessibleName=app.Name+" "+app.Version; AccessibleRole=AccessibleRole.CheckButton;
        BackColor=Print.Ink; Size=new Size(398,86);
    }
    protected override void OnMouseEnter(EventArgs e) { base.OnMouseEnter(e); hover=true; Invalidate(); }
    protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e); hover=false; Invalidate(); }
    protected override void OnPaint(PaintEventArgs e) {
        var g=e.Graphics;
        g.Clear(BackColor);
        g.SmoothingMode=SmoothingMode.AntiAlias;
        Color bg=Checked ? Print.Green : (hover && Enabled ? Print.Line:Print.Panel);
        Color ink=Checked ? Print.Ink : Print.Paper;
        Color edge=Checked ? Print.Ink : Print.Green;
        Color hint=Checked ? Print.Panel : Print.Muted;
        var shape=new[]{new Point(1,1),new Point(377,1),new Point(396,20),
            new Point(396,84),new Point(18,84),new Point(1,67)};
        using(var fill=new SolidBrush(bg)) g.FillPolygon(fill,shape);
        using(var pen=new Pen(Focused ? Print.Paper : (Checked ? Print.Green : Print.Line),Focused ? 2 : 1)) g.DrawPolygon(pen,shape);
        Press.Screen(g,Color.FromArgb(120,edge),304,58,77,23,true);
        g.TranslateTransform(19,24); Print.Icon(g,App.Name,edge); g.ResetTransform();
        Print.Text(g,App.Name,Print.Heavy,ink,76,11,190,34);
        Print.Text(g,App.Detail+"  /  "+App.Version,Print.Mono,hint,77,46,242,22);
        Print.Text(g,(App.Size/1048576d).ToString("0.#")+" MiB",Print.Mono,hint,265,19,78,22);
        using(var p=new Pen(edge,2){LineJoin=LineJoin.Round}) {
            g.DrawRectangle(p,352,32,20,20);
            if(Checked) { p.Width=2.8f; g.DrawLines(p,new[]{new Point(356,42),new Point(360,46),new Point(368,37)}); }
        }
    }
}

internal sealed class QuietSwitch : CheckBox {
    internal QuietSwitch() {
        Text=AccessibleName="Quiet install";
        Cursor=Cursors.Hand; AutoSize=false; DoubleBuffered=true;
        BackColor=Print.Ink; Font=Print.Strong;
    }
    protected override void OnPaint(PaintEventArgs e) {
        var g=e.Graphics;
        g.Clear(BackColor);
        g.TranslateTransform(Padding.Left,Height/2-22);
        var color=Enabled ? (Focused?Print.Paper:Print.Green) : Print.Muted;
        using(var p=new Pen(color,2)) {
            g.DrawRectangle(p,1,13,18,18);
            if(Checked) g.DrawLines(p,new[]{new Point(5,22),new Point(9,26),new Point(16,18)});
        }
        Print.Text(g,Text,Print.Strong,color,30,0,Width-30-Padding.Left,44);
    }
}

internal sealed class Picker : Form {
    readonly List<Choice> choices=new List<Choice>();
    readonly List<Button> portable=new List<Button>();
    readonly Label status;
    readonly Button go,all;
    readonly Button online,network;
    readonly CheckBox quiet;
    readonly Image art;
    bool busy,stop;

    [STAThread] static void Main() {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        try { Application.Run(new Picker()); }
        catch(Exception ex) { MessageBox.Show(ex.Message,"Aridlin",MessageBoxButtons.OK,MessageBoxIcon.Error); }
    }

    Button ActionButton(string icon,string caption,int x,int y,int width,bool primary=false) {
        var b=new PressButton(icon){Text=caption,Font=Print.Strong,FlatStyle=FlatStyle.Flat,Cursor=Cursors.Hand,
            BackColor=primary ? Print.Green : Print.Panel, ForeColor=primary ? Print.Ink : Print.Paper};
        b.FlatAppearance.BorderColor=primary ? Print.Green : Print.Line;
        b.FlatAppearance.MouseOverBackColor=primary ? Print.Paper : Print.Line;
        b.SetBounds(x,y,width,45);
        Controls.Add(b);
        return b;
    }
    protected override void OnPaint(PaintEventArgs e) {
        base.OnPaint(e);
        var g=e.Graphics;
        Press.Frame(g,ClientSize);
        Press.Screen(g,Print.Line,454,19,102,72,true);
        Print.Text(g,"ARIDLIN    /    WINDOWS  x64",Print.Strong,Print.Green,27,17,430,23);
        Print.Text(g,"OFFLINE APPS",Print.Title,Print.Paper,23,37,469,57);
        if(art!=null) {
            var st=g.Save();
            using(var path=new GraphicsPath()) {
                path.AddPolygon(new[]{new Point(574,19),new Point(838,19),new Point(838,91),new Point(515,91)});
                g.SetClip(path); g.DrawImage(art,515,19,323,72);
            }
            g.Restore(st);
        }
        using(var pen=new Pen(Print.Line)) {
            g.DrawLine(pen,26,104,837,104);
            g.DrawLine(pen,26,477,837,477);
        }
    }
    internal Picker() {
        Font=Print.Strong; ForeColor=Print.Paper; BackColor=Print.Ink;
        AutoScaleMode=AutoScaleMode.None; DoubleBuffered=true;
        MaximizeBox=false; ShowIcon=false; Text="Aridlin  /  Offline apps";
        FormBorderStyle=FormBorderStyle.FixedSingle; StartPosition=FormStartPosition.CenterScreen;
        art=Image.FromStream(Assembly.GetExecutingAssembly().GetManifestResourceStream("press_mast.png"));
        foreach(var app in Package.Catalog()) {
            if(app.Detail=="Portable") {
                var b=ActionButton("open","OPEN "+app.Name.ToUpperInvariant(),26+174*portable.Count,495,164);
                b.Click+=async(s,e)=>await OpenPortable(app);
                portable.Add(b);
            } else {
                int i=choices.Count;
                var c=new Choice(app){Location=new Point(26+414*(i%2),120+96*(i/2))};
                c.CheckedChanged+=(s,e)=>{ if(!busy) UpdateCount(); };
                choices.Add(c); Controls.Add(c);
            }
        }
        quiet=new QuietSwitch();
        quiet.SetBounds(29,416,174,44); Controls.Add(quiet);
        all=ActionButton("check","SELECT ALL",442,495,146);
        all.Click+=(s,e)=>{
            bool check=choices.Any(c=>!c.Checked);
            foreach(var item in choices) item.Checked=check;
        };
        go=ActionButton("install","INSTALL",598,495,240,true);
        go.Click+=async(s,e)=>{
            if(busy) { stop=true; go.Enabled=false; status.Text="Stopping after the current step."; return; }
            await Install();
        };
        int row=portable.Count==0 ? 495 : 550;
        online=ActionButton("online","MORE APPS ONLINE",26,row,250);
        online.Click+=(s,e)=>{ using(var dialog=new OnlinePicker()) dialog.ShowDialog(this); };
        network=ActionButton("wifi","WI-FI",286,row,130);
        network.Click+=(s,e)=>{
            try { System.Diagnostics.Process.Start(new System.Diagnostics.ProcessStartInfo("ms-availablenetworks:"){UseShellExecute=true}); }
            catch(Exception ex) { MessageBox.Show(this,ex.Message,"Wi-Fi",MessageBoxButtons.OK,MessageBoxIcon.Error); }
        };
        ClientSize=new Size(864,row+65);
        status=new Label { ForeColor=Print.Muted,Font=Print.Mono,TextAlign=ContentAlignment.MiddleRight,
            UseMnemonic=false,AccessibleName="Progress" };
        status.SetBounds(216,413,620,48);
        Controls.Add(status);
        FormClosing+=(s,e)=>{ if(busy && e.CloseReason==CloseReason.UserClosing) { stop=true; e.Cancel=true; status.Text="Stopping after the current step."; } };
        UpdateCount();
    }
    void UpdateCount() {
        var set=choices.Where(c=>c.Checked).ToList();
        go.Enabled=set.Count!=0;
        go.BackColor=go.Enabled ? Print.Green : Print.Panel;
        go.FlatAppearance.BorderColor=go.Enabled ? Print.Green : Print.Line;
        go.Text=set.Count==0 ? "INSTALL" : "INSTALL   /   "+set.Count;
        all.Text=set.Count==choices.Count ? "CLEAR ALL":"SELECT ALL";
        status.Text=set.Count==0 ? "Choose apps to install." :
            set.Count+" selected   /   "+(set.Sum(c=>c.App.Size)/1048576d).ToString("0.#")+" MiB";
    }
    void SetBusy(bool next) {
        busy=next; stop=false; all.Enabled=quiet.Enabled=!busy;
        foreach(var c in choices) c.Enabled=!busy;
        foreach(var b in portable) b.Enabled=!busy;
        online.Enabled=network.Enabled=!busy;
        if(!busy) UpdateCount();
    }
    async Task OpenPortable(Package app) {
        SetBusy(true); go.Enabled=false; status.Text="Checking "+app.Name+"...";
        string result;
        try { await Runner.Launch(app,false,true); result=app.Name+" started."; }
        catch(Exception ex) { result=ex.Message; }
        SetBusy(false); status.Text=result;
    }
    async Task Install() {
        var selected=choices.Where(c=>c.Checked).ToList();
        if(selected.Count==0) return;
        bool useDefaults=quiet.Checked;
        if(useDefaults && MessageBox.Show(this,"Install "+string.Join(", ",selected.Select(c=>c.App.Name))+
            " with the publishers' default options? Review their licenses in Packages\\Licenses before continuing.",
            "Quiet install",MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)!=DialogResult.Yes) return;
        SetBusy(true); go.Text="STOP AFTER CURRENT";
        int completed=0;
        string result="Installer queue finished.";
        try {
            foreach(var choice in selected) {
                if(stop) break;
                var app=choice.App;
                status.Text=(completed+1)+" / "+selected.Count+"    Installing "+app.Name+"...";
                int code=await Runner.Launch(app,useDefaults,false);
                if(code!=0) { result=app.Name+" exited with code "+code+". Queue stopped."; break; }
                completed++;
                choice.Checked=false;
            }
            if(stop) result="Queue stopped.";
        } catch(Win32Exception ex) when (ex.NativeErrorCode==1223) { result="Approval cancelled. Queue stopped."; }
          catch(Exception ex) { result=ex.Message; }
        finally { SetBusy(false); }
        status.Text=result+"   /   "+completed+" of "+selected.Count+" returned exit code 0.";
    }
}
