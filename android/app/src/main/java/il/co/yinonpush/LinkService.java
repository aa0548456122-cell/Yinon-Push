package il.co.yinonpush;

import android.app.*;
import android.bluetooth.*;
import android.content.*;
import android.os.*;
import org.json.JSONObject;
import java.io.*;
import java.util.UUID;

public class LinkService extends Service {
    private static final UUID UUID_BT = UUID.fromString("b3a7c2d4-5e6f-4a1b-9c8d-7e6f5a4b3c21");
    private static final String CHANNEL = "yinon_push_bt";
    private volatile boolean running = true;
    private BluetoothServerSocket server;

    public static void start(Context c) {
        Intent i = new Intent(c, LinkService.class);
        if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i); else c.startService(i);
    }
    @Override public void onCreate() {
        super.onCreate();
        NotificationManager nm=(NotificationManager)getSystemService(NOTIFICATION_SERVICE);
        if(Build.VERSION.SDK_INT>=26) nm.createNotificationChannel(new NotificationChannel(CHANNEL,"ינון פוש",NotificationManager.IMPORTANCE_LOW));
        Notification.Builder b=Build.VERSION.SDK_INT>=26?new Notification.Builder(this,CHANNEL):new Notification.Builder(this);
        b.setContentTitle("ינון פוש").setContentText("ממתין לחיבור מהמחשב").setSmallIcon(android.R.drawable.stat_sys_data_bluetooth);
        startForeground(7,b.build());
        new Thread(this::acceptLoop,"YinonPush-Bluetooth").start();
    }
    private void acceptLoop() {
        BluetoothAdapter a=BluetoothAdapter.getDefaultAdapter();
        if(a==null) { publishStatus("המכשיר אינו תומך ב-Bluetooth"); return; }
        while(running) {
            try {
                if(Build.VERSION.SDK_INT>=31 && checkSelfPermission(android.Manifest.permission.BLUETOOTH_CONNECT)!=android.content.pm.PackageManager.PERMISSION_GRANTED) {
                    publishStatus("נדרשת הרשאת Bluetooth"); Thread.sleep(3000); continue;
                }
                if(!a.isEnabled()) {
                    publishStatus("הפעל Bluetooth בטלפון כדי להתחבר למחשב"); Thread.sleep(3000); continue;
                }
                publishStatus("ממתין לחיבור מהמחשב");
                server=a.listenUsingRfcommWithServiceRecord("Yinon Push",UUID_BT);
                BluetoothSocket socket=server.accept();
                if(socket!=null) { publishStatus("המחשב מחובר"); handle(socket); publishStatus("החיבור נותק; ממתין לחיבור מחדש"); }
            } catch(Exception e) { publishStatus("ממתין לחיבור מהמחשב"); try{Thread.sleep(1500);}catch(InterruptedException ignored){} }
            finally { try{if(server!=null)server.close();}catch(Exception ignored){} }
        }
    }
    private void publishStatus(String message) {
        Intent i=new Intent("il.co.yinonpush.STATUS");
        i.putExtra("status",message);
        sendBroadcast(i);
    }
    private void handle(BluetoothSocket socket) {
        try(BluetoothSocket s=socket;
            BufferedReader in=new BufferedReader(new InputStreamReader(s.getInputStream(),"UTF-8"));
            BufferedWriter out=new BufferedWriter(new OutputStreamWriter(s.getOutputStream(),"UTF-8"))) {
            JSONObject cfg=new JSONObject();cfg.put("t","config");cfg.put("hagizra",false);cfg.put("authenti",false);cfg.put("pc",false);cfg.put("yinonews",true);cfg.put("interval",15);
            out.write(cfg.toString());out.write("\n");out.flush();
            String line;
            while(running && (line=in.readLine())!=null) {
                try {
                    JSONObject o=new JSONObject(line);
                    if("ping".equals(o.optString("t"))) {JSONObject pong=new JSONObject();pong.put("t","pong");out.write(pong.toString()+"\n");out.flush();}
                    else if("item".equals(o.optString("t")) && "yinonews".equals(o.optString("src"))) {
                        FeedStore.save(getApplicationContext(), o); // Persist even when the Activity is closed.
                        Intent i=new Intent("il.co.yinonpush.ITEM");i.putExtra("item",o.toString());sendBroadcast(i);
                    }
                } catch(Exception ignored) {}
            }
        } catch(Exception ignored) {}
    }
    @Override public int onStartCommand(Intent i,int f,int id){return START_STICKY;}
    @Override public void onDestroy(){running=false;try{if(server!=null)server.close();}catch(Exception ignored){}super.onDestroy();}
    @Override public android.os.IBinder onBind(Intent i){return null;}
}
