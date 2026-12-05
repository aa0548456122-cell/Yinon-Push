package il.co.yinonpush;
import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;

public class MainActivity extends Activity {
 @Override public void onCreate(Bundle b) { super.onCreate(b);
  LinearLayout root=new LinearLayout(this); root.setOrientation(1); root.setPadding(28,48,28,24); root.setBackgroundColor(Color.rgb(247,248,250));
  TextView title=new TextView(this); title.setText("ינון פוש"); title.setTextSize(28); title.setTextColor(Color.rgb(20,35,60)); title.setGravity(Gravity.RIGHT);
  TextView body=new TextView(this); body.setText("אפליקציה עצמאית לערוץ @yinonews\n\nזוהי גרסת בסיס ראשונית. חיבור לעדכונים, תמונות והעברה ב-Bluetooth עדיין בפיתוח."); body.setTextSize(18); body.setTextColor(Color.DKGRAY); body.setGravity(Gravity.RIGHT); body.setPadding(0,32,0,0);
  root.addView(title); root.addView(body); setContentView(root);
 }
}
