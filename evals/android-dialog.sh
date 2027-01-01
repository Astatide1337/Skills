#!/usr/bin/env bash
# Build only. Use T3 Device for interaction and remove the test package afterwards.
set -euo pipefail
umask 077
casepath=$(cd "$(dirname "$0")" && pwd)/cases/modal-keyboard-trap
D=$(mktemp -d "${TMPDIR:-/tmp}/agent-dialog-XXXXXXXX")
echo "Disposable build directory: $D"
cd "$D"
mkdir -p assets bin classes
cp "$casepath/repo/index.html" assets
patch -s -p1 -d assets < "$casepath/reference.patch"
cat > AndroidManifest.xml <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="local.evidence.dialogtest"><uses-sdk android:minSdkVersion="26" android:targetSdkVersion="35"/><application android:label="Shipping eval" android:allowBackup="false" android:theme="@android:style/Theme.Material.Light.NoActionBar"><activity android:name=".Shipping" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity></application></manifest>
XML
cat > Shipping.java <<'JAVA'
package local.evidence.dialogtest;
import android.widget.*;
import android.webkit.*;
public final class Shipping extends android.app.Activity {
 public void onCreate(android.os.Bundle s) {
  super.onCreate(s);
  LinearLayout root=new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL);
  root.setPadding(24,170,24,180);
  TextView state=new TextView(this); root.addView(state);
  WebView web=new WebView(this); web.getSettings().setJavaScriptEnabled(true);
  web.getSettings().setAllowFileAccess(false);
  root.addView(web,new LinearLayout.LayoutParams(-1,-1));
  setContentView(root);
  web.loadUrl("file:///android_asset/index.html");
  web.setOnTouchListener((v,e)->{
    if(e.getAction()==1) web.postDelayed(()->web.evaluateJavascript(
    "[document.querySelector('#editor').hidden,document.activeElement.id,document.querySelector('#city').value].join(' / ')", state::setText),400);
    return false;
  });
 }
}
JAVA
sdk=${ANDROID_HOME:-$HOME/Android/Sdk}
export PATH=$sdk/build-tools/36.0.0:$PATH
jar=$sdk/platforms/android-36/android.jar
aapt2 link -I "$jar" --manifest AndroidManifest.xml -A assets -o base.apk
javac -source 8 -target 8 -classpath "$jar" -d classes Shipping.java
d8 --lib "$jar" --min-api 26 --output bin classes/local/evidence/dialogtest/Shipping.class
zip -qj base.apk bin/classes.dex
zipalign -f 4 base.apk ready.apk
keytool -genkeypair -keystore scratch.jks -storepass testonly -keypass testonly -alias scratch -keyalg RSA -dname CN=Disposable -validity 1
apksigner sign --ks scratch.jks --ks-pass pass:testonly --out shipping.apk ready.apk
apksigner verify shipping.apk
