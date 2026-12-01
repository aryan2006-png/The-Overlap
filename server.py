"""Full-stack HTTP + SSE + SQLite server for The Overlap (PS 04: Talk About This)."""

from __future__ import annotations

import json
import mimetypes
import os
import queue
import re
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import db
import overlap_engine

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "public" if (BASE_DIR / "public").is_dir() else BASE_DIR / "static"

# Live SSE subscribers keyed by room_code -> list[queue.Queue]
_ROOM_SUBSCRIBERS: dict[str, list[queue.Queue[str]]] = {}
_SUB_LOCK = threading.Lock()


def broadcast_room_event(room_code: str, event_name: str, payload: dict[str, Any]) -> None:
    code = room_code.upper().strip()
    message = f"event: {event_name}\ndata: {json.dumps(payload)}\n\n"
    with _SUB_LOCK:
        subs = list(_ROOM_SUBSCRIBERS.get(code, []))
    for q in subs:
        try:
            q.put_nowait(message)
        except queue.Full:
            pass


class OverlapHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        # Clean concise server logging
        print(f"[overlap] {self.address_string()} - {format % args}")

    def _send_json(self, status: int, data: Any) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        if length > 1_000_000:
            raise ValueError("Payload too large")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def _serve_static(self, rel_path: str) -> None:
        if rel_path in ("", "/"):
            rel_path = "index.html"
        rel_path = rel_path.lstrip("/")
        target = (STATIC_DIR / rel_path).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            # SPA fallback to index.html for unknown non-api routes
            target = STATIC_DIR / "index.html"
            if not target.is_file():
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
                return

        mime, _ = mimetypes.guess_type(str(target))
        content = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8" if (mime or "").startswith("text/") or mime in ("application/javascript", "application/json", "image/svg+xml") else (mime or "application/octet-stream"))
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        db.ensure_initialized()
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "the-overlap-ps04", "timestamp": time.time()})
            return

        if path == "/api/ai/status":
            has_gemini = bool(os.environ.get("GEMINI_API_KEY", "").strip())
            has_openai = bool(os.environ.get("OPENAI_API_KEY", "").strip())
            self._send_json(
                200,
                {
                    "env_configured": has_gemini or has_openai,
                    "providers": {"gemini": has_gemini, "openai": has_openai},
                },
            )
            return

        if path == "/api/suggestions":
            q = qs.get("q", [""])[0]
            self._send_json(200, overlap_engine.get_suggestions(query=q))
            return

        if path == "/api/sessions":
            limit = int(qs.get("limit", ["20"])[0] or 20)
            self._send_json(200, {"sessions": db.list_sessions(limit=min(limit, 50))})
            return

        m_sess = re.fullmatch(r"/api/sessions/(\d+)", path)
        if m_sess:
            session = db.get_session(int(m_sess.group(1)))
            if not session:
                self._send_json(404, {"error": "Session not found"})
                return
            self._send_json(200, {"session": session})
            return

        m_room_stream = re.fullmatch(r"/api/rooms/([A-Za-z0-9-]+)/stream", path)
        if m_room_stream:
            self._handle_room_sse(m_room_stream.group(1).upper())
            return

        m_room = re.fullmatch(r"/api/rooms/([A-Za-z0-9-]+)", path)
        if m_room:
            room = db.get_room(m_room.group(1))
            if not room:
                self._send_json(404, {"error": "Room not found"})
                return
            latest_session = db.get_session(room["last_session_id"]) if room.get("last_session_id") else None
            self._send_json(200, {"room": room, "session": latest_session})
            return

        if path.startswith("/api/"):
            self._send_json(404, {"error": "API endpoint not found"})
            return

        self._serve_static(path)

    def do_POST(self) -> None:
        db.ensure_initialized()
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json(400, {"error": f"Invalid JSON: {exc}"})
            return

        if path == "/api/rooms":
            room = db.create_room(
                person_a_name=str(body.get("person_a_name", "Person A")),
                person_b_name=str(body.get("person_b_name", "Person B")),
                person_a_interests=_clean_str_list(body.get("person_a_interests", [])),
                person_b_interests=_clean_str_list(body.get("person_b_interests", [])),
                depth_mode=str(body.get("depth_mode", "light")),
                title=str(body.get("title", "Live Common Ground Room")),
            )
            self._send_json(201, {"room": room})
            return

        if path == "/api/analyze":
            person_a_name = str(body.get("person_a_name", "Person A")).strip() or "Person A"
            person_b_name = str(body.get("person_b_name", "Person B")).strip() or "Person B"
            a_interests = _clean_str_list(body.get("person_a_interests", []))
            b_interests = _clean_str_list(body.get("person_b_interests", []))
            depth_mode = str(body.get("depth_mode", "light")).lower()
            if depth_mode not in ("light", "deep"):
                depth_mode = "light"
            room_code = body.get("room_code")
            if isinstance(room_code, str):
                room_code = room_code.strip().upper() or None
            else:
                room_code = None

            if not a_interests or not b_interests:
                self._send_json(400, {"error": "Both people need at least one interest to discover common ground."})
                return

            analysis = overlap_engine.analyze_overlap(
                person_a_name=person_a_name,
                person_b_name=person_b_name,
                person_a_interests=a_interests,
                person_b_interests=b_interests,
            )

            use_ai = bool(body.get("use_ai", False))
            api_key = str(body.get("api_key", "")).strip() or None
            provider = str(body.get("provider", "auto")).strip().lower()
            remix_seed = body.get("remix_seed")

            if use_ai or api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("OPENAI_API_KEY"):
                starters, ai_enhanced, engine_used = overlap_engine.ai_enhance_starters(
                    analysis, depth_mode=depth_mode, api_key=api_key, provider=provider
                )
            else:
                starters = overlap_engine.generate_starters(
                    analysis,
                    depth_mode=depth_mode,
                    remix_seed=int(remix_seed) if isinstance(remix_seed, int) else None,
                )
                ai_enhanced = False
                engine_used = "semantic-engine"

            if not ai_enhanced and isinstance(remix_seed, int):
                starters = overlap_engine.generate_starters(
                    analysis, depth_mode=depth_mode, remix_seed=remix_seed
                )

            session = db.save_session(
                room_code=room_code,
                person_a_name=person_a_name,
                person_b_name=person_b_name,
                person_a_interests=a_interests,
                person_b_interests=b_interests,
                depth_mode=depth_mode,
                overlap_score=analysis["overlap_score"],
                exact_count=analysis["stats"]["exact_count"],
                related_count=analysis["stats"]["related_count"],
                analysis=analysis,
                starters=starters,
                ai_enhanced=ai_enhanced,
            )

            if room_code:
                db.update_room(
                    room_code,
                    {
                        "person_a_name": person_a_name,
                        "person_b_name": person_b_name,
                        "person_a_interests": a_interests,
                        "person_b_interests": b_interests,
                        "depth_mode": depth_mode,
                        "status": "revealed",
                        "last_session_id": session["id"],
                    },
                )
                broadcast_room_event(room_code, "session_revealed", {"session": session})

            self._send_json(
                200,
                {
                    "session": session,
                    "engine_used": engine_used,
                },
            )
            return

        self._send_json(404, {"error": "API endpoint not found"})

    def do_PATCH(self) -> None:
        db.ensure_initialized()
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            body = self._read_json_body()
        except Exception as exc:
            self._send_json(400, {"error": f"Invalid JSON: {exc}"})
            return

        m_room = re.fullmatch(r"/api/rooms/([A-Za-z0-9-]+)", path)
        if m_room:
            code = m_room.group(1).upper()
            updates: dict[str, Any] = {}
            if "person_a_name" in body:
                updates["person_a_name"] = str(body["person_a_name"])
            if "person_b_name" in body:
                updates["person_b_name"] = str(body["person_b_name"])
            if "person_a_interests" in body:
                updates["person_a_interests"] = _clean_str_list(body["person_a_interests"])
            if "person_b_interests" in body:
                updates["person_b_interests"] = _clean_str_list(body["person_b_interests"])
            if "depth_mode" in body:
                updates["depth_mode"] = str(body["depth_mode"])
            if "status" in body:
                updates["status"] = str(body["status"])

            room = db.update_room(code, updates)
            if not room:
                self._send_json(404, {"error": "Room not found"})
                return
            broadcast_room_event(code, "room_updated", {"room": room})
            self._send_json(200, {"room": room})
            return

        m_inter = re.fullmatch(r"/api/sessions/(\d+)/starters/(\d+)", path)
        if m_inter:
            session_id = int(m_inter.group(1))
            idx = int(m_inter.group(2))
            res = db.update_starter_interaction(
                session_id,
                idx,
                is_starred=body.get("is_starred") if "is_starred" in body else None,
                is_discussed=body.get("is_discussed") if "is_discussed" in body else None,
                note=body.get("note") if "note" in body else None,
            )
            if not res:
                self._send_json(404, {"error": "Session not found"})
                return
            self._send_json(200, {"interaction": res})
            return

        self._send_json(404, {"error": "API endpoint not found"})

    def do_DELETE(self) -> None:
        db.ensure_initialized()
        parsed = urlparse(self.path)
        m_sess = re.fullmatch(r"/api/sessions/(\d+)", parsed.path)
        if m_sess:
            ok = db.delete_session(int(m_sess.group(1)))
            self._send_json(200 if ok else 404, {"deleted": ok})
            return
        self._send_json(404, {"error": "API endpoint not found"})

    def _handle_room_sse(self, room_code: str) -> None:
        room = db.get_room(room_code)
        if not room:
            self._send_json(404, {"error": "Room not found"})
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        q: queue.Queue[str] = queue.Queue(maxsize=32)
        with _SUB_LOCK:
            _ROOM_SUBSCRIBERS.setdefault(room_code, []).append(q)

        try:
            init_payload = f"retry: 2500\nevent: room_updated\ndata: {json.dumps({'room': room})}\n\n"
            self.wfile.write(init_payload.encode("utf-8"))
            self.wfile.flush()

            if os.environ.get("VERCEL"):
                return

            while True:
                try:
                    msg = q.get(timeout=15)
                    self.wfile.write(msg.encode("utf-8"))
                    self.wfile.flush()
                except queue.Empty:
                    self.wfile.write(b": heartbeat\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with _SUB_LOCK:
                subs = _ROOM_SUBSCRIBERS.get(room_code, [])
                if q in subs:
                    subs.remove(q)


def _clean_str_list(val: Any) -> list[str]:
    if not isinstance(val, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in val:
        s = re.sub(r"\s+", " ", str(item).strip())
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s[:48])
    return out[:24]


# Top-level Vercel Python entrypoint (`handler` subclassing BaseHTTPRequestHandler)
class handler(OverlapHandler):
    """Vercel serverless entrypoint."""

    protocol_version = "HTTP/1.0" if os.environ.get("VERCEL") else "HTTP/1.1"


def run_server(host: str = "127.0.0.1", port: int = 8040) -> None:
    db.init_db()
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer((host, port), OverlapHandler)
    print(f"The Overlap (PS 04) running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()


if __name__ == "__main__":
    env_port = int(os.environ.get("PORT", "8040"))
    env_host = os.environ.get("HOST", "127.0.0.1")
    run_server(host=env_host, port=env_port)
