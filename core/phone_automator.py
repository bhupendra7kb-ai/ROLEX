LAST_LAUNCH_URL = ""
import time
import urllib.request
import json
import re
import subprocess
import urllib.parse

APP_PACKAGES = {
    "chatgpt": "com.openai.chatgpt",
    "chat gpt": "com.openai.chatgpt",
    "facebook": "com.facebook.katana",
    "fb": "com.facebook.katana",
    "insta": "com.instagram.android",
    "instagram": "com.instagram.android",
    "whatsapp": "com.whatsapp",
    "telegram": "org.telegram.messenger",
    "spotify": "com.spotify.music",
    "chrome": "com.android.chrome",
    "play store": "com.android.vending",
    "whatsapp": "com.whatsapp",
    "wa": "com.whatsapp",
    "व्हाट्सएप": "com.whatsapp",
    "व्हाट्सऐप": "com.whatsapp",
    "whatsapp business": "com.whatsapp.w4b",
    "youtube": "com.google.android.youtube",
    "yt": "com.google.android.youtube",
    "यूट्यूब": "com.google.android.youtube",
    "युटुब": "com.google.android.youtube",
    "यूटुब": "com.google.android.youtube",
    "chrome": "com.android.chrome",
    "क्रोम": "com.android.chrome",
    "browser": "com.android.chrome",
    "instagram": "com.instagram.android",
    "insta": "com.instagram.android",
    "ig": "com.instagram.android",
    "इंस्टाग्राम": "com.instagram.android",
    "इंस्टा": "com.instagram.android",
    "telegram": "org.telegram.messenger",
    "टेलीग्राम": "org.telegram.messenger",
    "spotify": "com.spotify.music",
    "स्पॉटिफाई": "com.spotify.music",
    "maps": "com.google.android.apps.maps",
    "google maps": "com.google.android.apps.maps",
    "मैप्स": "com.google.android.apps.maps",
    "gmail": "com.google.android.gm",
    "जीमेल": "com.google.android.gm",
    "play store": "com.android.vending",
    "playstore": "com.android.vending",
    "प्ले स्टोर": "com.android.vending",
    "settings": "com.android.settings",
    "setting": "com.android.settings",
    "सेटिंग": "com.android.settings",
    "सेटिंग्स": "com.android.settings",
    "calculator": "com.android.calculator2",
    "कैलकुलेटर": "com.android.calculator2",
    "clock": "com.google.android.deskclock",
    "alarm": "com.google.android.deskclock",
    "अलार्म": "com.google.android.deskclock",
    "phonepe": "com.phonepe.app",
    "फोनपे": "com.phonepe.app",
    "gpay": "com.google.android.apps.nbu.paisa.user",
    "google pay": "com.google.android.apps.nbu.paisa.user",
    "paytm": "net.one97.paytm",
    "पेटीएम": "net.one97.paytm",
    "amazon": "in.amazon.mShop.android.shopping",
    "flipkart": "com.flipkart.android",
    "zomato": "com.application.zomato",
    "swiggy": "in.swiggy.android",
    "truecaller": "com.truecaller",
    "gallery": "com.google.android.apps.photos",
    "photos": "com.google.android.apps.photos",
    "गैलरी": "com.google.android.apps.photos",
    "messages": "com.google.android.apps.messaging",
    "sms": "com.google.android.apps.messaging",
    "मैसेज": "com.google.android.apps.messaging",
    "files": "com.google.android.apps.nbu.files",
    "file manager": "com.google.android.apps.nbu.files",
}

APP_URLS = {
    "com.google.android.youtube": "https://m.youtube.com",
    "com.whatsapp": "https://api.whatsapp.com",
    "com.instagram.android": "https://www.instagram.com",
    "com.google.android.apps.maps": "https://maps.google.com",
}

SETTINGS_INTENTS = {
    "wifi": "android.settings.WIFI_SETTINGS",
    "wi-fi": "android.settings.WIFI_SETTINGS",
    "वाईफाई": "android.settings.WIFI_SETTINGS",
    "bluetooth": "android.settings.BLUETOOTH_SETTINGS",
    "ब्लूटूथ": "android.settings.BLUETOOTH_SETTINGS",
    "location": "android.settings.LOCATION_SOURCE_SETTINGS",
    "gps": "android.settings.LOCATION_SOURCE_SETTINGS",
    "display": "android.settings.DISPLAY_SETTINGS",
    "brightness": "android.settings.DISPLAY_SETTINGS",
    "sound": "android.settings.SOUND_SETTINGS",
    "battery": "android.settings.BATTERY_SAVER_SETTINGS",
    "airplane": "android.settings.AIRPLANE_MODE_SETTINGS",
    "hotspot": "android.settings.TETHER_SETTINGS",
    "हॉटस्पॉट": "android.settings.TETHER_SETTINGS",
    "data": "android.settings.DATA_ROAMING_SETTINGS",
    "mobile data": "android.settings.DATA_ROAMING_SETTINGS",
    "developer": "android.settings.APPLICATION_DEVELOPMENT_SETTINGS",
}

def _run(cmd: list[str], timeout: int = 6) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or p.stderr or "").strip()
    except Exception as e:
        return 1, str(e)

def _lookup_contact(query_name: str) -> tuple[str | None, str | None]:
    q = query_name.strip().lower()
    if not q:
        return None, None
    rc, out = _run(["termux-contact-list"], timeout=8)
    if rc != 0 or not out:
        return None, None
    try:
        contacts = json.loads(out)
        for c in contacts:
            name = (c.get("name") or "").strip()
            num = (c.get("number") or "").strip()
            if name and num and q == name.lower():
                return name, num
        for c in contacts:
            name = (c.get("name") or "").strip()
            num = (c.get("number") or "").strip()
            if name and num and q in name.lower():
                return name, num
    except Exception:
        pass
    return None, None

def _find_installed_package(app_name: str) -> str | None:
    key = app_name.lower().strip()
    if key in APP_PACKAGES:
        return APP_PACKAGES[key]
    for k, pkg in APP_PACKAGES.items():
        if k in key or key in k:
            return pkg
    rc, out = _run(["pm", "list", "packages"])
    if rc == 0 and out:
        clean_k = re.sub(r"[^a-z0-9]", "", key)
        if len(clean_k) >= 2:
            for line in out.splitlines():
                pkg = line.replace("package:", "").strip()
                if clean_k in pkg.lower():
                    return pkg
    return None

def _launch_package(pkg: str) -> bool:
    if not pkg:
        return False

    # 1. Verified VIEW deep-link with FLAG_ACTIVITY_NEW_TASK (most reliable in Termux)
    direct_urls = {
        "com.google.android.youtube": "https://www.youtube.com",
        "com.google.android.apps.youtube.music": "https://music.youtube.com",
        "com.whatsapp": "https://wa.me/",
        "com.instagram.android": "https://www.instagram.com/",
        "com.facebook.katana": "https://www.facebook.com/",
        "com.google.android.apps.maps": "https://maps.google.com/",
        "com.spotify.music": "https://open.spotify.com/",
        "org.telegram.messenger": "https://t.me/",
        "com.openai.chatgpt": "https://chatgpt.com/",
    }
    if pkg in direct_urls:
        rc_u, out_u = _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-p", pkg, "-d", direct_urls[pkg]])
        if rc_u == 0 and "Error" not in (out_u or "") and "Exception" not in (out_u or ""):
            return True
        rc_u2, out_u2 = _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", direct_urls[pkg]])
        if rc_u2 == 0 and "Error" not in (out_u2 or ""):
            return True

    # 2. Resolve exact launcher activity & launch via am start -n with NEW_TASK
    rc_res, out_res = _run(["cmd", "package", "resolve-activity", "--brief", pkg])
    if rc_res == 0 and out_res:
        lines = [ln.strip() for ln in out_res.splitlines() if "/" in ln and not ln.strip().startswith("priority")]
        if lines:
            comp = lines[-1]
            rc_n, out_n = _run(["am", "start", "-f", "0x10000000", "-n", comp])
            if rc_n == 0 and "Error" not in (out_n or "") and "Exception" not in (out_n or ""):
                return True

    # 3. Reliable monkey launcher
    rc_m, out_m = _run(["monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"])
    if rc_m == 0 and "No activities found" not in (out_m or "") and "Error" not in (out_m or ""):
        return True

    # 4. Final fallback: MAIN/LAUNCHER with NEW_TASK
    rc_f, out_f = _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER", "-p", pkg])
    return rc_f == 0 and "Error" not in (out_f or "") and "Exception" not in (out_f or "")


def execute_phone_action(user_text: str) -> str | None:
    raw = (user_text or "").strip().strip("\"\x27“”‘’").strip()
    if not raw:
        return None
    cleaned = re.sub(r"^(?:hey|hi|hello|oye|ok|okay)?\s*(?:rolex|रोलेक्स)[,\s]*", "", raw, flags=re.I).strip()
    low = cleaned.lower()
    # 12B. Universal App Open + Search + Play (YT Music, Spotify)
    if re.search(r"(yt\s*mu[sz]i[ck]|you\s*tub[e]?\s*mu[sz]i[ck]|ytm|spot[i]?fy|यूट्यूब\s*म्यूजिक|वाईटी\s*म्यूजिक|स्पॉटिफाई)", low):
        wants_play = bool(re.search(r"\b(play|bajao|chalao|chala|sunao|बजाओ|चलाओ|सुनाओ)\b", low))
        q_clean = re.sub(
            r"\b(?:yt\s*mu[sz]i[ck]|you\s*tub[e]?\s*mu[sz]i[ck]|ytm|spot[i]?fy|यूट्यूब\s*म्यूजिक|वाईटी\s*म्यूजिक|स्पॉटिफाई|"
            r"par|per|pe|mein|me|on|in|ko|ka|ke|ki|and|aur|पर|में|को|और|"
            r"open|kholo|khol|chalu\s*karo|chalu\s*kar|start|"
            r"search\s*karo|search\s*kar|search|dhundo|batao|dikhao|खोजो|सर्च\s*करो|सर्च|"
            r"play\s*karo|play\s*kar|play|bajao|chalao|chala|sunao|karo|kar|de|do|बजाओ|चलाओ|सुनाओ)\b",
            " ",
            cleaned,
            flags=re.I
        )
        q_clean = re.sub(r"\s+", " ", q_clean).strip().strip("\"\'“”‘’")
        is_spotify = bool(re.search(r"(spot[i]?fy|स्पॉटिफाई)", low))
        if q_clean:
            enc = urllib.parse.quote(q_clean)
            if is_spotify:
                _run(["am", "start", "-f", "0x10000000", "-a", "android.media.action.MEDIA_PLAY_FROM_SEARCH", "-p", "com.spotify.music", "--es", "query", q_clean])
                return f"Ji Big Boss, Spotify par '{q_clean}' play kar diya hai."
            ytm_pkg = "com.google.android.apps.youtube.music"
            if wants_play:
                vid_id = ""
                try:
                    req = urllib.request.Request(
                        f"https://www.youtube.com/results?search_query={enc}",
                        headers={"User-Agent": "Mozilla/5.0"}
                    )
                    html = urllib.request.urlopen(req, timeout=5).read().decode("utf-8", errors="ignore")
                    ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
                    if ids:
                        vid_id = ids[0]
                except Exception:
                    vid_id = ""
                if vid_id:
                    _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-p", ytm_pkg, "-d", f"https://music.youtube.com/watch?v={vid_id}"])
                    return f"Ji Big Boss, YT Music par '{q_clean}' play kar diya hai."
            _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", f"https://music.youtube.com/search?q={enc}"])
            return f"Ji Big Boss, YT Music par '{q_clean}' search kar diya hai."

    # 12C. Normal YouTube Play/Search (bina music ke)
    if re.search(r"\b(you\s*tub[e]?|yt|यूट्यूब)\b", low) and not re.search(r"(mu[sz]i[ck]|ytm|म्यूजिक)", low):
        wants_play = bool(re.search(r"\b(play|bajao|chalao|chala|sunao|बजाओ|चलाओ|सुनाओ)\b", low))
        q_yt = re.sub(
            r"\b(?:you\s*tub[e]?|yt|यूट्यूब|par|per|pe|mein|me|on|in|ko|ka|ke|ki|and|aur|पर|में|को|और|"
            r"open|kholo|khol|chalu\s*karo|chalu\s*kar|start|"
            r"search\s*karo|search\s*kar|search|dhundo|batao|dikhao|खोजो|सर्च\s*करो|सर्च|"
            r"play\s*karo|play\s*kar|play|bajao|chalao|chala|sunao|karo|kar|de|do|बजाओ|चलाओ|सुनाओ)\b",
            " ",
            cleaned,
            flags=re.I
        )
        q_yt = re.sub(r"\s+", " ", q_yt).strip().strip("\"\'“”‘’")
        if q_yt:
            enc_yt = urllib.parse.quote(q_yt)
            if wants_play:
                vid_id = ""
                try:
                    req = urllib.request.Request(
                        f"https://www.youtube.com/results?search_query={enc_yt}",
                        headers={"User-Agent": "Mozilla/5.0"}
                    )
                    html = urllib.request.urlopen(req, timeout=5).read().decode("utf-8", errors="ignore")
                    ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)
                    if ids:
                        vid_id = ids[0]
                except Exception:
                    vid_id = ""
                if vid_id:
                    _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", f"https://www.youtube.com/watch?v={vid_id}"])
                    return f"Ji Big Boss, YouTube par '{q_yt}' play kar diya hai."
            _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", f"https://www.youtube.com/results?search_query={enc_yt}"])
            return f"Ji Big Boss, YouTube par '{q_yt}' search kar diya hai."

    # 1. Flashlight / Torch
    if re.search(r"(torchlight|flashlight|flash\s*light|torch|light|टॉर्च|फ्लैश|लाइट)", low) and re.search(r"(on|off|chalu|kholo|jalao|band|bujhao|karo|ऑन|ऑफ|चालू|बंद|जलाओ|बुझाओ)", low):
        turn_on = bool(re.search(r"(on|chalu|kholo|jalao|ऑन|चालू|जलाओ)", low)) and not bool(re.search(r"(off|band|bujhao|ऑफ|बंद|बुझाओ)", low))
        state = "on" if turn_on else "off"
        rc, _ = _run(["termux-torch", state])
        if rc == 0:
            return f"Ji Big Boss, phone ki torch {state.upper()} kar di hai."
        return f"Big Boss, torch {state} karne ke liye Termux:API app aur camera permission chahiye."

    # 2. Ringer / Vibration / Silent Mode + Vibrate
    if re.search(r"(vibration\s*mode|vibrate\s*mode|silent\s*mode|ring\s*mode|general\s*mode|वाइब्रेशन\s*मोड|साइलेंट\s*मोड)", low):
        if re.search(r"(vibration|vibrate|वाइब्रेशन)", low):
            _run(["termux-volume", "ring", "0"])
            _run(["termux-volume", "notification", "0"])
            _run(["termux-vibrate", "-d", "400"])
            return "Ji Big Boss, phone vibration mode par kar diya hai."
        if re.search(r"(silent|साइलेंट)", low):
            _run(["termux-volume", "ring", "0"])
            _run(["termux-volume", "notification", "0"])
            _run(["termux-volume", "system", "0"])
            _run(["input", "keyevent", "164"])
            return "Ji Big Boss, phone silent mode par kar diya hai."
        _run(["termux-volume", "ring", "7"])
        _run(["termux-volume", "notification", "7"])
        _run(["termux-volume", "system", "7"])
        return "Ji Big Boss, phone normal ring mode par kar diya hai."

    if re.search(r"(vibrate|वाइब्रेट)", low):
        _run(["termux-vibrate", "-d", "600"])
        return "Ji Big Boss, phone vibrate kar diya hai."

    # 3. Battery Status
    if re.search(r"(battery|charge|charging|बैटरी|चार्ज)", low) and re.search(r"(kitni|kitna|status|check|percentage|level|batao|hai|कितनी|कितना|बताओ)", low):
        rc, out = _run(["termux-battery-status"])
        if rc == 0 and out:
            try:
                info = json.loads(out)
                pct = info.get("percentage", "?")
                st = info.get("status", "UNKNOWN")
                temp = info.get("temperature", "?")
                return f"Big Boss, phone ki battery abhi {pct} percent hai, status {st} hai aur temperature {temp} degree Celsius hai."
            except Exception:
                pass

    # 4. Volume Control (Sets media, ring & notification proportionally)
    m_vol = re.search(r"(?:volume|awaz|awaaz|वॉल्यूम|आवाज).*?(full|max|high|low|mute|silent|kam|jyada|zyada|फुल|कम|ज्यादा|\d{1,2})", low)
    if m_vol:
        val_str = m_vol.group(1)
        if val_str in ("full", "max", "high", "फुल"):
            lvl = 15
        elif val_str in ("mute", "silent"):
            lvl = 0
        elif val_str in ("low", "kam", "कम"):
            lvl = 3
        elif val_str in ("jyada", "zyada", "ज्यादा"):
            lvl = 12
        else:
            lvl = max(0, min(15, int(val_str)))
        r_lvl = round(lvl * 7 / 15)
        rc, _ = _run(["termux-volume", "music", str(lvl)])
        _run(["termux-volume", "ring", str(r_lvl)])
        _run(["termux-volume", "notification", str(r_lvl)])
        if rc == 0:
            return f"Ji Big Boss, phone ka volume {lvl}/15 par set kar diya hai."
        _run(["am", "start", "-f", "0x10000000", "-a", "android.settings.SOUND_SETTINGS"])
        return "Big Boss, volume badalne ke liye Termux:API ko Do Not Disturb / Audio permission dein (Sound settings khol di hain)."

    # 5. Brightness Control
    m_bri = re.search(r"(?:brightness|roshni|ब्राइटनेस|रोशनी).*?(full|max|high|low|kam|jyada|zyada|फुल|कम|ज्यादा|\d{1,3})", low)
    if m_bri:
        b_str = m_bri.group(1)
        if b_str in ("full", "max", "high", "फुल"):
            bval = 255
        elif b_str in ("low", "kam", "कम"):
            bval = 30
        elif b_str in ("jyada", "zyada", "ज्यादा"):
            bval = 200
        else:
            bval = max(10, min(255, int(b_str)))
        rc, err = _run(["termux-brightness", str(bval)])
        if rc == 0 and "error" not in err.lower():
            return "Ji Big Boss, screen brightness adjust kar di hai."
        _run(["am", "start", "-f", "0x10000000", "-a", "android.settings.DISPLAY_SETTINGS"])
        return "Big Boss, brightness badalne ke liye Android Settings > Apps > Termux:API mein Modify System Settings ON karein."

    # 6. Media Playback Controls (Play / Pause / Next / Previous)
    if re.search(r"(?:music|song|gaana|media|गाना|म्यूजिक)\s*(play|pause|stop|resume|next|previous|prev|chalu|band|agla|pichla|चलाओ|बंद|अगला|पिछला)", low):
        if re.search(r"(next|agla|अगला)", low):
            _run(["input", "keyevent", "87"])
            return "Ji Big Boss, agla gaana laga diya hai."
        if re.fullmatch(r"(?:media\s+)?(?:play|pause|resume|play\s*pause|gaana\s*roko|ruk|roko)(?:\s*karo|\s*kar)?", low):
            _run(["input", "keyevent", "88"])
            return "Ji Big Boss, pichla gaana chala diya hai."
        _run(["input", "keyevent", "85"])
        return "Ji Big Boss, media play/pause toggle kar diya hai."

    # 7. Alarm & Timer
    m_alarm = re.search(r"(?:alarm|अलार्म)\s*(?:set\s*karo|lagao|laga\s*do|set|लगाओ|लगा\s*दो)?\s*(?:for\s*|ka\s*|का\s*)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", low)
    if m_alarm:
        hr = int(m_alarm.group(1))
        mn = int(m_alarm.group(2) or 0)
        ampm = (m_alarm.group(3) or "").lower()
        if ampm == "pm" and hr < 12:
            hr += 12
        elif ampm == "am" and hr == 12:
            hr = 0
        _run([
            "am", "start", 
            "-a", "android.intent.action.SET_ALARM",
            "--ei", "android.intent.extra.alarm.HOUR", str(hr),
            "--ei", "android.intent.extra.alarm.MINUTES", str(mn),
            "--ez", "android.intent.extra.alarm.SKIP_UI", "true",
        ])
        return f"Ji Big Boss, {hr:02d}:{mn:02d} ka alarm set kar diya hai."

    m_timer = re.search(r"(?:timer|टाइमर)\s*(?:set\s*karo|lagao|laga\s*do|set|लगाओ|लगा\s*दो)?\s*(?:for\s*|ka\s*|का\s*)?(\d{1,3})\s*(minute|min|second|sec|मिनट|सेकंड)", low)
    if m_timer:
        val = int(m_timer.group(1))
        unit = m_timer.group(2)
        secs = val * 60 if unit.startswith(("min", "मिन")) else val
        _run([
            "am", "start", 
            "-a", "android.intent.action.SET_TIMER",
            "--ei", "android.intent.extra.alarm.LENGTH", str(secs),
            "--ez", "android.intent.extra.alarm.SKIP_UI", "true",
        ])
        return f"Ji Big Boss, {val} {unit} ka timer chalu kar diya hai."

# 8. Direct Phone Call (Number OR Contact Name - Any Word Order)
    m_call_num = (
        re.search(r"(?:call|dial|phone lagao|call karo|कॉल|फोन लगाओ)\s*(?:to\s*|par\s*|per\s*)?(\+?\d[\d\s-]{1,14}\d)", low)
        or re.search(r"^(\+?\d[\d\s-]{1,14}\d)\s*(?:par\s+|per\s+|ko\s+)?(?:call lagao|call karo|phone lagao|call|कॉल|फोन लगाओ)$", low)
    )
    if m_call_num:
        num = re.sub(r"[\s-]+", "", m_call_num.group(1))
        _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.CALL", "-d", f"tel:{num}"])
        return f"Ji Big Boss, {num} par direct call laga di hai."

    m_call_name = (
        re.search(r"^(?:call|dial)\s+(?:to\s+)?([a-zA-Z\s]{2,25})$", low)
        or re.search(r"^([a-zA-Z\s]{2,25})\s+(?:ko\s+|par\s+|per\s+)?(?:call lagao|call karo|phone lagao|call)$", low)
    )
    if m_call_name:
        target_name = (m_call_name.group(1) or "").strip()
        if target_name:
            cname, cnum = _lookup_contact(target_name)
            if cnum:
                clean_num = re.sub(r"[\s-]+", "", cnum)
                _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.CALL", "-d", f"tel:{clean_num}"])
                return f"Ji Big Boss, {cname} ({clean_num}) ko direct call laga di hai."
            return f"Big Boss, contacts mein '{target_name}' naam nahi mila (ya Termux:API ko Contacts permission dein)."

    # 9. Direct SMS (All Word Orders + +91 + Direct Send)
    if re.search(r"(sms|text message|एसएमएस)", cleaned, re.I):
        sms_clean = re.sub(r"\s+(?:bhejo|bejo|bhej\s*do|bhej\s*de|bhej|send\s*karo|send\s*kar|send\s*de|send|karo|kar|likho|भेजो|भेज\s*दो)$", "", cleaned, flags=re.I).strip()
        who, raw_msg = "", ""
        m1 = re.search(r"^(.+?)\s+(?:ko|par|per|pe|to|को|पर)\s+(?:sms|text message|एसएमएस)\s*(?:bhejo|send|karo|भेजो)?\s*[:\-]?\s*(.+)$", sms_clean, re.I)
        m2 = re.search(r"^(?:sms|text message|एसएमएस)\s+(?:bhejo\s+|send\s+|karo\s+|to\s+|par\s+|per\s+|pe\s+|ko\s+)?(\+?\d[\d\s-]{4,14}\d)\s+(?:ko|par|per|pe|को|पर)\s*[:\-]?\s*(.+)$", sms_clean, re.I)
        m3 = re.search(r"^(?:sms|text message|एसएमएस)\s+(.+?)\s+(\+?\d[\d\s-]{4,14}\d)\s+(?:ko|par|per|pe|को|पर)$", sms_clean, re.I)
        m4 = re.search(r"^(?:sms|text message|एसएमएस)\s+(?:bhejo\s+|send\s+|karo\s+|to\s+)?(.+?)\s+(?:ko|par|per|pe|को|पर)\s*[:\-]?\s*(.+)$", sms_clean, re.I)
        if m1:
            who, raw_msg = m1.group(1), m1.group(2)
        elif m2:
            who, raw_msg = m2.group(1), m2.group(2)
        elif m3:
            raw_msg, who = m3.group(1), m3.group(2)
        elif m4:
            who, raw_msg = m4.group(1), m4.group(2)

        if who and raw_msg:
            who = re.sub(r"^(?:par|per|pe|to|ko|पर|को)\s+", "", who.strip(), flags=re.I)
            raw_msg = re.sub(r"^(?:message|msg|ki|ke)\s+", "", raw_msg.strip(), flags=re.I)
            only_digits = re.sub(r"[^\d]", "", who)
            if len(only_digits) >= 5:
                num = ("+91" + only_digits) if len(only_digits) == 10 else ("+" + only_digits if who.strip().startswith("+") else only_digits)
                label = num
            else:
                cname, cnum = _lookup_contact(who)
                if not cnum:
                    return f"Big Boss, SMS ke liye contacts mein '{who}' nahi mila."
                c_dig = re.sub(r"[^\d]", "", cnum)
                num = ("+91" + c_dig) if len(c_dig) == 10 else cnum.strip()
                label = cname
            _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.SENDTO", "-d", f"smsto:{num}", "--es", "sms_body", raw_msg])
            return f"Ji Big Boss, {label} ko SMS bhejne ke liye Messages khol diya hai."

    # 9B. WhatsApp Voice / Video Call (Number OR Contact Name)
    if re.search(r"(whatsapp|व्हाट्सएप)", cleaned, re.I) and re.search(r"(call|video\s*call|कॉल)", cleaned, re.I):
        is_video = bool(re.search(r"(video|वीडियो)", cleaned, re.I))
        m_wc = (
            re.search(r"^(.+?)\s+(?:ko\s+|par\s+|per\s+|को\s+)?(?:whatsapp|व्हाट्सएप)\s+(?:video\s+)?(?:call|कॉल)", cleaned, re.I)
            or re.search(r"^(?:whatsapp|व्हाट्सएप)\s+(?:video\s+)?(?:call|कॉल)\s+(?:to\s+|par\s+|per\s+|ko\s+)?(.+?)(?:\s+(?:ko|par|per|karo|kar|lagao))?$", cleaned, re.I)
        )
        if m_wc:
            who = (m_wc.group(1) or "").strip()
            digits = re.sub(r"[^\d]", "", who)
            if len(digits) >= 10:
                num = ("91" + digits) if len(digits) == 10 else digits
                label = num
            else:
                cname, cnum = _lookup_contact(who)
                if not cnum:
                    return f"Big Boss, WhatsApp call ke liye contacts mein '{who}' nahi mila."
                c_digits = re.sub(r"[^\d]", "", cnum)
                num = ("91" + c_digits) if len(c_digits) == 10 else c_digits
                label = cname
            _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", f"https://wa.me/{num}"])
            kind = "video call" if is_video else "call"
            return f"Ji Big Boss, {label} ko WhatsApp {kind} ke liye chat khol di hai (upar {kind} icon par tap karein)."

    # 10. WhatsApp Direct Message (ANY Word Order)
    if re.search(r"(whatsapp|व्हाट्सएप)", cleaned, re.I):
        wa_clean = re.sub(r"\s+(?:bhejo|bejo|bhej\s*do|bhej\s*de|bhej|send\s*karo|send\s*kar|send\s*de|send|karo|kar|likho|भेजो|भेज\s*दो)$", "", cleaned, flags=re.I).strip()
        m_wa = (
            re.search(r"^(?:whatsapp|व्हाट्सएप)\s+(?:par\s+|per\s+|pe\s+|to\s+|पर\s+)?(.+?)\s+(?:ko\s+|को\s+)(?:message\s+|msg\s+|bhejo\s+|send\s+|भेजो\s+)?[:\-]?\s*(.+)$", wa_clean, re.I)
            or re.search(r"^(.+?)\s+(?:ko\s+|को\s+)(?:whatsapp|व्हाट्सएप)\s+(?:par\s+|per\s+|pe\s+|पर\s+)?(?:message\s+|msg\s+|bhejo\s+|send\s+|भेजो\s+)?[:\-]?\s*(.+)$", wa_clean, re.I)
        )
        if m_wa:
            who = re.sub(r"^(?:par|per|pe|to|पर)\s+", "", (m_wa.group(1) or "").strip(), flags=re.I)
            raw_msg = re.sub(r"^(?:message|msg|ki|ke)\s+", "", (m_wa.group(2) or "").strip(), flags=re.I)
            digits = re.sub(r"[^\d]", "", who)
            if len(digits) >= 10:
                num = ("91" + digits) if len(digits) == 10 else digits
                label = num
            else:
                cname, cnum = _lookup_contact(who)
                if not cnum:
                    return f"Big Boss, WhatsApp ke liye contacts mein '{who}' nahi mila."
                c_digits = re.sub(r"[^\d]", "", cnum)
                num = ("91" + c_digits) if len(c_digits) == 10 else c_digits
                label = cname
            msg = urllib.parse.quote(raw_msg)
            _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", f"https://wa.me/{num}?text={msg}"])
            return f"Ji Big Boss, WhatsApp par {label} ke liye message taiyar kar ke khol diya hai."

    # 11. Google Maps Navigation
    m_nav = re.search(r"(?:navigate\s+to|directions\s+to|rasta\s+dikhao)\s+(.+)|^(.+?)\s+(?:ka\s+rasta\s+dikhao|le\s+chalo|navigate\s+karo)$", cleaned, re.I)
    if m_nav:
        dest = (m_nav.group(1) or m_nav.group(2) or "").strip()
        enc = urllib.parse.quote(dest)
        _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", f"google.navigation:q={enc}"])
        return f"Ji Big Boss, Google Maps par {dest} ka navigation start kar diya hai."

    # 12. YouTube Play / Search
    m_yt = re.search(r"(?:(?:youtube|यूट्यूब|युटुब)\s+(?:par|pe|mein|me|पर|में)\s+(.+?)\s*(?:chalao|play karo|search karo|dikhao|lagao|चलाओ|दिखाओ|लगाओ)|play\s+(.+?)\s+on\s+youtube)", cleaned, re.I)
    if m_yt:
        q = (m_yt.group(1) or m_yt.group(2) or "").strip()
        enc = urllib.parse.quote(q)
        _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", f"https://www.youtube.com/results?search_query={enc}"])
        return f"Ji Big Boss, YouTube par {q} search kar diya hai."

    # 13. Google Search
    m_gg = re.search(r"(?:(?:google|गूगल)\s+(?:par|pe|mein|me|पर|में)\s+(.+?)\s*(?:search karo|dhundo|batao|dikhao|खोजो|दिखाओ)|search\s+(.+?)\s+on\s+google)", cleaned, re.I)
    if m_gg:
        q = (m_gg.group(1) or m_gg.group(2) or "").strip()
        enc = urllib.parse.quote(q)
        _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", f"https://www.google.com/search?q={enc}"])
        return f"Ji Big Boss, Google par {q} khol diya hai."

    # 14. Quick Settings Panels
    if any(w in low for w in ("setting", "settings", "सेटिंग", "सेटिंग्स")):
        for k, action in SETTINGS_INTENTS.items():
            if k in low:
                _run(["am", "start", "-f", "0x10000000", "-a", action])
                return f"Ji Big Boss, {k.upper()} settings khol di hain."

    # 15. Camera
    if re.search(r"(camera|selfie|photo khicho|कैमरा|सेल्फी|फोटो)", low) and re.search(r"(open|kholo|chalu|start|khicho|ओपन|खोलो|चालू|खींचो)", low):
        _run(["am", "start", "-f", "0x10000000", "-a", "android.media.action.IMAGE_CAPTURE"])
        return "Ji Big Boss, Camera open kar diya hai."

    # 16. Open Any App (Fuzzy Spelling + Short/Long Forms + All Languages)
    open_verbs = (
        r"open\s*karo|open\s*kar\s*do|open\s*kar\s*de|open\s*kr|open|"
        r"launch\s*karo|launch\s*kar|launch|start\s*karo|start\s*kar|start|run|"
        r"kholo|khol\s*do|khol\s*de|kholna|khulwao|khol|"
        r"chalu\s*karo|chalu\s*kar\s*do|chalu\s*kar\s*de|chalu\s*kar|chalu|chala\s*do|chala|"
        r"on\s*karo|on\s*kar\s*do|on\s*kar\s*de|on\s*kar|"
        r"ओपन\s*करो|ओपन\s*कर\s*दो|ओपन\s*कर|ओपन|"
        r"खोलो|खोल\s*दो|खोल\s*दे|खोलना|खुलवाओ|खोल|"
        r"चालू\s*करो|चालू\s*कर\s*दो|चालू\s*कर|चालू|चलाओ|चला\s*दो|चला|"
        r"ऑन\s*करो|ऑन\s*कर\s*दो|ऑन\s*कर|"
        r"उघड|उघडा|ખોલો|ખોલ|திற|తెరువు|খোলো|খুলুন|ਖੋਲ੍ਹੋ|کھولو|کھول"
    )
    m_open = (
        re.search(rf"^(?:please\s+|plz\s+|zara\s+|जरा\s+|प्लीज\s+)?(?:{open_verbs})\s+(?:the\s+|app\s+|ऐप\s+)?(.+?)(?:\s+(?:app|ऐप|ko|को))?$", low, re.I)
        or re.search(rf"^(?:please\s+|plz\s+|zara\s+|जरा\s+|प्लीज\s+)?(.+?)\s+(?:app\s+|ऐप\s+|ko\s+|को\s+)?(?:{open_verbs})$", low, re.I)
    )
    if m_open:
        import difflib
        raw_app = re.sub(r"\s+", " ", m_open.group(1).strip().strip("\"\'“”‘’")).lower()
        app_aliases = {
            "yt music": "com.google.android.apps.youtube.music",
            "youtube music": "com.google.android.apps.youtube.music",
            "you tube music": "com.google.android.apps.youtube.music",
            "ytm": "com.google.android.apps.youtube.music",
            "वाईटी म्यूजिक": "com.google.android.apps.youtube.music",
            "यूट्यूब म्यूजिक": "com.google.android.apps.youtube.music",
            "yt": "com.google.android.youtube",
            "youtube": "com.google.android.youtube",
            "you tube": "com.google.android.youtube",
            "यूट्यूब": "com.google.android.youtube",
            "wa": "com.whatsapp",
            "whatsapp": "com.whatsapp",
            "whats app": "com.whatsapp",
            "व्हाट्सएप": "com.whatsapp",
            "वाट्सएप": "com.whatsapp",
            "insta": "com.instagram.android",
            "instagram": "com.instagram.android",
            "ig": "com.instagram.android",
            "इंस्टाग्राम": "com.instagram.android",
            "fb": "com.facebook.katana",
            "facebook": "com.facebook.katana",
            "फेसबुक": "com.facebook.katana",
            "chrome": "com.android.chrome",
            "google chrome": "com.android.chrome",
            "क्रोम": "com.android.chrome",
            "maps": "com.google.android.apps.maps",
            "google maps": "com.google.android.apps.maps",
            "map": "com.google.android.apps.maps",
            "मैप्स": "com.google.android.apps.maps",
            "gmail": "com.google.android.gm",
            "mail": "com.google.android.gm",
            "जीमेल": "com.google.android.gm",
            "play store": "com.android.vending",
            "playstore": "com.android.vending",
            "प्ले स्टोर": "com.android.vending",
            "spotify": "com.spotify.music",
            "स्पॉटिफाई": "com.spotify.music",
            "tg": "org.telegram.messenger",
            "telegram": "org.telegram.messenger",
            "टेलीग्राम": "org.telegram.messenger",
            "snap": "com.snapchat.android",
            "snapchat": "com.snapchat.android",
            "स्नैपचैट": "com.snapchat.android",
            "paytm": "net.one97.paytm",
            "पेटीएम": "net.one97.paytm",
            "phonepe": "com.phonepe.app",
            "phone pe": "com.phonepe.app",
            "फोनपे": "com.phonepe.app",
            "gpay": "com.google.android.apps.nbu.paisa.user",
            "google pay": "com.google.android.apps.nbu.paisa.user",
            "गूगल पे": "com.google.android.apps.nbu.paisa.user",
            "gallery": "com.vivo.gallery",
            "photos": "com.google.android.apps.photos",
            "google photos": "com.google.android.apps.photos",
            "गैलरी": "com.vivo.gallery",
            "calc": "com.android.bbkcalculator",
            "calculator": "com.android.bbkcalculator",
            "कैलकुलेटर": "com.android.bbkcalculator",
            "clock": "com.android.deskclock",
            "alarm": "com.android.deskclock",
            "contacts": "com.android.contacts",
            "messages": "com.google.android.apps.messaging",
            "sms": "com.google.android.apps.messaging",
            "files": "com.google.android.apps.nbu.files",
            "file manager": "com.google.android.apps.nbu.files",
            "drive": "com.google.android.apps.docs",
            "google drive": "com.google.android.apps.docs",
        }
        uri_fallbacks = {
            "com.google.android.apps.youtube.music": "https://music.youtube.com",
            "com.google.android.youtube": "https://www.youtube.com",
            "com.whatsapp": "https://wa.me/",
            "com.instagram.android": "https://www.instagram.com",
        }
        if raw_app in SETTINGS_INTENTS:
            _run(["am", "start", "-f", "0x10000000", "-a", SETTINGS_INTENTS[raw_app]])
            return f"Ji Big Boss, {raw_app.upper()} settings khol di hain."
        matched_key = raw_app if raw_app in app_aliases else None
        if not matched_key:
            close = difflib.get_close_matches(raw_app, list(app_aliases.keys()), n=1, cutoff=0.72)
            if close:
                matched_key = close[0]
        pkg = app_aliases.get(matched_key) if matched_key else _find_installed_package(raw_app)
        display_name = matched_key or raw_app
        if pkg:
            if pkg in uri_fallbacks:
                _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", uri_fallbacks[pkg]])
                return f"Ji Big Boss, {display_name} open kar diya hai."
            if _launch_package(pkg):
                return f"Ji Big Boss, {display_name} open kar diya hai."
            if pkg in uri_fallbacks:
                _run(["am", "start", "-f", "0x10000000", "-a", "android.intent.action.VIEW", "-d", uri_fallbacks[pkg]])
                return f"Ji Big Boss, {display_name} open kar diya hai."
            return f"Big Boss, {display_name} phone mein install nahi hai ya disable hai."
        return f"Big Boss, {raw_app} app phone mein nahi mila."

    return None
