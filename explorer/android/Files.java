package pl.aridlin.files;

import android.app.*;
import android.content.*;
import android.database.Cursor;
import android.graphics.Color;
import android.net.Uri;
import android.os.*;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.text.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.security.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.function.*;

public final class Files extends Press {
    static final int PICK=20;
    static final String DIR=Document.MIME_TYPE_DIR;
    static final String[] COL={Document.COLUMN_DOCUMENT_ID,Document.COLUMN_DISPLAY_NAME,
        Document.COLUMN_MIME_TYPE,Document.COLUMN_SIZE,Document.COLUMN_LAST_MODIFIED};
    static final class Entry {
        Uri uri;
        String name,type;
        long bytes,modified;
        boolean folder(){return DIR.equals(type);}
    }
    final ArrayList<Uri> trail=new ArrayList<>();
    final ArrayList<Entry> entries=new ArrayList<>(), shown=new ArrayList<>();
    final ExecutorService worker=Executors.newSingleThreadExecutor();
    TextView title, status, paste, action, info;
    ListView list;
    EditText filter;
    Entry clip;
    Uri clipParent;
    int order, generation;
    boolean moving, busy, loading, compact;
    ContentResolver resolver;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        fonts();
        compact=getResources().getConfiguration().screenHeightDp<510;
        resolver=getContentResolver();
        LinearLayout shell=box(false);
        shell.setBackgroundColor(PAPER);
        shell.setOnApplyWindowInsetsListener((v,i)->{
            v.setPadding(dp(14)+i.getSystemWindowInsetLeft(),dp(9)+i.getSystemWindowInsetTop(),
                         dp(14)+i.getSystemWindowInsetRight(),dp(10)+i.getSystemWindowInsetBottom());
            return i;
        });
        LinearLayout head=box(true);
        TextView brand=text("ARIDLIN FILES",18,CREAM);
        brand.setTypeface(display);brand.setLetterSpacing(-.045f);
        brand.setCompoundDrawables(new Glyph("mark",LEAF),null,null,null);
        brand.setCompoundDrawablePadding(dp(10));
        add(head,brand,40,2);
        add(head,key("MENU","sort",this::menu),44,1);
        add(shell,head,-2,0);
        title=text("FOLDERS",22,PAPER);
        title.setTypeface(display);title.setLetterSpacing(-.045f);
        title.setPadding(dp(14),0,dp(22),0);
        title.setBackground(new Ink(LEAF,LEAF,true));
        add(shell,title,58,0);
        if(compact){
            head.removeView(brand);
            shell.removeView(title);
            head.addView(title,0,new LinearLayout.LayoutParams(0,dp(44),2));
        }
        LinearLayout nav=box(true);
        add(nav,key("UP","up",this::up),48,1);
        add(nav,key("PLACES","folder",this::places),48,1.35f);
        add(nav,key("ADD","plus",this::pick),48,1);
        add(shell,nav,-2,0);
        filter=input("Filter folder");
        filter.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int a,int b,int c){}
            public void onTextChanged(CharSequence s,int a,int b,int c){applyFilter();}
            public void afterTextChanged(Editable e){}
        });
        filter.setOnEditorActionListener((v,id,e)->{focusList();return true;});
        add(shell,filter,46,0);
        if(compact)filter.setVisibility(View.GONE);
        info=text("",12,MINT);
        add(shell,info,22,0);
        list=new ListView(this);
        list.setSelector(android.R.color.transparent);
        list.setBackground(new Ink(DARK,EDGE,false));
        list.setPadding(dp(6),dp(8),dp(6),dp(8));
        list.setDivider(new android.graphics.drawable.ColorDrawable(EDGE));
        list.setDividerHeight(1);
        list.setAdapter(new Rows());
        list.setOnItemClickListener((v,view,i,id)->open(shown.get(i)));
        list.setOnItemLongClickListener((v,view,i,id)->{options(shown.get(i));return true;});
        list.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> v,View row,int i,long id){repaint();}
            public void onNothingSelected(AdapterView<?> v){repaint();}
        });
        list.setOnFocusChangeListener((v,focus)->repaint());
        add(shell,list,0,1);
        LinearLayout bottom=box(true);
        action=key("OPEN FOLDER","folder",()->{if(here()==null)pick();else createMenu();});
        paste=key("PASTE","copy",this::paste);
        add(bottom,action,50,1.5f);add(bottom,paste,50,1);
        add(shell,bottom,-2,0);
        status=text("",12,LEAF);
        add(shell,status,24,0);
        setContentView(shell);
        if(saved!=null && saved.containsKey("trail")){
            trail.addAll(saved.<Uri>getParcelableArrayList("trail"));
            order=saved.getInt("order");
            if(saved.containsKey("clip") && !saved.getBoolean("busy")){
                clip=new Entry();
                clip.uri=saved.getParcelable("clip");
                clip.name=saved.getString("name");
                clip.type=saved.getString("type");
                clipParent=saved.getParcelable("clipParent");
                moving=saved.getBoolean("move");
            }
        }else if(getIntent().getData()!=null && hasGrant(getIntent().getData()))trail.add(getIntent().getData());
        refresh();
    }
    boolean hasGrant(Uri u){
        for(UriPermission permission:resolver.getPersistedUriPermissions())
            if(root(permission.getUri()).equals(u))return true;
        return false;
    }
    public void onSaveInstanceState(Bundle out){
        super.onSaveInstanceState(out);
        out.putParcelableArrayList("trail",trail);
        out.putInt("order",order);
        if(clip!=null){
            out.putParcelable("clip",clip.uri);
            out.putString("name",clip.name);
            out.putString("type",clip.type);
            out.putParcelable("clipParent",clipParent);
            out.putBoolean("move",moving);
            out.putBoolean("busy",busy);
        }
    }
    public void onDestroy(){worker.shutdown();super.onDestroy();}
    Uri here(){return trail.isEmpty()?null:trail.get(trail.size()-1);}
    void message(String s){status.setText(s);}
    void error(Exception e){
        Sheet s=new Sheet("FILES");
        TextView t=text(e.getMessage()==null?"The provider rejected the action.":e.getMessage(),14,CREAM);
        t.setSingleLine(false);t.setMaxLines(8);s.addText(t);
        s.action("BACK","up",()->{});s.show();
    }
    void pick(){
        startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_WRITE_URI_PERMISSION|
                      Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION),PICK);
    }
    public void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request==PICK && result==RESULT_OK && data!=null && data.getData()!=null){
            try{
                Uri u=data.getData();
                resolver.takePersistableUriPermission(u,data.getFlags()&3);
                trail.clear();trail.add(root(u));refresh();
            }catch(RuntimeException e){error(e);}
        }
    }
    Uri root(Uri tree){return DocumentsContract.buildDocumentUriUsingTree(tree,DocumentsContract.getTreeDocumentId(tree));}
    ArrayList<Entry> read(Uri parent,boolean children)throws IOException{
        ArrayList<Entry> output=new ArrayList<>();
        Uri uri=children?DocumentsContract.buildChildDocumentsUriUsingTree(parent,DocumentsContract.getDocumentId(parent)):parent;
        try(Cursor c=resolver.query(uri,COL,null,null,null)){
            if(c==null)throw new IOException("Folder unavailable.");
            while(c.moveToNext()){
                Entry item=new Entry();
                item.uri=DocumentsContract.buildDocumentUriUsingTree(parent,c.getString(0));
                item.name=c.getString(1);item.type=c.getString(2);item.bytes=c.getLong(3);item.modified=c.getLong(4);
                if(item.name!=null)output.add(item);
            }
        }
        return output;
    }
    void refresh(){
        final Uri parent=here();
        final int request=++generation;
        loading=true;
        entries.clear();filter.setText("");
        action.setText(parent==null?"OPEN FOLDER":"NEW");
        title.setText(parent==null?"PLACES":"…");
        message(busy?"Working…":clip==null?"":(moving?"MOVE   /   ":"COPY   /   ")+clip.name);
        paste.setEnabled(clip!=null && parent!=null && !busy);
        paste.setAlpha(paste.isEnabled()?1f:.45f);
        worker.execute(()->{
            try{
                ArrayList<Entry> found=new ArrayList<>();
                String name="PLACES";
                if(parent==null){
                    for(UriPermission grant:resolver.getPersistedUriPermissions()){
                        try{found.addAll(read(root(grant.getUri()),false));}
                        catch(Exception unavailable){ /* disconnected provider */ }
                    }
                }else{
                    name=read(parent,false).get(0).name;
                    found=read(parent,true);
                }
                final ArrayList<Entry> items=found;
                final String caption=name;
                runOnUiThread(()->{
                    if(isDestroyed() || request!=generation)return;
                    loading=false;entries.addAll(items);title.setText(caption);
                    applyFilter();focusList();
                });
            }catch(Exception e){
                runOnUiThread(()->{
                    if(!isDestroyed() && request==generation){
                        loading=false;
                        if(parent!=null)places();else applyFilter();
                        error(e);
                    }
                });
            }
        });
    }
    void applyFilter(){
        if(list==null)return;
        String query=filter.getText().toString().toLowerCase(Locale.ROOT);
        shown.clear();
        for(Entry item:entries)if(item.name.toLowerCase(Locale.ROOT).contains(query))shown.add(item);
        shown.sort((a,b)->{
            if(a.folder()!=b.folder())return a.folder()?-1:1;
            return order==1?Long.compare(b.bytes,a.bytes):order==2?Long.compare(b.modified,a.modified):
                a.name.compareToIgnoreCase(b.name);
        });
        ((BaseAdapter)list.getAdapter()).notifyDataSetChanged();
        info.setText(loading?"READING…":shown.isEmpty()?(query.isEmpty()?(here()==null?
            "CHOOSE A FOLDER TO BEGIN":"EMPTY FOLDER"):"NO MATCHES"):
            shown.size()+"   /   "+new String[]{"NAME","SIZE","MODIFIED"}[order]);
    }
    void find(){
        filter.setVisibility(View.VISIBLE);
        filter.requestFocus();filter.selectAll();
        ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE))
            .showSoftInput(filter,0);
    }
    void focusList(){
        if(compact && filter.length()==0)filter.setVisibility(View.GONE);
        list.requestFocusFromTouch();
        if(!shown.isEmpty())list.setSelection(0);
        ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE))
            .hideSoftInputFromWindow(filter.getWindowToken(),0);
    }
    void repaint(){
        for(int i=0;i<list.getChildCount();i++){
            int index=i+list.getFirstVisiblePosition();
            list.getChildAt(i).setBackgroundColor(index==list.getSelectedItemPosition() && list.hasFocus()?0xff155835:Color.TRANSPARENT);
        }
    }
    void places(){trail.clear();refresh();}
    void up(){if(!trail.isEmpty()){trail.remove(trail.size()-1);refresh();}}
    public void onBackPressed(){if(filter.length()>0){filter.setText("");focusList();}else if(here()!=null)up();else super.onBackPressed();}
    void open(Entry e){
        if(e.folder()){trail.add(e.uri);refresh();return;}
        try{startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(e.uri,e.type).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));}
        catch(RuntimeException ex){error(ex);}
    }
    void share(Entry e){
        Intent i=new Intent(Intent.ACTION_SEND).setType(e.type).putExtra(Intent.EXTRA_STREAM,e.uri)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setClipData(ClipData.newUri(resolver,e.name,e.uri));
        startActivity(Intent.createChooser(i,e.name));
    }
    void menu(){
        Sheet s=new Sheet("WORKSPACE");
        s.action("FILTER     Ctrl+F","sort",this::find);
        s.action("PLACES     Ctrl+P","folder",this::places);
        s.action("SORT BY "+new String[]{"SIZE","MODIFIED","NAME"}[order],"sort",()->{order=(order+1)%3;applyFilter();});
        s.action("REFRESH    F5","check",this::refresh);
        s.action("NEW WINDOW","open",this::newWindow);
        s.action("KEYBOARD   F1","mark",this::help);
        if(clip!=null)s.action("CLEAR CLIPBOARD","copy",()->{clip=null;refresh();});
        s.show();
    }
    void newWindow(){
        Intent i=new Intent(this,Files.class).addFlags(Intent.FLAG_ACTIVITY_NEW_DOCUMENT|
            Intent.FLAG_ACTIVITY_MULTIPLE_TASK|Intent.FLAG_ACTIVITY_LAUNCH_ADJACENT|Intent.FLAG_ACTIVITY_NEW_TASK);
        if(!trail.isEmpty())i.setData(trail.get(0));
        startActivity(i);
    }
    void help(){
        Sheet s=new Sheet("SHORTCUTS");
        for(String row:new String[]{"J / K    Select next / previous","H / L    Up / open","Space    Actions","Ctrl+K   Menu","Ctrl+P   Places","Ctrl+F   Filter","Ctrl+O   Choose folder","Ctrl+N   New item","Ctrl+T   New window","Ctrl+C / X / V   Copy / cut / paste","F2       Rename","Del      Delete","F5       Refresh"}){
            s.addText(text(row,13,CREAM));
        }
        s.action("BACK","up",()->{});s.show();
    }
    void options(Entry e){
        Sheet s=new Sheet(e.name);
        s.action("OPEN","open",()->open(e));
        if(here()==null){
            s.action("FORGET FOLDER","trash",()->forget(e));s.show();return;
        }
        s.action("COPY","copy",()->take(e,false));
        s.action("CUT","file",()->take(e,true));
        s.action("RENAME","sort",()->name(e,false));
        if(!e.folder()){
            s.action("SHARE","open",()->share(e));
            s.action("SHA-256","check",()->task(()->hash(e.uri)));
        }
        s.action("DELETE","trash",()->remove(e));s.show();
    }
    void forget(Entry e){
        for(UriPermission p:resolver.getPersistedUriPermissions())if(root(p.getUri()).equals(e.uri)){
            resolver.releasePersistableUriPermission(p.getUri(),(p.isReadPermission()?1:0)|(p.isWritePermission()?2:0));
        }
        places();
    }
    void createMenu(){
        if(here()==null){pick();return;}
        Sheet s=new Sheet("NEW");
        s.action("FOLDER","folder",()->name(null,true));
        s.action("TEXT FILE","file",()->name(null,false));s.show();
    }
    void name(Entry entry,boolean folder){
        final Uri parent=here();
        if(parent==null)return;
        Sheet s=new Sheet(entry!=null?"RENAME":folder?"NEW FOLDER":"NEW TEXT FILE");
        EditText edit=input("Name");
        edit.setText(entry!=null?entry.name:folder?"":"Note.txt");edit.selectAll();
        add(s.body,edit,54,0);
        Runnable submit=()->{
            String value=edit.getText().toString();
            if(value.trim().isEmpty() || value.contains("/") || value.equals(".") || value.equals("..")){
                message("Enter a single valid name.");return;
            }
            if(entry!=null && value.equals(entry.name))return;
            task(()->{
                checkName(parent,value);
                Uri done=entry!=null?DocumentsContract.renameDocument(resolver,entry.uri,value):
                    DocumentsContract.createDocument(resolver,parent,folder?DIR:"text/plain",value);
                if(done==null)throw new IOException("Could not save this name.");
                return entry!=null?"Renamed":"Created";
            });
        };
        s.action("APPLY","check",submit);
        edit.setOnEditorActionListener((v,k,event)->{s.dialog.dismiss();submit.run();return true;});
        s.show();edit.requestFocus();
    }
    void remove(Entry e){
        if(here()==null)return;
        Sheet s=new Sheet("PERMANENT DELETE");
        TextView t=text(e.name,15,RED);s.addText(t);
        if(e.folder())s.addText(text("Includes everything inside.",13,CREAM));
        s.action("CANCEL","up",()->{});
        s.action("DELETE","trash",()->task(()->{
            if(!DocumentsContract.deleteDocument(resolver,e.uri))throw new IOException("Delete failed.");
            return "Deleted";
        }));
        s.show();
    }
    void take(Entry item,boolean move){
        if(here()==null || busy)return;
        clipParent=here();clip=item;moving=move;
        message((move?"CUT    /    ":"COPY    /    ")+item.name);
        paste.setEnabled(true);paste.setAlpha(1f);
    }
    void checkName(Uri dir,String name)throws IOException{
        for(Entry item:read(dir,true))if(item.name.equals(name))throw new IOException("Name already in use: "+name);
    }
    void paste(){
        final Uri dest=here(), parent=clipParent;
        final Entry item=clip;
        final boolean move=moving;
        if(item==null || dest==null || busy)return;
        task(()->{
            checkName(dest,item.name);
            if(item.folder() && item.uri.getAuthority().equals(dest.getAuthority()) &&
                (DocumentsContract.getDocumentId(item.uri).equals(DocumentsContract.getDocumentId(dest))
                || DocumentsContract.isChildDocument(resolver,item.uri,dest)))
                throw new IOException("Choose a folder outside the source.");
            if(move){
                if(!item.uri.getAuthority().equals(dest.getAuthority()) ||
                    DocumentsContract.moveDocument(resolver,item.uri,parent,dest)==null)
                    throw new IOException("Move unavailable. Use Copy instead.");
                runOnUiThread(()->clip=null);
                return "Moved";
            }
            copy(item,dest,new HashSet<>());
            return "Copied and verified";
        });
    }
    void copy(Entry item,Uri dest,Set<String> visited)throws Exception{
        if(item.folder() && !visited.add(DocumentsContract.getDocumentId(item.uri)))
            throw new IOException("Recursive folder. Copy stopped.");
        if(item.folder() && visited.size()>128)throw new IOException("Folder is too deep.");
        ArrayList<Entry> children=item.folder()?read(item.uri,true):null;
        Uri out=DocumentsContract.createDocument(resolver,dest,item.type,item.name);
        if(out==null)throw new IOException("Cannot create "+item.name);
        if(item.folder()){
            visited.add(DocumentsContract.getDocumentId(out));
            for(Entry entry:children)copy(entry,out,visited);
            visited.remove(DocumentsContract.getDocumentId(item.uri));
            visited.remove(DocumentsContract.getDocumentId(out));
            return;
        }
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        try(InputStream in=resolver.openInputStream(item.uri);OutputStream os=resolver.openOutputStream(out)){
            byte[] buf=new byte[65536];int n;
            while((n=in.read(buf))!=-1){os.write(buf,0,n);digest.update(buf,0,n);}
        }
        if(!hex(digest.digest()).equals(hash(out)))throw new IOException("Check failed. Incomplete copy: "+item.name);
    }
    String hex(byte[] data){
        StringBuilder s=new StringBuilder();for(byte b:data)s.append(String.format(Locale.ROOT,"%02x",b));return s.toString();
    }
    String hash(Uri path)throws Exception{
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        try(InputStream in=resolver.openInputStream(path)){
            byte[] data=new byte[65536];int n;
            while((n=in.read(data))!=-1)digest.update(data,0,n);
        }
        return hex(digest.digest());
    }
    void task(Callable<String> fn){
        if(busy)return;
        busy=true;message("Working…");
        worker.execute(()->{
            try{
                String result=fn.call();
                runOnUiThread(()->{
                    if(isDestroyed())return;
                    busy=false;refresh();
                    if(result.length()==64){
                        getSystemService(android.content.ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("SHA-256",result));
                        message("SHA-256 copied");
                    }else message(result);
                });
            }catch(Exception e){runOnUiThread(()->{if(!isDestroyed()){busy=false;refresh();error(e);}});}
        });
    }
    @Override public boolean dispatchKeyEvent(KeyEvent event){
        if(event.getAction()!=KeyEvent.ACTION_DOWN || list==null)return super.dispatchKeyEvent(event);
        int k=event.getKeyCode(), pos=list.getSelectedItemPosition();
        Entry file=pos<0 || pos>=shown.size()?null:shown.get(pos);
        if(k==KeyEvent.KEYCODE_F1){help();return true;}
        if(k==KeyEvent.KEYCODE_ESCAPE){filter.setText("");focusList();return true;}
        if(event.isCtrlPressed()){
            if(k==KeyEvent.KEYCODE_F){find();return true;}
            if(k==KeyEvent.KEYCODE_K){menu();return true;}
            if(k==KeyEvent.KEYCODE_P){places();return true;}
            if(k==KeyEvent.KEYCODE_T){newWindow();return true;}
            if(k==KeyEvent.KEYCODE_O){pick();return true;}
            if(k==KeyEvent.KEYCODE_N){createMenu();return true;}
            if(!filter.isFocused()){
                if(k==KeyEvent.KEYCODE_V){paste();return true;}
                if(file!=null && (k==KeyEvent.KEYCODE_C || k==KeyEvent.KEYCODE_X)){take(file,k==KeyEvent.KEYCODE_X);return true;}
            }
        }
        if(k==KeyEvent.KEYCODE_F5){refresh();return true;}
        if(!filter.isFocused() && !event.isCtrlPressed()){
            if(k==KeyEvent.KEYCODE_SLASH){find();return true;}
            if(k==KeyEvent.KEYCODE_H || k==KeyEvent.KEYCODE_DPAD_LEFT || k==KeyEvent.KEYCODE_DEL){up();return true;}
            if(k==KeyEvent.KEYCODE_J || k==KeyEvent.KEYCODE_K){
                list.requestFocus();
                if(!shown.isEmpty())list.setSelection(Math.max(0,Math.min(shown.size()-1,pos+(k==KeyEvent.KEYCODE_J?1:-1))));
                return true;
            }
            if(file!=null && list.hasFocus()){
                if(k==KeyEvent.KEYCODE_L || k==KeyEvent.KEYCODE_DPAD_RIGHT){open(file);return true;}
                if(k==KeyEvent.KEYCODE_SPACE){options(file);return true;}
                if(k==KeyEvent.KEYCODE_F2){name(file,false);return true;}
                if(k==KeyEvent.KEYCODE_FORWARD_DEL){remove(file);return true;}
            }
        }
        return super.dispatchKeyEvent(event);
    }
    final class Rows extends BaseAdapter {
        public int getCount(){return shown.size();}
        public Object getItem(int i){return shown.get(i);}
        public long getItemId(int i){return i;}
        public View getView(int i,View recycled,ViewGroup parent){
            Entry e=shown.get(i);
            LinearLayout row=box(true);
            row.setPadding(dp(9),0,dp(7),0);
            TextView title=text(e.name,14,CREAM);
            title.setTypeface(mono);
            title.setCompoundDrawables(new Glyph(e.folder()?"folder":"file",LEAF),null,null,null);
            title.setCompoundDrawablePadding(dp(10));
            add(row,title,54,1);
            TextView meta=text(e.folder()?"›":android.text.format.Formatter.formatShortFileSize(Files.this,e.bytes),e.folder()?19:11,MINT);
            row.addView(meta);
            TextView more=text("···",17,LEAF);
            more.setGravity(Gravity.CENTER);
            more.setContentDescription("Actions for "+e.name);
            more.setOnClickListener(v->options(e));
            more.setFocusable(false);
            row.addView(more,new LinearLayout.LayoutParams(dp(48),dp(52)));
            if(list.hasFocus() && list.getSelectedItemPosition()==i)row.setBackgroundColor(0xff155835);
            return row;
        }
    }
}
