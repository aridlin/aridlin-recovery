package pl.aridlin.files;

import android.content.ContentResolver;
import android.graphics.*;
import android.graphics.pdf.PdfRenderer;
import android.media.MediaMetadataRetriever;
import android.os.*;
import android.util.LruCache;
import android.view.View;
import android.widget.ImageView;
import java.io.*;
import java.util.concurrent.*;

/** Only retain visible work and a bounded decoded cache. Providers can disappear mid-read. */
final class Previews {
    final ContentResolver resolver;
    final LruCache<String,Bitmap> cache=new LruCache<String,Bitmap>(12*1024*1024){
        protected int sizeOf(String key,Bitmap image){return image.getAllocationByteCount();}
    };
    final ThreadPoolExecutor pool=new ThreadPoolExecutor(2,2,0,TimeUnit.SECONDS,
        new LinkedBlockingQueue<>(64),new ThreadPoolExecutor.DiscardOldestPolicy());
    Previews(ContentResolver r){resolver=r;}
    static final class Request {
        volatile boolean cancelled;
    }
    void close(){pool.shutdownNow();cache.evictAll();}
    void bind(ImageView target,Files.Entry entry,int edge){
        String type=entry.type;
        Object old=target.getTag();
        if(old instanceof Request)((Request)old).cancelled=true;
        target.animate().cancel();
        target.setAlpha(1f);
        target.setTag(null);
        if(type==null || !(type.startsWith("image/") || type.startsWith("video/") || type.equals("application/pdf")))return;
        String id=entry.uri+"|"+entry.modified+"|"+entry.bytes+"|"+edge;
        Request request=new Request();
        target.setTag(request);
        Bitmap hit=cache.get(id);
        if(hit!=null){show(target,hit);return;}
        pool.execute(()->{
            if(request.cancelled || Thread.interrupted())return;
            android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND);
            try{
                Bitmap bitmap=read(entry,edge);
                if(bitmap==null || pool.isShutdown())return;
                cache.put(id,bitmap);
                target.post(()->{
                    if(target.getTag()!=request)return;
                    show(target,bitmap);
                    target.setAlpha(.55f);target.animate().alpha(1f).setDuration(105).start();
                });
            }catch(Exception unavailable){ /* Keep the type icon. */ }
        });
    }
    void show(ImageView v,Bitmap b){
        v.setVisibility(View.VISIBLE);
        v.setPadding(0,0,0,0);
        v.setImageBitmap(b);
    }
    Bitmap read(Files.Entry entry,int edge)throws IOException{
        if(entry.type.startsWith("video/")){
            MediaMetadataRetriever video=new MediaMetadataRetriever();
            try{
                try(ParcelFileDescriptor fd=resolver.openFileDescriptor(entry.uri,"r")){video.setDataSource(fd.getFileDescriptor());}
                int w=Integer.parseInt(video.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH));
                int h=Integer.parseInt(video.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT));
                if(w<=0 || h<=0)return null;
                if(Build.VERSION.SDK_INT<27)return (long)w*h<=2100000?video.getFrameAtTime():null;
                float scale=Math.min(1f,(float)edge/Math.max(w,h));
                return video.getScaledFrameAtTime(-1,MediaMetadataRetriever.OPTION_CLOSEST_SYNC,
                    Math.max(1,Math.round(w*scale)),Math.max(1,Math.round(h*scale)));
            }finally{video.release();}
        }
        if(entry.type.equals("application/pdf")){
            try(ParcelFileDescriptor file=resolver.openFileDescriptor(entry.uri,"r");
                PdfRenderer pdf=new PdfRenderer(file);PdfRenderer.Page page=pdf.openPage(0)){
                float scale=(float)edge/Math.max(page.getWidth(),page.getHeight());
                Bitmap bitmap=Bitmap.createBitmap(Math.max(1,Math.round(page.getWidth()*scale)),
                    Math.max(1,Math.round(page.getHeight()*scale)),Bitmap.Config.ARGB_8888);
                bitmap.eraseColor(Color.WHITE);
                page.render(bitmap,null,null,PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
                return bitmap;
            }
        }
        if(Build.VERSION.SDK_INT>=28){
            return ImageDecoder.decodeBitmap(ImageDecoder.createSource(resolver,entry.uri),(decoder,info,source)->{
                int w=info.getSize().getWidth(), h=info.getSize().getHeight();
                float scale=Math.min(1f,(float)edge/Math.max(w,h));
                decoder.setTargetSize(Math.max(1,Math.round(w*scale)),Math.max(1,Math.round(h*scale)));
                decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            });
        }
        BitmapFactory.Options opts=new BitmapFactory.Options();
        opts.inJustDecodeBounds=true;opts.inSampleSize=1;
        try(InputStream s=resolver.openInputStream(entry.uri)){BitmapFactory.decodeStream(s,null,opts);}
        while(Math.max(opts.outWidth,opts.outHeight)/opts.inSampleSize>edge*2)opts.inSampleSize*=2;
        opts.inJustDecodeBounds=false;
        try(InputStream s=resolver.openInputStream(entry.uri)){return BitmapFactory.decodeStream(s,null,opts);}
    }
}
