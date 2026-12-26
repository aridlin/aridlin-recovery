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
    // One period of the stepped print screen, shared by every button and sweep.
    final Map<Integer,BitmapShader> screens=new HashMap<>();
    BitmapShader screen(int color){
        BitmapShader hit=screens.get(color);
        if(hit!=null)return hit;
        int step=Math.max(1,dp(1)),width=dp(138);
        Bitmap strip=Bitmap.createBitmap(width,8*step,Bitmap.Config.ARGB_8888);
        Canvas c=new Canvas(strip);
        Paint paint=new Paint();
        paint.setColor(color);
        int[] band={0,4,2,6,1,5,3,7};
        for(int x=0;x<width;x+=step){
            paint.setAlpha(x<dp(15)?180:65);
            for(int y=0;y<8*step;y+=step)
                if(band[((x+y)/step)&7]<6-x*7/width)c.drawRect(x,y,x+step,y+step,paint);
        }
        BitmapShader result=new BitmapShader(strip,Shader.TileMode.CLAMP,Shader.TileMode.REPEAT);
        screens.put(color,result);
        return result;
    }
    void reveal(View target,int direction){
        target.animate().cancel();
        if(!android.animation.ValueAnimator.areAnimatorsEnabled()){
            target.setTranslationY(0);target.setAlpha(1f);return;
        }
        target.setTranslationY(direction*dp(12));
        target.setAlpha(.65f);
        target.animate().translationY(0).alpha(1f).setDuration(155)
            .setInterpolator(new android.view.animation.DecelerateInterpolator(1.7f)).start();
    }
    void scan(View target,boolean reverse){
        if(!android.animation.ValueAnimator.areAnimatorsEnabled())return;
        if(target.getWidth()==0){target.post(()->{if(target.getWidth()>0)scan(target,reverse);});return;}
        class Sweep extends Drawable {
            final Paint paint=new Paint();
            float t;
            public void draw(Canvas c){
                int width=getBounds().width(),height=getBounds().height();
                float x=(width+dp(138))*t;
                c.save();
                c.clipRect(0,0,width,height);
                if(reverse){c.translate(width,0);c.scale(-1,1);}
                c.translate(x,0);
                c.skew(-.28f,0);c.scale(-1,1);
                paint.setShader(screen(PAPER));paint.setAlpha(190);
                c.drawRect(0,0,dp(138),height,paint);
                paint.setShader(null);paint.setColor(CREAM);
                c.drawRect(0,0,dp(2),height,paint);
                c.restore();
            }
            public int getOpacity(){return PixelFormat.TRANSLUCENT;}
            public void setAlpha(int a){}
            public void setColorFilter(ColorFilter f){}
        }
        Sweep stripe=new Sweep();
        stripe.setBounds(0,0,target.getWidth(),target.getHeight());
        target.getOverlay().add(stripe);
        android.animation.ValueAnimator animator=android.animation.ValueAnimator.ofFloat(0,1);
        animator.setDuration(235);
        animator.addUpdateListener(a->{stripe.t=(float)a.getAnimatedValue();stripe.invalidateSelf();});
        animator.addListener(new android.animation.AnimatorListenerAdapter(){
            @Override public void onAnimationEnd(android.animation.Animator a){target.getOverlay().remove(stripe);}
        });
        animator.start();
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
                int width=Math.min(w/2,dp(138));
                if(width>0){
                    canvas.translate(w,0);
                    canvas.scale(-width/(float)dp(138),1);
                    brush.setShader(screen(fill==LEAF?PAPER:LEAF));
                    canvas.drawRect(0,0,dp(138),h,brush);
                    brush.setShader(null);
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
            case "close":c.drawLines(new float[]{4,4,20,20,20,4,4,20},p);break;
            case "cut":c.drawCircle(5,17,3,p);c.drawCircle(19,17,3,p);c.drawLines(new float[]{7,15,20,3,17,15,4,3},p);break;
            case "package":c.drawLines(new float[]{2,7,12,2,12,2,22,7,22,7,22,17,22,17,12,22,12,22,2,17,2,17,2,7,2,7,12,12,12,12,22,7,12,12,12,22,7,5,17,10},p);break;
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
            case "folder":{
                Path folder=new Path();
                folder.moveTo(2,20);folder.lineTo(2,4);folder.lineTo(10,4);folder.lineTo(13,7);
                folder.lineTo(20,7);folder.lineTo(20,10);folder.lineTo(22.5f,10);folder.lineTo(19.5f,20);
                folder.close();folder.moveTo(2,20);folder.lineTo(5,10);folder.lineTo(20,10);
                c.drawPath(folder,p);break;
            }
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
        t.setOnTouchListener((v,event)->{
            int a=event.getActionMasked();
            if(a==MotionEvent.ACTION_DOWN || a==MotionEvent.ACTION_UP || a==MotionEvent.ACTION_CANCEL){
                float scale=a==MotionEvent.ACTION_DOWN?.955f:1f;
                v.animate().scaleX(scale).scaleY(scale).setDuration(scale<1?55:110).start();
            }
            return false;
        });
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
            reveal(body,1);
            dialog.getWindow().setLayout(Math.min(dp(448),getResources().getDisplayMetrics().widthPixels-dp(24)),-2);
        }
    }
}
