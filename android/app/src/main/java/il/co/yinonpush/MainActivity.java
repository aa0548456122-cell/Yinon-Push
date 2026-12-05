package il.co.yinonpush;

import android.Manifest;
import android.app.Activity;
import android.bluetooth.BluetoothAdapter;
import android.content.Intent;
import android.content.Context;
import android.content.BroadcastReceiver;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import android.graphics.BitmapFactory;
import android.util.Base64;
import java.io.File;
import java.io.FileOutputStream;
import org.json.JSONArray;
import org.json.JSONObject;
import java.text.SimpleDateFormat;
import java.util.*;

public class MainActivity extends Activity {
    LinearLayout rows; TextView status; final ArrayList<JSONObject> items=new ArrayList<>();
    static final int REQ_BT=41;
    final BroadcastReceiver itemReceiver=new BroadcastReceiver(){@Override public void onReceive(Context context,Intent intent){try{String raw=intent.getStringExtra("item");if(raw!=null)add(new JSONObject(raw));}catch(Exception ignored){}}};
    final BroadcastReceiver statusReceiver=new BroadcastReceiver(){@Override public void onReceive(Context context,Intent intent){String message=intent.getStringExtra("status");if(message!=null&&status!=null)status.setText(message);}};
    @Override public void onCreate(Bundle b){super.onCreate(b); getWindow().setStatusBarColor(0xff14243a); getWindow().setNavigationBarColor(0xff14243a);
        LinearLayout root=new LinearLayout(this);root.setOrientation(1);root.setBackgroundColor(0xfff4f6f9);
        LinearLayout head=new LinearLayout(this);head.setPadding(20,22,20,18);head.setGravity(Gravity.CENTER_VERTICAL);head.setBackgroundColor(0xff14243a);
        TextView title=new TextView(this);title.setText("ינון פוש");title.setTextColor(-1);title.setTextSize(25);title.setTypeface(null,1);head.addView(title,new LinearLayout.LayoutParams(0,-2,1));
        status=new TextView(this);status.setText("ממתין לחיבור Bluetooth");status.setTextColor(0xffdce6f2);status.setTextSize(13);head.addView(status);root.addView(head);
        TextView info=new TextView(this);info.setText("עדכונים ותמונות מערוץ @yinonews");info.setTextColor(0xff526174);info.setTextSize(14);info.setPadding(18,14,18,10);root.addView(info);
        ScrollView scroll=new ScrollView(this);rows=new LinearLayout(this);rows.setOrientation(1);rows.setPadding(12,4,12,20);scroll.addView(rows);root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));setContentView(root);
        load();
        IntentFilter filter=new IntentFilter("il.co.yinonpush.ITEM");
        if(Build.VERSION.SDK_INT>=33){registerReceiver(itemReceiver,filter,Context.RECEIVER_NOT_EXPORTED);registerReceiver(statusReceiver,new IntentFilter("il.co.yinonpush.STATUS"),Context.RECEIVER_NOT_EXPORTED);}else{registerReceiver(itemReceiver,filter);registerReceiver(statusReceiver,new IntentFilter("il.co.yinonpush.STATUS"));}
        requestBt();
    }
    void requestBt(){
        if(Build.VERSION.SDK_INT>=31){
            ArrayList<String> p=new ArrayList<>(); if(checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT)!=PackageManager.PERMISSION_GRANTED)p.add(Manifest.permission.BLUETOOTH_CONNECT);
            if(checkSelfPermission(Manifest.permission.BLUETOOTH_ADVERTISE)!=PackageManager.PERMISSION_GRANTED)p.add(Manifest.permission.BLUETOOTH_ADVERTISE);
            if(!p.isEmpty())requestPermissions(p.toArray(new String[0]),REQ_BT); else LinkService.start(this);
        } else if(Build.VERSION.SDK_INT>=23 && checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)!=PackageManager.PERMISSION_GRANTED) requestPermissions(new String[]{Manifest.permission.ACCESS_FINE_LOCATION},REQ_BT); else LinkService.start(this);
    }
    void load(){items.clear();try{JSONArray a=new JSONArray(getPreferences(0).getString("items","[]"));for(int i=0;i<a.length();i++)items.add(a.getJSONObject(i));}catch(Exception ignored){}render();}
    void add(JSONObject o){String src=o.optString("src",""); if(!src.equals("yinonews"))return;String id=o.optString("id","");if(id.isEmpty())return;
        String encoded=o.optString("image_data","");
        if(!encoded.isEmpty()) { try { byte[] bytes=Base64.decode(encoded,Base64.DEFAULT); if(bytes.length<=4*1024*1024) { File dir=new File(getFilesDir(),"photos");dir.mkdirs();File photo=new File(dir,id.replaceAll("[^A-Za-z0-9_-]","_")+".jpg");try(FileOutputStream fos=new FileOutputStream(photo)){fos.write(bytes);}o.put("image_local",photo.getAbsolutePath()); } } catch(Exception ignored) {} }
        for(JSONObject x:items)if(id.equals(x.optString("id")))return;
        items.add(0,o);while(items.size()>500)items.remove(items.size()-1);
        JSONArray a=new JSONArray();for(JSONObject x:items)a.put(x);getPreferences(0).edit().putString("items",a.toString()).apply();runOnUiThread(this::render);
    }
    void render(){if(rows==null)return;rows.removeAllViews();if(items.isEmpty()){TextView e=new TextView(this);e.setText("עדיין לא התקבלו עדכונים.\\nודא שהמחשב מפעיל את ינון פוש ושהמכשירים מצומדים ב-Bluetooth.");e.setTextSize(17);e.setTextColor(0xff64748b);e.setGravity(Gravity.CENTER);e.setPadding(20,60,20,60);rows.addView(e);return;}
        for(JSONObject o:items){LinearLayout card=new LinearLayout(this);card.setOrientation(1);card.setPadding(16,14,16,14);card.setBackgroundColor(-1);LinearLayout.LayoutParams cp=new LinearLayout.LayoutParams(-1,-2);cp.bottomMargin=10;rows.addView(card,cp);
            TextView date=new TextView(this);long t=o.optLong("time",System.currentTimeMillis());date.setText(new SimpleDateFormat("dd/MM/yyyy  HH:mm",Locale.getDefault()).format(new Date(t>100000000000L?t:t*1000)));date.setTextColor(0xff64748b);date.setTextSize(12);card.addView(date);
            String text=o.optString("title","");if(!o.optString("text","").isEmpty())text+=(text.isEmpty()?"":"\\n")+o.optString("text");
            TextView body=new TextView(this);body.setText(text.isEmpty()?"פרסום עם תמונה":text);body.setTextColor(0xff172338);body.setTextSize(17);body.setPadding(0,8,0,4);card.addView(body);
            String local=o.optString("image_local","");
            if(!local.isEmpty()){ImageView pic=new ImageView(this);pic.setAdjustViewBounds(true);pic.setScaleType(ImageView.ScaleType.FIT_CENTER);try{pic.setImageBitmap(BitmapFactory.decodeFile(local));}catch(Exception ignored){}card.addView(pic,new LinearLayout.LayoutParams(-1,-2));}
            else if(!o.optString("img","").isEmpty()){TextView pic=new TextView(this);pic.setText("התמונה לא התקבלה — יש לשלוח מחדש");pic.setTextColor(0xffb45309);pic.setTextSize(14);card.addView(pic);}
        }
    }
    @Override public void onRequestPermissionsResult(int r,String[] p,int[] g){super.onRequestPermissionsResult(r,p,g);if(r==REQ_BT){boolean ok=g.length>0;for(int x:g)ok &= x==PackageManager.PERMISSION_GRANTED;if(ok)LinkService.start(this);else status.setText("נדרשת הרשאת Bluetooth");}}
    @Override protected void onDestroy(){try{unregisterReceiver(itemReceiver);}catch(Exception ignored){}try{unregisterReceiver(statusReceiver);}catch(Exception ignored){}super.onDestroy();}
}