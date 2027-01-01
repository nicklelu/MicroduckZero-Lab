"""Replayable MuJoCo trials. Summary angles in degrees, sway in mm."""
import argparse
from history_store import recording
import json
from pathlib import Path
import time

import numpy as np

from sim import HZ, model, run

RUNS = Path(__file__).resolve().parent / "runs"
# name, task, seconds, horizontal force (N)
CASES = {
    "walk": ("直行 2 米", "walk", 70, (0, 0)),
    "stand": ("站立 60 秒", "stand", 60, (0, 0)),
    "squat": ("下蹲起立", "squat", 6, (0, 0)),
    "left": ("左转 90°", "left", 14, (0, 0)),
    "right": ("右转 90°", "right", 14, (0, 0)),
    "forward": ("向前推", "walk", 50, (.5, 0)),
    "back": ("向后推", "walk", 50, (-.5, 0)),
    "sideL": ("向左推", "walk", 50, (0, .5)),
    "sideR": ("向右推", "walk", 50, (0, -.5)),
}
SPRINT_PUSH_TIME = 3.6  # At 8 s the sprinter is already past the line.


def support_stats(a, stop):
    # Ignore the initial stance and braking, and check both support directions.
    steps = a[round(1.6 * HZ):stop]
    stance = steps[:, 11] - steps[:, 12]
    support = stance[stance != 0]
    return dict(single=len(support) / max(len(stance), 1),
                flight=np.count_nonzero(steps[:, 11] + steps[:, 12] == 0) / max(len(steps), 1),
                switches=int(np.count_nonzero(np.diff(support))))


def middle_speed(a):
    """Mean speed over the middle metre, interpolating the first crossings."""
    times = []
    for mark in (.5, 1.5):
        indices = np.flatnonzero(a[:, 1] >= mark)
        if not indices.size or indices[0] == 0:
            return None
        i = indices[0]
        times.append(np.interp(mark, a[i-1:i+1, 1], a[i-1:i+1, 0]))
    return 1 / (times[1] - times[0])


def sway_stats(a, stop):
    """Body motion during the walk, excluding the ramp and braking."""
    steps = a[round(1.6 * HZ):stop]
    if len(steps) == 0:
        return dict(yawPeak=None, yawRms=None, rollPeak=None, rollRms=None, swayMm=None)
    yaw, roll = np.degrees(steps[:, 4]), np.degrees(steps[:, 13])
    return dict(yawPeak=np.abs(yaw).max(), yawRms=np.sqrt(np.mean(yaw**2)),
                rollPeak=np.abs(roll).max(), rollRms=np.sqrt(np.mean(roll**2)),
                swayMm=np.std(steps[:, 2]) * 1000)


def summarize(task, a):
    t, x, y, z, yaw, tilt = a[-1, :6]
    upright = np.all(a[:, 5] <= .8) and np.all(a[:, 3] >= .07)
    stable = upright and tilt < .1 and np.linalg.norm(a[-20:, 6:9], axis=1).max() < .05
    stats = dict(seconds=t, x=x, y=y, yaw=np.degrees(yaw), peakTilt=np.degrees(a[:, 5].max()),
                 deviation=np.abs(a[:, 2]).max(), drop=a[39, 3] - a[:, 3].min() if len(a) > 39 else 0.)
    if task in ("walk", "sprint"):
        reached = np.flatnonzero(a[:, 1] >= 2)
        stop = int(reached[0]) if reached.size else len(a)
        stats.update(sway_stats(a, stop))
        stats.update(support_stats(a, stop), middleSpeed=middle_speed(a),
                     arrival=a[stop, 0] if reached.size else None,
                     stopYawPeak=np.degrees(np.abs(a[stop:, 4]).max()) if reached.size else None)
        passed = (stable and reached.size and t - a[stop, 0] >= 1.99 and 1.98 <= x <= 2.1
                  and stats["deviation"] < .1 and stats["single"] > .5 and stats["switches"] >= 12)
    elif task == "stand":
        passed = stable and t >= 59.99 and np.hypot(x, y) < .05
    elif task == "squat":
        passed = stable and t >= 5.99 and stats["drop"] >= .01 and abs(z - a[39, 3]) < .004
    else:
        target = 90 if task == "left" else -90
        stats.update(support_stats(a, -2 * HZ))
        passed = (stable and abs(stats["yaw"] - target) < 15 and np.hypot(x, y) < .08
                  and stats["single"] > .5 and stats["switches"] >= 4)
    return dict(stats, passed=bool(passed), fell=not upright)


def save(path, data, *, ledger=None, result=None):
    if ledger:
        ledger.append(path.name, result, data)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def record_trial(m, task, path, *, reference=False, ledger=None, **kwargs):
    poses = []

    def record(d):
        poses.append(np.column_stack((d.xpos, d.xquat)).ravel())

    a = run(m, task, reference=reference, trace=record, **kwargs)
    result = summarize(task, a)
    # Alpha stand receives only a 5 mm height command, below our 10 mm criterion.
    if reference and task == "squat":
        result["passed"] = None
    # Per frame: 13 telemetry channels followed by position + wxyz for each body.
    frames = np.column_stack((a[:, :13], poses)).astype("<f4")
    result = dict(result, width=frames.shape[1], force=kwargs.get("push", (0, 0)),
                pushStart=kwargs.get("push_start"),
                engine="ONNX" if reference else "C99")
    save(path, frames.tobytes(), ledger=ledger,
         result=dict(result, params=kwargs["gait"]) if kwargs.get("gait") else result)
    return result


def batch(alpha=False):
    RUNS.mkdir(exist_ok=True)
    sprint_cases = [case for case, (_, task, _, _) in CASES.items() if task == "walk"]
    jobs = [("sprint", case) for case in sprint_cases]
    jobs += [("zero", case) for case in CASES] + [("initial", "walk")]
    if alpha:
        jobs += [("alpha", case) for case in CASES]
    state = dict(version=time.time_ns() // 1_000_000, hz=HZ, total=len(jobs), results={},
                 names={k: v[0] for k, v in CASES.items()}, sprintCases=sprint_cases,
                 alpha=alpha, active=None, error=None)

    def publish():
        save(RUNS / "status.json", json.dumps(state, ensure_ascii=False, allow_nan=False).encode())

    with recording(RUNS, "status", state, alpha=alpha, publish=publish) as ledger:
        m = model()
        for kind, case in jobs:
            key = f"{kind}-{case}"
            name, task, seconds, force = CASES[case]
            if kind == "sprint":
                task = "sprint"
            state["active"] = key
            publish()
            result = record_trial(m, task, RUNS / f"{key}.bin", reference=kind == "alpha",
                                  ledger=ledger, original=kind == "initial", push=force, limit=seconds,
                                  push_start=SPRINT_PUSH_TIME if kind == "sprint" else 8)
            state["results"][key] = result
            print(kind, name, json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alpha", action="store_true", help="Also run official ONNX models")
    batch(parser.parse_args().alpha)
