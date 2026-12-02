#!/usr/bin/env python3
"""Local browser interface for the ACA19/ACA36 ViennaRNA design engine.

Standalone mode serves web/design.html plus the JSON API on a loopback port:

    python server/app.py

The DSH plugin reuses the same Handler through server/bridge.py, which adds a
shared-secret check because the host proxies browser requests.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.engine import design  # noqa: E402

HTML = ROOT / "web" / "design.html"
PLOT_TEMP = Path(tempfile.gettempdir()) / "gsnorna-design-plots"
PLOT_TEMP.mkdir(exist_ok=True)
SESSIONS: dict[str, dict] = {}
SESSION_LOCK = threading.RLock()
SESSION_ID_RE = re.compile(r"^[0-9a-fA-F-]{32,36}$")

def cleanup_session(session_id: str):
    if not SESSION_ID_RE.fullmatch(session_id):
        return
    with SESSION_LOCK:
        session = SESSIONS.pop(session_id, None)
        if not session:
            return
        for path in session.get("files", []):
            try:
                if path.resolve().parent == PLOT_TEMP.resolve():
                    path.unlink(missing_ok=True)
            except OSError:
                pass

def cleanup_expired_sessions():
    cutoff = time.time() - 6 * 60 * 60
    with SESSION_LOCK:
        expired = [key for key, value in SESSIONS.items() if value.get("touched", 0) < cutoff]
    for session_id in expired:
        cleanup_session(session_id)

def prepare_plot(session_id: str, index: int) -> bytes | None:
    if not SESSION_ID_RE.fullmatch(session_id):
        return None
    with SESSION_LOCK:
        session = SESSIONS.get(session_id)
        if not session:
            return None
        candidates = session["candidates"]
        if not 0 <= index < len(candidates):
            return None
        candidate = candidates[index]
        path = PLOT_TEMP / f"{session_id}_{index}.svg"
        if not path.exists():
            import RNA
            result = RNA.svg_rna_plot(candidate["snoRNA_sequence"],
                                     candidate["snoRNA_mfe_structure"], str(path))
            if not result or not path.exists():
                raise RuntimeError("ViennaRNA SVG 二级结构图生成失败。")
            svg = path.read_text(encoding="utf-8")
            svg = re.sub(r"<script\b[\s\S]*?</script>", "", svg, flags=re.IGNORECASE)
            path.write_text(svg, encoding="utf-8")
            session["files"].append(path)
        session["touched"] = time.time()
        return path.read_bytes()

class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, content_type: str):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        cleanup_expired_sessions()
        path = urlparse(self.path).path
        if path in ("/", "/design.html"):
            self._send(200, HTML.read_bytes(), "text/html; charset=utf-8")
        elif path == "/health":
            self._send(200, b'{"status":"ok","module":"gsnorna"}', "application/json; charset=utf-8")
        elif path.startswith("/api/structure/") and path.endswith(".svg"):
            parts = path.split("/")
            try:
                data = prepare_plot(parts[3], int(parts[4][:-4]))
            except (IndexError, ValueError, RuntimeError) as exc:
                self._send(500, json.dumps({"error": str(exc)}, ensure_ascii=False).encode(),
                           "application/json; charset=utf-8")
                return
            if data is None:
                self._send(404, b"Structure image expired. Run the design again.", "text/plain; charset=utf-8")
            else:
                self._send(200, data, "image/svg+xml; charset=utf-8")
        else:
            self._send(404, b"Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        request_path = urlparse(self.path).path
        if request_path not in ("/api/design", "/api/cleanup"):
            self._send(404, b'{"error":"Not found"}', "application/json; charset=utf-8")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 2_000_000 or (request_path == "/api/design" and length == 0):
                raise ValueError("请求大小无效（上限 2 MB）。")
            raw_body = self.rfile.read(length).decode("utf-8")
            if request_path == "/api/cleanup":
                cleanup_session(raw_body.strip().strip('"'))
                self._send(204, b"", "text/plain; charset=utf-8")
                return
            payload = json.loads(raw_body)
            session_id = str(payload.get("session_id", ""))
            if session_id:
                cleanup_session(session_id)
            result = design(payload)
            if SESSION_ID_RE.fullmatch(session_id):
                result["structure_image_session"] = session_id
                for idx, candidate in enumerate(result["candidates"]):
                    candidate["structure_plot_url"] = f"/api/structure/{session_id}/{idx}.svg"
                with SESSION_LOCK:
                    SESSIONS[session_id] = {"candidates": result["candidates"], "files": [],
                                            "touched": time.time()}
            body = json.dumps(result, ensure_ascii=False).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8")
        except Exception as exc:
            body = json.dumps({"error": str(exc)}, ensure_ascii=False).encode("utf-8")
            self._send(400, body, "application/json; charset=utf-8")

    def log_message(self, fmt, *args):
        print("[gsnorna] " + fmt % args)

def create_server(host: str | None = None, port: int | None = None) -> ThreadingHTTPServer:
    """Bind a loopback server; host and port come from GSNORNA_HOST/GSNORNA_PORT."""
    host = host or os.environ.get("GSNORNA_HOST", "127.0.0.1")
    port = int(os.environ.get("GSNORNA_PORT", "8768") if port is None else port)
    return ThreadingHTTPServer((host, port), Handler)

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Serve the gSnoRNA designer on a loopback port.")
    parser.add_argument("--host", default=None,
                        help="bind address (default: GSNORNA_HOST or 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None,
                        help="bind port, 0 picks a free port (default: GSNORNA_PORT or 8768)")
    args = parser.parse_args(argv)
    server = create_server(args.host, args.port)
    host, port = server.server_address[0], server.server_port
    print(f"gSnoRNA design: http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        with SESSION_LOCK:
            active_sessions = list(SESSIONS)
        for session_id in active_sessions:
            cleanup_session(session_id)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
