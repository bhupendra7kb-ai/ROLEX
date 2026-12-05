from datetime import datetime
import asyncio
import json
from pathlib import Path
from aiohttp import web
from core.phone_automator import execute_phone_action
from core.brain import truncate_session_from, append_msg, ensure_session, load_sessions, save_sessions, stream_reply

BASE_DIR = Path(__file__).resolve().parent
UI_FILE = BASE_DIR / "static" / "index.html"


async def home(request: web.Request) -> web.Response:
    return web.FileResponse(UI_FILE)


async def get_sessions(request: web.Request) -> web.Response:
    return web.json_response(load_sessions())


async def clear_sessions(request: web.Request) -> web.Response:
    save_sessions({"sessions": []})
    return web.json_response({"ok": True})


async def chat_stream(request: web.Request) -> web.StreamResponse:
    body = await request.json()
    message = (body.get("message") or "").strip()
    attachments = body.get("attachments") or []
    if not message and not attachments:
        return web.json_response({"error": "Empty message"}, status=400)

    first_label = message or (attachments[0].get("name") if attachments else "Media Chat")
    session = ensure_session(body.get("session_id"), first_label)
    sid = session["id"]
    trunc_idx = body.get("truncate_from")
    if isinstance(trunc_idx, int) and trunc_idx >= 0:
        truncate_session_from(sid, trunc_idx)

    resp = web.StreamResponse(
        status=200,
        headers={
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )
    await resp.prepare(request)
    await resp.write(f"data: {json.dumps({'session_id': sid, 'title': session['title']})}\n\n".encode("utf-8"))

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()
    auto_reply = execute_phone_action(message)
    if auto_reply:
        append_msg(sid, "assistant", auto_reply)
        import core.phone_automator as _pa_mod
        _launch_url = getattr(_pa_mod, "LAST_LAUNCH_URL", "")
        await resp.write(f"data: {json.dumps({'type': 'chunk', 'delta': auto_reply, 'text': auto_reply})}\n\n".encode("utf-8"))
        if _launch_url:
            await resp.write(f"data: {json.dumps({'type': 'open_url', 'url': _launch_url})}\n\n".encode("utf-8"))
        await resp.write(b'data: {"type": "done"}\n\n')
        await resp.write_eof()
        return resp

    def worker():
        try:
            for token in stream_reply(sid, message, attachments):
                loop.call_soon_threadsafe(queue.put_nowait, ("delta", token))
            loop.call_soon_threadsafe(queue.put_nowait, ("done", None))
        except Exception as exc:
            err_msg = f"Error: {exc}"
            append_msg(sid, "assistant", err_msg)
            loop.call_soon_threadsafe(queue.put_nowait, ("error", err_msg))

    loop.run_in_executor(None, worker)

    while True:
        kind, payload = await queue.get()
        if kind == "delta":
            await resp.write(f"data: {json.dumps({'delta': payload})}\n\n".encode("utf-8"))
        elif kind == "error":
            await resp.write(f"data: {json.dumps({'error': payload})}\n\n".encode("utf-8"))
            break
        else:
            await resp.write(f"data: {json.dumps({'done': True, 'session_id': sid})}\n\n".encode("utf-8"))
            break

    await resp.write_eof()
    return resp



async def download_upload(request: web.Request) -> web.Response:
    fname = Path(request.match_info["fname"]).name
    fpath = BASE_DIR / "data" / "uploads" / fname
    if not fpath.exists():
        return web.Response(status=404, text="File not found")
    orig = fname.split("_", 1)[1] if "_" in fname else fname
    return web.FileResponse(fpath, headers={"Content-Disposition": f'attachment; filename="{orig}"'})

async def tts_audio(request: web.Request) -> web.Response:
    import os, subprocess
    from aiohttp import ClientSession, ClientTimeout
    data = await request.json()
    txt = (data.get("text") or "").strip()[:750]
    if not txt:
        return web.Response(status=204)

    env_file = Path(__file__).resolve().parent / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip()

    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB").strip()

    # Always use ElevenLabs Multilingual v2 for BOTH Hindi & English (Heavy AI Voice)
    if api_key and voice_id:
        try:
            url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?optimize_streaming_latency=4"
            headers = {
                "xi-api-key": api_key,
                "Content-Type": "application/json",
                "Accept": "audio/mpeg",
            }
            payload = {
                "text": txt,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {
                    "stability": 0.38,
                    "similarity_boost": 0.85,
                    "style": 0.45,
                    "use_speaker_boost": True
                }
            }
            async with ClientSession(timeout=ClientTimeout(total=15)) as sess:
                async with sess.post(url, headers=headers, json=payload) as resp:
                    if resp.status == 200:
                        audio_bytes = await resp.read()
                        if audio_bytes:
                            return web.Response(body=audio_bytes, content_type="audio/mpeg")
        except Exception:
            pass

    # Fallback only if ElevenLabs fails
    try:
        import edge_tts
        comm = edge_tts.Communicate(txt, "hi-IN-MadhurNeural", pitch="-8Hz", rate="+2%")
        audio_bytes = bytearray()
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                audio_bytes.extend(chunk["data"])
        if audio_bytes:
            return web.Response(body=bytes(audio_bytes), content_type="audio/mpeg")
    except Exception:
        pass

    try:
        subprocess.Popen(["termux-tts-speak", txt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return web.Response(text="TERMUX_TTS", status=202)
    except Exception:
        return web.Response(status=204)


UPDATE_META = BASE_DIR / "data" / "update_meta.json"

def _get_local_commit() -> str:
    import subprocess
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(BASE_DIR), stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return ""

def _read_meta() -> dict:
    if UPDATE_META.exists():
        try:
            return json.loads(UPDATE_META.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"last_updated": "Never"}

async def check_update(request: web.Request) -> web.Response:
    import subprocess
    meta = _read_meta()
    local_sha = _get_local_commit()
    remote_sha = ""
    try:
        out = subprocess.check_output(
            ["git", "ls-remote", "origin", "HEAD"],
            cwd=str(BASE_DIR),
            stderr=subprocess.DEVNULL,
            timeout=8,
        ).decode().strip()
        if out:
            remote_sha = out.split()[0]
    except Exception:
        pass
    has_update = bool(remote_sha and local_sha and remote_sha != local_sha)
    return web.json_response({
        "has_update": has_update,
        "local_sha": local_sha[:7],
        "remote_sha": remote_sha[:7],
        "last_updated": meta.get("last_updated", "Never"),
    })

async def run_hard_update(request: web.Request) -> web.StreamResponse:
    import os, sys, shutil, subprocess
    resp = web.StreamResponse(
        status=200,
        headers={
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        },
    )
    await resp.prepare(request)

    async def send_pct(pct: int, msg: str, done: bool = False):
        await resp.write(f"data: {json.dumps({"pct": pct, "msg": msg, "done": done})}\n\n".encode("utf-8"))

    try:
        await send_pct(15, "Connecting to ROLEX Cloud...")
        await asyncio.sleep(0.25)
        subprocess.run(["git", "fetch", "--all", "--prune"], cwd=str(BASE_DIR), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        await send_pct(45, "Downloading latest core & UI...")
        await asyncio.sleep(0.25)
        subprocess.run(["git", "reset", "--hard", "origin/main"], cwd=str(BASE_DIR), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        await send_pct(75, "Syncing Android & Web assets...")
        www_ui = BASE_DIR / "android-app" / "www" / "index.html"
        if UI_FILE.exists() and www_ui.parent.exists():
            shutil.copy2(UI_FILE, www_ui)

        await send_pct(90, "Clearing old cache & saving timestamp...")
        now_str = datetime.now().strftime("%d %b %Y, %I:%M %p")
        UPDATE_META.parent.mkdir(parents=True, exist_ok=True)
        UPDATE_META.write_text(json.dumps({"last_updated": now_str, "sha": _get_local_commit()[:7]}), encoding="utf-8")

        import importlib
        import core.brain as _cb
        import core.phone_automator as _cp
        importlib.reload(_cp)
        importlib.reload(_cb)
        global truncate_session_from, append_msg, ensure_session, load_sessions, save_sessions, stream_reply, execute_phone_action
        truncate_session_from = _cb.truncate_session_from
        append_msg = _cb.append_msg
        ensure_session = _cb.ensure_session
        load_sessions = _cb.load_sessions
        save_sessions = _cb.save_sessions
        stream_reply = _cb.stream_reply
        execute_phone_action = _cp.execute_phone_action

        await send_pct(100, "Hard Update Complete! Reloading UI...", done=True)
        await resp.write_eof()
        return resp
    except Exception as exc:
        await send_pct(100, f"Update failed: {exc}", done=True)
        await resp.write_eof()
        return resp

def create_app() -> web.Application:
    async def api_voice_cmd(request):
        try:
            data = await request.json()
            msg = (data.get('message') or '').strip()
            if not msg:
                return web.json_response({'reply': '', 'open_url': ''})
            import core.phone_automator as _pa_mod
            reply = execute_phone_action(msg)
            open_url = getattr(_pa_mod, 'LAST_LAUNCH_URL', '')
            if not reply:
                reply = 'Ji Big Boss, command samajh nahi aaya.'
            return web.json_response({'reply': reply, 'open_url': open_url})
        except Exception as exc:
            return web.json_response({'reply': f'Error: {exc}', 'open_url': ''})

    app = web.Application(client_max_size=25 * 1024 * 1024)
    app.router.add_post("/api/voice_cmd", api_voice_cmd)
    app.router.add_get("/", home)
    app.router.add_get("/api/update/check", check_update)
    app.router.add_post("/api/update/now", run_hard_update)
    app.router.add_get("/api/sessions", get_sessions)
    app.router.add_delete("/api/sessions", clear_sessions)
    app.router.add_post("/api/chat-stream", chat_stream)
    app.router.add_post("/api/tts", tts_audio)
    app.router.add_get("/api/download/{fname}", download_upload)
    app.router.add_static("/uploads", BASE_DIR / "data" / "uploads")
    app.router.add_static("/static", BASE_DIR / "static")
    return app



if __name__ == "__main__":
    web.run_app(create_app(), host="127.0.0.1", port=8000)
