from pathlib import Path
import shutil

root = Path("android")
manifest = root / "app/src/main/AndroidManifest.xml"
m_txt = manifest.read_text(encoding="utf-8")

perms = """    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
    <uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />
    <uses-permission android:name="android.permission.CAMERA" />
    <application"""

if "android.permission.RECORD_AUDIO" not in m_txt:
    m_txt = m_txt.replace("<application", perms, 1)

if 'android:usesCleartextTraffic="true"' not in m_txt:
    m_txt = m_txt.replace("<application", '<application android:usesCleartextTraffic="true"', 1)

manifest.write_text(m_txt, encoding="utf-8")

# Restore custom ROLEX logo across all mipmap densities + remove adaptive icon XML override
logo_src = Path("rolex_logo.png")
if logo_src.exists():
    res_dir = root / "app/src/main/res"
    for anydpi in res_dir.glob("mipmap-anydpi*"):
        shutil.rmtree(anydpi, ignore_errors=True)
    for mm in res_dir.glob("mipmap-*"):
        if mm.is_dir():
            shutil.copy2(logo_src, mm / "ic_launcher.png")
            shutil.copy2(logo_src, mm / "ic_launcher_round.png")
            shutil.copy2(logo_src, mm / "ic_launcher_foreground.png")
    print("CUSTOM_ROLEX_LOGO_APPLIED_OK")

main_act = next(root.glob("app/src/main/java/**/MainActivity.java"))
main_java = """package com.bigboss.rolex;

import android.Manifest;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO, Manifest.permission.CAMERA}, 101);
        }
        WebSettings ws = this.bridge.getWebView().getSettings();
        ws.setMediaPlaybackRequiresUserGesture(false);
        final WebChromeClient orig = this.bridge.getWebView().getWebChromeClient();
        this.bridge.getWebView().setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                runOnUiThread(() -> request.grant(request.getResources()));
            }
            @Override
            public void onProgressChanged(android.webkit.WebView view, int newProgress) {
                if (orig != null) orig.onProgressChanged(view, newProgress);
            }
        });
    }
}
"""
main_act.write_text(main_java, encoding="utf-8")
print("CLEAN_ANDROID_PATCH_WITH_LOGO_OK")
