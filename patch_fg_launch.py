from pathlib import Path
import re

# 1. Patch core/phone_automator.py to record the last launched URL
pa = Path("core/phone_automator.py")
pt = pa.read_text(encoding="utf-8")
if "LAST_LAUNCH_URL = " not in pt:
    pt = 'LAST_LAUNCH_URL = ""\n' + pt
    pt = re.sub(
        r"(def _run\([^)]*\):[^\n]*\n)",
        r'\1    global LAST_LAUNCH_URL\n    if isinstance(cmd, list) and "-d" in cmd:\n        try:\n            _u = cmd[cmd.index("-d") + 1]\n            if _u.startswith(("https://", "http://", "spotify:")):\n                LAST_LAUNCH_URL = _u\n        except Exception:\n            pass\n',
        pt,
        count=1
    )
    pt = re.sub(
        r"(def execute_phone_action\([^)]*\):[^\n]*\n)",
        r'\1    global LAST_LAUNCH_URL\n    LAST_LAUNCH_URL = ""\n',
        pt,
        count=1
    )
    pa.write_text(pt, encoding="utf-8")
print("1_AUTOMATOR_OK")

# 2. Patch app.py to send open_url SSE event to ROLEX App
ap = Path("app.py")
at = ap.read_text(encoding="utf-8")
old_sse = """        await resp.write(f"data: {json.dumps({'type': 'chunk', 'delta': auto_reply, 'text': auto_reply})}\\n\\n".encode("utf-8"))"""
new_sse = """        import core.phone_automator as _pa_mod
        _launch_url = getattr(_pa_mod, "LAST_LAUNCH_URL", "")
        await resp.write(f"data: {json.dumps({'type': 'chunk', 'delta': auto_reply, 'text': auto_reply})}\\n\\n".encode("utf-8"))
        if _launch_url:
            await resp.write(f"data: {json.dumps({'type': 'open_url', 'url': _launch_url})}\\n\\n".encode("utf-8"))"""
if "'type': 'open_url'" not in at:
    assert old_sse in at, "app.py SSE line not found"
    at = at.replace(old_sse, new_sse, 1)
    ap.write_text(at, encoding="utf-8")
print("2_APP_OK")

# 3. Patch static/index.html to open the URL from foreground ROLEX App
hp = Path("static/index.html")
ht = hp.read_text(encoding="utf-8")
if "open_url" not in ht:
    m = re.search(r"if\s*\(\s*([a-zA-Z0-9_$]+)\.type\s*===?\s*['\"]chunk['\"]\s*\)", ht)
    assert m, "index.html chunk handler not found"
    v = m.group(1)
    inject = (
        f"if ({v}.type === 'open_url' && {v}.url) {{ "
        f"const _a = document.createElement('a'); _a.href = {v}.url; _a.target = '_blank'; _a.rel = 'noopener'; "
        f"document.body.appendChild(_a); _a.click(); _a.remove(); }} else "
    )
    ht = ht[:m.start()] + inject + ht[m.start():]
    hp.write_text(ht, encoding="utf-8")
print("3_INDEX_OK")
