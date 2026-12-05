from pathlib import Path
import shutil

root = Path("android")
manifest = root / "app/src/main/AndroidManifest.xml"
m_txt = manifest.read_text(encoding="utf-8")

perms = """    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
    <uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />
    <uses-permission android:name="android.permission.CAMERA" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MICROPHONE" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.WAKE_LOCK" />
    <application"""

if "android.permission.FOREGROUND_SERVICE_MICROPHONE" not in m_txt:
    m_txt = m_txt.replace("<application", perms, 1)

if 'android:usesCleartextTraffic="true"' not in m_txt:
    m_txt = m_txt.replace("<application", '<application android:usesCleartextTraffic="true"', 1)

service_decl = """        <service
            android:name=".RolexVoiceService"
            android:exported="false"
            android:foregroundServiceType="microphone" />
    </application>"""

if "RolexVoiceService" not in m_txt:
    m_txt = m_txt.replace("</application>", service_decl, 1)

manifest.write_text(m_txt, encoding="utf-8")

# Add Vosk offline dependency to app/build.gradle
gradle_file = root / "app/build.gradle"
g_txt = gradle_file.read_text(encoding="utf-8")
if "com.alphacephei:vosk-android" not in g_txt:
    g_txt = g_txt.replace(
        "dependencies {",
        "dependencies {\n    implementation 'com.alphacephei:vosk-android:0.3.47'\n    implementation 'net.java.dev.jna:jna:5.13.0@aar'",
        1
    )
    gradle_file.write_text(g_txt, encoding="utf-8")

# Restore custom ROLEX logo across all mipmap densities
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

main_act = next(root.glob("app/src/main/java/**/MainActivity.java"))
java_dir = main_act.parent

voice_service_java = """package com.bigboss.rolex;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import org.json.JSONObject;
import org.vosk.Model;
import org.vosk.Recognizer;
import org.vosk.android.RecognitionListener;
import org.vosk.android.SpeechService;
import org.vosk.android.StorageService;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class RolexVoiceService extends Service implements RecognitionListener {
    private static final String CHANNEL_ID = "rolex_voice_channel";
    public static RolexVoiceService instance = null;

    public static void pauseNow() {
        if (instance != null && instance.mainHandler != null) {
            instance.mainHandler.post(() -> instance.pauseVosk());
        }
    }

    public static void resumeNow() {
        if (instance != null && instance.mainHandler != null) {
            instance.mainHandler.postDelayed(() -> instance.startVoskListening(), 600);
        }
    }
    private Model model;
    private SpeechService speechService;
    private Handler mainHandler;
    private long lastTriggerMs = 0;

    private static final Pattern WAKE_PATTERN = Pattern.compile(
        "(?i)(?:^|\\\\s)(?:hey|hi|o|oh|ae|a|aye|oye|sun|hello)?\\\\s*(?:rolex|rolax|roll\\\\s*ex|roleks|relax|raw\\\\s*lex)[,\\\\s]*(.*)"
    );

    @Override
    public void onCreate() {
        super.onCreate();
        instance = this;
        mainHandler = new Handler(Looper.getMainLooper());
        createNotificationChannel();
        Notification notif = buildNotification("Silent Wake-Word Active (Hey Rolex)");
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(1001, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
        } else {
            startForeground(1001, notif);
        }

        StorageService.unpack(this, "model-en-in", "model",
            (loadedModel) -> {
                this.model = loadedModel;
                startVoskListening();
            },
            (exception) -> stopSelf()
        );
    }

    private void createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel ch = new NotificationChannel(
                CHANNEL_ID, "ROLEX Silent Listener", NotificationManager.IMPORTANCE_LOW
            );
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(ch);
        }
    }

    private Notification buildNotification(String text) {
        Intent openIntent = new Intent(this, MainActivity.class);
        PendingIntent pi = PendingIntent.getActivity(this, 0, openIntent, PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder b = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
            ? new Notification.Builder(this, CHANNEL_ID)
            : new Notification.Builder(this);
        return b.setContentTitle("ROLEX Active")
            .setContentText(text)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentIntent(pi)
            .setOngoing(true)
            .build();
    }

    private void startVoskListening() {
        if (model == null) return;
        if (MainActivity.isAppInForeground) {
            pauseVosk();
            mainHandler.postDelayed(this::startVoskListening, 1500);
            return;
        }
        try {
            if (speechService != null) {
                speechService.stop();
                speechService.shutdown();
                speechService = null;
            }
            String grammar = new org.json.JSONArray(java.util.Arrays.asList("rolex", "hey rolex", "hi rolex", "o rolex", "ae rolex", "a rolex", "oye rolex", "sun rolex", "relax", "roll ex", "[unk]")).toString();
            Recognizer rec = new Recognizer(model, 16000.0f, grammar);
            speechService = new SpeechService(rec, 16000.0f);
            speechService.startListening(this);
        } catch (Exception e) {
            mainHandler.postDelayed(this::startVoskListening, 2000);
        }
    }

    private void pauseVosk() {
        if (speechService != null) {
            try {
                speechService.stop();
                speechService.shutdown();
            } catch (Exception ignored) {}
            speechService = null;
        }
    }

    private void checkHypothesis(String jsonStr, boolean isFinal) {
        if (MainActivity.isAppInForeground || jsonStr == null) return;
        try {
            JSONObject obj = new JSONObject(jsonStr);
            String text = obj.optString(isFinal ? "text" : "partial", "").trim();
            if (text.isEmpty()) return;

            Matcher m = WAKE_PATTERN.matcher(text);
            if (m.find()) {
                long now = System.currentTimeMillis();
                if (now - lastTriggerMs < 3500) return;
                lastTriggerMs = now;
                pauseVosk();
                launchAppWithCommand("");
            }
        } catch (Exception ignored) {}
    }

    private void launchAppWithCommand(String cmd) {
        Intent i = new Intent(this, MainActivity.class);
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        i.putExtra("rolex_wake", true);
        i.putExtra("rolex_cmd", cmd);
        startActivity(i);
        mainHandler.postDelayed(this::startVoskListening, 4000);
    }

    @Override public void onPartialResult(String hypothesis) { checkHypothesis(hypothesis, false); }
    @Override public void onResult(String hypothesis) { checkHypothesis(hypothesis, true); }
    @Override public void onFinalResult(String hypothesis) { checkHypothesis(hypothesis, true); }
    @Override public void onError(Exception exception) { mainHandler.postDelayed(this::startVoskListening, 2000); }
    @Override public void onTimeout() { mainHandler.postDelayed(this::startVoskListening, 500); }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (speechService == null && model != null) startVoskListening();
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        pauseVosk();
        if (model != null) {
            try { model.close(); } catch (Exception ignored) {}
            model = null;
        }
        super.onDestroy();
    }

    @Override public IBinder onBind(Intent intent) { return null; }
}
"""
(java_dir / "RolexVoiceService.java").write_text(voice_service_java, encoding="utf-8")

main_java = """package com.bigboss.rolex;

import android.Manifest;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import com.getcapacitor.BridgeActivity;
import org.json.JSONObject;

public class MainActivity extends BridgeActivity {
    public static volatile boolean isAppInForeground = false;

    private void syncVoiceService(boolean enabled) {
        SharedPreferences prefs = getSharedPreferences("rolex_prefs", MODE_PRIVATE);
        prefs.edit().putBoolean("wake_enabled", enabled).apply();
        Intent svc = new Intent(this, RolexVoiceService.class);
        if (enabled && checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(svc);
            } else {
                startService(svc);
            }
        } else {
            stopService(svc);
        }
    }

    public class RolexNativeBridge {
        @JavascriptInterface
        public void setWakeEnabled(boolean enabled) {
            runOnUiThread(() -> syncVoiceService(enabled));
        }
    }

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (Build.VERSION.SDK_INT >= 33) {
            requestPermissions(new String[]{
                Manifest.permission.RECORD_AUDIO,
                Manifest.permission.CAMERA,
                Manifest.permission.POST_NOTIFICATIONS
            }, 101);
        } else if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO, Manifest.permission.CAMERA}, 101);
        }

        SharedPreferences prefs = getSharedPreferences("rolex_prefs", MODE_PRIVATE);
        if (prefs.getBoolean("wake_enabled", false)) {
            syncVoiceService(true);
        }

        WebSettings ws = this.bridge.getWebView().getSettings();
        ws.setMediaPlaybackRequiresUserGesture(false);
        this.bridge.getWebView().addJavascriptInterface(new RolexNativeBridge(), "RolexNative");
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
        handleWakeIntent(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleWakeIntent(intent);
    }

    private void handleWakeIntent(Intent intent) {
        if (intent != null && intent.getBooleanExtra("rolex_wake", false)) {
            String cmd = intent.getStringExtra("rolex_cmd");
            if (cmd == null) cmd = "";
            intent.removeExtra("rolex_wake");
            final String jsCmd = JSONObject.quote(cmd);
            this.bridge.getWebView().postDelayed(() ->
                this.bridge.getWebView().evaluateJavascript(
                    "if(window.__rolexNativeWake){window.__rolexNativeWake(" + jsCmd + ");}", null
                ), 600
            );
        }
    }

    @Override
    public void onResume() {
        super.onResume();
        isAppInForeground = true;
        RolexVoiceService.pauseNow();
    }

    @Override
    public void onPause() {
        super.onPause();
        isAppInForeground = false;
        RolexVoiceService.resumeNow();
    }
}
"""
main_act.write_text(main_java, encoding="utf-8")
print("VOSK_SILENT_UNIFIED_PATCH_OK")
