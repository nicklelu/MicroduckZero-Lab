"""Local transport for sealed C99 speech engines. No text or WAV is logged."""
import json
from pathlib import Path
import subprocess
import tempfile
import threading

from lab import history_store as history

# Pin reviewed manifests here. A new archive or a browser parameter must
# never by itself be able to select arbitrary source code for compilation.
ENGINES = {
    "V16": ("20261231T011723629845Z-359d8bab27b4", "a6b6609f215e459d36fa0d773266c8f3501bd7836b018d3692f8dabdc4a19fde"),
    "V15": ("20261231T011241571973Z-f3c4659591d2", "b77fbb1124482b9815f7754567d4e4f252216b67d19aa8615b2531f743f3c9cc"),
    "V14": ("20261231T011142632986Z-51201c81ec0a", "1aafe9461126bde8122752e99e36af2d673c1ab36924e3b07c0e13113f509e5e"),
    "V13": ("20261231T011059339997Z-56b58756e4ec", "3e1cd1e9e7fde15f92a2a2fff06b17f73d7f429dee33a7e6fabf66216e4773d9"),
}
MOODS = ("excited", "curious", "sad", "sleepy")


def build(version, directory):
    batch, expected = ENGINES[version]
    raw = (history.STORE / "batches" / batch / "start.json").read_bytes()
    if history.digest(raw) != expected:
        raise RuntimeError("DuckVoice source manifest differs from reviewed release")
    manifest = json.loads(raw)
    sources = {name: manifest["inputs"]["components/microduck_zero/" + name]
               for name in ("duckvoice.h", "duckvoice.c", "english.h")}
    # V13–V16 predate the separate C99 song tables.
    scores = manifest["inputs"].get("components/microduck_zero/qua_scores.h")
    if scores:
        sources["qua_scores.h"] = scores
    sources["demo.c"] = manifest["options"]["scriptObject"]
    for name, key in sources.items():
        (directory/name).write_bytes(history.read_object(history.STORE, key))
    subprocess.run(["cc", "-std=c99", "-pedantic-errors", "-O2", "-ffp-contract=off",
                    "-fno-fast-math", "duckvoice.c", "demo.c", "-lm", "-o", version],
                   cwd=directory, check=True, timeout=30)
    return directory/version


class Speech:
    """Build once per selected release. Bounded input and one render at a time."""

    def __init__(self):
        self.files = tempfile.TemporaryDirectory(prefix="duckvoice-")
        self.binaries = {}
        self.lock = threading.Lock()

    def render(self, data):
        if not isinstance(data, dict):
            raise ValueError
        text, version = data.get("text"), data.get("version")
        mood, accent = data.get("mood"), data.get("accent")
        if (not isinstance(version, str) or version not in ENGINES or mood not in MOODS or
                type(accent) is not int or not 0 <= accent <= 100 or
                not isinstance(text, str) or not 0 < len(text) <= 120 or not text.isascii()):
            raise ValueError
        with self.lock:
            if version not in self.binaries:
                self.binaries[version] = build(version, Path(self.files.name))
            result = subprocess.run([self.binaries[version], "--speak", mood, str(accent)],
                                    input=text.encode("ascii"), capture_output=True, timeout=10)
        if result.returncode == 2:
            raise ValueError
        result.check_returncode()
        return result.stdout, list(map(int, result.stderr.split()))
