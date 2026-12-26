package pl.aridlin.files;

import android.text.*;
import android.widget.*;

/** Native Neovim word motions with Android-owned edits, selection and undo. */
final class Modal {
    static {System.loadLibrary("motions");}
    static native int word(String text,int offset,int motion,int count,int operator);
    final TextDesk desk;
    final EditText view;
    boolean insert=true, visual, linewise, go;
    char op;
    int count, before, anchor, point;
    String register="";

    Modal(TextDesk desk){this.desk=desk;view=desk.body;}
    String state(){
        return (insert?"INSERT":visual?"VISUAL":"NORMAL")+(op==0?"":" "+op)+(count==0?"":" "+count)+(go?" g":"");
    }
    void reset(){go=false;op=0;count=before=0;}
    void mode(boolean editing,int pos){
        reset();visual=false;insert=editing;
        view.requestFocus();
        view.setSelection(Math.max(0,Math.min(view.length(),pos)));
        desk.status();
    }
    void escape(){
        int at=visual?point:Math.max(0,view.getSelectionStart());
        if(insert && at>0 && view.getText().charAt(at-1)!='\n')at=Character.offsetByCodePoints(view.getText(),at,-1);
        mode(false,at);
    }
    static int start(String s,int pos){return s.lastIndexOf('\n',pos-1)+1;}
    static int end(String s,int pos){int n=s.indexOf('\n',pos);return n<0?s.length():n;}
    static int next(String s,int pos){return pos>=s.length()?s.length():s.offsetByCodePoints(pos,1);}
    static int prev(String s,int pos){return pos<=0?0:s.offsetByCodePoints(pos,-1);}
    static int first(String s,int pos){
        int n=start(s,pos);
        while(n<s.length() && (s.charAt(n)==' ' || s.charAt(n)=='\t'))n++;
        return n;
    }
    void operate(String s,char action,int a,int b,boolean lines){
        int from=Math.min(a,b),to=Math.max(a,b);
        register=s.substring(from,to);
        linewise=lines;
        if(lines && !register.endsWith("\n"))register+="\n";
        if(action!='y'){
            if(lines && action=='c' && to>from && s.charAt(to-1)=='\n')to--;
            else if(lines && action=='d' && from>0 && to==s.length() && !s.endsWith("\n"))from--;
            view.getText().delete(from,to);
        }
        mode(action=='c',from);
    }
    void key(char k){
        if(insert)return;
        String s=view.getText().toString();
        int len=s.length();
        int at=Math.min(len,Math.max(0,visual?point:view.getSelectionStart()));
        if(k>='0' && k<='9' && (k!='0' || count>0)){
            count=Math.min(9999,count*10+k-'0');desk.status();return;
        }
        int n=Math.min(9999,Math.max(1,count)*Math.max(1,before));
        int left=start(s,at),right=end(s,at),dest=at;
        if(k=='d'||k=='c'||k=='y'){
            if(visual){operate(s,k,Math.min(anchor,at),next(s,Math.max(anchor,at)),false);return;}
            if(op==k){
                int limit=right;
                for(int j=1;j<n && limit<len;j++)limit=end(s,limit+1);
                operate(s,k,left,Math.min(len,limit+1),true);return;
            }
            op=k;before=count;count=0;desk.status();return;
        }
        if(k=='g' && !go){go=true;desk.status();return;}
        if("wbWeEB".indexOf(k)>=0)dest=word(s,at,k,n,op);
        else switch(k){
        case 'h':while(n-->0 && dest>left)dest=prev(s,dest);break;
        case 'l':while(n-->0 && dest<right)dest=next(s,dest);break;
        case '0':dest=left;break;
        case '^':dest=first(s,at);break;
        case '$':dest=right==left?left:prev(s,right);break;
        case 'j':case 'k':
            int col=s.codePointCount(left,at);
            while(n-->0){
                int edge=k=='j'?end(s,dest):start(s,dest);
                if(k=='j'?edge>=len:edge==0)break;
                dest=k=='j'?edge+1:start(s,edge-1);
            }
            int base=start(s,dest);
            dest=s.offsetByCodePoints(base,Math.min(col,s.codePointCount(base,end(s,base))));
            break;
        case 'g':case 'G':
            dest=k=='G' && count==0?len:0;
            if(count>0)while(--n>0 && end(s,dest)<len)dest=end(s,dest)+1;
            dest=first(s,dest);break;
        case 'i':mode(true,at);return;
        case 'a':mode(true,at<right?next(s,at):at);return;
        case 'I':mode(true,first(s,at));return;
        case 'A':mode(true,right);return;
        case 'O':case 'o':
            String indent=s.substring(left,first(s,at));
            int target=k=='o'?right:left;
            view.getText().insert(target,k=='o'?"\n"+indent:indent+"\n");
            mode(true,target+indent.length()+(k=='o'?1:0));return;
        case 'v':
            if(visual){mode(false,at);return;}
            visual=true;anchor=at;break;
        case 'x':
            if(visual){key('d');return;}
            while(n-->0 && dest<right)dest=next(s,dest);
            operate(s,'d',at,dest,false);return;
        case 'p':case 'P':
            if(register.isEmpty()){reset();return;}
            int off=linewise?(k=='P'?left:Math.min(len,right+1)):(k=='P'?at:next(s,at));
            boolean last=linewise && k=='p' && right==len;
            String value=last?"\n"+register.substring(0,register.length()-1):register;
            view.getText().insert(off,value);
            mode(false,linewise?off+(last?1:0):prev(view.getText().toString(),off+value.length()));return;
        case 'u':view.onTextContextMenuItem(android.R.id.undo);reset();return;
        case ':':desk.command();reset();return;
        case '/':desk.toggle();reset();return;
        case 'n':desk.next();reset();return;
        default:reset();desk.status();return;
        }
        if(op!=0){
            if(k=='j'||k=='k'||k=='G'||k=='g'){
                operate(s,op,start(s,Math.min(at,dest)),Math.min(len,end(s,Math.max(at,dest))+1),true);
            }else{
                if(k=='e'||k=='E'||k=='$')dest=next(s,dest);
                operate(s,op,at,dest,false);
            }
            return;
        }
        if(dest>0 && (dest==len || s.charAt(dest)=='\n') && s.charAt(dest-1)!='\n')dest=prev(s,dest);
        reset();point=dest;
        if(visual)view.setSelection(Math.min(anchor,dest),next(s,Math.max(anchor,dest)));
        else view.setSelection(dest);
        desk.status();
    }
}
