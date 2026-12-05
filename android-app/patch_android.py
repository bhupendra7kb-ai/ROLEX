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
print("CUSTOM_ROLEX_LOGO_APPLIED_OK")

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
import android.media.AudioManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import org.json.JSONObject;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class RolexVoiceService extends Service {
    private static final String CHANNEL_ID = "rolex_voice_channel";
    private SpeechRecognizer recognizer;
    private TextToSpeech tts;
    private Handler mainHandler;
    private boolean awaitingCommand = false;
    private boolean isListening = false;

    private static final Pattern WAKE_PATTERN = Pattern.compile(
        "(?i)(?:^|\\\\s)(?:hey|hi|o|oh|ae|a|aye|oye|sun|hello)?\\\\s*(?:rolex|rolax|roll\\\\s*ex|roleks|रोलेक्स)[,\\\\s]*(.*)"
    );

    @Override
    public void onCreate() {
        super.onCreate();
        mainHandler = new Handler(Looper.getMainLooper());
        createNotificationChannel();
        Notification notif = buildNotification("ROLEX Listening (Hey Rolex / Oye Rolex)");
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(1001, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE);
        } else {
            startForeground(1001, notif);
        }

        tts = new TextToSpeech(this, status -> {
            if (status == TextToSpeech.SUCCESS) {
                tts.setLanguage(new Locale("hi", "IN"));
            }
        });

        mainHandler.postDelayed(this::startListening, 800);
    }

    private void createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel ch = new NotificationChannel(
                CHANNEL_ID, "ROLEX Voice Listener", NotificationManager.IMPORTANCE_LOW
            );
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(ch);
        }
    }

    private Notification buildNotification(String text) {
        Intent openIntent = new Intent(this, MainActivity.class);
        PendingIntent pi = PendingIntent.getActivity(
            this, 0, openIntent, PendingIntent.FLAG_IMMUTABLE
        );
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

    private void muteBeep(boolean mute) {
        try {
            AudioManager am = (AudioManager) getSystemService(AUDIO_SERVICE);
            if (am != null) {
                int dir = mute ? AudioManager.ADJUST_MUTE : AudioManager.ADJUST_UNMUTE;
                am.adjustStreamVolume(AudioManager.STREAM_NOTIFICATION, dir, 0);
                am.adjustStreamVolume(AudioManager.STREAM_SYSTEM, dir, 0);
            }
        } catch (Exception ignored) {}
    }

    private void startListening() {
        if (MainActivity.isAppInForeground) {
            isListening = false;
            mainHandler.postDelayed(this::startListening, 1500);
            return;
        }
        if (isListening) return;
        try {
            muteBeep(true);
            if (recognizer != null) {
                recognizer.destroy();
                recognizer = null;
            }
            if (!SpeechRecognizer.isRecognitionAvailable(this)) return;
            recognizer = SpeechRecognizer.createSpeechRecognizer(this);
            recognizer.setRecognitionListener(new RecognitionListener() {
                @Override public void onReadyForSpeech(Bundle params) { isListening = true; }
                @Override public void onBeginningOfSpeech() {}
                @Override public void onRmsChanged(float rmsdB) {}
                @Override public void onBufferReceived(byte[] buffer) {}
                @Override public void onEndOfSpeech() { isListening = false; }
                @Override public void onPartialResults(Bundle partialResults) {}
                @Override public void onEvent(int eventType, Bundle params) {}

                @Override
                public void onError(int error) {
                    isListening = false;
                    mainHandler.postDelayed(() -> startListening(), 700);
                }

                @Override
                public void onResults(Bundle results) {
                    isListening = false;
                    ArrayList<String> matches = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    if (matches != null && !matches.isEmpty()) {
                        handleSpokenText(matches.get(0));
                    } else {
                        mainHandler.postDelayed(() -> startListening(), 500);
                    }
                }
            });

            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "en-IN");
            intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
            intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 8000L);
            intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 8000L);
            mainHandler.postDelayed(() -> muteBeep(false), 450);
            recognizer.startListening(intent);
        } catch (Exception e) {
            isListening = false;
            mainHandler.postDelayed(() -> startListening(), 1500);
        }
    }

    private void handleSpokenText(String raw) {
        String text = raw == null ? "" : raw.trim();
        if (text.isEmpty()) {
            mainHandler.postDelayed(this::startListening, 500);
            return;
        }

        if (awaitingCommand) {
            awaitingCommand = false;
            sendCommandToBackend(text);
            return;
        }

        Matcher m = WAKE_PATTERN.matcher(text);
        if (m.find()) {
            String cmd = m.group(1) != null ? m.group(1).trim() : "";
            if (!cmd.isEmpty()) {
                sendCommandToBackend(cmd);
            } else {
                awaitingCommand = true;
                speak("Ji Big Boss");
                mainHandler.postDelayed(this::startListening, 1400);
            }
        } else {
            mainHandler.postDelayed(this::startListening, 400);
        }
    }

    private void sendCommandToBackend(String command) {
        new Thread(() -> {
            try {
                URL url = new URL("http://127.0.0.1:8000/api/voice_cmd");
                HttpURLConnection conn = (HttpURLConnection) url.openConnection();
                conn.setRequestMethod("POST");
                conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
                conn.setConnectTimeout(4000);
                conn.setReadTimeout(8000);
                conn.setDoOutput(true);

                JSONObject body = new JSONObject();
                body.put("message", command);
                try (OutputStream os = conn.getOutputStream()) {
                    os.write(body.toString().getBytes(StandardCharsets.UTF_8));
                }

                StringBuilder sb = new StringBuilder();
                try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
                    String line;
                    while ((line = br.readLine()) != null) sb.append(line);
                }

                JSONObject resp = new JSONObject(sb.toString());
                String reply = resp.optString("reply", "");
                String openUrl = resp.optString("open_url", "");

                mainHandler.post(() -> {
                    if (!reply.isEmpty()) speak(reply);
                    if (!openUrl.isEmpty()) {
                        try {
                            Intent viewIntent = new Intent(Intent.ACTION_VIEW, Uri.parse(openUrl));
                            viewIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                            startActivity(viewIntent);
                        } catch (Exception ignored) {}
                    }
                    mainHandler.postDelayed(this::startListening, 2200);
                });
            } catch (Exception e) {
                mainHandler.postDelayed(this::startListening, 1200);
            }
        }).start();
    }

    private void speak(String text) {
        if (tts != null) {
            tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "rolex_bg_tts");
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        if (recognizer != null) recognizer.destroy();
        if (tts != null) { tts.stop(); tts.shutdown(); }
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
"""
(java_dir / "RolexVoiceService.java").write_text(voice_service_java, encoding="utf-8")

main_java = """package com.bigboss.rolex;

import android.Manifest;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    public static volatile boolean isAppInForeground = false;

    @Override
    public void onResume() {
        super.onResume();
        isAppInForeground = true;
    }

    @Override
    public void onPause() {
        super.onPause();
        isAppInForeground = false;
    }
    private void startRolexVoiceService() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            Intent svc = new Intent(this, RolexVoiceService.class);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(svc);
            } else {
                startService(svc);
            }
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

        startRolexVoiceService();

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

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        startRolexVoiceService();
    }
}
"""
main_act.write_text(main_java, encoding="utf-8")
print("ROLEX_BG_VOICE_SERVICE_PATCH_OK")
