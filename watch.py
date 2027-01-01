"""Local-only viewer. Run with .venv/bin/python watch.py [--alpha]."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import subprocess
import sys
import threading
import duckvoice_host
import history_store as history
from urllib.parse import parse_qsl, urlencode, urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
THREE = ROOT / "node_modules/three"
STATIC = {
    "/": ROOT / "web/index.html",
    "/behaviors.json": ROOT / "runs/behaviors.json",
    "/chorus.wav": ROOT / "runs/chorus.wav",
    "/lab.js": ROOT / "web/lab.js",
    "/coverage.js": ROOT / "web/coverage.js",
    "/measure.js": ROOT / "web/measure.js",
    "/catalog.js": ROOT / "web/catalog.js",
    "/dashboard.js": ROOT / "web/dashboard.js",
    "/dashboard.css": ROOT / "web/dashboard.css",
    "/router.js": ROOT / "web/router.js",
    "/i18n.js": ROOT / "web/i18n.js",
    "/english.js": ROOT / "web/english.js",
    "/notes.txt": ROOT / "TUNING.md",
    "/app.js": ROOT / "web/app.js",
    "/style.css": ROOT / "web/style.css",
    "/three.module.min.js": THREE / "build/three.module.min.js",
    "/three.core.min.js": THREE / "build/three.core.min.js",
    "/orbit.js": THREE / "examples/jsm/controls/OrbitControls.js",
    "/stl.js": THREE / "examples/jsm/loaders/STLLoader.js",
    "/status.json": ROOT / "runs/status.json",
    "/rounds.json": ROOT / "runs/rounds.json",
}


def visuals(wheels=False):
    xml = ET.parse(ROOT / "model" / ("robot_allcollisions_rollers.xml" if wheels else "robot_walk.xml"))
    colors = {m.get("name"): m.get("rgba") for m in xml.findall("asset/material")}
    parts = []
    for index, body in enumerate(xml.iter("body"), 1):
        for g in body.findall("geom[@class='visual']"):
            parts.append(dict(body=index, name=body.get("name"), mesh=g.get("mesh"), pos=g.get("pos"),
                              quat=g.get("quat"), color=colors[g.get("material")]))
    return json.dumps(parts).encode()


class Viewer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, mime="application/json", status=200, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        request = urlsplit(self.path)
        url = request.path
        if url == "/history.json":
            return self.reply(history.encoded(history.index()))
        match = re.fullmatch(r"/history/(" + history.ID + r")/([a-zA-Z0-9.-]+)", url)
        if match:
            ident, name = match.groups()
            try:
                data = history.resource(ident, name)
            except FileNotFoundError:
                return self.send_error(404)
            except (ValueError, OSError):
                return self.send_error(500, "Archive integrity check failed")
            return self.reply(data, mimetypes.guess_type(name)[0] or "application/octet-stream")
        if url == "/rollers.json":
            return self.reply(visuals(True))
        if url == "/parts.json":
            return self.reply(visuals())
        if url == "/duckvoice/engines.json":
            return self.reply(json.dumps(list(duckvoice_host.ENGINES)).encode())
        if url.startswith("/duckvoice/"):
            name = url[len("/duckvoice/"):] or "index.html"
            # Keep old bookmarks, including exact A/B and archive links.
            if name in ("index.html", "speak.html", "songs.html") and request.query != "panel":
                args = [(key, value) for key, value in parse_qsl(request.query, keep_blank_values=True)
                        if key in ("at", "versions", "a", "b", "tone", "blind", "lang")]
                target = "/?voice" + {"index.html": "&compare", "songs.html": "&songs"}.get(name, "")
                self.send_response(302)
                self.send_header("Location", target + ("&" + urlencode(args) if args else ""))
                self.end_headers()
                return
            assets = ("index.html", "player.js", "versions.js", "player.css", "cover.svg",
                      "songs.html", "songs.js", "songs.css",
                      "speak.html", "speak.js", "speak.css", "waveform.js", "lab.js", "lab.css")
            if name not in assets and not history.DUCKVOICE.fullmatch(name):
                return self.send_error(404)
            path = ROOT / "web/duckvoice" / name
        elif re.fullmatch(r"/[a-z0-9_]+\.stl", url):
            path = ROOT / "model/assets" / url[1:]
        elif re.fullmatch(r"/((zero|alpha|initial|sprint)-[a-zA-Z]+|demo-(zero|official)-[a-zA-Z]+-[0-9]+(-r[23])?|round-[0-9]+|push-[0-9]+-[a-zA-Z]+-[0-9]+)\.bin", url):
            path = ROOT / "runs" / url[1:]
        else:
            path = STATIC.get(url)
        if not path or not path.is_file():
            return self.send_error(404)
        self.reply(path.read_bytes(), mimetypes.guess_type(path)[0] or "application/octet-stream")

    def do_POST(self):
        if self.path == "/duckvoice/speak":
            if (self.headers.get("Origin") != self.server.origin or
                    self.headers.get("X-Microduck") != "speak"):
                return self.send_error(403)
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 1024 or self.headers.get_content_type() != "application/json":
                    return self.send_error(400)
                body = json.loads(self.rfile.read(size))
                wav, offsets = self.server.speech.render(body)
            except (ValueError, RecursionError):
                return self.send_error(400)
            except (OSError, RuntimeError, subprocess.SubprocessError):
                return self.send_error(503, "C99 speech engine unavailable")
            return self.reply(wav, "audio/wav", headers={"X-Guessed": json.dumps(offsets)})
        if (self.path not in ("/run", "/drive") or self.headers.get("Origin") != self.server.origin
                or self.headers.get("X-Microduck") != "run"):
            return self.send_error(403)
        if self.path == "/drive":
            if not self.server.joystick.acquire(blocking=False):
                return self.send_error(409)
            try:
                from drive import simulate
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 16384:
                    return self.send_error(400)
                data = simulate(json.loads(self.rfile.read(size)))
                return self.reply(data, "application/octet-stream")
            except (ValueError, TypeError, OverflowError):
                return self.send_error(400)
            finally:
                self.server.joystick.release()
        if not self.server.start_batch():
            return self.send_error(409)
        self.reply(b'{"started":true}', status=202)


class Lab(ThreadingHTTPServer):
    # A fresh lab tab loads the module graph and many STL meshes concurrently.
    request_queue_size = 128

    def __init__(self, port, alpha, behaviors=False, *, handler=Viewer):
        super().__init__(("127.0.0.1", port), handler)
        self.origin = f"http://127.0.0.1:{self.server_port}"
        self.lock = threading.Lock()
        self.joystick = threading.Lock()
        self.speech = duckvoice_host.Speech()
        self.behaviors = behaviors
        self.bench = None
        self.process = None
        self.history = None
        self.command = [sys.executable, str(ROOT / "experiments.py")]
        if alpha:
            self.command.append("--alpha")

    def server_close(self):
        super().server_close()
        if hasattr(self, "speech"):
            self.speech.files.cleanup()

    def start_batch(self):
        with self.lock:
            if any(p and p.poll() is None for p in (self.process, self.bench)) or (
                    self.history and self.history.is_alive()):
                return False
            self.process = subprocess.Popen(self.command, cwd=ROOT)
            if self.behaviors and (not self.bench or self.bench.poll() is not None):
                self.bench = subprocess.Popen([sys.executable, str(ROOT / "benchmarks.py"),
                                               *self.command[2:]], cwd=ROOT)
            if not self.history or not self.history.is_alive():
                self.history = threading.Thread(target=subprocess.run, daemon=True,
                                                args=([sys.executable, str(ROOT / "rounds.py"), "--pushes"],),
                                                kwargs={"cwd": ROOT})
                self.history.start()
            return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--alpha", action="store_true")
    parser.add_argument("--behaviors", action="store_true", help="Run the full behavior comparison")
    parser.add_argument("--rerun", action="store_true", help="Start a new batch even with saved results")
    args = parser.parse_args()
    with Lab(args.port, args.alpha, args.behaviors) as server:
        print(server.origin, flush=True)
        for group in history.KINDS:
            history.migrate(history.LIVE, group)
        required = ["status", "rounds"] + (["behaviors"] if args.behaviors else [])
        if args.rerun or any(not (history.LIVE / (k + ".json")).exists() for k in required):
            server.start_batch()
        server.serve_forever()
