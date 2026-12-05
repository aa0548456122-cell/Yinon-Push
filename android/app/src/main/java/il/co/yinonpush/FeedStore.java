package il.co.yinonpush;

import android.content.Context;
import android.util.Base64;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;

public final class FeedStore {
    private FeedStore() {}
    public static synchronized void save(Context context, JSONObject item) {
        try {
            if (!"yinonews".equals(item.optString("src"))) return;
            String id=item.optString("id","");
            if(id.isEmpty()) return;
            String encoded=item.optString("image_data","");
            if(!encoded.isEmpty()) {
                byte[] bytes=Base64.decode(encoded,Base64.DEFAULT);
                if(bytes.length>0 && bytes.length<=4*1024*1024) {
                    File dir=new File(context.getFilesDir(),"photos");
                    if(!dir.exists()) dir.mkdirs();
                    String safe=id.replaceAll("[^A-Za-z0-9_-]","_");
                    File photo=new File(dir,safe+".jpg");
                    try(FileOutputStream out=new FileOutputStream(photo)){out.write(bytes);out.flush();}
                    item.put("image_local",photo.getAbsolutePath());
                }
            }
            // Activity.getPreferences(0) uses the activity class name as its preference file.
            android.content.SharedPreferences prefs=context.getSharedPreferences("MainActivity",Context.MODE_PRIVATE);
            JSONArray old=new JSONArray(prefs.getString("items","[]"));
            JSONArray updated=new JSONArray();
            updated.put(item);
            for(int i=0;i<old.length() && updated.length()<500;i++) {
                JSONObject existing=old.optJSONObject(i);
                if(existing!=null && !id.equals(existing.optString("id"))) updated.put(existing);
            }
            prefs.edit().putString("items",updated.toString()).commit();
        } catch(Exception ignored) {}
    }
}
