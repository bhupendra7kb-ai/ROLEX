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
        await resp.write(f"data: {json.dumps({'type': 'chunk', 'text': auto_reply})}\n\n".encode("utf-8"))
        await resp.write(b'data: {"type": "done"}\n\n')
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

def create_app() -> web.Application:
    app = web.Application(client_max_size=25 * 1024 * 1024)
    app.router.add_get("/", home)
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
