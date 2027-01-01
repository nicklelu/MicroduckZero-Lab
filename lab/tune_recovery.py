"""Offline recovery search. Evaluate unmodified zero_behavior_step with trial keyframes."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import copy
import ctypes as ct
from multiprocessing import get_context
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import mujoco as mj
import numpy as np

from lab.arena import HOME, arena, start
from lab.benchmarks import ANGLES
from lab.history_store import search
from lab.policy import SOURCE

NAMES = {"back": "back_up", "front": "prone_up", "wheel": "wheel_up"}
TITLES = {"back": "仰卧", "front": "俯卧", "wheel": "轮上仰卧"}
# The test shim is never compiled into the controller or firmware. Each worker
# owns its copy. Only the selected keyframe array is mutable during a sweep.
SHIM = """
#include <mujoco/mujoco.h>
#include <string.h>
void read_pose(double *p) { memcpy(p, TARGET, sizeof TARGET); }
void simulate(mjModel *m, mjData *d, double *home, double *params, int n, double *traj)
{
    memcpy(TARGET, params, sizeof TARGET);
    zero_behavior state;
    zero_behavior_reset(&state, home, WHEELS);
    int gyro = m->sensor_adr[mj_name2id(m, mjOBJ_SENSOR, "imu_ang_vel")];
    for (int i=0; i<n; ++i, traj+=5) {
        zero_input in = {0};
        for (int j=0; j<14; ++j)
            in.q[j] = d->qpos[m->jnt_qposadr[m->actuator_trnid[2*j]]];
        for (int j=0; j<3; ++j) {
            in.gyro[j] = d->sensordata[gyro+j];
            in.gravity[j] = -d->xmat[15+j];
        }
        zero_command cmd = {i ? ZERO_HOLD : ZERO_GET_UP, 0, 0, 0};
        zero_response output;
        if (zero_behavior_step(&state, &in, &cmd, 20000, &output)) return;
        for (int j=0; j<14; ++j) d->ctrl[j] = output.target[j];
        for (int j=0; j<4; ++j) mj_step(m,d);
        mj_forward(m,d);
        traj[0] = d->xmat[17];
        traj[1] = d->qpos[2];
        traj[2] = mju_norm3(d->qvel);
        traj[3] = fabs(d->qvel[4]);
        traj[4] = atan2(d->xmat[12],d->xmat[9]);
    }
}
"""


def prepare(action, folder, hold=False):
    global robot, initial, kernel
    code = (SOURCE / "behavior.c").read_text()
    motions = (SOURCE / "motions.h").read_text()
    target = NAMES[action]
    motions = motions.replace("static const key_pose "+target, "static key_pose "+target)
    if hold:
        prefix = "static key_pose "+target+"[] = {"
        motions = motions.replace(prefix, prefix+"\n    {0.1, {0}},")
    code = code.replace('#include "motions.h"', motions)
    code += SHIM.replace("TARGET", target).replace("WHEELS", str(int(action == "wheel")))
    code += '\ntypedef char check_size[sizeof('+target+')=='+str(35 if hold else 28)+'*sizeof(double)?1:-1];\n'
    kernel = build(code, folder)
    seed = np.empty((5 if hold else 4,7))
    kernel.read_pose(ct.c_void_p(seed.ctypes.data))
    if hold:
        seed[0,1:] = [*HOME[2:7],0]
    scene = "rollers" if action == "wheel" else "flat"
    robot = arena(scene)
    initial = [start(scene, (1 if action == "front" else -1)*np.pi/2+a) for a in ANGLES]
    return seed


def build(code, folder):
    libdir = Path(mj.__file__).parent
    lib = next(libdir.glob("libmujoco*.dylib" if sys.platform == "darwin" else "libmujoco.so*"))
    out = Path(folder)/"trial.so"
    src = Path(folder)/"trial.c"
    src.write_text(code)
    subprocess.run([os.getenv("CC", "cc"), "-std=c99", "-O2", "-ffp-contract=off", "-fno-fast-math",
                    "-fPIC", "-dynamiclib" if sys.platform == "darwin" else "-shared",
                    "-I"+str(libdir/"include"), "-I"+str(SOURCE), str(src), str(SOURCE / "zero.c"), str(lib),
                    "-Wl,-rpath,"+str(libdir), "-lm", "-o", str(out)], check=True)
    kernel = ct.CDLL(str(out))
    kernel.simulate.argtypes = [ct.c_void_p]*4 + [ct.c_int, ct.c_void_p]
    kernel.simulate.restype = None
    return kernel


def score(params):
    observations = []
    costs = []
    for d0 in initial:
        d = copy(d0)
        a = np.full((130,5), np.nan)
        kernel.simulate(robot._address,d._address,HOME.ctypes.data,params.ctypes.data,len(a),a.ctypes.data)
        if not np.isfinite(a).all():
            return 100., observations
        up, z, speed, twist, heading = a.T
        tilt = np.arccos(up.clip(-1,1))
        failures = np.flatnonzero((tilt>=.12) | (z<=.105) | (speed>=.05))
        elapsed = (failures[-1]+1)/50 if len(failures) else 0.
        ok = elapsed <= 2.2
        penalty = np.mean(tilt[-20:]) + .18*np.mean(speed[-20:]) + .03*np.mean(twist[-20:])
        cost = (elapsed if ok else 4 + min(1.5,penalty)) + .35*np.mean(tilt[38:]) + .1*abs(heading[-1])
        costs.append(float(cost))
        observations.append(dict(offset=ANGLES[len(observations)],settled=bool(ok),
                                 time=round(float(elapsed),3) if ok else None,
                                 endTilt=round(float(tilt[-20:].max()),5),yaw=round(float(heading[-1]),5)))
        if not ok and len(observations)==1:
            return 10+cost, observations
    return float(max(costs)*.3+np.mean(costs)), observations


def optimize(args):
    rng = np.random.default_rng(args.seed)
    with tempfile.TemporaryDirectory() as folder:
        x = prepare(args.action,folder,args.pause)
        options = dict(seed=args.seed, action=args.action, cases=ANGLES, seconds=2.6,
                       hypothesis="调整收腿、落地时序和髋踝角度以减小过冲，先保留标准初姿再测其余四组",
                       ranges="时长 0.02～0.54 秒，姿态角 ±1.56 rad，平衡系数 0～1.2",
                       generations=args.generations, size=args.size, pause=args.pause)
        if args.pause:
            options["hypothesis"] = "预备姿势停留，测试起身前收敛初始差异"
        with search(TITLES[args.action]+"起身 · 落地与恢复时间", script=__file__, options=options) as log, \
                ProcessPoolExecutor(6, mp_context=get_context("fork")) as pool:
            best, observed = score(x)
            log.append("base",dict(params=x.tolist(),loss=best,metrics=observed,reason="基线"))
            print(log.id, "baseline", best, observed, flush=True)
            elite = [x]
            for generation in range(args.generations):
                group = []
                for j in range(args.size):
                    b = (elite[rng.integers(len(elite))] if j%2 else x).copy()
                    scale = rng.choice([.002,.01,.03,.08,.16])
                    pose = b[-4:-1,1:]
                    pose += rng.normal(size=(3,6))*scale*(rng.random((3,6))<.5)
                    pose[:] = np.clip(pose,[-1.56,-1.55,-1.56,-1.56,-1.56,0],
                                       [1.56,1.55,1.56,1.04,1.56,1.2])
                    if j%3 != 1:
                        k = rng.integers(len(b))
                        b[k,0] = np.clip(round(50*b[k,0])+rng.integers(-5,3),5,27)/50
                    if args.pause and generation==0:
                        b = x.copy()
                        b[0,0] = (1+j%18)/50
                        if j//18==1:
                            b[0,1:] = x[1,1:]
                            b[1,0] = x[1,0]
                            b[0,0],b[1,0] = b[1,0],b[0,0]
                        if j//18==2:
                            b[0,1:] = .5*(x[0,1:]+x[1,1:])
                    group.append(b)
                values = list(pool.map(score,group))
                ids = sorted(range(len(group)),key=lambda j: values[j][0])
                selected = ids[0] if values[ids[0]][0]<best else None
                for j,(loss,metrics) in enumerate(values):
                    reason = ("新最优" if j==selected else "初姿未恢复" if len(metrics)<len(ANGLES)
                              else "容差不足" if not all(r['settled'] for r in metrics) else "综合代价未降低")
                    log.append(f"{generation+1}-{j}",dict(params=group[j].tolist(),metrics=metrics,
                                                        loss=loss,reason=reason))
                if selected is not None:
                    best, observed = values[selected]
                    x = group[selected]
                elite = [x]+[group[i] for i in ids[:4]]
                print(generation+1, round(best,5), [r["time"] for r in observed], flush=True)
            log.append("best",dict(params=x.tolist(),metrics=observed,loss=best,reason="候选，待长时闭环复测"))
            print("best",x.tolist(),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=NAMES)
    parser.add_argument("--pause", action="store_true")
    parser.add_argument("--seed", type=int, default=750)
    parser.add_argument("--generations", type=int, default=18)
    parser.add_argument("--size", type=int, default=48)
    optimize(parser.parse_args())
