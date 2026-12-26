package pl.aridlin.files;

import android.content.*;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import android.database.*;
import android.net.Uri;
import android.os.*;
import android.os.storage.*;
import android.provider.OpenableColumns;
import android.webkit.MimeTypeMap;
import java.io.*;
import java.util.*;

import java.nio.file.LinkOption;

/** Local volumes use direct I/O. Other apps get a read grant for one file at a time. */
public final class Shared extends ContentProvider {
    static final String AUTHORITY="pl.aridlin.files.shared";
    static boolean enabled(Context context){
        if(Build.VERSION.SDK_INT>=30)return Environment.isExternalStorageManager();
        return context.checkSelfPermission(android.Manifest.permission.WRITE_EXTERNAL_STORAGE)==0;
    }
    static boolean local(Uri u){return u!=null && AUTHORITY.equals(u.getAuthority());}
    static Uri uri(File file){
        return new Uri.Builder().scheme("content").authority(AUTHORITY).path(file.getAbsolutePath()).build();
    }
    static Map<File,String> roots(Context context){
        Map<File,String> roots=new LinkedHashMap<>();
        if(!enabled(context))return roots;
        roots.put(Environment.getExternalStorageDirectory(),"Internal storage");
        if(Build.VERSION.SDK_INT>=30){
            for(StorageVolume volume:context.getSystemService(StorageManager.class).getStorageVolumes()){
                File root=volume.getDirectory();
                if(root!=null && !volume.isPrimary())roots.put(root,volume.getDescription(context));
            }
        }else{
            for(File dir:context.getExternalFilesDirs(null)){
                if(dir==null)continue;
                File parent=dir;
                for(int i=0;i<4 && parent!=null;i++)parent=parent.getParentFile();
                if(parent!=null && !"storage".equals(parent.getName()))roots.putIfAbsent(parent,parent.getName());
            }
        }
        return roots;
    }
    static final class Store {
        final Map<File,String> roots;
        Store(Context context){roots=Shared.roots(context);}
        File file(Uri u)throws IOException{
            if(!local(u) || u.getPath()==null)throw new IOException("Unknown location.");
            File f=new File(u.getPath());
            for(File root:roots.keySet()){
                if(f.toPath().startsWith(root.toPath()) && f.getCanonicalFile().equals(f))return f;
            }
            throw new IOException("Check storage access and the connected drive.");
        }
        File child(Uri dir,String name)throws IOException{
            if(name.isEmpty() || name.contains("/") || ".".equals(name) || "..".equals(name))
                throw new IOException("Enter one valid name.");
            File f=new File(file(dir),name);
            if(java.nio.file.Files.exists(f.toPath(),LinkOption.NOFOLLOW_LINKS))throw new IOException("Name already in use: "+name);
            return f;
        }
        ArrayList<Files.Entry> read(Uri parent,boolean children)throws IOException{
            File folder=file(parent);
            File[] files=children?folder.listFiles():new File[]{folder};
            if(files==null || !folder.exists())throw new IOException("Folder unavailable.");
            ArrayList<Files.Entry> items=new ArrayList<>();
            for(File f:files){
                StructStat stat;
                try{stat=Os.lstat(f.getPath());}
                catch(ErrnoException err){
                    if(children && err.errno==OsConstants.ENOENT)continue;
                    throw new IOException("Cannot read "+f.getName(),err);
                }
                if(OsConstants.S_ISLNK(stat.st_mode))continue;
                Files.Entry e=new Files.Entry();
                e.name=roots.getOrDefault(f,f.getName());
                e.uri=uri(f);
                e.type=OsConstants.S_ISDIR(stat.st_mode)?Files.DIR:mime(e.name);
                e.bytes=stat.st_size;
                e.modified=Build.VERSION.SDK_INT>=27?stat.st_mtim.tv_sec*1000+stat.st_mtim.tv_nsec/1000000:f.lastModified();
                e.repo=e.folder() && new File(f,".git").exists();
                items.add(e);
            }
            return items;
        }
        Uri create(Uri parent,String mime,String name)throws IOException{
            File out=child(parent,name);
            if(!(Files.DIR.equals(mime)?out.mkdir():out.createNewFile()))
                throw new IOException("Could not create "+name);
            return uri(out);
        }
        Uri move(Uri source,Uri parent,String name)throws IOException{
            File f=file(source);
            if(roots.containsKey(f))throw new IOException("Choose a file inside the drive.");
            File out=child(parent,name);
            if(out.toPath().startsWith(f.toPath()) || !f.renameTo(out))
                throw new IOException("Cannot move here. Try Copy instead.");
            return uri(out);
        }
        void remove(Uri item)throws IOException{
            File f=file(item);
            if(roots.containsKey(f))throw new IOException("Cannot delete the drive root.");
            // walkFileTree does not follow symbolic links.
            java.nio.file.Files.walkFileTree(f.toPath(),new java.nio.file.SimpleFileVisitor<java.nio.file.Path>(){
                public java.nio.file.FileVisitResult visitFile(java.nio.file.Path p,
                        java.nio.file.attribute.BasicFileAttributes attrs)throws IOException{
                    java.nio.file.Files.delete(p);return java.nio.file.FileVisitResult.CONTINUE;
                }
                public java.nio.file.FileVisitResult postVisitDirectory(java.nio.file.Path p,IOException error)throws IOException{
                    if(error!=null)throw error;
                    java.nio.file.Files.delete(p);return java.nio.file.FileVisitResult.CONTINUE;
                }
            });
        }
    }
    static final String APK="application/vnd.android.package-archive";
    static String type(File f){return f.isDirectory()?Files.DIR:mime(f.getName());}
    static String mime(String name){
        if(name.toLowerCase(Locale.ROOT).endsWith(".apk"))return APK;
        String type=MimeTypeMap.getSingleton().getMimeTypeFromExtension(
            name.substring(name.lastIndexOf('.')+1).toLowerCase(Locale.ROOT));
        return type==null?"application/octet-stream":type;
    }
    public boolean onCreate(){return true;}
    File readable(Uri u)throws FileNotFoundException{
        if(Updates.URI.equals(u))return Updates.apk(getContext());
        try{
            File f=new Store(getContext()).file(u);
            if(f.isFile())return f;
        }catch(IOException ignored){}
        throw new FileNotFoundException();
    }
    public ParcelFileDescriptor openFile(Uri u,String mode)throws FileNotFoundException{
        if(!"r".equals(mode))throw new FileNotFoundException();
        return ParcelFileDescriptor.open(readable(u),ParcelFileDescriptor.MODE_READ_ONLY);
    }
    public String getType(Uri u){
        try{return type(readable(u));}catch(IOException e){return null;}
    }
    public Cursor query(Uri u,String[] cols,String sel,String[] args,String order){
        if(cols==null)cols=new String[]{OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE};
        MatrixCursor c=new MatrixCursor(cols);
        try{
            File f=readable(u);
            MatrixCursor.RowBuilder row=c.newRow();
            for(String col:cols){
                if(OpenableColumns.DISPLAY_NAME.equals(col))row.add(f.getName());
                else if(OpenableColumns.SIZE.equals(col))row.add(f.length());
                else row.add(null);
            }
        }catch(IOException ignored){}
        return c;
    }
    public Uri insert(Uri u,ContentValues v){throw new UnsupportedOperationException();}
    public int update(Uri u,ContentValues v,String s,String[] a){throw new UnsupportedOperationException();}
    public int delete(Uri u,String s,String[] a){throw new UnsupportedOperationException();}
}
