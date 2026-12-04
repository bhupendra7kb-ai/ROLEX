from pathlib import Path
import re

base = Path.home() / "Jarvis-"
core_dir = base / "core"
core_dir.mkdir(exist_ok=True)

# 1. Create core/phone_automator.py
automator_code = '''import json
import re
import subprocess
import urllib.parse

APP_PACKAGES = {
    "whatsapp": "com.whatsapp",
    "whatsapp business": "com.whatsapp.w4b",
    "youtube": "com.google.android.youtube",
    "chrome": "com.android.chrome",
    "browser": "com.android.chrome",
    "instagram": "com.instagram.android",
    "insta": "com.instagram.android",
    "telegram": "org.telegram.messenger",
    "spotify": "com.spotify.music",
    "maps": "com.google.android.apps.maps",
    "google maps": "com.google.android.apps.maps",
    "gmail": "com.google.android.gm",
    "play store": "com.android.vending",
    "playstore": "com.android.vending",
    "settings": "com.android.settings",
    "setting": "com.android.settings",
    "calculator": "com.google.android.calculator",
    "clock": "com.google.android.deskclock",
    "alarm": "com.google.android.deskclock",
    "calendar": "com.google.android.calendar",
    "contacts": "com.google.android.contacts",
    "messages": "com.google.android.apps.messaging",
    "files": "com.google.android.documentsui",
    "file manager": "com.google.android.documentsui",
    "termux": "com.termux",
}

SETTINGS_INTENTS = {
    "wifi": "android.settings.WIFI_SETTINGS",
    "wi-fi": "android.settings.WIFI_SETTINGS",
    "bluetooth": "android.settings.BLUETOOTH_SETTINGS",
    "location": "android.settings.LOCATION_SOURCE_SETTINGS",
    "gps": "android.settings.LOCATION_SOURCE_SETTINGS",
    "display": "android.settings.DISPLAY_SETTINGS",
    "brightness": "android.settings.DISPLAY_SETTINGS",
    "sound": "android.settings.SOUND_SETTINGS",
    "battery": "android.settings.BATTERY_SAVER_SETTINGS",
    "airplane": "android.settings.AIRPLANE_MODE_SETTINGS",
    "hotspot": "android.settings.TETHER_SETTINGS",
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
    rc, out = _run(["pm", "list", "packages"])
    if rc == 0 and out:
        for line in out.splitlines():
            pkg = line.replace("package:", "").strip()
            if key.replace(" ", "") in pkg.lower():
                return pkg
    return None

def execute_phone_action(user_text: str) -> str | None:
    """
    Checks if user_text is a direct phone automation command.
    Returns a natural confirmation reply if executed, or None if normal AI chat should handle it.
    """
    raw = (user_text or "").strip()
    if not raw:
        return None
    low = raw.lower()

    # 1. Flashlight / Torch
    if re.search(r"\\b(torch|flashlight|flash light|light)\\b", low) and re.search(r"\\b(on|off|chalu|kholo|jalao|band|bujhao|karo)\\b", low):
        turn_on = bool(re.search(r"\\b(on|chalu|kholo|jalao)\\b", low)) and not bool(re.search(r"\\b(off|band|bujhao)\\b", low))
        state = "on" if turn_on else "off"
        rc, _ = _run(["termux-torch", state])
        if rc == 0:
            return f"Ji Big Boss, phone ki torch {state.upper()} kar di hai."
        return f"Big Boss, torch {state} karne ke liye Termux:API app aur camera permission chahiye."

    # 2. Battery Status
    if re.search(r"\\b(battery|charge|charging)\\b", low) and re.search(r"\\b(kitni|kitna|status|check|percentage|level|batao|hai)\\b", low):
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
    m_vol = re.search(r"\\b(?:volume|awaz|awaaz)\\s*(?:ko\\s*)?(full|max|high|low|mute|silent|kam|jyada|zyada|\\d{1,2})\\b", low)
    if m_vol:
        val_str = m_vol.group(1)
        if val_str in ("full", "max", "high"):
            lvl = 15
        elif val_str in ("mute", "silent"):
            lvl = 0
        elif val_str in ("low", "kam"):
            lvl = 4
        elif val_str in ("jyada", "zyada"):
            lvl = 12
        else:
            lvl = max(0, min(15, int(val_str)))
        rc, _ = _run(["termux-volume", "music", str(lvl)])
        if rc == 0:
            return f"Ji Big Boss, media volume {lvl} par set kar diya hai."

    # 4. Brightness Control
    m_bri = re.search(r"\\b(?:brightness|roshni)\\s*(?:ko\\s*)?(full|max|high|low|kam|jyada|zyada|\\d{1,3})\\b", low)
    if m_bri:
        b_str = m_bri.group(1)
        if b_str in ("full", "max", "high"):
            bval = 255
        elif b_str in ("low", "kam"):
            bval = 40
        elif b_str in ("jyada", "zyada"):
            bval = 200
        else:
            bval = max(10, min(255, int(b_str)))
        rc, _ = _run(["termux-brightness", str(bval)])
        if rc == 0:
            return f"Ji Big Boss, screen brightness adjust kar di hai."

    # 5. Direct Phone Call (Number)
    m_call = re.search(r"(?:call|dial|phone lagao|call karo)\\s*(?:to\\s*)?(\\+?\\d[\\d\\s-]{6,14}\\d)", low)
    if m_call:
        num = re.sub(r"[\\s-]+", "", m_call.group(1))
        _run(["am", "start", "-a", "android.intent.action.DIAL", "-d", f"tel:{num}"])
        return f"Ji Big Boss, {num} par dialer khol diya hai."

    # 6. WhatsApp Direct Message to Number
    m_wa = re.search(r"whatsapp\\s+(?:par\\s+|pe\\s+|to\\s+)?(\\+?\\d[\\d\\s-]{7,14}\\d)\\s+(?:ko\\s+)?(?:message|msg|bhejo|send)?\\s*[:\\-]?\\s*(.+)", raw, re.I)
    if m_wa:
        num = re.sub(r"[^\\d]", "", m_wa.group(1))
        if len(num) == 10:
            num = "91" + num
        msg = urllib.parse.quote(m_wa.group(2).strip())
        _run(["am", "start", "-a", "android.intent.action.VIEW", "-d", f"https://wa.me/{num}?text={msg}"])
        return f"Ji Big Boss, WhatsApp par {num} ke liye message taiyar kar ke khol diya hai."

    # 7. YouTube Play / Search
    m_yt = re.search(r"(?:youtube\\s+(?:par|pe|mein|me)\\s+(.+?)\\s*(?:chalao|play karo|search karo|dikhao|lagao)|play\\s+(.+?)\\s+on\\s+youtube)", raw, re.I)
    if m_yt:
        q = (m_yt.group(1) or m_yt.group(2) or "").strip()
        enc = urllib.parse.quote(q)
        _run(["am", "start", "-a", "android.intent.action.VIEW", "-d", f"https://www.youtube.com/results?search_query={enc}"])
        return f"Ji Big Boss, YouTube par {q} search kar diya hai."

    # 8. Google Search
    m_gg = re.search(r"(?:google\\s+(?:par|pe|mein|me)\\s+(.+?)\\s*(?:search karo|dhundo|batao|dikhao)|search\\s+(.+?)\\s+on\\s+google)", raw, re.I)
    if m_gg:
        q = (m_gg.group(1) or m_gg.group(2) or "").strip()
        enc = urllib.parse.quote(q)
        _run(["am", "start", "-a", "android.intent.action.VIEW", "-d", f"https://www.google.com/search?q={enc}"])
        return f"Ji Big Boss, Google par {q} khol diya hai."

    # 9. Quick Settings Panels (Wi-Fi, Bluetooth, Hotspot, Location, etc.)
    if "setting" in low or "settings" in low:
        for k, action in SETTINGS_INTENTS.items():
            if k in low:
                _run(["am", "start", "-a", action])
                return f"Ji Big Boss, {k.upper()} settings khol di hain."

    # 10. Camera
    if re.search(r"\\b(camera|selfie|photo khicho)\\b", low) and re.search(r"\\b(open|kholo|chalu|start|khicho)\\b", low):
        _run(["am", "start", "-a", "android.media.action.IMAGE_CAPTURE"])
        return "Ji Big Boss, Camera open kar diya hai."

    # 11. Open Any App ("open whatsapp", "youtube kholo", "instagram chalu karo")
    m_open = re.search(r"^(?:hey\\s+rolex[,\\s]*)?(?:open|launch|start)\\s+([a-z0-9 ._-]{2,30})$", low) or \\
             re.search(r"^(?:hey\\s+rolex[,\\s]*)?([a-z0-9 ._-]{2,30})\\s+(?:kholo|open karo|chalu karo|start karo)$", low)
    if m_open:
        app_name = m_open.group(1).strip()
        if app_name in SETTINGS_INTENTS:
            _run(["am", "start", "-a", SETTINGS_INTENTS[app_name]])
            return f"Ji Big Boss, {app_name.upper()} settings khol di hain."
        pkg = _find_installed_package(app_name)
        if pkg:
            rc, _ = _run(["monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"])
            if rc == 0:
                return f"Ji Big Boss, {app_name.title()} open kar diya hai."
        return f"Big Boss, {app_name} app phone mein nahi mila ya launch nahi ho paya."

    return None
'''

(core_dir / "phone_automator.py").write_text(automator_code, encoding="utf-8")

# 2. Hook execute_phone_action inside app.py chat_stream before LLM streaming
app_p = base / "app.py"
ap = app_p.read_text(encoding="utf-8")

if "from core.phone_automator import execute_phone_action" not in ap:
    ap = ap.replace(
        "from core.brain import",
        "from core.phone_automator import execute_phone_action\nfrom core.brain import",
        1
    )

# Inspect chat_stream to inject fast instant-action response when a phone command matches
if "execute_phone_action(" not in ap:
    m = re.search(r'(?m)^([ \t]+)(?:for|async for)\s+chunk\s+in\s+stream_reply\(', ap)
    if m:
        ind = m.group(1)
        hook = (
            f'{ind}auto_reply = execute_phone_action(prompt)\n'
            f'{ind}if auto_reply:\n'
            f'{ind}    append_msg(session_id, "assistant", auto_reply)\n'
            f'{ind}    await resp.write(f"data: {{json.dumps({{\'type\': \'chunk\', \'text\': auto_reply}})}}\\n\\n".encode("utf-8"))\n'
            f'{ind}    await resp.write(b"data: {\\"type\\": \\"done\\"}\\n\\n")\n'
            f'{ind}    return resp\n'
        )
        # Find exact variable name passed as prompt/text in chat_stream
        cs_block = ap[m.start()-400:m.start()]
        var_m = re.search(r'(\w+)\s*=\s*\(?data\.get\(["\'](?:message|prompt|text)["\']\)', cs_block)
        if var_m:
            hook = hook.replace("execute_phone_action(prompt)", f"execute_phone_action({var_m.group(1)})")
        ap = ap[:m.start()] + hook + ap[m.start():]

compile(ap, str(app_p), "exec")
app_p.write_text(ap, encoding="utf-8")
print("PHONE_AUTOMATOR_INSTALLED_OK")
