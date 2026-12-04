import base64, json, os, re, requests
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from core.persona import SYSTEM_INSTRUCTION

BASE_DIR = Path(__file__).resolve().parent.parent
for env_path in [BASE_DIR / ".env", Path.home() / ".env"]:
    if env_path.exists():
        load_dotenv(env_path, override=False)

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
UPLOADS_DIR = DATA_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)
SESSIONS_FILE = DATA_DIR / "sessions.json"

EXT_MIME = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".webp": "image/webp", ".gif": "image/gif", ".heic": "image/heic",
    ".pdf": "application/pdf", ".webm": "audio/webm", ".m4a": "audio/mp4",
    ".mp4": "audio/mp4", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg"
}
DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

def _now_str() -> str:
    return datetime.now().strftime("%d %b %Y, %I:%M %p")

def _api_key() -> str:
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or key == "yahan_apni_gemini_api_key_dalein":
        raise RuntimeError("GEMINI_API_KEY missing or not set in .env")
    return key

def load_sessions() -> dict:
    if not SESSIONS_FILE.exists():
        return {"sessions": []}
    try:
        data = json.loads(SESSIONS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("sessions"), list):
            return data
    except Exception:
        pass
    return {"sessions": []}

def save_sessions(data: dict) -> None:
    SESSIONS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

def _title(text: str) -> str:
    clean = " ".join((text or "").split()).strip()
    return (clean[:40] + "...") if len(clean) > 40 else (clean or "New Chat")

def ensure_session(session_id: str | None, first_msg: str) -> dict:
    store = load_sessions()
    for s in store["sessions"]:
        if s.get("id") == session_id:
            if not s.get("updated_at"):
                s["updated_at"] = _now_str()
                save_sessions(store)
            return s
    now = _now_str()
    s = {"id": session_id or os.urandom(6).hex(), "title": _title(first_msg), "created_at": now, "updated_at": now, "messages": []}
    store["sessions"].insert(0, s)
    save_sessions(store)
    return s

def append_msg(session_id: str, role: str, content: str, saved_atts: list[dict] | None = None) -> None:
    store = load_sessions()
    now = _now_str()
    target = next((s for s in store["sessions"] if s.get("id") == session_id), None)
    if target is None:
        target = {"id": session_id, "title": _title(content), "created_at": now, "updated_at": now, "messages": []}
        store["sessions"].insert(0, target)
    msg_obj = {"role": role, "content": content, "time": now}
    if saved_atts:
        msg_obj["attachments"] = saved_atts
    target["messages"].append(msg_obj)
    target["updated_at"] = now
    if role == "user" and len(target["messages"]) == 1:
        target["title"] = _title(content)
    save_sessions(store)

def _persist_attachment(name: str, mime: str, b64: str) -> dict:
    safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", name).strip("_") or "file.bin"
    stored_name = f"{os.urandom(4).hex()}_{safe}"
    (UPLOADS_DIR / stored_name).write_bytes(base64.b64decode(b64))
    return {"name": name, "mime_type": mime, "url": f"/uploads/{stored_name}", "download_url": f"/api/download/{stored_name}"}

def truncate_session_from(session_id: str, msg_index: int) -> None:
    if not session_id or msg_index < 0:
        return
    store = load_sessions()
    for s in store["sessions"]:
        if s.get("id") == session_id:
            msgs = s.get("messages", [])
            if msg_index < len(msgs):
                s["messages"] = msgs[:msg_index]
                s["updated_at"] = _now_str()
                save_sessions(store)
            return

def stream_reply(session_id: str, message: str, attachments: list[dict] | None = None):
    key = _api_key()
    store = load_sessions()
    current = next((s for s in store["sessions"] if s.get("id") == session_id), None)
    contents = []
    if current:
        for m in current.get("messages", [])[-12:]:
            role = "user" if m.get("role") == "user" else "model"
            contents.append({"role": role, "parts": [{"text": m.get("content", "")}]})

    parts, labels, saved_atts = [], [], []
    for att in (attachments or []):
        name = (att.get("name") or "attachment").strip()
        ext = Path(name).suffix.lower()
        raw_mime = (att.get("mime_type") or "").split(";")[0].strip()
        mime = EXT_MIME.get(ext) or (raw_mime if raw_mime and raw_mime != "application/octet-stream" else "application/octet-stream")
        b64 = (att.get("data") or "").strip()
        if not b64:
            continue
        labels.append(name)
        saved_atts.append(_persist_attachment(name, mime, b64))
        if mime.startswith(("image/", "audio/", "video/")) or mime == "application/pdf":
            parts.append({"inlineData": {"mimeType": mime, "data": b64}})
        else:
            raw_txt = base64.b64decode(b64).decode("utf-8", errors="replace")
            parts.append({"text": f"[File: {name}]\n{raw_txt[:25000]}"})

    prompt_text = message.strip() or ("Is attached file/photo/voice message ko samajh kar Hinglish mein madad karein." if labels else "")
    if prompt_text:
        parts.append({"text": prompt_text})
    contents.append({"role": "user", "parts": parts})

    append_msg(session_id, "user", message.strip(), saved_atts)

    models = list(dict.fromkeys([DEFAULT_MODEL, "gemini-2.5-flash", "gemini-2.5-flash-lite"]))
    payload = {"systemInstruction": {"parts": [{"text": (f"[LIVE REAL-TIME CLOCK: {datetime.now().strftime('%A, %d %B %Y, %I:%M %p')} IST — Always trust this exact current date and time over training memory.]\n" + SYSTEM_INSTRUCTION)}]}, "contents": contents, "generationConfig": {"maxOutputTokens": 8192, "temperature": 0.7}}
    chunks, last_err = [], None
    for mdl in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:streamGenerateContent?alt=sse&key={key}"
        try:
            with requests.post(url, json=payload, stream=True, timeout=180) as resp:
                resp.encoding = "utf-8"
                if resp.status_code in (404, 429, 500, 502, 503, 504):
                    last_err = f"Model {mdl} ({resp.status_code})"
                    continue
                if resp.status_code != 200:
                    raise RuntimeError(f"Gemini API Error {resp.status_code}: {resp.text[:250]}")
                for raw_line in resp.iter_lines(decode_unicode=True):
                    if not raw_line or not raw_line.startswith("data: "):
                        continue
                    data_str = raw_line[6:].strip()
                    if not data_str or data_str == "[DONE]":
                        continue
                    obj = json.loads(data_str)
                    for cand in obj.get("candidates", []):
                        for part in cand.get("content", {}).get("parts", []):
                            delta = part.get("text", "")
                            if delta:
                                chunks.append(delta)
                                yield delta
                if chunks:
                    break
        except RuntimeError:
            raise
        except Exception as exc:
            last_err = str(exc)
            continue
    if not chunks and last_err:
        raise RuntimeError(f"Sabhi models busy hain: {last_err}")
    append_msg(session_id, "assistant", "".join(chunks).strip() or "Kuch reply nahi mila, Big Boss.")
