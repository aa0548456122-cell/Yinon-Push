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
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        getWindow().setStatusBarColor(0xffffffff);
        getWindow().setNavigationBarColor(0xffffffff);
        if(Build.VERSION.SDK_INT>=21) getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        LinearLayout root=new LinearLayout(this);root.setOrientation(1);root.setBackgroundColor(0xfff4f5f7);
        LinearLayout head=new LinearLayout(this);head.setOrientation(1);head.setPadding(18,18,18,12);head.setBackgroundColor(0xffffffff);
        LinearLayout titleRow=new LinearLayout(this);titleRow.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout titles=new LinearLayout(this);titles.setOrientation(1);
        TextView title=new TextView(this);title.setText("ינון פוש");title.setTextColor(0xff17212b);title.setTextSize(23);title.setTypeface(null,1);
        titles.addView(title);
        status=new TextView(this);status.setText("ממתין לחיבור מהמחשב");status.setTextColor(0xff7b8794);status.setTextSize(13);
        titles.addView(status);titleRow.addView(titles,new LinearLayout.LayoutParams(0,-2,1));
        TextView mark=new TextView(this);mark.setText("●");mark.setTextColor(0xff8b9aaa);mark.setTextSize(18);titleRow.addView(mark);
        head.addView(titleRow);
        TextView info=new TextView(this);info.setText("@yinonews  ·  עדכונים ותמונות");info.setTextColor(0xff687684);info.setTextSize(14);info.setPadding(0,12,0,4);head.addView(info);
        LinearLayout chip=new LinearLayout(this);chip.setGravity(Gravity.CENTER);chip.setPadding(14,7,14,7);chip.setBackgroundColor(0xffe8f0fa);
        TextView chipText=new TextView(this);chipText.setText("ינון ניוז");chipText.setTextColor(0xff2874c8);chipText.setTextSize(13);chipText.setTypeface(null,1);chip.addView(chipText);
        LinearLayout.LayoutParams chipParams=new LinearLayout.LayoutParams(-2,-2);chipParams.topMargin=8;head.addView(chip,chipParams);
        root.addView(head);
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);
        rows=new LinearLayout(this);rows.setOrientation(1);rows.setPadding(12,12,12,20);scroll.addView(rows);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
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
    void render(){
        if(rows==null)return;
        rows.removeAllViews();
        if(items.isEmpty()){
            LinearLayout empty=new LinearLayout(this);empty.setOrientation(1);empty.setGravity(Gravity.CENTER);empty.setPadding(24,60,24,60);
            TextView icon=new TextView(this);icon.setText("◉");icon.setTextColor(0xffb7c4d1);icon.setTextSize(42);icon.setGravity(Gravity.CENTER);empty.addView(icon);
            TextView e=new TextView(this);e.setText("עדיין אין עדכונים");e.setTextSize(18);e.setTypeface(null,1);e.setTextColor(0xff263445);e.setGravity(Gravity.CENTER);e.setPadding(0,14,0,6);empty.addView(e);
            TextView hint=new TextView(this);hint.setText("כשהמחשב יתחבר ב-Bluetooth, פרסומים חדשים מערוץ ינון ניוז יופיעו כאן.\nהעדכונים שכבר התקבלו נשמרים לצפייה ללא אינטרנט.");hint.setTextSize(14);hint.setTextColor(0xff758394);hint.setGravity(Gravity.CENTER);empty.addView(hint);
            rows.addView(empty,new LinearLayout.LayoutParams(-1,-2));return;
        }
        for(JSONObject o:items){
            LinearLayout card=new LinearLayout(this);card.setOrientation(1);card.setPadding(16,14,16,14);card.setBackgroundColor(0xffffffff);
            LinearLayout.LayoutParams cp=new LinearLayout.LayoutParams(-1,-2);cp.bottomMargin=10;rows.addView(card,cp);
            TextView date=new TextView(this);long t=o.optLong("time",System.currentTimeMillis());date.setText(new SimpleDateFormat("dd/MM/yyyy  HH:mm",Locale.getDefault()).format(new Date(t>100000000000L?t:t*1000)));date.setTextColor(0xff8a96a3);date.setTextSize(12);card.addView(date);
            String text=o.optString("title","");if(!o.optString("text","").isEmpty())text+=(text.isEmpty()?"":"\n")+o.optString("text");
            TextView body=new TextView(this);body.setText(text.isEmpty()?"פרסום עם תמונה":text);body.setTextColor(0xff202b38);body.setTextSize(16);body.setLineSpacing(0,1.12f);body.setPadding(0,9,0,6);card.addView(body);
            String local=o.optString("image_local","");
            if(!local.isEmpty()){ImageView pic=new ImageView(this);pic.setAdjustViewBounds(true);pic.setScaleType(ImageView.ScaleType.CENTER_CROP);try{pic.setImageBitmap(BitmapFactory.decodeFile(local));}catch(Exception ignored){}card.addView(pic,new LinearLayout.LayoutParams(-1,-2));}
            else if(!o.optString("img","").isEmpty()){TextView pic=new TextView(this);pic.setText("התמונה לא התקבלה — יש לשלוח מחדש");pic.setTextColor(0xffb7791f);pic.setTextSize(13);card.addView(pic);}
        }
    }
    @Override public void onRequestPermissionsResult(int r,String[] p,int[] g){super.onRequestPermissionsResult(r,p,g);if(r==REQ_BT){boolean ok=g.length>0;for(int x:g)ok &= x==PackageManager.PERMISSION_GRANTED;if(ok)LinkService.start(this);else status.setText("נדרשת הרשאת Bluetooth");}}
    @Override protected void onDestroy(){try{unregisterReceiver(itemReceiver);}catch(Exception ignored){}try{unregisterReceiver(statusReceiver);}catch(Exception ignored){}super.onDestroy();}
}