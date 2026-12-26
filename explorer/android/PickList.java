package pl.aridlin.files;

import android.net.Uri;
import android.view.*;
import android.widget.ListView;
import java.util.*;
import static android.view.KeyEvent.*;

/** Selection belongs to the displayed order. Store URIs, never positions, across scans. */
final class PickList extends ListView {
    final Files host;
    final BitSet marks=new BitSet();
    BitSet baseline;
    int anchor=-1,cursor=-1;
    boolean additive,painting,erase,scrolling;
    int pointerY;
    int pressed=-1,slop;
    float startX,startY;
    boolean inMotion;
    final Runnable tick=new Runnable(){
        public void run(){
            scrolling=false;
            if(!painting)return;
            int edge=host.dp(40);
            int direction=pointerY<edge?-1:pointerY>getHeight()-edge?1:0;
            if(direction!=0 && canScrollList(direction)){
                scrollListBy(direction*host.dp(12));
                paintToPointer();
            }
        }
    };

    PickList(Files activity){
        super(activity);
        host=activity;
        slop=ViewConfiguration.get(activity).getScaledTouchSlop();
        setOnScrollListener(new OnScrollListener(){
            public void onScrollStateChanged(android.widget.AbsListView v,int state){
                inMotion=state!=SCROLL_STATE_IDLE;
                if(inMotion)pressed=-1;
            }
            public void onScroll(android.widget.AbsListView v,int start,int visible,int total){}
        });
        setOnItemClickListener((v,row,i,id)->{
            if(active())toggle(i);else host.open(host.shown.get(i));
        });
        setOnItemLongClickListener((v,row,i,id)->{
            if(host.here()==null)host.options(host.shown.get(i));
            else begin(i);
            return true;
        });
    }
    boolean active(){return !marks.isEmpty();}
    int position(){
        if(cursor>=0 && cursor<host.shown.size())return cursor;
        return getSelectedItemPosition();
    }
    ArrayList<Files.Entry> picked(){
        ArrayList<Files.Entry> out=new ArrayList<>();
        for(int i=marks.nextSetBit(0);i>=0 && i<host.shown.size();i=marks.nextSetBit(i+1))
            out.add(host.shown.get(i));
        return out;
    }
    Set<Uri> identities(){
        Set<Uri> saved=new HashSet<>();
        for(Files.Entry e:picked())saved.add(e.uri);
        return saved;
    }
    void restore(Set<Uri> saved){
        clearMarks();
        if(saved==null || saved.isEmpty() || host.here()==null)return;
        for(int i=0;i<host.shown.size();i++)if(saved.contains(host.shown.get(i).uri))marks.set(i);
        changed();
    }
    void changed(){
        host.updateSelection();
        host.repaint();
    }
    void end(){
        painting=false;
        removeCallbacks(tick);
        scrolling=false;
    }
    void clearMarks(){
        end();
        cursor=anchor=-1;
        baseline=null;
        if(!active())return;
        marks.clear();
        changed();
    }
    void all(){
        if(host.here()==null)return;
        marks.set(0,host.shown.size());
        baseline=null;
        changed();
    }
    void toggle(int i){
        if(!valid(i) || host.here()==null)return;
        cursor=anchor=i;
        baseline=null;
        marks.flip(i);
        changed();
    }
    boolean valid(int i){return i>=0 && i<host.shown.size();}
    void begin(int i){
        if(!valid(i) || host.here()==null)return;
        painting=true;
        anchor=i;
        erase=marks.get(i);
        baseline=(BitSet)marks.clone();
        range(i,erase);
    }
    void range(int i,boolean remove){
        marks.clear();
        marks.or(baseline);
        marks.set(Math.min(anchor,i),Math.max(anchor,i)+1,!remove);
        cursor=i;
        changed();
    }
    void paintToPointer(){
        if(!painting || getChildCount()==0)return;
        int i=getFirstVisiblePosition();
        while(i<getLastVisiblePosition() && getChildAt(i-getFirstVisiblePosition()).getBottom()<=pointerY)i++;
        if(i!=cursor && valid(i))range(i,erase);
        if(!scrolling && (pointerY<host.dp(40) || pointerY>getHeight()-host.dp(40))){
            scrolling=true;postDelayed(tick,30);
        }
    }
    // Commit a stationary finger tap on lift. Let ListView handle flings,
    // accessibility, keyboard events and long presses. Child controls dispatch
    // their own taps and never enter this path.
    @Override public boolean onTouchEvent(MotionEvent e){
        switch(e.getActionMasked()){
        case MotionEvent.ACTION_DOWN:
            startX=e.getX();startY=e.getY();
            pressed=inMotion?-1:pointToPosition((int)startX,(int)startY);
            break;
        case MotionEvent.ACTION_MOVE:
            if(Math.abs(e.getX()-startX)>slop || Math.abs(e.getY()-startY)>slop)pressed=-1;
            break;
        case MotionEvent.ACTION_UP:
            int i=pressed;
            pressed=-1;
            if(valid(i) && !painting && e.getEventTime()-e.getDownTime()<ViewConfiguration.getLongPressTimeout()
                    && pointToPosition((int)e.getX(),(int)e.getY())==i){
                View row=getChildAt(i-getFirstVisiblePosition());
                if(row!=null && ((Files.Cell)row).file==host.shown.get(i)){
                    MotionEvent cancel=MotionEvent.obtain(e);
                    cancel.setAction(MotionEvent.ACTION_CANCEL);
                    super.onTouchEvent(cancel);cancel.recycle();
                    performItemClick(row,i,getItemIdAtPosition(i));
                    return true;
                }
            }
            break;
        default:pressed=-1;
        }
        return super.onTouchEvent(e);
    }
    @Override public boolean dispatchTouchEvent(MotionEvent event){
        int action=event.getActionMasked();
        if(action==MotionEvent.ACTION_DOWN){
            end();cursor=-1;
        }
        if(!painting)return super.dispatchTouchEvent(event);
        if(action==MotionEvent.ACTION_MOVE){
            pointerY=Math.round(event.getY());
            paintToPointer();
        }else if(action==MotionEvent.ACTION_UP || action==MotionEvent.ACTION_CANCEL){
            if(action==MotionEvent.ACTION_CANCEL){
                marks.clear();marks.or(baseline);changed();
            }
            end();baseline=null;
            // Reset ListView's pending press without opening the last touched file.
            MotionEvent cancel=MotionEvent.obtain(event);
            cancel.setAction(MotionEvent.ACTION_CANCEL);
            super.dispatchTouchEvent(cancel);cancel.recycle();
        }
        return true;
    }
    @Override protected void onDetachedFromWindow(){end();super.onDetachedFromWindow();}

    boolean key(KeyEvent event){
        int k=event.getKeyCode(),count=host.shown.size(),old=position();
        boolean ctrl=event.isCtrlPressed(),shift=event.isShiftPressed();
        if(event.isAltPressed() || event.isMetaPressed())return false;
        if(ctrl && k==KEYCODE_A){
            if(shift)clearMarks();else all();
            return true;
        }
        if(ctrl && k==KEYCODE_SPACE){
            if(event.getRepeatCount()==0)toggle(Math.max(0,old));
            return true;
        }
        int next;
        switch(k){
        case KEYCODE_J: case KEYCODE_K:
            if(ctrl)return false;
            next=old+(k==KEYCODE_J?1:-1);break;
        case KEYCODE_DPAD_UP:next=old-1;break;
        case KEYCODE_DPAD_DOWN:next=old+1;break;
        case KEYCODE_MOVE_HOME:next=0;break;
        case KEYCODE_MOVE_END:next=count-1;break;
        case KEYCODE_PAGE_DOWN:next=old+Math.max(1,getChildCount()-1);break;
        case KEYCODE_PAGE_UP:next=old-Math.max(1,getChildCount()-1);break;
        default:return false;
        }
        if(count==0)return true;
        next=Math.max(0,Math.min(next,count-1));
        if(shift && host.here()!=null){
            if(baseline==null || additive!=ctrl){
                anchor=Math.max(0,old);
                additive=ctrl;
                baseline=ctrl?(BitSet)marks.clone():new BitSet();
            }
            range(next,false);
        }else{
            if(!ctrl)marks.clear();
            baseline=null;
            cursor=anchor=next;
            changed();
        }
        requestFocus();
        if(next<getFirstVisiblePosition() || next>getLastVisiblePosition())setSelection(next);
        else{
            View row=getChildAt(next-getFirstVisiblePosition());
            if(row!=null && row.getTop()<getPaddingTop())scrollListBy(row.getTop()-getPaddingTop());
            else if(row!=null && row.getBottom()>getHeight()-getPaddingBottom())
                scrollListBy(row.getBottom()-getHeight()+getPaddingBottom());
        }
        host.repaint();
        return true;
    }
}
