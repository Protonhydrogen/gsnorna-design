"""Authenticated adapter; science and plot generation stay in server/app.py.

The DSH host proxies browser traffic, so this sidecar requires a per-launch
shared secret. The standalone server (python server/app.py) never needs one.
"""
import hmac
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer

project = Path(sys.argv[1]).resolve()
state = Path(sys.argv[2]).resolve()
state.mkdir(parents=True, exist_ok=True)
tempfile.tempdir = str(state)
sys.path.insert(0, str(project))
from server import app as original  # noqa: E402

token = os.environ.get("GSNORNA_TOKEN", "")
if len(token) < 32:
    raise RuntimeError("A private backend token is required")

class Handler(original.Handler):
    def authorized(self):
        if hmac.compare_digest(self.headers.get("X-RNA-Token", ""), token):
            return True
        self.close_connection = True
        self._send(401, b'{"error":"Unauthorized"}', "application/json")
        return False

    def do_GET(self):
        if self.authorized():
            super().do_GET()

    def do_POST(self):
        if self.authorized():
            super().do_POST()

    def log_message(self, fmt, *args):
        pass

server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)

def control():
    # EOF means the owning DSH host has exited; terminate our owned server too.
    for line in sys.stdin:
        if line.strip() == "shutdown":
            break
    server.shutdown()

threading.Thread(target=control, daemon=True).start()
print(json.dumps({"kind": "dsh-gsnorna-design", "port": server.server_port}), flush=True)
try:
    server.serve_forever(poll_interval=0.1)
finally:
    server.server_close()
    with original.SESSION_LOCK:
        active = list(original.SESSIONS)
    for session in active:
        original.cleanup_session(session)
