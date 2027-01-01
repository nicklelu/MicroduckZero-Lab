"""Re-run the saved winner of each search round, retaining failures too."""
import argparse
import hashlib
import json

import mujoco

from lab import LAB_DIR, ROOT
from lab.experiments import CASES, RUNS, SPRINT_PUSH_TIME, record_trial, save
from lab.history_store import recording
from lab.policy import Gait, SOURCE, default_gait
from lab.sim import HZ, MODEL, model

ARCHIVE = ROOT / "gait_rounds.json"
SPRINT_BASELINE = 203
PUSH_DIRECTIONS = ("forward", "back", "sideL", "sideR")
PUSH_TICKS = 14  # Fixed benchmark, even if a later gait has a different frequency.


def profiles():
    archive = json.loads(ARCHIVE.read_text())
    if tuple(archive["fields"]) != Gait.names:
        raise ValueError("Gait archive and C parameter names differ")
    for stage in archive["stages"]:
        for row in stage["rounds"]:
            yield stage["name"], stage["candidates"], dict(zip(Gait.names, row, strict=True))


def push_replays(m, directory, current, baseline, cached, ledger=None):
    """Compare the same forces and start times against both sprint profiles."""
    steps = [round(SPRINT_PUSH_TIME + i / HZ, 2) for i in range(PUSH_TICKS)]
    results = {}
    params = {str(current): default_gait(sprint=True), str(SPRINT_BASELINE): baseline}
    if cached.get("params") != params:
        cached = {}
    for profile in params:
        for direction in PUSH_DIRECTIONS:
            force = CASES[direction][3]
            for i, start in enumerate(steps):
                key = f"push-{profile}-{direction}-{i}"
                path = directory / f"{key}.bin"
                old = cached.get("results", {}).get(key)
                if (old and old["pushStart"] == start and tuple(old["force"]) == force
                        and path.is_file() and path.stat().st_size == old["bytes"]):
                    if ledger:
                        ledger.append(path.name, old, path.read_bytes())
                    results[key] = old
                    continue
                live = profile == str(current)
                result = record_trial(m, "sprint" if live else "walk", path,
                                      gait=None if live else baseline, push=force,
                                      push_start=start, limit=12, ledger=ledger)
                results[key] = dict(result, bytes=path.stat().st_size)
    return dict(baseline=SPRINT_BASELINE, current=current, steps=steps,
                directions=PUSH_DIRECTIONS, params=params, results=results)


def rebuild(directory=RUNS, force=False, pushes=False):
    directory.mkdir(exist_ok=True)
    path = directory / "rounds.json"
    state = dict(total=0, rounds=[], selected=None, sprint=None, error=None)

    def publish():
        save(path, json.dumps(state, ensure_ascii=False, allow_nan=False).encode())

    with recording(directory, "rounds", state, force=force, pushes=pushes, publish=publish) as ledger:
        # Old metrics and trajectories must not survive simulation code changes.
        digest = hashlib.sha256(mujoco.__version__.encode())
        for source in (SOURCE / "zero.c", SOURCE / "zero.h", LAB_DIR / "policy.py",
                       LAB_DIR / "sim.py", LAB_DIR / "experiments.py", MODEL / "scene_walk.xml", MODEL / "robot_walk.xml"):
            digest.update(source.read_bytes())
        state["version"] = digest.hexdigest()
        cached = json.loads(path.read_text()) if path.is_file() and not force else {}
        if cached.get("version") != state["version"]:
            cached = {}
        previous = cached.get("rounds", [])
        selected = default_gait()
        sprint = default_gait(sprint=True)
        entries = list(profiles())
        state["total"] = len(entries)
        m = model()
        for i, (stage, count, gait) in enumerate(entries):
            replay = directory / f"round-{i}.bin"
            if (i < len(previous) and previous[i]["params"] == gait and replay.is_file()
                    and replay.stat().st_size == previous[i]["bytes"]):
                result = previous[i]
                ledger.append(replay.name, result, replay.read_bytes())
            else:
                publish()
                result = record_trial(m, "walk", replay, gait=gait, limit=50, ledger=ledger)
                result.update(params=gait, bytes=replay.stat().st_size)
                print(i, stage, result["arrival"], result["yawPeak"], result["passed"], flush=True)
            if gait == selected:
                state["selected"] = i
            if gait == sprint:
                state["sprint"] = i
            result.update(stage=stage, candidates=count, index=i)
            state["rounds"].append(result)
        if pushes and state["sprint"] is not None:
            publish()
            state["pushes"] = push_replays(m, directory, state["sprint"], entries[SPRINT_BASELINE][2],
                                          cached.get("pushes", {}), ledger)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Regenerate even valid cached replays")
    parser.add_argument("--pushes", action="store_true", help="Include the sprint recovery comparison")
    args = parser.parse_args()
    rebuild(force=args.force, pushes=args.pushes)
