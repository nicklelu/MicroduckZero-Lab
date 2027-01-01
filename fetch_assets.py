"""Download pinned Microduck meshes and optional Alpha policies to local caches."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "model"
REVISION = "1e79c29c97d8b38aee9eefde77a545860ba7658e"
MESHES = f"https://raw.githubusercontent.com/pollen-robotics/microduck_rl/{REVISION}/src/mjlab_microduck/robot/microduck/assets"
ALPHA = "https://huggingface.co/pollen-robotics/microduck-policies/resolve/9a27b7ae49d1d1fadfaeb8e0a4a783514319d8dc"
CHECKSUMS = {
    "alpha_walking.onnx": "e36332d383997d51401897734cd3e79cf5038406feddb18b4d57ecfb141daa6c",
    "alpha_stand.onnx": "1569268713e40deea795dd2922dba50d3621e15a872855408b6b1b125b1c094b",
}
BEHAVIORS = {
    "alpha_ground_pick.onnx": "ffbf5109982ff999b0ba53afe86b9ae731bbec679d67fb7f8ab4c52152c88872",
    "alpha_sitstand.onnx": "a6f102d9fd655782ba85bfffe18175c34621da719cffcdd673be7982a06fc254",
    "ball_kick_left.onnx": "d6928284dccd3dd61e08bf2f760effa74309fbefd97b2b31afb2a60f526d196a",
    "ball_kick_right.onnx": "147a32c388c6b19111b3ac3b550a9a6dc8b8bf267118af4d8c3712522eedb5af",
    "roller.onnx": "7b581097a9bc4782a695fd7654edb0c565649ad593ae439563ddf4b2b2e8a8c7",
    "roller_crouch.onnx": "a1a084be240469c76ac9d3fa44d4792f16d4b1da60398b3ecd3cfc5e2244d990",
    "roller_stand_up.onnx": "ce894d30b3343036d499bfac1102bdaa58d59a21c1b58401ecb70fb6a2f63e0a",
    "velstand.onnx": "ce894d30b3343036d499bfac1102bdaa58d59a21c1b58401ecb70fb6a2f63e0a",
}


def download(job):
    path, url, checksum = job
    path.parent.mkdir(exist_ok=True)
    if path.exists() and sha256(path.read_bytes()).hexdigest() == checksum:
        return
    data = subprocess.check_output(["curl", "-fsSL", "--retry", "3", "--max-time", "90", url])
    if sha256(data).hexdigest() != checksum:
        raise ValueError(f"Unexpected file contents: {path.name}")
    path.write_bytes(data)
    print(path.name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--viewer", action="store_true", help="Include visual meshes")
    parser.add_argument("--alpha", action="store_true", help="Include ONNX reference")
    parser.add_argument("--behaviors", action="store_true", help="Include full collisions and roller assets")
    prepare(**vars(parser.parse_args()))


def prepare(*, viewer=False, alpha=False, behaviors=False):
    robot = ET.parse(MODEL / "robot_walk.xml")
    meshes = {g.get("mesh") + ".stl" for g in robot.iter("geom")
              if g.get("mesh") and (viewer or g.get("class") != "visual")}
    if behaviors:
        for name in ("robot_allcollisions.xml", "robot_allcollisions_rollers.xml"):
            meshes.update(g.get("mesh") + ".stl" for g in ET.parse(MODEL / name).iter("geom")
                          if g.get("mesh") and (viewer or g.get("class") != "visual"))
    hashes = {name: digest for digest, name in (line.split() for line in
              (MODEL / "assets.sha256").read_text().splitlines())}
    jobs = [(MODEL / "assets" / name, f"{MESHES}/{name}", hashes[name]) for name in sorted(meshes)]
    if alpha:
        jobs.extend((ROOT / ".cache" / name, f"{ALPHA}/{name}", digest)
                    for name, digest in (CHECKSUMS | (BEHAVIORS if behaviors else {})).items())
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(download, jobs))


if __name__ == "__main__":
    main()
