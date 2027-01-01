"""Scenario sweeps with the same initial state, deadline and scoring for both controllers."""
import argparse
from collections import deque
from lab.history_store import recording, store_for
from dataclasses import dataclass
import json
import math
import time

import mujoco as mj
import numpy as np

from lab.arena import HOME, arena, start
from lab.behavior import Behavior
from lab.experiments import RUNS, save
from lab.sim import HZ
from lab.routine_metrics import ROUTINES, signature
from lab.voice import chorus


@dataclass(frozen=True)
class Case:
    group: str
    title: str
    policy: str | None
    variations: tuple
    scene: str = "flat"


ANGLES = (0., -.05, .05, -.10, .10)
CASES = {
    "drive": Case("行走", "前进与后退", "velstand", (.135, .08, -.08)),
    "strafe": Case("行走", "左右横移", "velstand", (.06, -.06)),
    "steer": Case("行走", "原地转向", "velstand", (1., -1.)),
    "crouch": Case("坐立", "蹲伏与起立", "alpha_stand", (0., -.25, .25)),
    "seat": Case("坐立", "低坐与站起", "alpha_sitstand", (0., -.25, .25)),
    "balance": Case("平衡", "站立抗扰", "velstand", (0., .5, -.5, 1., -1.)),
    "back": Case("平衡", "仰卧起身", "velstand", ANGLES),
    "front": Case("平衡", "俯卧起身", "velstand", ANGLES),
    "pick": Case("喙部", "低头触地", "alpha_ground_pick", (0., -.25, .25)),
    "carry": Case("喙部", "夹起与叼持", None, (0., -.002, .002), "grip"),
    "kickL": Case("踢球", "左脚踢球", "ball_kick_left", (0., -.005, .005), "ball"),
    "kickR": Case("踢球", "右脚踢球", "ball_kick_right", (0., -.005, .005), "ball"),
    "kickBox": Case("踢球", "左脚踢方块", "ball_kick_left", (0., -.005, .005), "box"),
    "skate": Case("轮滑", "推进与滑行", "roller", (.30, .25, .20), "rollers"),
    "low": Case("轮滑", "轮上蹲伏", "roller_crouch", (0., -.25, .25), "rollers"),
    "wheel": Case("轮滑", "轮上仰卧起身", "roller_stand_up", ANGLES, "rollers"),
    "spin": Case("轮滑", "轮上旋转", None, (1., -1.), "rollers"),
    "roll": Case("翻滚", "平地前滚翻", None, (0., -.25, .25)),
}
for _id, (_title, _) in ROUTINES.items():
    CASES[_id] = Case("趣味动作", _title, None, (1., -1.) if _id=="madSpin" else (0., .25, -.25))
RECOVERY = ("back", "front", "wheel")
PUSH = ("balance", "seat", "pick", "crouch", "roll", "low")


def request(name, value, tick):
    """Scripted operator inputs. t=0 is the first command after preparation."""
    idle = ("hold", 0., 0., 0.)
    if tick < 0:
        return idle
    if name in ROUTINES:
        return (name, 0., 0., value if name=="madSpin" else 0.) if tick==0 else idle
    if name in ("drive", "strafe", "steer"):
        twist = [0., 0., 0.]
        twist[("drive", "strafe", "steer").index(name)] = value
        return ("drive", *twist) if tick < 125 else idle
    if name == "skate":
        return ("skate", value, 0., 0.) if tick < 125 else ("glide", 0., 0., 0.)
    if name == "spin":
        return ("spin", 0., 0., value) if tick < 125 else idle
    if name in RECOVERY:
        return ("getup", 0., 0., 0.) if tick == 0 else idle
    if name == "balance":
        return idle
    if name == "carry" and 145 <= tick < 245:
        return ("drive", .10, 0., 0.)
    action = {"carry": "pick", "low": "crouch", "kickBox": "strikeL"}.get(name, name)
    return (action, 0., 0., 0.) if tick < 125 else idle


def evaluate(name, value, reference=False, replay=None, *, ledger=None, delay_ticks=0, library=None,
             push_shift=0, trace=None):
    if delay_ticks < 0 or (delay_ticks and name not in ("strafe", "drive", "steer", "skate")):
        raise ValueError("Lag probe requires a drive task and nonnegative control ticks")
    pending = deque([HOME] * delay_ticks)
    case = CASES[name]
    if reference and not case.policy:
        raise ValueError("No matched reference")
    wheels = case.scene == "rollers"
    m = arena(case.scene)
    fallen = 0.
    if name in RECOVERY:
        fallen = (-1 if name != "front" else 1) * math.pi/2 + value
    d = start(case.scene, fallen, -.042 if name == "kickR" else .042)
    if case.scene in ("grip", "ball", "box"):
        d.qpos[-7] += value
        mj.mj_forward(m, d)
    if reference:
        from lab.reference import Reference
        policy = Reference(case.policy)
    else:
        policy = Behavior(HOME, wheels, library=library)
    ids = m.actuator_trnid[:14, 0]
    qp, qv = m.jnt_qposadr[ids], m.jnt_dofadr[ids]
    floor = m.geom("floor").id
    foot = ("tire", "tire_2", "tire_3", "tire_4") if wheels else ("ankle_left", "ankle_right")
    feet = [m.body(b).id for b in foot]
    half = len(feet)//2
    body_ids = [m.body(i).name for i in range(m.nbody)]
    pad_contact, foot_contact = [], []
    log, frames = [], []
    lead = 0 if fallen else 50
    limit = 325 if name in (*RECOVERY, "seat", "carry") else 200
    samples = []
    if name in ROUTINES:
        limit = HZ*ROUTINES[name][1]
        if name == "running":
            lead = 0
    force = value if name in PUSH or (name in ROUTINES and name != "madSpin") else 0.
    push_tick = (186 if name=="running" else 35) + push_shift
    if push_shift and (not force or push_tick < 0 or push_tick+5 > limit):
        raise ValueError("The entire disturbance must occur within the active test window")
    for tick in range(-lead, limit):
        cmd = request(name, value, tick)
        q, gyro, gravity = d.qpos[qp], d.sensor("imu_ang_vel").data, -d.xmat[1, 6:9]
        if reference:
            d.ctrl[:14] = policy.step(q, d.qvel[qv], gyro, gravity, tick, cmd)
        else:
            odom = (*d.qpos[:2], math.atan2(d.xmat[1,3],d.xmat[1,0])) if name=="running" else None
            target, jaw, _ = policy.step(20000, q, gyro, gravity, *cmd, odometry=odom)
            d.ctrl[:14] = target
            if case.scene == "grip":
                d.ctrl[14:] = .011 * (1 - jaw)
        if delay_ticks:
            pending.append(d.ctrl[:14].copy())
            d.ctrl[:14] = pending.popleft()
        d.xfrc_applied[1, 0] = force if push_tick <= tick < push_tick+5 else 0.
        hit = False
        for _ in range(4):
            mj.mj_step(m, d)
            if case.scene in ("ball", "box"):
                for a, b in d.contact.geom:
                    pair = {m.geom_bodyid[a], m.geom_bodyid[b]}
                    hit |= pair == {m.body("ball").id, feet[name == "kickR"]}
        mj.mj_forward(m, d)
        r = d.xmat[1]
        pitch = math.atan2(-r[6], r[8])
        tilt = math.acos(np.clip(r[8], -1, 1))
        yaw = math.atan2(r[3], r[0])
        if replay is not None or name in ROUTINES:
            contacts = {m.geom_bodyid[b if a == floor else a] for a,b in d.contact.geom if floor in (a,b)}
        if replay is not None:
            frames.append([(tick+lead+1)/HZ, *d.qpos[:3], yaw, tilt, *d.qvel[:3],
                           d.site("left_foot").xpos[2], d.site("right_foot").xpos[2],
                           bool(contacts.intersection(feet[:half])), bool(contacts.intersection(feet[half:])),
                           *np.column_stack((d.xpos, d.xquat)).ravel()])
        if tick < 0:
            continue
        if trace is not None:
            trace(d)
        if name in ROUTINES:
            samples.append([(feet[i] in contacts, d.site(site).xpos[2], d.site(site).xpos[0])
                            for i,site in enumerate(("left_foot","right_foot"))])
        if case.scene == "grip":
            touching = {b if a == m.geom("block").id else a for a,b in d.contact.geom
                        if m.geom("block").id in (a,b)}
            pad_contact.append({m.geom("upper").id, m.geom("lower").id} <= touching)
        foot_contact.append(hit)
        log.append([*d.qpos[:3], yaw, tilt, pitch, np.linalg.norm(d.qvel[:3]),
                    d.site("mouth_tip").xpos[2], d.qpos[-7], d.qpos[-5], d.qvel[-6]])
    a = np.array(log)
    attempts = policy.state.attempts if name == "back" and not reference else None
    result = metrics(name, value, a, foot_contact, pad_contact, attempts=attempts, feet=np.asarray(samples))
    if replay is not None:
        data = np.asarray(frames, dtype="<f4")
        if name in ("drive","strafe","steer","skate"):
            result.update(delayMs=20*delay_ticks, doubleSupport=int(np.count_nonzero(
                data[lead:lead+125,11:13].all(axis=1))), commandFrames=125,
                lateralMm=float((a[124,1]-a[39,1])*1000))
        result.update(width=data.shape[1], seconds=len(data)/HZ, bodies=body_ids,
                      force=[force, 0], pushStart=(lead+push_tick)/HZ if force else None,
                      engine=case.policy if reference else "C99", scene=case.scene)
        save(replay, data.tobytes(), ledger=ledger, result=result)
    return result


def metrics(name, value, a, foot, pads, *, attempts=None, feet=None):
    x, y, z, yaw, tilt, pitch, speed, tip, obj_x, obj_z, obj_v = a.T
    yaw = np.unwrap(yaw)
    upright = (tilt < .12) & (z > .105) & (speed < .05)
    settled = bool(upright[-20:].all())
    failed = np.flatnonzero(~upright)
    elapsed = (int(failed[-1])+1)/HZ if len(failed) else 0.
    stable = settled and tilt.max() < .8
    unit = "m/s"
    detail = {}
    if name in ROUTINES:
        measure, unit, matched, detail = signature(name,value,a,feet)
        passed = stable and matched
    elif name in ("drive", "strafe", "steer"):
        axis = {"drive": x, "strafe": y, "steer": yaw}[name]
        measure = (axis[124] - axis[39]) / 1.7
        unit = "rad/s" if name == "steer" else "m/s"
        passed = stable and abs(measure-value) <= .3*abs(value)
    elif name in ("crouch", "seat", "low"):
        measure = (z[0] - z[104:124].mean()) * 1000
        unit = "mm"
        passed = stable and measure >= (40 if name == "seat" else 10) and np.ptp(z[104:124]) < .005
    elif name in RECOVERY:
        measure, unit = elapsed if settled else None, "s"
        passed = settled and elapsed <= 6.
        # Preserve the historical interval start and also expose the first
        # measured sample of the final uninterrupted run of upright frames.
        detail["stableFrom"] = (int(failed[-1])+2)/HZ if settled and len(failed) else 1/HZ if settled else None
        if name == "back" and attempts is not None:
            detail.update(attempts=attempts, recovered=passed)
            passed = passed and attempts == 1
    elif name == "balance":
        measure, unit = math.degrees(tilt.max()), "°"
        passed = stable and measure < 12
    elif name == "pick":
        measure, unit = max(0., tip.min()*1000), "mm"
        passed = stable and measure <= 5 and tip[-1] > .18
    elif name == "carry":
        measure, unit = obj_z[-1]*1000, "mm"
        detail = dict(transport=float(obj_x[-1] - obj_x[144]), clamped=bool(np.all(pads[-20:])))
        passed = (stable and min(obj_z[-20:]) > .15 and detail["clamped"]
                  and detail["transport"] > .05)
    elif name.startswith("kick"):
        measure = obj_v.max()
        detail = dict(transport=float(obj_x[-1]-obj_x[0]), hit=bool(any(foot)))
        passed = stable and detail["hit"] and detail["transport"] > .20 and measure > .2
    elif name == "skate":
        measure = (x[124]-x[39])/1.7
        passed = tilt.max() < .5 and x[-1]-x[150] > .05 and abs(measure-value) <= .3*value
    elif name == "spin":
        measure, unit = math.degrees(yaw[-1]), "°"
        passed = tilt.max() < .5 and value*measure >= 330 and np.hypot(x[-1], y[-1]) < .15
    elif name == "roll":
        measure, unit = math.degrees(np.unwrap(pitch)[-1]), "°"
        passed = settled and abs(measure-360) < 10 and x[-1] > .05
    return dict(passed=bool(passed), value=value, score=float(measure) if measure is not None else None, unit=unit,
                tilt=math.degrees(tilt.max()), endTilt=math.degrees(tilt[-20:].max()),
                settled=settled, settleTime=elapsed if settled else None,
                x=float(x[-1]), y=float(y[-1]), yaw=float(np.degrees(yaw[-1])), **detail)


REPEATS = 3


def repeat_group(name, value, reference, key, directory, ledger, *, delay_ticks=0, push_shift=0):
    """A group passes only when all three fresh controller/physics resets pass."""
    trials = []
    for i in range(REPEATS):
        clip = key if not i else f"{key}-r{i+1}"
        result = evaluate(name, value, reference, directory/(clip+".bin"), ledger=ledger,
                          delay_ticks=delay_ticks, push_shift=push_shift)
        trials.append(dict(result,key=clip))
    passed = all(t["passed"] for t in trials)
    scores = [t["score"] for t in trials]
    score = None if None in scores else math.fsum(scores)/REPEATS
    times = [t.get("settleTime") for t in trials]
    group = dict(trials[0], passed=passed, score=score, repeats=trials,
                settleTime=None if None in times else math.fsum(times)/REPEATS,
                tilt=max(t["tilt"] for t in trials), endTilt=max(t["endTilt"] for t in trials),
                settled=all(t["settled"] for t in trials))
    if "attempts" in trials[0]:
        group["attempts"] = max(t["attempts"] for t in trials)
        group["recovered"] = all(t["recovered"] for t in trials)
    if "stableFrom" in trials[0]:
        stable = [t["stableFrom"] for t in trials]
        group["stableFrom"] = None if None in stable else math.fsum(stable)/REPEATS
    return group


def batch(alpha=False, directory=RUNS, *, extended=False):
    directory.mkdir(exist_ok=True)
    report = dict(rows=[], repeats=REPEATS, version=time.time_ns()//1_000_000, active=True, error=None)
    path = directory / "behaviors.json"

    def publish():
        save(path, json.dumps(report, allow_nan=False, ensure_ascii=False).encode())

    if extended and not alpha:
        raise ValueError("Extended comparisons require --alpha")
    with recording(directory, "behaviors", report, alpha=alpha, extended=extended, repeats=REPEATS, publish=publish) as ledger:
        report["voice"], audio = chorus()
        save(directory/"chorus.wav", audio, ledger=ledger, result=report["voice"])
        publish()
        for name, case in CASES.items():
            row = dict(id=name, title=case.title, group=case.group, policy=case.policy)
            for ref in range(2 if alpha and case.policy else 1):
                label = "official" if ref else "zero"
                records = []
                for i, value in enumerate(case.variations):
                    key = f"demo-{label}-{name}-{i}"
                    records.append(repeat_group(name, value, ref, key, directory, ledger))
                row[label] = records
                print(name, label, sum(r["passed"] for r in records), "/",
                      len(records), [None if r["score"] is None else round(r["score"], 3) for r in records], flush=True)
            report["rows"].append(row)
            publish()
        if extended:
            from lab.check_recovery import MIDPOINTS, check
            store = store_for(directory)
            additional = check("起身复测 · 额外八档初姿", RECOVERY, extended=True, store=store)
            report["recoveryArchive"] = additional["archiveId"]
            probe = check("仰卧复测 · 十二档中间角", ("back",), probe=MIDPOINTS, store=store)
            report["midpointsArchive"] = probe["archiveId"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alpha", action="store_true", help="Include official policy comparisons")
    args = parser.parse_args()
    batch(args.alpha, extended=args.alpha)
