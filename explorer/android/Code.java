package pl.aridlin.files;

import android.text.*;
import android.text.style.ForegroundColorSpan;
import android.widget.EditText;
import java.util.regex.*;

/** Apply lexical colour to the visible lines only, without modifying text. */
final class Code {
    final EditText view;
    final boolean hash;
    final Pattern tokens;
    final Runnable paint=this::highlight;
    Code(EditText view,String file){
        this.view=view;
        hash=file.matches("(?i).*\\.(py|sh|rb|yaml|yml|toml|conf|ini|ps1)$");
        tokens=Pattern.compile("("+ (hash?"#":"//") +"[^\\n]*)|"+
          "(\"(?:[^\"\\\\\\n]++|\\\\.)*+\"|'(?:[^'\\\\\\n]++|\\\\.)*+')|"+
          "(\\b(?:def|class|if|else|elif|then|function|fn|func|let|const|var|val|return|try|except|catch|for|in|while|do|end|local|from|import|package|int|boolean|public|private|static|void|switch|case|break|continue|new|throw|extends|async|await|yield|pass|true|false|null|None|True|False)\\b)|"+
          "(\\b[0-9][0-9a-fA-Fx_.]*\\b)|([a-zA-Z_]\\w*(?=\\())");
        view.setOnScrollChangeListener((v,x,y,oldX,oldY)->schedule());
    }
    void schedule(){view.removeCallbacks(paint);view.postDelayed(paint,55);}
    void highlight(){
        Layout layout=view.getLayout();
        if(layout==null)return;
        Editable text=view.getText();
        int first=layout.getLineForVertical(view.getScrollY());
        int last=layout.getLineForVertical(view.getScrollY()+view.getHeight());
        int start=layout.getLineStart(first), stop=Math.min(start+12000,layout.getLineEnd(last));
        for(ForegroundColorSpan span:text.getSpans(0,text.length(),ForegroundColorSpan.class))
            text.removeSpan(span);
        Matcher m=tokens.matcher(text.subSequence(start,stop).toString());
        int left=900;
        while(left-->0 && m.find()){
            int color=m.start(1)>=0?0xff86ab92:m.start(2)>=0?0xffffbb98:
                m.start(3)>=0?Press.LEAF:m.start(4)>=0?0xffb7aaff:0xff77e3d6;
            text.setSpan(new ForegroundColorSpan(color),start+m.start(),start+m.end(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
    }
    static CharSequence indentation(CharSequence src,int a,int b,Spanned dest,int start,int end){
        if(b-a!=1 || src.charAt(a)!='\n' || start!=end)return null;
        int line=start,tail=start;
        while(line>0 && dest.charAt(line-1)!='\n')line--;
        int indent=line;
        while(indent<start && (dest.charAt(indent)==' ' || dest.charAt(indent)=='\t'))indent++;
        while(tail>line && Character.isWhitespace(dest.charAt(tail-1)))tail--;
        boolean extra=tail>line && "{[(:".indexOf(dest.charAt(tail-1))>=0;
        return "\n"+dest.subSequence(line,indent)+(extra?"    ":"");
    }
}
