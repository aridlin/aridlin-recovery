// Dither Press / WinForms. Compile with System.Drawing and System.Windows.Forms.
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

internal static class Press {
    internal static readonly Color Ink=Color.FromArgb(3,28,16), Green=Color.FromArgb(134,238,118),
        Paper=Color.FromArgb(244,241,217), Line=Color.FromArgb(33,108,65), Muted=Color.FromArgb(171,203,171);

    // Stagger the cells by half a pitch on alternate rows. Keep dots on pixel boundaries.
    internal static void Screen(Graphics g, Color color, int x, int y, int width, int height, bool fade=false) {
        var mode=g.SmoothingMode;
        g.SmoothingMode=SmoothingMode.None;
        using (var brush=new SolidBrush(color)) {
            for(int j=0;j<height-1;j+=4)
                for(int i=j%8==0 ? 0 : 2;i<width-1;i+=4) {
                    int d=fade ? Math.Min(3,4*(i+j/3)/width) : 2;
                    if(d!=0) g.FillRectangle(brush,x+i,y+j,d,d);
                }
        }
        g.SmoothingMode=mode;
    }

    internal static void Frame(Graphics g, Size size) {
        int w=size.Width,h=size.Height;
        Screen(g,Line,3,14,8,h-28);
        Screen(g,Line,w-10,14,8,h-28);
        using(var line=new Pen(Line))
        using(var accent=new Pen(Green,2)) {
            g.DrawPolygon(line,new[]{new Point(14,3),new Point(w-15,3),new Point(w-4,14),
                new Point(w-4,h-15),new Point(w-15,h-4),new Point(14,h-4),new Point(3,h-15),new Point(3,14)});
            g.DrawLine(accent,22,3,72,3);
            g.DrawLine(accent,w-73,h-4,w-23,h-4);
        }
    }

    internal static void Symbol(Graphics g,string icon, Color ink) {
        using(var p=new Pen(ink,1.8f) { LineJoin=LineJoin.Round, StartCap=LineCap.Round, EndCap=LineCap.Round }) {
            switch(icon) {
                case "usb":
                    g.DrawRectangle(p,5,7,10,11); g.DrawRectangle(p,7,1,6,6);
                    g.DrawLine(p,8,14,12,14); break;
                case "disc":
                    g.DrawEllipse(p,1,1,17,17); g.DrawEllipse(p,7,7,5,5);
                    g.DrawLine(p,12,5,14,3); break;
                case "refresh":
                    g.DrawArc(p,2,2,15,15,-52,292);
                    g.DrawLines(p,new[]{new Point(11,5),new Point(16,5),new Point(16,1)}); break;
                case "clock":
                    g.DrawEllipse(p,1,1,17,17);
                    g.DrawLines(p,new[]{new Point(10,5),new Point(10,10),new Point(14,12)}); break;
                case "close":
                    g.DrawLine(p,4,4,16,16); g.DrawLine(p,16,4,4,16); break;
                case "user":
                    g.DrawEllipse(p,5,1,8,8); g.DrawArc(p,2,12,14,12,180,180); break;
                case "key":
                    g.DrawEllipse(p,1,6,8,8); g.DrawLine(p,9,10,19,10);
                    g.DrawLine(p,18,10,18,14); g.DrawLine(p,14,10,14,12); break;
                case "settings":
                    g.DrawLine(p,2,5,7,5); g.DrawEllipse(p,7,3,4,4); g.DrawLine(p,11,5,18,5);
                    g.DrawLine(p,2,14,11,14); g.DrawEllipse(p,11,12,4,4); g.DrawLine(p,15,14,18,14); break;
                case "check":
                    g.DrawRectangle(p,2,2,16,16);
                    g.DrawLines(p,new[]{new Point(5,10),new Point(9,14),new Point(15,6)}); break;
                case "wifi":
                    g.DrawArc(p,-2,3,24,24,226,88); g.DrawArc(p,2,8,16,15,226,88);
                    g.DrawEllipse(p,9,15,2,2); break;
                case "online":
                    g.DrawEllipse(p,1,1,17,17); g.DrawEllipse(p,6,1,7,17); g.DrawLine(p,1,10,18,10); break;
                case "install":
                    g.DrawLine(p,10,1,10,13);
                    g.DrawLines(p,new[]{new Point(5,8),new Point(10,13),new Point(15,8)});
                    g.DrawLines(p,new[]{new Point(2,14),new Point(2,18),new Point(18,18),new Point(18,14)}); break;
                case "stop":
                    g.DrawRectangle(p,3,3,14,14); break;
                default:
                    g.DrawLines(p,new[]{new Point(3,16),new Point(16,3),new Point(5,3)});
                    g.DrawLine(p,16,3,16,14); break;
            }
        }
    }
}

internal sealed class PressButton : Button {
    readonly string icon;
    bool hover,held;
    internal PressButton(string symbol) {
        icon=symbol;
        DoubleBuffered=true;
        Cursor=Cursors.Hand;
        FlatStyle=FlatStyle.Flat;
        UseMnemonic=false;
    }

    protected override void OnMouseEnter(EventArgs e) { base.OnMouseEnter(e); hover=true; Invalidate(); }
    protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e); hover=held=false; Invalidate(); }
    protected override void OnMouseDown(MouseEventArgs e) { base.OnMouseDown(e); held=e.Button==MouseButtons.Left; Invalidate(); }
    protected override void OnMouseUp(MouseEventArgs e) { base.OnMouseUp(e); held=false; Invalidate(); }
    protected override void OnPaint(PaintEventArgs e) {
        var g=e.Graphics;
        int w=Width-1, h=Height-1;
        Color fill=!Enabled ? Color.FromArgb(10,42,27) : held ? Press.Paper : hover ? Press.Green : BackColor;
        bool bright=fill.GetBrightness()>.45f;
        Color ink=!Enabled ? Color.FromArgb(126,157,133) : bright ? Press.Ink : Press.Paper;
        Color edge=Focused && ShowFocusCues ? Press.Paper : bright ? fill : Press.Line;
        g.Clear(Press.Ink);
        g.SmoothingMode=SmoothingMode.AntiAlias;
        var shape=new[]{new Point(1,1),new Point(w-11,1),new Point(w-1,11),
            new Point(w-1,h-1),new Point(9,h-1),new Point(1,h-9)};
        using(var brush=new SolidBrush(fill))
        using(var pen=new Pen(edge,Focused && ShowFocusCues ? 2 : 1)) {
            g.FillPolygon(brush,shape);
            g.DrawPolygon(pen,shape);
        }
        var state=g.Save();
        g.TranslateTransform(11,(Height-20)/2);
        Press.Symbol(g,icon,bright || !Enabled ? ink : Press.Green);
        g.Restore(state);
        int right=Width>182 ? 34 : 9;
        if(right>9) Press.Screen(g,Color.FromArgb(bright ? 103 : 126,bright ? Press.Line : Press.Green),
            Width-39,12,33,Height-16,true);
        TextRenderer.DrawText(g,Text,Font,new Rectangle(36,0,Width-36-right,Height),ink,
            TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.SingleLine|
            TextFormatFlags.NoPadding|TextFormatFlags.NoPrefix|TextFormatFlags.EndEllipsis);
    }
}
