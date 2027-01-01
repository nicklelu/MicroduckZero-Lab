"""Open recorded MuJoCo runs locally. No robot, simulator or Python packages needed."""
import argparse
import base64
import hashlib
import io
import json
import mimetypes
import shutil
import subprocess
import tarfile
import webbrowser
from urllib.parse import urlsplit

from lab import ROOT, fetch_assets
from lab import history_store as history
from lab.watch import Lab, STATIC, THREE, Viewer

# Explicit releases keep the first screen stable as new experiments accumulate.
DEMO = {
    "status": "20261230T234034763190Z-77daf784a766",
    "rounds": "20261230T234031229339Z-b19b00659053",
    "behaviors": "20261231T003044094854Z-26f04a49c44e",
}
THREE_FILES = {url: path.relative_to(THREE).as_posix()
               for url, path in STATIC.items() if path.is_relative_to(THREE)}


def unpack_three(raw, integrity, dest):
    """Read only the viewer modules and their license from the locked npm tarball."""
    actual = "sha512-" + base64.b64encode(hashlib.sha512(raw).digest()).decode()
    if actual != integrity:
        raise ValueError("Three.js download did not match package-lock.json")
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for name in [*THREE_FILES.values(), "LICENSE"]:
            item = archive.getmember("package/" + name)
            if not item.isfile():
                raise ValueError(f"Unexpected Three.js archive member: {name}")
            path = dest/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.extractfile(item).read())


def viewer_modules():
    package = json.loads((ROOT/"package-lock.json").read_bytes())["packages"]["node_modules/three"]
    installed = THREE/"package.json"
    if (installed.is_file() and json.loads(installed.read_bytes())["version"] == package["version"]
            and all((THREE/name).is_file() for name in THREE_FILES.values())):
        return THREE
    cache = ROOT/".cache"/("three-" + package["version"])
    tarball = cache/"three.tgz"
    if tarball.exists():
        raw = tarball.read_bytes()
    else:
        print("Downloading Three.js from the npm registry…", flush=True)
        raw = subprocess.check_output(["curl", "-fsSL", "--retry", "2", "--max-time", "120",
                                       package["resolved"]])
    unpack_three(raw, package["integrity"], cache)
    if not tarball.exists():
        tarball.write_bytes(raw)
    return cache


def demo_files():
    files = {}
    for kind, ident in DEMO.items():
        report = kind + ".json"
        info = json.loads(history.resource(ident, report))
        if info.get("archiveId") != ident or info.get("error"):
            raise ValueError("Invalid demo batch " + ident)
        files["/" + report] = ident
        for name in history.load(history.STORE/"batches"/ident/"end.json")["files"]:
            files["/" + name] = ident
    return files


class Replay(Viewer):
    """Serve the standard viewer with sealed data instead of the local runs folder."""
    def do_GET(self):
        url = urlsplit(self.path).path
        if url == "/":
            page = STATIC["/"].read_bytes().replace(b"<html ", b"<html data-replay ", 1)
            return self.reply(page, "text/html; charset=utf-8")
        if url in THREE_FILES:
            return self.reply((self.server.modules/THREE_FILES[url]).read_bytes(), "text/javascript")
        if url in self.server.recordings:
            try:
                data = history.resource(self.server.recordings[url], url[1:])
            except (OSError, ValueError):
                return self.send_error(500, "Recording unavailable or damaged")
            return self.reply(data, mimetypes.guess_type(url)[0] or "application/octet-stream")
        if url.endswith(".bin") and not url.startswith("/history/"):
            return self.send_error(404)
        return super().do_GET()

    def do_POST(self):
        if self.path != "/duckvoice/speak":
            return self.send_error(405, "Recorded demo. Run python -m lab.watch for new simulations.")
        return super().do_POST()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--lang", choices=["en", "zh"], default="en")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error("Choose a port from 0 to 65535.")
    try:
        files = demo_files()
    except (OSError, ValueError) as exc:
        parser.error(f"Missing or damaged demo data. Extract the entire source archive. {exc}")
    try:
        print("Checking the viewer and robot meshes. First launch needs internet.", flush=True)
        modules = viewer_modules()
        fetch_assets.prepare(viewer=True, behaviors=True)
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError, KeyError) as exc:
        parser.error(f"Viewer setup failed. Check curl, internet access and file permissions. {exc}")
    try:
        server = Lab(args.port, False, handler=Replay)
    except OSError as exc:
        parser.error(f"Cannot open local server ({exc}). Try --port 8768.")
    with server:
        server.modules = modules
        server.recordings = files
        link = f"{server.origin}/?lab&lang={args.lang}#demo-zero-happyHop-0"
        print(f"Open {link}\nRecorded simulation only. Press Ctrl+C to stop.", flush=True)
        if not shutil.which("cc"):
            print("Custom speech needs a C compiler. Recorded voice samples and songs work without one.")
        if not args.no_browser:
            webbrowser.open(link)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
