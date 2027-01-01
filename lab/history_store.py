"""Append-only local experiment ledger. The runs directory is only a live projection."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import gzip
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid
import zipfile

from lab import LAB_DIR, ROOT

LIVE = ROOT / "runs"
STORE = ROOT / "training_history"
KINDS = ("status", "behaviors", "rounds")
ID = r"[0-9]{8}T[0-9]{12}Z-[a-f0-9]{12}"
DUCKVOICE = re.compile(r"(?:(?:light|duck|bold|english)-(?:excited|curious|sad|sleepy)|four-moods)\.wav")
SONG = re.compile(r"qua-[a-z]+(?:-[a-z]+)*\.wav")
MEDIA = re.compile(r"(?:[a-zA-Z0-9-]+\.bin|chorus\.wav|" + DUCKVOICE.pattern + "|" + SONG.pattern + ")")


def store_for(live):
    return STORE if live.resolve() == LIVE else live / "training_history"


def now():
    return datetime.now(timezone.utc)


def encoded(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def create(path, raw):
    """Publish a complete file once. A racing writer can never replace it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(raw)
        tmp.flush()
        os.fsync(tmp.fileno())
        os.link(tmp.name, path)


def object_path(store, key):
    if not re.fullmatch("[a-f0-9]{64}", key):
        raise ValueError("Invalid object id")
    return store / "objects" / key[:2] / (key[2:] + ".gz")


def read_object(store, key):
    raw = gzip.decompress(object_path(store, key).read_bytes())
    if digest(raw) != key:
        raise ValueError(f"Archive checksum mismatch: {key}")
    return raw


def put(store, raw):
    key = digest(raw)
    path = object_path(store, key)
    if not path.exists():
        try:
            create(path, gzip.compress(raw, compresslevel=3, mtime=0))
            return key
        except FileExistsError:
            pass
    read_object(store, key)  # corruption must stop publication, never silently overwrite
    return key


def receipt(folder):
    return encoded({name: digest((folder / name).read_bytes()) for name in ("start.json", "end.json")})


def sources(store):
    patterns = ("components/microduck_zero/*.[ch]", "model/*.xml", "model/assets.sha256",
                "lab/requirements*.txt", "gait_rounds.json", "TUNING.md", "CAPABILITIES.md",
                "web/coverage.js", "web/catalog.js")
    files = [p for pattern in patterns for p in ROOT.glob(pattern)]
    # Only capture the known lab sources. Keep unrelated local scripts out of public batches.
    files += [LAB_DIR / (name + ".py") for name in (
        "__init__", "arena", "baseline", "behavior", "benchmarks", "check_drive", "check_duckvoice",
        "check_recovery", "check_routines", "drive", "duckvoice_host", "experiments", "fetch_assets",
        "history_store", "policy", "reference", "rounds", "routine_metrics", "sim", "tune_extension",
        "tune_recovery", "tune_retry", "tune_routines", "tune_supine", "voice", "watch")]
    return {p.relative_to(ROOT).as_posix(): put(store, p.read_bytes()) for p in sorted(files) if p.is_file()}


def trials(kind, report):
    if kind == "status":
        yield from report["results"].items()
    if kind == "behaviors":
        for row in report["rows"]:
            for side in ("zero", "official"):
                for entry in row.get(side, []):
                    for run in entry.get("repeats", [entry]):
                        yield run["key"], run
    if kind == "rounds":
        for row in report["rounds"]:
            yield "round-" + str(row["index"]), row
        yield from report.get("pushes", {}).get("results", {}).items()


class Ledger:
    def __init__(self, kind, store=STORE, *, imported=False, title="", options=None):
        self.store = store
        self.kind = kind
        self.id = now().strftime("%Y%m%dT%H%M%S%fZ-") + uuid.uuid4().hex[:12]
        self.folder = store / "batches" / self.id
        self.folder.mkdir(parents=True, exist_ok=False)
        self.files = {}
        self.closed = False
        self.count = 0
        versions = {"python": sys.version.split()[0]}
        for package in ("mujoco", "numpy", "onnxruntime"):
            try:
                versions[package] = importlib.metadata.version(package)
            except importlib.metadata.PackageNotFoundError:
                pass
        inputs = sources(store)
        self.start = dict(id=self.id, schema=1, kind=kind, title=title, imported=imported,
                          started=now().isoformat(), versions=versions, options=options or {},
                          source=digest(encoded(inputs)), inputs=inputs)
        create(self.folder / "start.json", encoded(self.start))

    def append(self, key, result, raw=None):
        """Commit the trial before making it visible in the replaceable live view."""
        if self.closed:
            raise RuntimeError("Batch already sealed")
        event = dict(key=key, result=result, at=now().isoformat())
        if raw is not None:
            if not MEDIA.fullmatch(key) or key in self.files:
                raise ValueError(f"Invalid or duplicate recording: {key}")
            event["object"] = put(self.store, raw)
            self.files[key] = event["object"]
        with (self.folder / "trials.jsonl").open("ab") as stream:
            stream.write(encoded(event) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        self.count += 1

    def finish(self, report):
        if self.closed:
            raise RuntimeError("Batch already sealed")
        log = self.folder / "trials.jsonl"
        end = dict(finished=now().isoformat(), error=report.get("error"), count=self.count,
                   files=self.files, report=put(self.store, encoded(report)),
                   journal=digest(log.read_bytes() if log.exists() else b""))
        create(self.folder / "end.json", encoded(end))
        create(self.store / "receipts" / self.id, receipt(self.folder))
        self.closed = True


@contextmanager
def search(title, *, options=None, store=STORE, script=None):
    """Use inside optimizers. Append every candidate, including rejected ones."""
    setup = dict(options or {})
    if script:
        setup["scriptObject"] = put(store, Path(script).read_bytes())
    record = Ledger("search", store, title=title, options=setup)
    report = dict(title=title, options=setup)
    try:
        yield record
    except BaseException as exc:
        record.finish(dict(report, error=f"{type(exc).__name__}: {exc}"))
        raise
    else:
        record.finish(report)


def load(path):
    return json.loads(path.read_bytes())


def migrate(live, kind):
    """Seal a pre-ledger batch once, including replays left by older runs."""
    store = store_for(live)
    path = live / (kind + ".json")
    if not path.is_file():
        return
    raw = path.read_bytes()
    data = json.loads(raw)
    ident = data.get("archiveId", "")
    if re.fullmatch(ID, ident) and (store / "batches" / ident / "end.json").is_file():
        return
    marker = store / "imports" / (kind + "-" + digest(raw))
    if marker.exists() and (store / "batches" / marker.read_text() / "end.json").is_file():
        return
    batch = Ledger(kind, store, imported=True, options={"mtime": path.stat().st_mtime})
    entries = {key + ".bin": row for key, row in trials(kind, data)}
    for file in sorted(live.iterdir()):
        if not MEDIA.fullmatch(file.name) or DUCKVOICE.fullmatch(file.name) or SONG.fullmatch(file.name):
            continue
        group = ("behaviors" if file.name.startswith(("demo-", "chorus.")) else
                 "rounds" if file.name.startswith(("round-", "push-")) else "status")
        if group == kind:
            batch.append(file.name, entries.get(file.name, {}), file.read_bytes())
    missing = entries.keys() - batch.files.keys()
    if missing or data.get("active"):
        data["error"] = data.get("error") or f"导入未完成批次，缺少 {len(missing)} 条轨迹"
    batch.finish(data)
    if not marker.exists():
        create(marker, batch.id.encode())


def import_materials():
    """One explicit import of the original optimizer logs, candidates and scripts."""
    cache = ROOT / ".cache"
    paths = [p for p in sorted(cache.iterdir()) if p.is_file() and not p.is_symlink() and
             (p.suffix in (".py", ".sh", ".c", ".jsonl", ".log", ".npy", ".npz", ".bin", ".txt")
              or p.name in ("results", "before_c99.json", "gait-before-stab.json"))]
    paths += [cache / "official" / "manifest.json"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            if p.is_file():
                z.write(p, p.relative_to(cache))
    raw = buf.getvalue()
    name = "materials-" + digest(raw) + ".zip"
    if not (STORE / name).exists():
        create(STORE / name, raw)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            record = Ledger("materials", imported=True, title="早期搜索日志、候选参数与脚本",
                            options={"bundle": name, "count": len(z.namelist())})
            record.finish({"files": z.namelist()})


def batches(store=STORE):
    for path in sorted((store / "batches").glob("*/start.json"), reverse=True):
        start = load(path)
        end = path.parent / "end.json"
        yield start, load(end) if end.exists() else None


@contextmanager
def recording(live, kind, report, *, publish, **options):
    """One writer per projection. Different experiment families may run together."""
    import fcntl
    live.mkdir(parents=True, exist_ok=True)
    with (live / (kind + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        migrate(live, kind)
        ledger = Ledger(kind, store_for(live), options=options)
        report["archiveId"] = ledger.id
        try:
            yield ledger
        except BaseException as exc:
            report["error"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            if "active" in report:
                report["active"] = False if kind == "behaviors" else None
            ledger.finish(report)
            publish()


def index(store=STORE):
    rows = []
    for start, end in batches(store):
        row = {k: start[k] for k in ("kind", "id", "started", "source", "imported", "title")}
        opts = start["options"]
        row.update(recorded=opts.get("mtime"), count=opts.get("count", 0),
                   state="未封存", replays=0, error=None, finished=None)
        if end:
            row.update(state="中断" if end["error"] else "已封存", finished=end["finished"],
                       count=opts.get("count", end["count"]), error=end["error"],
                       replays=sum(name.endswith(".bin") for name in end["files"]))
            if opts.get("audio") == "duckvoice-v1":
                row["audio"] = len(end["files"])
                if opts.get("english"):
                    row["english"] = opts["english"]
            elif opts.get("audio") == "duckvoice-songs-v1":
                row.update(songs=True, audio=len(end["files"]))
                row["songIds"] = opts["songs"]
        rows.append(row)
    return rows


def resource(ident, name, store=STORE):
    """Expose only sealed reports, recorded media and public review notes."""
    if not re.fullmatch(ID, ident):
        raise FileNotFoundError
    folder = store / "batches" / ident
    if receipt(folder) != (store / "receipts" / ident).read_bytes():
        raise ValueError("Archive manifest changed")
    start, end = load(folder / "start.json"), load(folder / "end.json")
    if name == "notes.txt":
        return read_object(store, start["inputs"]["TUNING.md"])
    if name == "trials.jsonl" and end["count"]:
        raw = (folder / name).read_bytes()
        if digest(raw) != end["journal"]:
            raise ValueError("Changed journal")
        return raw
    if name == start["kind"] + ".json":
        return read_object(store, end["report"])
    if MEDIA.fullmatch(name) and name in end["files"]:
        return read_object(store, end["files"][name])
    raise FileNotFoundError


def verify(store=STORE):
    seen = set()
    count = 0
    expected = {p.name for p in (store / "receipts").glob("*") if re.fullmatch(ID, p.name)}
    present = {p.name for p in (store / "batches").glob("*") if re.fullmatch(ID, p.name)}
    if not expected or expected != present:
        raise ValueError(f"Missing or unsealed batches: {expected ^ present}")
    for start, end in batches(store):
        count += 1
        if not end:
            raise ValueError(f"Unsealed batch: {start['id']}")
        folder = store / "batches" / start["id"]
        if receipt(folder) != (store / "receipts" / start["id"]).read_bytes():
            raise ValueError(f"Batch metadata changed: {start['id']}")
        if digest(encoded(start["inputs"])) != start["source"]:
            raise ValueError("Source manifest changed")
        keys = [*start["inputs"].values(), *end["files"].values(), end["report"]]
        options = start["options"]
        if "scriptObject" in options:
            keys.append(options["scriptObject"])
        if "bundle" in options:
            name = options["bundle"]
            if "materials-" + digest((store/name).read_bytes()) + ".zip" != name:
                raise ValueError("Original search bundle changed")
        for key in keys:
            if key not in seen:
                read_object(store, key)
                seen.add(key)
        journal = store / "batches" / start["id"] / "trials.jsonl"
        raw = journal.read_bytes() if journal.exists() else b""
        if digest(raw) != end["journal"] or len(raw.splitlines()) != end["count"]:
            raise ValueError(f"Journal changed: {start['id']}")
        media = {r["key"]: r["object"] for r in map(json.loads, raw.splitlines()) if "object" in r}
        if media != end["files"]:
            raise ValueError("Recording manifest changed")
        if start["kind"] == "search" and options.get("replay"):
            for line in raw.splitlines():
                trial = json.loads(line)
                if options["replay"] == "routines-v1":
                    # One full-body clip per trial. Duration depends on the action.
                    result = trial["result"]
                    if result["width"] != 125 or options["hz"] != 50 or result["seconds"] <= 0:
                        raise ValueError(f"Invalid routine replay: {trial['key']}")
                    size = round(result["seconds"]*options["hz"])*result["width"]*4
                else:
                    size = len(trial["result"]["metrics"])*options["width"]*options["frames"]*4
                if len(read_object(store, media[trial["key"]])) != size:
                    raise ValueError(f"Wrong search frame count: {trial['key']}")
        if start["kind"] in KINDS and not end["error"]:
            report = json.loads(read_object(store, end["report"]))
            if start["kind"] == "behaviors" and "repeats" in options:
                for row in report["rows"]:
                    for group in row["zero"]+row.get("official", []):
                        runs = group["repeats"]
                        if (len(runs) != options["repeats"] or len({r["key"] for r in runs}) != len(runs)
                                or group["passed"] != all(r["passed"] for r in runs)
                                or any(r["value"] != group["value"] for r in runs)):
                            raise ValueError(f"Invalid repeat group: {group['key']}")
            for key, row in trials(start["kind"], report):
                obj = media[key + ".bin"]
                if "width" in row and len(read_object(store, obj)) != row["width"] * round(row["seconds"]*50) * 4:
                    raise ValueError(f"Wrong frame count: {key}")
    if count != len(expected):
        raise ValueError("Missing batch metadata")
    return count, len(seen)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["import", "verify", "materials"])
    args = parser.parse_args()
    if args.command == "import":
        for group in KINDS:
            migrate(LIVE, group)
    if args.command == "materials":
        import_materials()
    print("Verified %d batches, %d unique objects" % verify())
