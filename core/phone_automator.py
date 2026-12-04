import json
import re
import subprocess
import urllib.parse

APP_PACKAGES = {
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
    "calendar": "com.google.android.calendar",
    "contacts": "com.google.android.contacts",
    "messages": "com.google.android.apps.messaging",
    "files": "com.google.android.documentsui",
    "file manager": "com.google.android.documentsui",
    "termux": "com.termux",
}

APP_URLS = {
    "com.google.android.youtube": "https://www.youtube.com",
    "com.whatsapp": "https://api.whatsapp.com",
    "com.instagram.android": "https://www.instagram.com",
    "org.telegram.messenger": "https://t.me",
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
    "developer": "android.settings.APPLICATION_DEVELOPMENT_SETTINGS",
}

def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=6)
        return p.returncode, (p.stdout or p.stderr or "").strip()
    except Exception as e:
        return 1, str(e)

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
    # Method 1: Resolve exact launcher activity & start with --user 0
    rc, act = _run(["cmd", "package", "resolve-activity", "--brief", "-c", "android.intent.category.LAUNCHER", pkg])
    if rc == 0 and "/" in act:
        comp = act.splitlines()[-1].strip()
        r1, _ = _run(["am", "start", "--user", "0", "-n", comp])
        if r1 == 0:
            return True
    # Method 2: monkey launcher
    r2, _ = _run(["monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"])
    if r2 == 0:
        return True
    # Method 3: Deep link fallback for popular apps
    if pkg in APP_URLS:
        r3, _ = _run(["am", "start", "--user", "0", "-a", "android.intent.action.VIEW", "-d", APP_URLS[pkg]])
        if r3 == 0:
            return True
    return False

def execute_phone_action(user_text: str) -> str | None:
    raw = (user_text or "").strip()
    if not raw:
        return None
    # Strip leading wake words in English & Hindi ("hey rolex", "रोलेक्स", etc.)
    cleaned = re.sub(r"^(?:hey|hi|hello|oye|ok|okay)?\s*(?:rolex|रोलेक्स)[,\s]*", "", raw, flags=re.I).strip()
    low = cleaned.lower()

    # 1. Flashlight / Torch (English + Hindi)
    if re.search(r"(torchlight|flashlight|flash\s*light|torch|light|टॉर्च|फ्लैश|लाइट)", low) and re.search(r"(on|off|chalu|kholo|jalao|band|bujhao|karo|ऑन|ऑफ|चालू|बंद|जलाओ|बुझाओ)", low):
        turn_on = bool(re.search(r"(on|chalu|kholo|jalao|ऑन|चालू|जलाओ)", low)) and not bool(re.search(r"(off|band|bujhao|ऑफ|बंद|बुझाओ)", low))
        state = "on" if turn_on else "off"
        rc, _ = _run(["termux-torch", state])
        if rc == 0:
            return f"Ji Big Boss, phone ki torch {state.upper()} kar di hai."
        return f"Big Boss, torch {state} karne ke liye Termux:API app aur camera permission chahiye."

    # 2. Battery Status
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

    # 3. Volume Control
    m_vol = re.search(r"(?:volume|awaz|awaaz|वॉल्यूम|आवाज)\s*(?:को\s*|ko\s*)?(full|max|high|low|mute|silent|kam|jyada|zyada|फुल|कम|ज्यादा|\d{1,2})", low)
    if m_vol:
        val_str = m_vol.group(1)
        if val_str in ("full", "max", "high", "फुल"):
            lvl = 15
        elif val_str in ("mute", "silent"):
            lvl = 0
        elif val_str in ("low", "kam", "कम"):
            lvl = 4
        elif val_str in ("jyada", "zyada", "ज्यादा"):
            lvl = 12
        else:
            lvl = max(0, min(15, int(val_str)))
        rc, _ = _run(["termux-volume", "music", str(lvl)])
        if rc == 0:
            return f"Ji Big Boss, media volume {lvl} par set kar diya hai."

    # 4. Brightness Control
    m_bri = re.search(r"(?:brightness|roshni|ब्राइटनेस|रोशनी)\s*(?:को\s*|ko\s*)?(full|max|high|low|kam|jyada|zyada|फुल|कम|ज्यादा|\d{1,3})", low)
    if m_bri:
        b_str = m_bri.group(1)
        if b_str in ("full", "max", "high", "फुल"):
            bval = 255
        elif b_str in ("low", "kam", "कम"):
            bval = 40
        elif b_str in ("jyada", "zyada", "ज्यादा"):
            bval = 200
        else:
            bval = max(10, min(255, int(b_str)))
        rc, _ = _run(["termux-brightness", str(bval)])
        if rc == 0:
            return "Ji Big Boss, screen brightness adjust kar di hai."

    # 5. Direct Phone Call (Number)
    m_call = re.search(r"(?:call|dial|phone lagao|call karo|कॉल|फोन लगाओ)\s*(?:to\s*)?(\+?\d[\d\s-]{6,14}\d)", low)
    if m_call:
        num = re.sub(r"[\s-]+", "", m_call.group(1))
        _run(["am", "start", "--user", "0", "-a", "android.intent.action.DIAL", "-d", f"tel:{num}"])
        return f"Ji Big Boss, {num} par dialer khol diya hai."

    # 6. WhatsApp Direct Message
    m_wa = re.search(r"(?:whatsapp|व्हाट्सएप)\s+(?:par\s+|pe\s+|to\s+|पर\s+)?(\+?\d[\d\s-]{7,14}\d)\s+(?:ko\s+|को\s+)?(?:message|msg|bhejo|send|भेजो)?\s*[:\-]?\s*(.+)", cleaned, re.I)
    if m_wa:
        num = re.sub(r"[^\d]", "", m_wa.group(1))
        if len(num) == 10:
            num = "91" + num
        msg = urllib.parse.quote(m_wa.group(2).strip())
        _run(["am", "start", "--user", "0", "-a", "android.intent.action.VIEW", "-d", f"https://wa.me/{num}?text={msg}"])
        return f"Ji Big Boss, WhatsApp par {num} ke liye message taiyar kar ke khol diya hai."

    # 7. YouTube Play / Search
    m_yt = re.search(r"(?:(?:youtube|यूट्यूब|युटुब)\s+(?:par|pe|mein|me|पर|में)\s+(.+?)\s*(?:chalao|play karo|search karo|dikhao|lagao|चलाओ|दिखाओ|लगाओ)|play\s+(.+?)\s+on\s+youtube)", cleaned, re.I)
    if m_yt:
        q = (m_yt.group(1) or m_yt.group(2) or "").strip()
        enc = urllib.parse.quote(q)
        _run(["am", "start", "--user", "0", "-a", "android.intent.action.VIEW", "-d", f"https://www.youtube.com/results?search_query={enc}"])
        return f"Ji Big Boss, YouTube par {q} search kar diya hai."

    # 8. Google Search
    m_gg = re.search(r"(?:(?:google|गूगल)\s+(?:par|pe|mein|me|पर|में)\s+(.+?)\s*(?:search karo|dhundo|batao|dikhao|खोजो|दिखाओ)|search\s+(.+?)\s+on\s+google)", cleaned, re.I)
    if m_gg:
        q = (m_gg.group(1) or m_gg.group(2) or "").strip()
        enc = urllib.parse.quote(q)
        _run(["am", "start", "--user", "0", "-a", "android.intent.action.VIEW", "-d", f"https://www.google.com/search?q={enc}"])
        return f"Ji Big Boss, Google par {q} khol diya hai."

    # 9. Quick Settings Panels
    if any(w in low for w in ("setting", "settings", "सेटिंग", "सेटिंग्स")):
        for k, action in SETTINGS_INTENTS.items():
            if k in low:
                _run(["am", "start", "--user", "0", "-a", action])
                return f"Ji Big Boss, {k.upper()} settings khol di hain."

    # 10. Camera
    if re.search(r"(camera|selfie|photo khicho|कैमरा|सेल्फी|फोटो)", low) and re.search(r"(open|kholo|chalu|start|khicho|ओपन|खोलो|चालू|खींचो)", low):
        _run(["am", "start", "--user", "0", "-a", "android.media.action.IMAGE_CAPTURE"])
        return "Ji Big Boss, Camera open kar diya hai."

    # 11. Open Any App (Handles English + Hindi + joined words like "ओपनयुटुब" or "openyoutube")
    m_open = (
        re.search(r"^(?:open|launch|start|ओपन)\s*(.+)$", low)
        or re.search(r"^(.+?)\s*(?:kholo|open karo|chalu karo|start karo|खोलो|ओपन करो|चालू करो)$", low)
    )
    if m_open:
        app_name = m_open.group(1).strip()
        if app_name in SETTINGS_INTENTS:
            _run(["am", "start", "--user", "0", "-a", SETTINGS_INTENTS[app_name]])
            return f"Ji Big Boss, {app_name.upper()} settings khol di hain."
        pkg = _find_installed_package(app_name)
        if pkg:
            if _launch_package(pkg):
                return f"Ji Big Boss, {app_name} open kar diya hai."
            return f"Big Boss, Android ne background se {app_name} kholne par rok lagayi hai — Termux ko 'Display over other apps' permission dein."
        return f"Big Boss, {app_name} app phone mein nahi mila."

    return None
