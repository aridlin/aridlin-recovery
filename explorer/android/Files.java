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
        long bytes,modified,total,free;
        String badge;
        boolean repo;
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
    boolean moving, busy, loading, compact, access;
    Uri sorted;
    ContentResolver resolver;
    TextDesk editor;

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        fonts();
        compact=getResources().getConfiguration().screenHeightDp<510;
        resolver=getContentResolver();
        previews=new Previews(resolver);dense=getPreferences(0).getBoolean("dense",false);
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
        viewButton=tool("list","Toggle compact rows",()->{
            dense=!dense;getPreferences(0).edit().putBoolean("dense",dense).apply();
            ((BaseAdapter)list.getAdapter()).notifyDataSetChanged();
        });
        tabButton=key("1","copy",this::tabMenu);
        tabButton.setContentDescription("Tabs");
        LinearLayout.LayoutParams tabSize=new LinearLayout.LayoutParams(dp(64),dp(48));
        tabSize.leftMargin=dp(6);
        head.addView(tabButton,tabSize);
        fixed(head,viewButton);
        fixed(head,tool("mark","Workspace menu",this::menu));
        add(shell,head,-2,0);
        LinearLayout nav=compact?head:box(true);
        if(compact)head.removeView(brand);
        upButton=tool("up","Parent folder",this::up);
        fixed(nav,upButton);
        title=text("PLACES",20,PAPER);
        title.setTypeface(display);title.setLetterSpacing(-.04f);
        title.setPadding(dp(13),0,dp(22),0);
        title.setBackground(new Ink(LEAF,LEAF,true));
        title.setCompoundDrawablePadding(dp(9));
        title.setOnClickListener(v->ancestors());
        title.setTooltipText("Location and pins");
        add(nav,title,48,3);
        sortButton=tool("sort","Sort by",this::sortMenu);
        fixed(nav,sortButton);
        if(!compact)add(shell,nav,-2,0);
        filter=input("Filter folder");
        filter.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int a,int b,int c){}
            public void onTextChanged(CharSequence s,int a,int b,int c){applyFilter();}
            public void afterTextChanged(Editable e){}
        });
        filter.setOnEditorActionListener((v,id,e)->{focusList();return true;});
        add(shell,filter,46,0);
        filter.setVisibility(View.GONE);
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
        action=key("OPEN FOLDER","folder",()->{if(here()!=null)createMenu();else if(!access)requestStorage();else pick();});
        paste=key("PASTE","copy",this::paste);
        placesButton=tool("home","Places",this::places);
        fixed(bottom,placesButton);
        searchButton=tool("search","Find in folder",()->{
            if(filter.getVisibility()==View.VISIBLE){filter.setText("");focusList();}else find();
        });
        fixed(bottom,searchButton);
        add(bottom,action,48,1);add(bottom,paste,48,1);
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
        access=Shared.enabled(this);
        if(saved!=null && saved.containsKey("tabs")){
            tabs.addAll(saved.<Bundle>getParcelableArrayList("tabs"));
            selectTab(saved.getInt("selectedTab"));
        }else{
            tabs.add(new Bundle());refresh();
        }
        Object retained=getLastNonConfigurationInstance();
        if(retained instanceof TextDesk.Draft)showEditor((TextDesk.Draft)retained);
        if(!access && !getPreferences(0).getBoolean("asked",false))requestStorage();
    }
    void requestStorage(){
        getPreferences(0).edit().putBoolean("asked",true).apply();
        if(Build.VERSION.SDK_INT<30){
            requestPermissions(new String[]{android.Manifest.permission.READ_EXTERNAL_STORAGE,
                android.Manifest.permission.WRITE_EXTERNAL_STORAGE},21);
            return;
        }
        try{
            startActivity(new Intent(android.provider.Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                Uri.parse("package:"+getPackageName())));
        }catch(ActivityNotFoundException e){
            try{startActivity(new Intent(android.provider.Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION));}
            catch(ActivityNotFoundException unavailable){error(unavailable);}
        }
    }
    public void onResume(){
        super.onResume();checkAccess();
    }
    public void onRequestPermissionsResult(int code,String[] names,int[] results){
        super.onRequestPermissionsResult(code,names,results);checkAccess();
    }
    void checkAccess(){
        boolean enabled=Shared.enabled(this);
        if(enabled!=access){
            access=enabled;
            if(!access && clip!=null && Shared.local(clip.uri))clip=null;
            places();
        }
    }
    boolean hasGrant(Uri u){
        if(Shared.local(u))return Shared.roots(this).keySet().stream().anyMatch(f->Shared.uri(f).equals(u));
        for(UriPermission permission:resolver.getPersistedUriPermissions())
            if(root(permission.getUri()).equals(u))return true;
        return false;
    }
    public void onSaveInstanceState(Bundle out){
        super.onSaveInstanceState(out);
        snapshot();
        out.putParcelableArrayList("tabs",tabs);
        out.putInt("selectedTab",selectedTab);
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
    public Object onRetainNonConfigurationInstance(){return editor==null?null:editor.retain();}
    public void onDestroy(){
        if(editor!=null)editor.dismiss();
        previews.close();worker.shutdown();super.onDestroy();
    }
    void showEditor(TextDesk.Draft draft){
        if(!isDestroyed() && !isFinishing() && editor==null){
            editor=new TextDesk(this,draft);editor.show();
        }
    }
    void edit(Entry e){
        worker.execute(()->{
            try{
                TextDesk.Draft draft=TextDesk.load(resolver,e);
                runOnUiThread(()->showEditor(draft));
            }catch(Exception error){runOnUiThread(()->{if(!isDestroyed())error(error);});}
        });
    }
    Uri here(){return trail.isEmpty()?null:trail.get(trail.size()-1);}
    void message(String s){status.setText(s);status.setVisibility(s.isEmpty()?View.GONE:View.VISIBLE);}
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
        if(Shared.local(parent))return new Shared.Store(this).read(parent,children);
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
        tabButton.setText(Integer.toString(tabs.size()));
        tabButton.setContentDescription("Tabs, "+(selectedTab+1)+" of "+tabs.size());
        Bundle state=restoreTab;
        restoreTab=null;
        loading=true;
        entries.clear();filter.setText("");
        action.setText(parent==null?(access?"ADD FOLDER":"ALLOW ACCESS"):"NEW");
        title.setText(parent==null?"Places":"…");
        title.setCompoundDrawables(new Glyph(parent==null?"home":"folder",PAPER),null,null,null);
        placesButton.setVisibility(parent==null?View.GONE:View.VISIBLE);
        upButton.setVisibility(parent==null?View.GONE:View.VISIBLE);
        sortButton.setVisibility(parent==null?View.GONE:View.VISIBLE);
        paste.setVisibility(parent!=null && clip!=null?View.VISIBLE:View.GONE);
        message(busy?"Working…":clip==null?"":(moving?"MOVE   /   ":"COPY   /   ")+clip.name);
        paste.setEnabled(clip!=null && parent!=null && !busy);
        paste.setAlpha(paste.isEnabled()?1f:.45f);
        worker.execute(()->{
            try{
                ArrayList<Entry> found=new ArrayList<>();
                String name="Places";
                if(parent==null){
                    Shared.Store volumes=new Shared.Store(this);
                    for(File volume:volumes.roots.keySet()){
                        try{
                            Entry drive=volumes.read(Shared.uri(volume),false).get(0);
                            drive.total=volume.getTotalSpace();drive.free=volume.getUsableSpace();found.add(drive);
                        }
                        catch(IOException unavailable){ /* volume was removed */ }
                    }
                    shortcuts(volumes,found);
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
                    if(parent!=null){
                        Entry location=new Entry();location.name=caption;location.type=DIR;
                        title.setCompoundDrawables(new Glyph(glyph(location),PAPER),null,null,null);
                    }
                    if(!Objects.equals(sorted,parent)){
                        order=caption.matches("(?i)downloads?|documents")?2:0;
                        sorted=parent;
                    }
                    applyFilter();focusList();
                    if(state!=null){
                        String query=state.getString("query","");
                        if(!query.isEmpty()){
                            filter.setVisibility(View.VISIBLE);filter.setText(query);
                        }
                        list.setSelectionFromTop(state.getInt("top"),state.getInt("offset"));
                    }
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
        if(here()!=null)shown.sort((a,b)->{

            if(order!=2 && a.folder()!=b.folder())return a.folder()?-1:1;
            return order==1?Long.compare(b.bytes,a.bytes):order==2?Long.compare(b.modified,a.modified):
                a.name.compareToIgnoreCase(b.name);
        });
        ((BaseAdapter)list.getAdapter()).notifyDataSetChanged();
        info.setText(loading?"READING…":shown.isEmpty()?(query.isEmpty()?(here()==null?
            "ALLOW STORAGE OR ADD A FOLDER":"EMPTY FOLDER"):"NO MATCHES"):
            here()==null?"STORAGE   /   "+shown.size()+" LOCATIONS":
            shown.size()+" ITEMS   /   "+new String[]{"NAME ↑","SIZE ↓","MODIFIED ↓"}[order]);
    }
    void find(){
        filter.setVisibility(View.VISIBLE);
        filter.requestFocus();filter.selectAll();
        ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE))
            .showSoftInput(filter,0);
    }
    void focusList(){
        if(filter.length()==0)filter.setVisibility(View.GONE);
        list.requestFocusFromTouch();
        if(!shown.isEmpty())list.setSelection(0);
        ((android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE))
            .hideSoftInputFromWindow(filter.getWindowToken(),0);
    }
    void repaint(){
        for(int i=0;i<list.getChildCount();i++){
            int index=i+list.getFirstVisiblePosition();
            ((Cell)list.getChildAt(i)).highlight(index);
        }
    }
    void places(){trail.clear();refresh();}
    void up(){if(!trail.isEmpty()){trail.remove(trail.size()-1);refresh();}}
    public void onBackPressed(){if(filter.getVisibility()==View.VISIBLE){filter.setText("");focusList();}else if(here()!=null)up();else super.onBackPressed();}
    void open(Entry e){
        if(e.folder()){
            if(here()==null && e.badge!=null){
                File folder=new File(e.uri.getPath());
                for(File root:Shared.roots(this).keySet())if(folder.toPath().startsWith(root.toPath())){
                    trail.add(Shared.uri(root));
                    for(java.nio.file.Path part:root.toPath().relativize(folder.toPath())){
                        root=new File(root,part.toString());trail.add(Shared.uri(root));
                    }
                    refresh();return;
                }
            }
            trail.add(e.uri);refresh();return;
        }
        if((e.type!=null && e.type.startsWith("text/")) ||
            e.name.matches("(?i).*\\.(md|txt|log|ini|conf|yaml|yml|json|xml|csv|java|py|js|css|toml|sh|kt|c|cpp|h|hpp|ts|jsx|tsx|go|rs|rb|lua|sql|cs|php|dart|gradle|vim|ps1)$")){
            edit(e);return;
        }
        external(e);
    }
    void external(Entry e){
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
        s.action(access?"STORAGE ACCESS":"ALLOW ALL FILES","folder",this::requestStorage);
        s.action("FILTER     Ctrl+F","sort",this::find);
        s.action("PLACES     Ctrl+P","folder",this::places);
        if(here()!=null)s.action("SORT BY","sort",this::sortMenu);
        s.action("REFRESH    F5","check",this::refresh);
        s.action("TABS","copy",this::tabMenu);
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
        for(String row:new String[]{"J / K    Select next / previous","H / L    Up / open","Space    Actions","Ctrl+K   Menu","Ctrl+P   Places","Ctrl+F   Filter","Ctrl+O   Choose folder","Ctrl+N   New item","Ctrl+T / W   New / close tab","Ctrl+Tab   Switch tab","Ctrl+C / X / V   Copy / cut / paste","F2       Rename","F4       Edit text","Del      Delete","F5       Refresh"}){
            s.addText(text(row,13,CREAM));
        }
        s.action("BACK","up",()->{});s.show();
    }
    void options(Entry e){
        Sheet s=new Sheet(e.name);
        s.action("OPEN","open",()->open(e));
        s.action("DETAILS","info",()->details(e));
        if(e.folder() && Shared.local(e.uri) && e.total==0)
            s.action(pins().contains(e.uri.toString())?"UNPIN":"PIN TO PLACES","pin",()->pin(e.uri));
        if(here()==null){
            if(!Shared.local(e.uri))s.action("FORGET FOLDER","trash",()->forget(e));
            s.show();return;
        }
        if(e.folder())s.action("OPEN IN NEW TAB","folder",()->{
            snapshot();
            Bundle tab=new Bundle();
            ArrayList<Uri> next=new ArrayList<>(trail);
            next.add(e.uri);tab.putParcelableArrayList("path",next);
            tab.putInt("sort",e.name.matches("(?i)downloads?|documents")?2:0);
            tabs.add(tab);selectTab(tabs.size()-1);
        });
        s.action("COPY","copy",()->take(e,false));
        s.action("CUT","file",()->take(e,true));
        s.action("RENAME","sort",()->name(e,false));
        if(!e.folder()){
            s.action("EDIT TEXT    F4","file",()->edit(e));
            s.action("OPEN WITH","open",()->external(e));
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
                Uri done;
                if(entry==null)done=create(parent,folder?DIR:"text/plain",value);
                else if(Shared.local(parent))done=new Shared.Store(this).move(entry.uri,parent,value);
                else done=DocumentsContract.renameDocument(resolver,entry.uri,value);
                if(done==null)throw new IOException("Could not save this name.");
                if(entry==null && !folder)runOnUiThread(()->{
                    if(isDestroyed())return;
                    Entry file=new Entry();file.uri=done;file.type="text/plain";file.name=value;edit(file);
                });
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
            if(Shared.local(e.uri))new Shared.Store(this).remove(e.uri);
            else if(!DocumentsContract.deleteDocument(resolver,e.uri))throw new IOException("Delete failed.");
            return "Deleted";
        }));
        s.show();
    }
    void take(Entry item,boolean move){
        if(here()==null || busy)return;
        clipParent=here();clip=item;moving=move;
        message((move?"CUT    /    ":"COPY    /    ")+item.name);
        paste.setVisibility(View.VISIBLE);paste.setEnabled(true);paste.setAlpha(1f);
    }
    Uri create(Uri parent,String type,String name)throws IOException{
        if(Shared.local(parent))return new Shared.Store(this).create(parent,type,name);
        return DocumentsContract.createDocument(resolver,parent,type,name);
    }
    String identity(Uri item){
        if(Shared.local(item))return item.toString();
        return item.getAuthority()+"/"+DocumentsContract.getDocumentId(item);
    }
    void checkName(Uri dir,String name)throws IOException{
        if(Shared.local(dir)){new Shared.Store(this).child(dir,name);return;}
        for(Entry item:read(dir,true))if(item.name.equals(name))throw new IOException("Name already in use: "+name);
    }
    void paste(){
        final Uri dest=here(), parent=clipParent;
        final Entry item=clip;
        final boolean move=moving;
        if(item==null || dest==null || busy)return;
        task(()->{
            checkName(dest,item.name);
            boolean same=item.uri.getAuthority().equals(dest.getAuthority());
            if(item.folder() && same){
                boolean inside;
                if(Shared.local(dest)){
                    Shared.Store store=new Shared.Store(this);
                    inside=store.file(dest).toPath().startsWith(store.file(item.uri).toPath());
                }else inside=identity(item.uri).equals(identity(dest)) ||
                    DocumentsContract.isChildDocument(resolver,item.uri,dest);
                if(inside)throw new IOException("Choose a folder outside the source.");
            }
            if(move){
                if(!same)throw new IOException("Use Copy between providers.");
                if(Shared.local(dest))new Shared.Store(this).move(item.uri,dest,item.name);
                else if(DocumentsContract.moveDocument(resolver,item.uri,parent,dest)==null)
                    throw new IOException("Move unavailable. Use Copy instead.");
                runOnUiThread(()->clip=null);
                return "Moved";
            }
            copy(item,dest,new HashSet<>());
            return "Copied and verified";
        });
    }
    void copy(Entry item,Uri dest,Set<String> visited)throws Exception{
        if(item.folder() && !visited.add(identity(item.uri)))
            throw new IOException("Recursive folder. Copy stopped.");
        if(item.folder() && visited.size()>128)throw new IOException("Folder is too deep.");
        ArrayList<Entry> children=item.folder()?read(item.uri,true):null;
        Uri out=create(dest,item.type,item.name);
        if(out==null)throw new IOException("Cannot create "+item.name);
        if(item.folder()){
            visited.add(identity(out));
            for(Entry entry:children)copy(entry,out,visited);
            visited.remove(identity(item.uri));
            visited.remove(identity(out));
            return;
        }
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        try(InputStream in=resolver.openInputStream(item.uri);OutputStream os=Shared.local(out)?new FileOutputStream(new Shared.Store(this).file(out)):resolver.openOutputStream(out)){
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
            if(k==KeyEvent.KEYCODE_T){newTab();return true;}
            if(k==KeyEvent.KEYCODE_W){closeTab();return true;}
            if(k==KeyEvent.KEYCODE_TAB){switchTab((selectedTab+(event.isShiftPressed()?-1:1)+tabs.size())%tabs.size());return true;}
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
                if(k==KeyEvent.KEYCODE_F4 && !file.folder()){edit(file);return true;}
                if(k==KeyEvent.KEYCODE_F2){name(file,false);return true;}
                if(k==KeyEvent.KEYCODE_FORWARD_DEL){remove(file);return true;}
            }
        }
        return super.dispatchKeyEvent(event);
    }
    // Keep each trail and list position together so rotation and tab changes use
    // the same restoration path. Only the active folder has a running scan.
    final ArrayList<Bundle> tabs=new ArrayList<>();
    int selectedTab;
    TextView tabButton;
    Bundle restoreTab;

    void snapshot(){
        if(loading && tabs.get(selectedTab).containsKey("path") && Objects.equals(tabs.get(selectedTab).getParcelableArrayList("path"),trail))return;
        Bundle tab=tabs.get(selectedTab);
        tab.putParcelableArrayList("path",new ArrayList<>(trail));
        tab.putInt("sort",order);
        tab.putString("query",filter.getText().toString());
        tab.putInt("top",list.getFirstVisiblePosition());
        tab.putInt("offset",list.getChildCount()==0?0:list.getChildAt(0).getTop()-list.getPaddingTop());
        tab.putString("title",title.getText().toString());
    }
    void selectTab(int index){
        selectedTab=index;
        Bundle tab=tabs.get(index);
        trail.clear();
        if(tab.containsKey("path"))trail.addAll(tab.<Uri>getParcelableArrayList("path"));
        sorted=here();
        order=tab.getInt("sort");
        restoreTab=tab;
        refresh();
    }
    void switchTab(int index){
        snapshot();
        selectTab(index);
    }
    void newTab(){
        snapshot();
        tabs.add(new Bundle());
        selectTab(tabs.size()-1);
    }
    void closeTab(){
        if(tabs.size()<2)return;
        tabs.remove(selectedTab);
        selectTab(Math.min(selectedTab,tabs.size()-1));
    }
    void tabMenu(){
        snapshot();
        Sheet s=new Sheet("TABS");
        s.action("NEW TAB     Ctrl+T","plus",this::newTab);
        for(int i=0;i<tabs.size();i++){
            int index=i;
            String name=tabs.get(i).getString("title","Places");
            s.action((i+1)+"   /   "+name,i==selectedTab?"check":"folder",()->switchTab(index));
        }
        if(tabs.size()>1)s.action("CLOSE CURRENT TAB","trash",this::closeTab);
        s.show();
    }
    TextView upButton,searchButton,viewButton,placesButton,sortButton;
    Previews previews;
    boolean dense;
    TextView tool(String symbol,String description,Runnable run){
        TextView t=key("",symbol,run);
        t.setContentDescription(description);t.setTooltipText(description);
        t.setCompoundDrawablePadding(0);t.setPadding(dp(15),0,0,0);
        return t;
    }
    void fixed(LinearLayout row,View v){
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(dp(48),dp(48));
        if(row.getChildCount()>0)lp.leftMargin=dp(6);
        row.addView(v,lp);
    }
    String size(long n){return android.text.format.Formatter.formatShortFileSize(this,n);}
    String date(Entry e){return e.modified>0?android.text.format.DateFormat.format("dd MMM yy HH:mm",e.modified).toString():"";}
    String kind(Entry e){
        if(e.folder())return e.repo?"GIT":"FOLDER";
        int pos=e.name.lastIndexOf('.');
        return pos>0 && pos<e.name.length()-1 && e.name.length()-pos<=9?
            e.name.substring(pos+1).toUpperCase(Locale.ROOT):"FILE";
    }
    String glyph(Entry e){
        if(e.repo)return "code";
        if(e.folder()){
            switch(e.name.toLowerCase(Locale.ROOT)){
            case "downloads":case "download":return "download";
            case "pictures":case "dcim":case "camera":return "image";
            case "movies": case "videos":return "video";
            case "music":return "music";
            case "documents":return "file";
            case ".git":case "src":return "code";
            default:return "folder";
            }
        }
        if(e.type!=null){
            if(e.type.startsWith("image/"))return "image";
            if(e.type.startsWith("video/"))return "video";
            if(e.type.startsWith("audio/"))return "music";
        }
        return "file";
    }
    Set<String> pins(){return new LinkedHashSet<>(getPreferences(0).getStringSet("pins",Collections.emptySet()));}
    void pin(Uri u){
        Set<String> values=pins();
        if(!values.remove(u.toString()))values.add(u.toString());
        getPreferences(0).edit().putStringSet("pins",values).apply();
        if(here()==null)refresh();
        else Toast.makeText(this,values.contains(u.toString())?"Pinned to Places":"Unpinned",Toast.LENGTH_SHORT).show();
    }
    void shortcuts(Shared.Store store,ArrayList<Entry> found){
        Set<String> saved=pins();
        Set<String> links=new LinkedHashSet<>(saved);
        for(String name:new String[]{"Download","Documents","DCIM","Pictures","Movies","Music"})
            links.add(Shared.uri(new File(Environment.getExternalStorageDirectory(),name)).toString());
        for(String path:links){
            try{
                Uri u=Uri.parse(path);
                if(!Shared.local(u) || !store.file(u).isDirectory() || store.roots.containsKey(store.file(u)))continue;
                Entry entry=store.read(u,false).get(0);
                entry.badge=saved.contains(path)?"PINNED":"Internal storage  /  "+entry.name;
                found.add(entry);
            }catch(Exception missing){ /* disconnected drive */ }
        }
    }
    void ancestors(){
        if(here()==null){menu();return;}
        Sheet s=new Sheet("LOCATION");
        s.action("PLACES","home",this::places);
        for(int i=0;i<trail.size();i++){
            int length=i+1;
            String name=trail.get(i).getLastPathSegment();
            s.action(name==null?"/":name,"folder",()->{trail.subList(length,trail.size()).clear();refresh();});
        }
        if(Shared.local(here()))s.action(pins().contains(here().toString())?"UNPIN":"PIN TO PLACES","pin",()->pin(here()));
        s.show();
    }
    void sortMenu(){
        Sheet s=new Sheet("SORT BY");
        String[] names={"NAME    A–Z","SIZE    LARGEST FIRST","DATE    NEWEST FIRST"};
        for(int i=0;i<names.length;i++){
            int n=i;s.action(names[i],n==order?"check":"sort",()->{order=n;applyFilter();focusList();});
        }
        s.show();
    }
    void details(Entry e){
        Sheet s=new Sheet("DETAILS");
        ImageView image=new ImageView(this);
        image.setVisibility(View.GONE);
        image.setScaleType(ImageView.ScaleType.FIT_CENTER);
        add(s.body,image,210,0);previews.bind(image,e,960);
        String path=Shared.local(e.uri)?e.uri.getPath():e.uri.toString();
        for(String line:new String[]{e.name,e.folder()?kind(e):e.type,
                e.total>0?size(e.free)+" free of "+size(e.total):e.folder()?"":String.format(Locale.getDefault(),"%,d bytes",e.bytes),
                date(e),path}){
            if(line==null || line.isEmpty())continue;
            TextView t=text(line,14,line.equals(e.name)?LEAF:CREAM);t.setSingleLine(false);
            t.setEllipsize(null);t.setTextIsSelectable(true);s.addText(t);
        }
        s.action("COPY PATH","copy",()->getSystemService(android.content.ClipboardManager.class).setPrimaryClip(ClipData.newPlainText(e.name,path)));
        s.action("OPEN","open",()->open(e));
        if(!e.folder())s.action("SHARE","open",()->share(e));
        s.show();
    }
    final class Drive extends View {
        Entry entry;
        final android.graphics.Paint ink=new android.graphics.Paint(1);
        Drive(){super(Files.this);}
        protected void onDraw(android.graphics.Canvas c){
            int w=getWidth(),h=getHeight();
            int slots=32, step=w/slots;
            for(int i=0;i<slots;i++){
                ink.setColor(i*entry.total/slots<entry.total-entry.free?PAPER:0x44216c41);
                c.drawRect(i*step,0,i*step+step-dp(2),h,ink);
            }
        }
    }
    final class Cell extends LinearLayout {
        final ImageView art=new ImageView(Files.this);
        final TextView name=text("",15,CREAM),meta=text("",11,MINT),more=text("•••",15,LEAF);
        final Drive gauge=new Drive();
        Entry file;
        Cell(){
            super(Files.this);
            setPadding(dp(9),0,0,0);setGravity(Gravity.CENTER_VERTICAL);
            addView(art,new LinearLayout.LayoutParams(dp(46),dp(46)));
            LinearLayout body=box(false);
            body.setPadding(dp(6),dp(8),0,dp(8));
            body.addView(name);body.addView(meta);
            Files.this.add(body,gauge,7,0);Files.this.add(this,body,-2,1);
            more.setGravity(Gravity.CENTER);more.setOnClickListener(v->options(file));more.setFocusable(false);
            fixed(this,more);
            art.setOnClickListener(v->details(file));art.setFocusable(false);
        }
        void bind(Entry e,int i){
            file=e;
            boolean drive=e.total>0;
            boolean small=dense && !drive;
            setMinimumHeight(dp(drive?100:small?50:68));
            name.setText(e.name);
            name.setTypeface(drive?display:bold);name.setTextSize(drive?18:14);
            meta.setTextColor(drive?PAPER:MINT);name.setTextColor(drive?PAPER:CREAM);more.setTextColor(drive?PAPER:LEAF);
            String date=date(e);
            meta.setText(drive?size(e.free)+" FREE  /  "+size(e.total):e.badge!=null?e.badge:
                kind(e)+(e.folder()?"":"  /  "+size(e.bytes))+(date.isEmpty()?"":"  /  "+date));
            meta.setVisibility(small?GONE:VISIBLE);
            gauge.entry=e;gauge.setVisibility(drive?VISIBLE:GONE);gauge.invalidate();
            art.setContentDescription("Details for "+e.name);
            art.setBackground(new Ink(drive?PAPER:0xff06311c,drive?PAPER:EDGE,false));
            art.setScaleType(ImageView.ScaleType.CENTER_CROP);
            art.setPadding(dp(10),dp(10),dp(10),dp(10));
            art.setImageDrawable(new Glyph(drive?"drive":glyph(e),LEAF));
            int edge=dp(small?36:46);
            art.getLayoutParams().height=art.getLayoutParams().width=edge;
            previews.bind(art,e,192);
            more.setContentDescription("Actions for "+e.name);
            highlight(i);
        }
        void highlight(int i){
            boolean selected=list.hasFocus() && list.getSelectedItemPosition()==i;
            if(file.total>0)setBackground(new Ink(selected?CREAM:LEAF,LEAF,false));
            else setBackgroundColor(selected?0xff155835:Color.TRANSPARENT);
        }
    }
    final class Rows extends BaseAdapter {
        public int getCount(){return shown.size();}
        public Object getItem(int i){return shown.get(i);}
        public long getItemId(int i){return i;}
        public View getView(int i,View recycled,ViewGroup parent){
            Cell row=recycled instanceof Cell?(Cell)recycled:new Cell();
            row.bind(shown.get(i),i);
            return row;
        }
    }
}
