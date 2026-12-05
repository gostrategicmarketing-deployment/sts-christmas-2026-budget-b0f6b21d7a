#!/usr/bin/env python3
"""Budget Rebalance Tracker, served locally at http://localhost:8780 with a working Refresh button.

Refresh runs refresh.py (Meta + Hyros) and rewrites data.json. Keys are read at refresh time from the
existing STS key files (never copied, never sent to the browser); $FB_TOKEN / $HYROS_API_KEY win if set.
Stdlib only. Listens on 127.0.0.1 only. Separate from the main Christmas dashboard (port 8779).
"""
import http.server, json, os, pathlib, subprocess, sys, threading, webbrowser

PORT = 8780
HERE = pathlib.Path(__file__).resolve().parent
STS = HERE.parent
KEY_FILES = {"FB_TOKEN": STS / "fb_token.txt",
             "HYROS_API_KEY": STS / "2026-09-07 - Fall Summit 2026 Dashboard/hyros_key.txt"}
LOCK = threading.Lock()


def run_refresh():
    env = dict(os.environ)
    for name, f in KEY_FILES.items():
        if not env.get(name, "").strip():
            if not f.exists() or not f.read_text().strip():
                raise RuntimeError(f"missing key file for {name}: {f}")
            env[name] = f.read_text().strip()
    p = subprocess.run([sys.executable, str(HERE / "refresh.py")], env=env, cwd=HERE, capture_output=True, text=True, timeout=300)
    out = (p.stdout + p.stderr).strip()
    if p.returncode != 0:
        raise RuntimeError(out.splitlines()[-1] if out else f"refresh.py exited {p.returncode}")
    return out.splitlines()[-1] if out else ""


class H(http.server.BaseHTTPRequestHandler):
    def send(self, code, body, ctype):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/data.json":
            return self.send(200, (HERE / "data.json").read_bytes(), "application/json")
        self.send(404, "not found", "text/plain")

    def do_POST(self):
        if self.path != "/refresh":
            return self.send(404, "not found", "text/plain")
        if not LOCK.acquire(blocking=False):
            return self.send(409, json.dumps({"ok": False, "error": "a refresh is already running"}), "application/json")
        try:
            out = run_refresh()
            print("refresh ok:", out)
            self.send(200, json.dumps({"ok": True, "summary": out}), "application/json")
        except Exception as e:
            print("refresh failed:", e)
            self.send(500, json.dumps({"ok": False, "error": str(e)}), "application/json")
        finally:
            LOCK.release()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H)
    url = f"http://localhost:{PORT}/"
    print(f"Christmas 2026 Budget Rebalance Tracker at {url}  (Ctrl+C or close this window to stop)")
    if "--no-open" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    srv.serve_forever()
