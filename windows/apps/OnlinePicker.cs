using System;
using System.Diagnostics;
using System.Drawing;
using System.Linq;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows.Forms;

// Invoke WinGet directly with fixed package IDs; no shell is used.
internal sealed class OnlinePicker : Form {
    readonly List<CheckBox> apps=new List<CheckBox>();
    readonly Panel appPanel=new Panel();
    readonly Label status=new Label();
    readonly Button install=new PressButton("install"), close=new PressButton("close");
    bool busy;
    static readonly string[,] Catalog={
        {"Google Chrome", "Google.Chrome"}, {"Brave", "Brave.Brave"},
        {"Discord", "Discord.Discord"}, {"Steam", "Valve.Steam"},
        {"OBS Studio", "OBSProject.OBSStudio"}, {"GIMP", "GIMP.GIMP"},
        {"LibreOffice", "TheDocumentFoundation.LibreOffice"}, {"Visual Studio Code", "Microsoft.VisualStudioCode"},
        {"PowerToys", "Microsoft.PowerToys"}, {"Spotify", "Spotify.Spotify"},
        {"Zoom", "Zoom.Zoom"}, {"Audacity", "Audacity.Audacity"}
    };
    protected override void OnPaint(PaintEventArgs e) {
        base.OnPaint(e);
        Press.Frame(e.Graphics,ClientSize);
    }
    internal OnlinePicker() {
        Padding=new Padding(11,5,11,6);
        DoubleBuffered=true;
        Text="Aridlin  /  More apps"; BackColor=Print.Ink; ForeColor=Print.Paper;
        Font=Print.Strong; StartPosition=FormStartPosition.CenterParent; ShowIcon=false;
        MinimumSize=new Size(650,520); Size=new Size(700,570);
        var title=new Label{Text="MORE APPS ONLINE",Font=Print.Heavy,ForeColor=Print.Green,Dock=DockStyle.Top,Height=55,Padding=new Padding(20,14,0,0)};
        title.Paint+=(s,e)=>Press.Screen(e.Graphics,Print.Green,title.Width-188,11,166,32,true);
        var note=new Label{Text="Connect to Wi-Fi or Ethernet. Installs use Windows Package Manager (WinGet) and publisher installers.",Dock=DockStyle.Top,Height=52,Padding=new Padding(20,4,20,0),ForeColor=Print.Muted};
        appPanel.Dock=DockStyle.Fill;
        var grid=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=2,RowCount=6,BackColor=Print.Panel};
        for(int i=0;i<Catalog.GetLength(0);i++) {
            var item=new QuietSwitch{Text=Catalog[i,0],AccessibleName=Catalog[i,0],Dock=DockStyle.Fill,Padding=new Padding(12,0,0,0)};
            item.FlatAppearance.BorderColor=Print.Green;apps.Add(item);grid.Controls.Add(item,i%2,i/2);
        }
        for(int i=0;i<2;i++)grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,50));
        for(int i=0;i<6;i++)grid.RowStyles.Add(new RowStyle(SizeType.Percent,100f/6));
        appPanel.Controls.Add(grid);
        var body=new Panel{Dock=DockStyle.Fill,Padding=new Padding(20,0,20,0)}; body.Controls.Add(appPanel);
        status.Dock=DockStyle.Top;status.Height=48;status.Padding=new Padding(20,8,20,0);status.ForeColor=Print.Muted;status.Text="Select apps to install.";
        var buttons=new FlowLayoutPanel{Dock=DockStyle.Bottom,Height=64,Padding=new Padding(20,5,0,0)};
        Setup(install,"INSTALL",true); Setup(close,"CLOSE",false); buttons.Controls.Add(install);buttons.Controls.Add(close);
        install.Click+=async(s,e)=>await Run(); close.Click+=(s,e)=>Close();
        FormClosing+=(s,e)=>{if(busy && e.CloseReason==CloseReason.UserClosing)e.Cancel=true;};
        Controls.Add(body);Controls.Add(status);Controls.Add(note);Controls.Add(title);Controls.Add(buttons);
    }
    void Setup(Button b,string text,bool primary) {
        b.Text=text;b.Width=180;b.Height=43;b.FlatStyle=FlatStyle.Flat;b.Cursor=Cursors.Hand;
        b.BackColor=primary?Print.Green:Print.Panel;b.ForeColor=primary?Print.Ink:Print.Paper;
        b.FlatAppearance.BorderColor=Print.Line;
    }
    async Task Run() {
        var indices=Enumerable.Range(0,apps.Count).Where(i=>apps[i].Checked).ToArray(); if(indices.Length==0)return;
        if(MessageBox.Show(this,"Install the selected apps from WinGet? Publisher and source terms may apply. Windows may request administrator approval.","Install online apps",MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)!=DialogResult.Yes)return;
        busy=true;appPanel.Enabled=install.Enabled=close.Enabled=false;
        int complete=0;
        try {
            foreach(int i in indices) {
                status.Text="Installing "+Catalog[i,0]+" ("+(complete+1)+" / "+indices.Length+")...";
                string id=Catalog[i,1];
                int result=await Task.Run(()=>{
                    var info=new ProcessStartInfo("winget.exe","install --id "+id+" --exact --source winget --accept-source-agreements --accept-package-agreements --disable-interactivity") {UseShellExecute=false,CreateNoWindow=true};
                    using(var p=Process.Start(info)) { if(p==null)throw new InvalidOperationException("Could not start WinGet.");p.WaitForExit();return p.ExitCode; }
                });
                if(result!=0) {status.Text=Catalog[i,0]+" failed (code "+result+"). Check connectivity and WinGet, then retry.";return;}
                apps[i].Checked=false;complete++;
            }
            status.Text="Finished: "+complete+" installer(s) returned success.";
        } catch(Exception ex) {status.Text="Could not run WinGet: "+ex.Message;}
        finally {busy=false;appPanel.Enabled=install.Enabled=close.Enabled=true;}
    }
}
