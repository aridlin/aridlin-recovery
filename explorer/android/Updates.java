package pl.aridlin.files;

import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import java.io.*;
import java.net.URL;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.net.ssl.HttpsURLConnection;
import org.json.*;

final class Updates {
    private static final String REPO="aridlin/aridlin-recovery";
    private static final String NAME="Aridlin-Files-Android.apk";
    private static final AtomicBoolean running=new AtomicBoolean();
    static final Uri URI=Uri.parse("content://"+Shared.AUTHORITY+"/updates/"+NAME);

    static File apk(Context context){return new File(context.getCacheDir(),NAME);}

    static void menu(Files f){
        SharedPreferences prefs=f.getPreferences(0);
        boolean enabled=prefs.getBoolean("autoUpdate",true);
        Press.Sheet s=f.new Sheet("UPDATES");
        s.action("CHECK FOR UPDATES","download",()->check(f,true));
        s.action("AUTO-UPDATE    "+(enabled?"ON":"OFF"),enabled?"check":"close",()->{
            prefs.edit().putBoolean("autoUpdate",!enabled).apply();
            menu(f);
        });
        s.show();
    }

    static void check(Files f,boolean manual){
        SharedPreferences prefs=f.getPreferences(0);
        long now=System.currentTimeMillis(),elapsed=now-prefs.getLong("lastUpdate",0);
        if(!manual && (!prefs.getBoolean("autoUpdate",true) || (elapsed>=0 && elapsed<86400000)))return;
        if(!running.compareAndSet(false,true)){
            if(manual)f.message("Already checking for updates.");
            return;
        }
        prefs.edit().putLong("lastUpdate",now).apply();
        if(manual)f.message("Checking for updates…");
        new Thread(()->{
            try{
                String version=stage(f);
                f.runOnUiThread(()->{
                    if(f.isFinishing() || f.isDestroyed())return;
                    if(version==null){
                        if(manual)f.message("Files is up to date.");
                        return;
                    }
                    f.message("");
                    Press.Sheet s=f.new Sheet("FILES    /    "+version);
                    s.action("INSTALL UPDATE","package",()->{
                        try{
                            f.startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(URI,Shared.APK)
                                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));
                        }catch(RuntimeException e){f.error(e);}
                    });
                    s.action("LATER","up",()->{});
                    s.show();
                });
            }catch(Exception e){
                if(manual)f.runOnUiThread(()->{
                    if(!f.isFinishing() && !f.isDestroyed()){f.message("");f.error(e);}
                });
            }finally{running.set(false);}
        },"Files updates").start();
    }

    private static long version(String v){
        if(!v.matches("[0-9]{1,6}\\.[0-9]{1,6}\\.[0-9]{1,6}"))return -1;
        long n=0;
        for(String part:v.split("\\."))n=n*1000000+Long.parseLong(part);
        return n;
    }

    private static long fetch(String url,OutputStream out,long limit) throws IOException {
        HttpsURLConnection c=(HttpsURLConnection)new URL(url).openConnection();
        c.setRequestProperty("User-Agent","Aridlin-Files");
        c.setConnectTimeout(15000);
        c.setReadTimeout(25000);
        long size=0;
        try(InputStream in=c.getInputStream()){
            byte[] buf=new byte[32768];
            int n;
            while((n=in.read(buf))!=-1){
                size+=n;
                if(size>limit)throw new IOException("Unexpected download size.");
                out.write(buf,0,n);
            }
        }finally{c.disconnect();}
        return size;
    }

    @SuppressWarnings("deprecation")
    private static String stage(Files f)throws Exception{
        PackageManager pm=f.getPackageManager();
        PackageInfo installed=pm.getPackageInfo(f.getPackageName(),PackageManager.GET_SIGNATURES);
        ByteArrayOutputStream body=new ByteArrayOutputStream();
        fetch("https://api.github.com/repos/"+REPO+"/releases?per_page=100",body,4194304);
        JSONArray releases=new JSONArray(body.toString("UTF-8"));
        JSONObject asset=null;
        String best=installed.versionName;
        for(int i=0;i<releases.length();i++){
            JSONObject r=releases.getJSONObject(i);
            String tag=r.optString("tag_name");
            if(r.optBoolean("draft") || r.optBoolean("prerelease") || !tag.startsWith("files-v"))continue;
            String candidate=tag.substring(7);
            if(version(candidate)<=version(best))continue;
            JSONArray assets=r.getJSONArray("assets");
            String url="https://github.com/"+REPO+"/releases/download/"+tag+"/"+NAME;
            for(int j=0;j<assets.length();j++){
                JSONObject a=assets.getJSONObject(j);
                if(NAME.equals(a.optString("name")) && url.equals(a.optString("browser_download_url"))
                   && a.optString("digest").matches("sha256:[0-9a-f]{64}")
                   && a.optLong("size")>0 && a.optLong("size")<=134217728){
                    best=candidate;
                    asset=a;
                }
            }
        }
        if(asset==null)return null;
        File tmp=File.createTempFile("update-",".apk",f.getCacheDir());
        try{
            MessageDigest sha=MessageDigest.getInstance("SHA-256");
            long size=asset.getLong("size");
            try(OutputStream out=new java.security.DigestOutputStream(new FileOutputStream(tmp),sha)){
                if(fetch(asset.getString("browser_download_url"),out,size)!=size)
                    throw new IOException("Incomplete update.");
            }
            StringBuilder digest=new StringBuilder("sha256:");
            for(byte b:sha.digest())digest.append(Integer.toHexString(256+(b&255)).substring(1));
            if(!asset.getString("digest").equals(digest.toString()))throw new IOException("Update checksum failed.");
            PackageInfo next=pm.getPackageArchiveInfo(tmp.getAbsolutePath(),PackageManager.GET_SIGNATURES);
            if(next==null || !installed.packageName.equals(next.packageName) || !best.equals(next.versionName)
               || next.versionCode<=installed.versionCode || installed.signatures==null || installed.signatures.length==0
               || !Arrays.equals(installed.signatures,next.signatures))
                throw new IOException("The update does not match the installed app.");
            if(!tmp.renameTo(apk(f)))throw new IOException("Could not save update.");
            return best;
        }finally{tmp.delete();}
    }
}
