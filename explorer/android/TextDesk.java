package pl.aridlin.files;

import android.app.Dialog;
import android.content.ContentResolver;
import android.graphics.*;
import android.net.Uri;
import android.text.*;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.charset.*;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;

/** Plain text editor. Reads and verified writes run on the file worker. */
final class TextDesk extends Dialog {
    static final int LIMIT=1024*1024;
    static final class Draft {
        Files.Entry file;
        byte[] source, bom;
        String text, newline;
        Charset encoding;
        int cursor;
        boolean dirty;
    }
    static byte[] read(ContentResolver resolver,Uri uri)throws IOException{
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        try(InputStream in=resolver.openInputStream(uri)){
            if(in==null)throw new IOException("Cannot read this file.");
            byte[] buf=new byte[16384];
            int n;
            while((n=in.read(buf))!=-1){
                if(data.size()+n>LIMIT)throw new IOException("Editor limit is 1 MiB. Use Open with for larger files.");
                data.write(buf,0,n);
            }
        }
        return data.toByteArray();
    }
    static Draft load(ContentResolver resolver,Files.Entry file)throws IOException{
        Draft d=new Draft();
        d.file=file;
        byte[] data=d.source=read(resolver,file.uri);
        d.encoding=StandardCharsets.UTF_8;
        int skip=0;
        if(data.length>=3 && data[0]==-17 && data[1]==-69 && data[2]==-65)skip=3;
        if(data.length>=2 && data[0]==-1 && data[1]==-2){skip=2;d.encoding=StandardCharsets.UTF_16LE;}
        if(data.length>=2 && data[0]==-2 && data[1]==-1){skip=2;d.encoding=StandardCharsets.UTF_16BE;}
        d.bom=Arrays.copyOf(data,skip);
        String raw;
        try{raw=d.encoding.newDecoder().decode(ByteBuffer.wrap(data,skip,data.length-skip)).toString();}
        catch(CharacterCodingException e){throw new IOException("Use Open with for binary or non-UTF text.");}
        if(raw.indexOf(0)>=0)throw new IOException("This file contains binary data.");
        d.newline=raw.contains("\r\n")?"\r\n":"\n";
        d.text=raw.replace("\r\n","\n");
        return d;
    }

    final Files host;
    final Draft draft;
    final TextView title, position;
    final EditText body, query, replacement;
    final LinearLayout search;
    boolean saving,quitAfter;
    Modal modal;
    Code code;
    TextView mode;
    boolean source;

    class Paper extends EditText {
        final Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG);
        Paper(){
            super(host);
            setGravity(Gravity.TOP|Gravity.START);
            setTypeface(host.mono);
            setTextColor(Press.CREAM);
            setTextSize(15);
            setHighlightColor(0xff267944);
            setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE|
                         InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            setHorizontallyScrolling(true);
            setPadding(host.dp(61),host.dp(10),host.dp(12),host.dp(10));
            setBackground(host.new Ink(Press.DARK,Press.EDGE,false));
            pen.setTypeface(host.mono);pen.setTextSize(host.dp(12));pen.setTextAlign(Paint.Align.RIGHT);
        }
        public boolean onKeyPreIme(int key,KeyEvent e){
            if(key==KeyEvent.KEYCODE_ESCAPE && modal!=null){
                if(e.getAction()==KeyEvent.ACTION_DOWN && !saving)modal.escape();
                return true;
            }
            return super.onKeyPreIme(key,e);
        }
        public InputConnection onCreateInputConnection(EditorInfo attrs){
            InputConnection base=super.onCreateInputConnection(attrs);
            if(base==null)return null;
            attrs.imeOptions|=EditorInfo.IME_FLAG_NO_EXTRACT_UI;
            return new InputConnectionWrapper(base,false){
                public boolean commitText(CharSequence text,int cursor){
                    if(modal==null || modal.insert)return super.commitText(text,cursor);
                    if(text.length()>0)modal.key(text.charAt(0));
                    return true;
                }
                public boolean setComposingText(CharSequence text,int cursor){
                    if(modal==null || modal.insert)return super.setComposingText(text,cursor);
                    return commitText(text,cursor);
                }
                public boolean deleteSurroundingText(int a,int b){
                    if(modal==null || modal.insert)return super.deleteSurroundingText(a,b);
                    modal.key('h');return true;
                }
            };
        }
        protected void onDraw(Canvas c){
            super.onDraw(c);
            Layout l=getLayout();
            if(l==null)return;
            int first=l.getLineForVertical(getScrollY());
            int last=l.getLineForVertical(getScrollY()+getHeight());
            int line=l.getLineForOffset(Math.max(0,getSelectionStart()));
            c.save();c.translate(getScrollX(),getTotalPaddingTop());
            pen.setColor(Press.PAPER);
            c.drawRect(0,getScrollY()-getTotalPaddingTop(),host.dp(51),getScrollY()+getHeight(),pen);
            for(int i=first;i<=last;i++){
                pen.setColor(i==line?Press.LEAF:Press.MINT);
                c.drawText(Integer.toString(i+1),host.dp(45),l.getLineBaseline(i),pen);
            }
            c.restore();
        }
        protected void onSelectionChanged(int a,int b){
            super.onSelectionChanged(a,b);
            if(position!=null)post(TextDesk.this::status);
        }
    }

    TextDesk(Files files,Draft doc){
        super(files,android.R.style.Theme_Material_NoActionBar);
        host=files;draft=doc;
        LinearLayout shell=host.box(false);
        shell.setBackgroundColor(Press.PAPER);
        shell.setOnApplyWindowInsetsListener((v,i)->{
            v.setPadding(host.dp(9)+i.getSystemWindowInsetLeft(),host.dp(5)+i.getSystemWindowInsetTop(),
                host.dp(9)+i.getSystemWindowInsetRight(),host.dp(6)+i.getSystemWindowInsetBottom());
            return i;
        });
        LinearLayout top=host.box(true);
        title=host.text(doc.file.name,15,Press.CREAM);
        host.add(top,title,44,2);
        host.add(top,host.key("SAVE","check",this::save),46,1);
        host.add(top,host.key("EXIT","up",this::cancel),46,1);
        host.add(shell,top,-2,0);
        search=host.box(false);
        LinearLayout find=host.box(true), replace=host.box(true);
        query=host.input("Find");
        replacement=host.input("Replace with");
        host.add(find,query,44,2);
        host.add(find,host.key("NEXT","open",this::next),44,1);
        host.add(replace,replacement,44,2);
        host.add(replace,host.key("CHANGE","check",this::replace),44,1);
        host.add(search,find,-2,0);host.add(search,replace,-2,0);
        host.add(shell,search,-2,0);search.setVisibility(View.GONE);
        query.setOnEditorActionListener((v,i,e)->{next();return true;});
        position=host.text("",12,Press.MINT);
        body=new Paper();
        body.setContentDescription("Edit text");
        body.setText(doc.text);
        body.setSelection(Math.min(doc.text.length(),Math.max(0,doc.cursor)));
        modal=new Modal(this);
        source=!doc.file.name.matches("(?i).*\\.(txt|log|csv|tsv|md)$");
        if(source){
            code=new Code(body,doc.file.name);
            body.setFilters(new InputFilter[]{Code::indentation});
            body.post(code::schedule);
        }
        body.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence t,int a,int b,int c){}
            public void onTextChanged(CharSequence t,int a,int b,int c){doc.dirty=true;if(code!=null)code.schedule();body.post(TextDesk.this::status);}
            public void afterTextChanged(Editable text){}
        });
        host.add(shell,body,0,1);
        LinearLayout bar=host.box(true);
        mode=host.key("INSERT","mark",()->{
            if(modal.insert || modal.visual)modal.escape();else modal.mode(true,body.getSelectionStart());
        });
        mode.setTextColor(Press.LEAF);
        mode.setMinWidth(host.dp(118));
        mode.setOnLongClickListener(v->{command();return true;});
        host.add(bar,mode,42,1);
        host.add(bar,position,42,2);
        position.setOnClickListener(v->command());
        host.add(shell,bar,-2,0);
        LinearLayout tools=host.box(true);
        host.add(tools,host.key("UNDO","up",()->body.onTextContextMenuItem(android.R.id.undo)),46,1);
        host.add(tools,host.key("REDO","open",()->body.onTextContextMenuItem(android.R.id.redo)),46,1);
        host.add(tools,host.key("FIND","sort",this::toggle),46,1);
        host.add(tools,host.key("TAB","plus",this::indent),46,1);
        HorizontalScrollView strip=new HorizontalScrollView(host);
        strip.setHorizontalScrollBarEnabled(false);
        for(String key:new String[]{":","()","{}","[]",";","/","=","_","<",">"}){
            TextView control=host.key(key,"mark",()->{
                if(":".equals(key) && !modal.insert){command();return;}
                int first=Math.min(body.getSelectionStart(),body.getSelectionEnd());
                int last=Math.max(body.getSelectionStart(),body.getSelectionEnd());
                String value=key.length()==2?key.substring(0,1)+body.getText().subSequence(first,last)+key.substring(1):key;
                body.getText().replace(first,last,value);modal.mode(true,first+1);
            });
            control.setCompoundDrawables(null,null,null,null);
            host.add(tools,control,46,1);
        }
        for(int i=0;i<tools.getChildCount();i++){
            LinearLayout.LayoutParams lp=(LinearLayout.LayoutParams)tools.getChildAt(i).getLayoutParams();
            lp.width=host.dp(i<4?91:48);lp.weight=0;
        }
        strip.addView(tools);
        host.add(shell,strip,46,0);
        setContentView(shell);
        setCanceledOnTouchOutside(false);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        setOnDismissListener(d->{if(host.editor==this)host.editor=null;});
        body.requestFocus();
        body.post(()->{body.setSelection(Math.max(0,Math.min(doc.cursor,body.length())));status();});
        if(!host.getPreferences(0).getBoolean("codeIntro",false)){
            host.getPreferences(0).edit().putBoolean("codeIntro",true).apply();
            Toast.makeText(host,"Modified Neovim motions · Tap INSERT for Normal mode, hold for commands",Toast.LENGTH_LONG).show();
        }
    }
    void status(){
        if(modal==null || mode==null)return;
        mode.setText(modal.state());
        title.setText((draft.dirty?"● ":"")+draft.file.name);
        Layout layout=body.getLayout();
        if(layout==null)return;
        int at=Math.max(0,body.getSelectionStart()), line=layout.getLineForOffset(at);
        position.setText("LN "+(line+1)+"   COL "+(at-layout.getLineStart(line)+1)+"    "+
            draft.encoding.name()+"    "+(draft.newline.length()==2?"CRLF":"LF"));
    }
    void command(){
        Press.Sheet s=host.new Sheet("COMMAND");
        EditText input=host.input(":w   :q   :wq   :42   :help");
        host.add(s.body,input,48,0);
        Runnable run=()->{
            String cmd=input.getText().toString().trim().replaceFirst("^:","");
            switch(cmd){
            case "w":save();break;
            case "q":cancel();break;
            case "q!":dismiss();break;
            case "wq":case "x":if(draft.dirty){quitAfter=true;save();}else dismiss();break;
            case "version":case "help":
                Press.Sheet help=host.new Sheet("ARIDLIN CODE");
                for(String row:new String[]{"Modified Neovim 0.11.5 motions","Tap mode or press Esc","h j k l   Move    w b e   Word","i a o     Insert    v   Visual","d c y p   Delete change yank paste","dd yy     Lines     u   Undo","gg G      First / last line","/  n      Find / next",":w  :q  :wq    Save / quit"}){
                    help.addText(host.text(row,13,Press.CREAM));
                }
                help.action("BACK","up",()->{});help.show();break;
            default:
                if(cmd.matches("[0-9]{1,7}")){
                    int line=Math.min(body.getLineCount(),Math.max(1,Integer.parseInt(cmd)));
                    if(line>0)modal.mode(false,body.getLayout().getLineStart(line-1));
                }else Toast.makeText(host,"Unknown command",Toast.LENGTH_SHORT).show();
            }
        };
        s.action("RUN","open",run);
        input.setOnEditorActionListener((v,i,e)->{s.dialog.dismiss();run.run();return true;});
        s.show();input.requestFocus();
        s.dialog.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_VISIBLE);
    }
    void toggle(){
        if(search.getVisibility()==View.VISIBLE){
            search.setVisibility(View.GONE);body.requestFocus();
        }else{
            search.setVisibility(View.VISIBLE);query.requestFocus();query.selectAll();
        }
    }
    void indent(){
        int a=body.getSelectionStart(),b=body.getSelectionEnd();
        body.getText().replace(Math.min(a,b),Math.max(a,b),"    ");
        body.requestFocus();
    }
    void next(){
        String needle=query.getText().toString(),text=body.getText().toString();
        if(needle.isEmpty())return;
        int start=text.indexOf(needle,body.getSelectionEnd());
        if(start<0)start=text.indexOf(needle);
        if(start<0){Toast.makeText(host,"No matches",Toast.LENGTH_SHORT).show();return;}
        body.requestFocus();body.setSelection(start,start+needle.length());
    }
    void replace(){
        int a=body.getSelectionStart(),b=body.getSelectionEnd();
        if(b>a && body.getText().subSequence(a,b).toString().contentEquals(query.getText()))
            body.getText().replace(a,b,replacement.getText().toString());
        next();
    }
    public void cancel(){
        if(saving)return;
        if(search.getVisibility()==View.VISIBLE){toggle();return;}
        if(!draft.dirty){dismiss();return;}
        Press.Sheet s=host.new Sheet("UNSAVED CHANGES");
        s.action("KEEP EDITING","up",()->{});
        s.action("SAVE AND EXIT","check",()->{quitAfter=true;save();});
        s.action("DISCARD","trash",this::dismiss);
        s.show();
    }
    public boolean dispatchKeyEvent(KeyEvent e){
        if(e.getAction()==KeyEvent.ACTION_DOWN){
            int k=e.getKeyCode();
            if(saving)return true;
            if(k==KeyEvent.KEYCODE_ESCAPE){
                if(search.getVisibility()==View.VISIBLE)toggle();
                else modal.escape();
                return true;
            }
            if(body.hasFocus() && !modal.insert && !e.isCtrlPressed() && !e.isAltPressed()){
                int ch=e.getUnicodeChar();
                if(k==KeyEvent.KEYCODE_DEL)ch='h';
                if(ch>0){modal.key((char)ch);return true;}
            }
            if(k==KeyEvent.KEYCODE_TAB && body.hasFocus() && !e.isShiftPressed()){indent();return true;}
            if(e.isCtrlPressed()){
                if(k==KeyEvent.KEYCODE_L){command();return true;}
                if(k==KeyEvent.KEYCODE_R && !modal.insert){body.onTextContextMenuItem(android.R.id.redo);return true;}
                if(k==KeyEvent.KEYCODE_S){save();return true;}
                if(k==KeyEvent.KEYCODE_F){toggle();return true;}
                if(k==KeyEvent.KEYCODE_G){next();return true;}
                if(k==KeyEvent.KEYCODE_Y){body.onTextContextMenuItem(android.R.id.redo);return true;}
            }
        }
        return super.dispatchKeyEvent(e);
    }
    Draft retain(){
        draft.text=body.getText().toString();
        draft.cursor=body.getSelectionStart();
        return draft;
    }
    void save(){
        if(saving)return;
        if(!draft.dirty){Toast.makeText(host,"No changes",Toast.LENGTH_SHORT).show();return;}
        saving=true;body.setEnabled(false);
        String text=retain().text;
        host.worker.execute(()->{
            try{
                byte[] contents=text.replace("\n",draft.newline).getBytes(draft.encoding);
                if(contents.length+draft.bom.length>LIMIT)throw new IOException("File exceeds the 1 MiB editor limit.");
                ByteArrayOutputStream bytes=new ByteArrayOutputStream();
                bytes.write(draft.bom);bytes.write(contents);
                byte[] data=bytes.toByteArray();
                Uri uri=draft.file.uri;
                if(!Arrays.equals(draft.source,read(host.resolver,uri)))
                    throw new IOException("The file changed on disk. Copy your edits before reopening.");
                if(Shared.local(uri)){
                    File dest=new Shared.Store(host).file(uri);
                    File tmp=File.createTempFile(".aridlin-", ".tmp",dest.getParentFile());
                    try{
                        try(FileOutputStream file=new FileOutputStream(tmp)){file.write(data);file.getFD().sync();}
                        java.nio.file.Files.move(tmp.toPath(),dest.toPath(),StandardCopyOption.ATOMIC_MOVE,
                            StandardCopyOption.REPLACE_EXISTING);
                    }finally{tmp.delete();}
                }else{
                    try(OutputStream stream=host.resolver.openOutputStream(uri,"rwt")){
                        if(stream==null)throw new IOException("Cannot write this file.");
                        stream.write(data);
                    }
                }
                if(!Arrays.equals(data,read(host.resolver,uri)))throw new IOException("Save verification failed.");
                host.runOnUiThread(()->{
                    draft.source=data;draft.dirty=false;
                    if(!host.isDestroyed()){
                        saving=false;body.setEnabled(true);body.requestFocus();status();
                        host.refresh();if(quitAfter)dismiss();Toast.makeText(host,"Saved",Toast.LENGTH_SHORT).show();
                    }
                });
            }catch(Exception e){
                host.runOnUiThread(()->{if(!host.isDestroyed()){saving=false;quitAfter=false;body.setEnabled(true);host.error(e);}});
            }
        });
    }
}
