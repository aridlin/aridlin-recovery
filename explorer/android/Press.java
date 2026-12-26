package pl.aridlin.files;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.Drawable;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.*;
import android.widget.*;
import java.util.*;

class Press extends Activity {
    static final int PAPER=0xff031c10, DARK=0xff092c1a, EDGE=0xff216c41, MINT=0xffabcbab,
        LEAF=0xff86ee76, CREAM=0xfff4f1d9, RED=0xffff9281;
    Typeface mono, bold, display;
    int dp(int n) { return Math.round(n*getResources().getDisplayMetrics().density); }
    void fonts() {
        mono=Typeface.createFromAsset(getAssets(),"plex_mono.ttf");
        bold=Typeface.createFromAsset(getAssets(),"plex_bold.ttf");
        display=Typeface.createFromAsset(getAssets(),"archivo_black.ttf");
    }
    class Ink extends Drawable {
        final int fill, line;
        final boolean print;
        final Paint brush=new Paint();
        Ink(int color,int edge,boolean printed) { fill=color; line=edge; print=printed; }
        public void draw(Canvas canvas) {
            Rect r=getBounds();
            int w=r.width(),h=r.height(),z=dp(10);
            canvas.save();
            canvas.translate(r.left,r.top);
            Path outline=new Path();
            outline.moveTo(0,0);outline.lineTo(w-z,0);outline.lineTo(w,z);
            outline.lineTo(w,h);outline.lineTo(z,h);outline.lineTo(0,h-z);outline.close();
            canvas.clipPath(outline);
            int base=fill;
            if(print) for(int state:getState()) {
                if(state==android.R.attr.state_pressed || state==android.R.attr.state_focused) base=0xff155835;
            }
            canvas.drawColor(base);
            brush.setColor(line);brush.setStyle(Paint.Style.STROKE);brush.setStrokeWidth(dp(2));
            canvas.drawPath(outline,brush);
            brush.setStyle(Paint.Style.FILL);
            brush.setColor(fill==LEAF ? PAPER : LEAF);
            canvas.drawRect(0,0,dp(3),dp(14),brush);
            if(!print && h>dp(100)){
                brush.setAlpha(44);
                for(int y=dp(4);y<Math.min(h,dp(100));y+=dp(4)){
                    for(int x=dp(4);x<Math.min(w,dp(174)-y*2);x+=dp(4)){
                        if((x+y*3)%11 < 10-(x+y)/dp(17))
                            canvas.drawRect(w-x,h-y,w-x+dp(1),h-y+dp(1),brush);
                    }
                }
            }else if(print) {
                int step=Math.max(1,dp(1));
                int[] band={0,4,2,6,1,5,3,7};
                for(int x=0;x<Math.min(w/2,dp(138));x+=step) {
                    for(int y=0;y<h;y+=step) {
                        if(band[((x+y)/step)&7] < 6-x*7/Math.min(w/2+1,dp(138))) {
                            brush.setAlpha(x<dp(15)?180:65);
                            canvas.drawRect(w-x-step,y,w-x,y+step,brush);
                        }
                    }
                }
            }
            canvas.restore();
        }
        public boolean isStateful(){return true;}
        protected boolean onStateChange(int[] states){invalidateSelf();return true;}
        public void setAlpha(int a) {}
        public void setColorFilter(ColorFilter filter) {}
        public int getOpacity(){return PixelFormat.TRANSLUCENT;}
    }

    class Glyph extends Drawable {
        final String type;
        final int color;
        Glyph(String name,int ink){type=name;color=ink;setBounds(0,0,dp(18),dp(18));}
        public void draw(Canvas c) {
            c.save();c.translate(getBounds().left,getBounds().top);c.scale(getBounds().width()/24f,getBounds().height()/24f);
            Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
            p.setColor(color);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(1.8f);
            switch(type) {
            case "search":c.drawCircle(10,10,7,p);c.drawLine(15,15,22,22,p);break;
            case "pin":c.drawLines(new float[]{8,4,16,4,9,4,8,12,15,4,16,12,8,12,5,15,16,12,19,15,5,15,19,15,12,15,12,22},p);break;
            case "download":c.drawLines(new float[]{12,2,12,16,5,9,12,16,12,16,19,9,3,20,21,20},p);break;
            case "video":c.drawRect(2,5,16,19,p);c.drawLines(new float[]{16,11,22,6,22,6,22,18,22,18,16,13},p);break;
            case "music":c.drawCircle(6,17,3,p);c.drawCircle(17,15,3,p);c.drawLines(new float[]{9,17,9,5,9,5,20,3,20,3,20,15},p);break;
            case "image":c.drawRect(2,4,22,20,p);c.drawCircle(16,9,2,p);c.drawLines(new float[]{2,18,9,10,9,10,16,20,14,17,18,14,18,14,22,19},p);break;
            case "info":c.drawCircle(12,12,10,p);c.drawLine(12,10,12,18,p);c.drawLine(12,6,12,8,p);break;
            case "list":for(int i=4;i<23;i+=8){c.drawLine(2,i,5,i,p);c.drawLine(8,i,22,i,p);}break;
            case "drive":c.drawOval(2,3,22,11,p);c.drawArc(2,9,22,17,0,180,false,p);c.drawArc(2,13,22,21,0,180,false,p);c.drawLines(new float[]{2,7,2,17,22,7,22,17},p);break;
            case "home":c.drawLines(new float[]{1,12,12,2,12,2,23,12,5,9,5,21,5,21,19,21,19,21,19,9,12,21,12,15},p);break;
            case "code":c.drawLines(new float[]{7,6,2,12,2,12,7,18,17,6,22,12,22,12,17,18,14,3,10,21},p);break;
            case "folder": c.drawLines(new float[]{2,19,2,5,2,5,9,5,9,5,12,8,12,8,22,8,22,8,22,19,22,19,2,19,2,11,22,11},p);break;
            case "file": c.drawRect(5,2,19,22,p);c.drawLine(8,13,16,13,p);c.drawLine(8,17,14,17,p);break;
            case "up": c.drawLines(new float[]{3,12,12,3,12,3,21,12,12,3,12,22},p);break;
            case "plus": c.drawLines(new float[]{2,12,22,12,12,2,12,22},p);break;
            case "copy": c.drawRect(8,8,21,22,p);c.drawLines(new float[]{5,16,3,16,3,16,3,3,3,3,16,3,16,3,16,5},p);break;
            case "check":c.drawLines(new float[]{2,12,9,19,9,19,22,5},p);break;
            case "trash":c.drawRect(5,6,19,21,p);c.drawLine(2,6,22,6,p);c.drawLine(8,3,16,3,p);break;
            case "open":c.drawLines(new float[]{3,21,21,3,9,3,21,3,21,3,21,15},p);break;
            case "sort":for(int i=0;i<3;i++) c.drawLine(2,5+7*i,22-i*6,5+7*i,p);break;
            default: for(int i=0;i<3;i++) c.drawLine(2+7*i,20,9+7*i,4,p);
            }
            c.restore();
        }
        public void setAlpha(int a){}
        public void setColorFilter(ColorFilter f){}
        public int getOpacity(){return PixelFormat.TRANSLUCENT;}
    }

    LinearLayout box(boolean horizontal) {
        LinearLayout l=new LinearLayout(this);
        l.setOrientation(horizontal?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }
    void add(LinearLayout parent,View child,int height,float weight) {
        boolean row=parent.getOrientation()==LinearLayout.HORIZONTAL;
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(row?0:-1,height>0?dp(height):height,weight);
        if(parent.getChildCount()>0) {
            if(row)lp.leftMargin=dp(6);
            else lp.topMargin=dp(9);
        }
        parent.addView(child,lp);
    }
    TextView text(String title,int size,int color){
        TextView t=new TextView(this);
        t.setText(title);t.setTextColor(color);t.setTypeface(bold);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP,size);
        t.setGravity(Gravity.CENTER_VERTICAL);
        t.setSingleLine();t.setEllipsize(TextUtils.TruncateAt.MIDDLE);
        return t;
    }
    TextView key(String title,String symbol,Runnable action){
        TextView t=text(title,12,CREAM);
        t.setBackground(new Ink(DARK,EDGE,true));
        t.setPadding(dp(9),0,dp(8),0);
        t.setCompoundDrawables(new Glyph(symbol,LEAF),null,null,null);
        t.setCompoundDrawablePadding(dp(7));
        t.setGravity(Gravity.CENTER);
        t.setFocusable(true);
        t.setOnClickListener(v->action.run());
        t.setAccessibilityDelegate(new View.AccessibilityDelegate(){
            public void onInitializeAccessibilityNodeInfo(View view, android.view.accessibility.AccessibilityNodeInfo info){
                super.onInitializeAccessibilityNodeInfo(view,info);info.setClassName(Button.class.getName());
            }
        });
        return t;
    }
    EditText input(String hint){
        EditText e=new EditText(this);
        e.setHint(hint);e.setTypeface(mono);e.setTextSize(15);e.setTextColor(CREAM);e.setHintTextColor(MINT);
        e.setSingleLine();e.setBackground(new Ink(DARK,EDGE,false));e.setPadding(dp(13),0,dp(12),0);
        return e;
    }
    class Sheet {
        final Dialog dialog=new Dialog(Press.this);
        final LinearLayout body=box(false);
        Sheet(String title){
            dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
            body.setPadding(dp(18),dp(18),dp(18),dp(18));
            body.setBackground(new Ink(PAPER,LEAF,true));
            TextView heading=text(title,19,CREAM);heading.setTypeface(display);
            add(body,heading,38,0);
            ScrollView scroll=new ScrollView(Press.this);scroll.addView(body);
            dialog.setContentView(scroll);
            dialog.getWindow().setBackgroundDrawableResource(android.R.color.transparent);
        }
        void addText(TextView view){add(body,view,-2,0);}
        void action(String name,String icon,Runnable fn) {
            TextView k=key(name,icon,()->{dialog.dismiss();fn.run();});
            k.setGravity(Gravity.CENTER_VERTICAL);add(body,k,48,0);
        }
        void show(){
            dialog.show();
            dialog.getWindow().setLayout(Math.min(dp(448),getResources().getDisplayMetrics().widthPixels-dp(24)),-2);
        }
    }
}
