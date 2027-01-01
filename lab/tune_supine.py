"""Offline shooting search. Every evaluated candidate carries all its 50 Hz replays."""
import argparse
import ctypes as ct
import json
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from multiprocessing import get_context
from pathlib import Path
import tempfile

import numpy as np

from lab.arena import HOME, arena, start
from lab.benchmarks import ANGLES
from lab.check_recovery import EXTRA, MIDPOINTS
from lab.history_store import search
from lab.policy import SOURCE
from lab.tune_recovery import SHIM, build

# Same frame layout as benchmarks.evaluate, with additional double precision
# diagnostics after each frame that never enter the policy.
RECORD = """
        traj[0] = (i+1)/50.;
        for (int j=0;j<3;++j) {
            traj[1+j] = d->qpos[j];
            traj[6+j] = d->qvel[j];
        }
        traj[4] = atan2(d->xmat[12],d->xmat[9]);
        traj[5] = acos(fmin(1.,fmax(-1.,d->xmat[17])));
        traj[9] = d->site_xpos[3*left+2];
        traj[10] = d->site_xpos[3*right+2];
        traj[11] = traj[12] = 0;
        for (int j=0;j<d->ncon;++j) {
            int a=d->contact[j].geom[0], b=d->contact[j].geom[1];
            if (a!=floor && b!=floor) continue;
            int foot=m->geom_bodyid[a==floor ? b : a];
            if (foot==lf) traj[11]=1;
            if (foot==rf) traj[12]=1;
        }
        memcpy(traj+13,d->qpos+3,18*sizeof(double));
        traj[31]=d->qvel[4];
    }
    return state.attempts;
}
"""
LOOKUP = """
    int left=mj_name2id(m,mjOBJ_SITE,"left_foot"), right=mj_name2id(m,mjOBJ_SITE,"right_foot");
    int lf=mj_name2id(m,mjOBJ_BODY,"ankle_left"), rf=mj_name2id(m,mjOBJ_BODY,"ankle_right");
    int floor=mj_name2id(m,mjOBJ_GEOM,"floor");
"""


# name -> (C array, number of scalars, first tick affected, absolute limit)
ADJUST = {
    "sway": ("sway_gain",10,56,2.),
    "settle": ("settle_gain",36,49,3.),
    "track": ("track_gain",20,35,12.),
    "trim": ("trim_gain",48,38,.28),
    "extend": ("extend_gain",40,34,1.56),
    "tuck": ("tuck_gain",5,21,12.),
    "roll": ("roll_gain",5,30,12.),
}


def prepare(folder, *, retry=False, adjust=None):
    global model, kernel, initial, width, prefix, stage
    stage = adjust
    prefix = {}
    model = arena("flat")
    width = 31
    if (model.nq != 21 or not np.array_equal(model.jnt_bodyid,np.arange(1,16))
            or np.any(model.jnt_pos) or not np.all(model.jnt_axis==[0,0,1])):
        raise ValueError("Replay requires the flat model with local Z hinges")
    initial = {v: start("flat",-np.pi/2+v) for v in ANGLES+EXTRA+MIDPOINTS}
    code = (SOURCE/"behavior.c").read_text()
    poses = (SOURCE/"motions.h").read_text().replace("static const key_pose back_up", "static key_pose back_up")
    code = code.replace('#include "motions.h"',poses)
    shim = SHIM.split("traj[0] =")[0].replace("int gyro =", LOOKUP+"int gyro =")
    target, size = "back_up", 28
    if retry:
        target, size = "(&supine_retry_wait)", 1
        code = code.replace("static const double supine_retry_wait", "static double supine_retry_wait")
        shim = shim.replace("sizeof TARGET", "sizeof(double)")
    if adjust:
        target, size, common, _ = ADJUST[adjust]
        feedback_code = (SOURCE/"landing.h").read_text()
        feedback_code = feedback_code.replace("static const double "+target,"static double "+target)
        code = code.replace('#include "landing.h"',feedback_code)
        # Only skip ticks independent of the varied parameters. Resume from
        # an exact copy of the MuJoCo state with the C motion still active.
        shim = shim.replace("for (int i=0; i<n;", """
            int begin = 0;
            if (n<0) {
                n=-n;
                begin=PREFIX;
                traj+=begin*32;
                state.age_us=begin*20000;
                state.active=ZERO_GET_UP;
                state.attempts=1;
            }
            for (int i=begin; i<n;""".replace("PREFIX",str(common)))
    code += shim.replace("TARGET",target).replace("WHEELS","0").replace("traj+=5","traj+=32")+RECORD
    array = "supine_retry_wait" if retry else target
    code += f"\ntypedef char check_size[sizeof({array})=={size}*sizeof(double)?1:-1];\n"
    code = code.replace("void simulate(", "int simulate(").replace("output)) return;", "output)) return 0;")
    kernel = build(code,folder)
    kernel.simulate.restype = ct.c_int
    x = np.empty((4,7) if target == "back_up" else size)
    kernel.read_pose(ct.c_void_p(x.ctypes.data))
    if adjust:
        for v,d in initial.items():
            a = np.empty((common,width+1))
            kernel.simulate(model._address,d._address,HOME.ctypes.data,x.ctypes.data,common,a.ctypes.data)
            prefix[v]=a
    return x


def evaluate(job):
    x, cases, frames, align = job
    values, clips, losses = [], [], []
    for v in cases:
        d = copy(initial[v])
        a = np.full((frames,width+1),np.nan)
        if prefix:
            a[:len(prefix[v])]=prefix[v]
        attempts = kernel.simulate(model._address,d._address,HOME.ctypes.data,x.ctypes.data,
                        -frames if prefix else frames,a.ctypes.data)
        if not np.isfinite(a).all():
            raise ValueError("Nonfinite trajectory")
        tilt, z, twist = a[:,5], a[:,3], abs(a[:,-1])
        speed = np.linalg.norm(a[:,6:9],axis=1)
        failed = np.flatnonzero((tilt>=.12)|(z<=.105)|(speed>=.05))
        t = (int(failed[-1])+1) if len(failed) else 0
        ok = t <= min(frames-20,300) and attempts == 1
        values.append(dict(value=v, attempts=attempts, passed=ok, score=t/50 if ok else None,
                           endTilt=round(float(np.degrees(tilt[-20:].max())),4),
                           yaw=round(float(np.degrees(a[-1,4])),4)))
        clips.append(a[:,:width].astype('<f4'))
        # Reward an early stable landing even when the final posture is still a miss.
        err = tilt + 6*abs(z-.117) + .42*speed + .028*twist
        loss = np.mean(err[36:52]) + .35*np.mean(err[52:]) + .04*abs(a[-1,4]) if not align else 0.
        if align:
            # Match the state of the stable 200 ms launch, shifted in time.
            ids = np.array([24,26,27,30,34,36]) + round((x[0,0]-.2)*50)
            w,rx,ry,rz = a[ids,13:17].T
            pitch = np.arctan2(2*(w*ry-rx*rz),1-2*(rx*rx+ry*ry))
            deviation = abs(pitch - [-1.665,-1.61,-1.422,-1.128,-.354,.060])
            velocity = abs(a[ids,6] - [-.126,-.149,.052,.369,.693,.694])
            loss = np.mean(deviation)*2+deviation[-1]+.5*np.mean(velocity)+.3*velocity[-1]
            values[-1]["pitchError"] = float(deviation[-1])
        if stage in ("tuck", "roll"):
            # Match the stable group's first touchdown, including its momentum.
            pitch = a[36:39,5]
            loss = (np.mean(abs(pitch-[.058,.104,.062]))*5
                    + np.mean(abs(a[36:39,6]-[.695,.52,.27])) + .1*abs(a[44,4])
                    + .2*np.mean(err[43:60]))
        if stage in ("extend", "track", "settle", "trim", "sway"):
            # Smooth gradients below the pass thresholds, higher weight on
            # avoiding rebound just after 1 s. Stable screens must hold to end.
            drift = speed + 1.2*tilt + 7*abs(z-.117) + .017*twist
            loss = (np.mean(drift[46:53])+1.5*np.mean(drift[50:60])
                    + np.mean(drift[60:])+.2*np.max(drift[49:])+.04*abs(a[-1,4]))
            loss += .006*t if ok else .6
        elif x.size == 1:  # Retry timing prioritizes success over a quick failure.
            loss = t/50 if t<=min(frames-20,300) else 10.
        elif not align:
            loss += t/55 if ok else 1.65
        losses.append(float(loss))
        if not ok and not stage and len(cases)>4 and frames<300 and not align:
            break
    loss = .6*np.mean(losses) + .4*max(losses) + 2*(1-len(values)/len(cases))
    return float(loss),values,np.array(clips).tobytes()


def mutate(x, rng, scale):
    b = x.copy()
    if x.ndim == 1:
        b += rng.normal(size=x.shape)*scale*10*(rng.random(x.shape)<.55)
        return np.clip(b,-12,12).round(6)
    b[:3,1:] += rng.normal(size=(3,6))*scale*(rng.random((3,6))<.6)
    b[:3,1:] = np.clip(b[:3,1:],[-1.56,-1.55,-1.56,-1.56,-1.56,0],[1.56,1.55,1.56,1.04,1.56,1.2])
    if rng.random()<.65:
        j = rng.integers(4)
        b[j,0] = np.clip(round(50*b[j,0])+rng.integers(-3,3),4,17)/50
    return b.round(7)


def optimize(args):
    rng = np.random.default_rng(args.seed)
    cases = (.075,) if args.short else ANGLES+EXTRA
    if args.launch:
        priority = (-.0875,.1375,-.125,-.025,.15,.1,-.05,-.15,.025,-.075)
        cases = priority + tuple(v for v in ANGLES+EXTRA+MIDPOINTS if v not in priority)
    if args.cases:
        cases = tuple(float(v) for v in args.cases.split(","))
    with tempfile.TemporaryDirectory() as folder:
        x = prepare(folder,retry=args.retry,adjust=args.adjust)
        if not cases or not set(cases).issubset(initial):
            raise ValueError("Unknown initial angle")
        if args.initial:
            loaded = np.asarray(json.loads(Path(args.initial).read_text()),float)
            if loaded.shape!=x.shape or not np.isfinite(loaded).all():
                raise ValueError("Incompatible parameter shape or nonfinite values")
            x = loaded
        options = dict(seed=args.seed,cases=cases,frames=args.frames,width=width,hz=50,
                       replay="supine-qpos-v1",align=args.align,
                       skeleton=dict(parent=model.body_parentid.tolist(),rot=model.body_quat.tolist(),
                                     pos=model.body_pos.tolist()),generations=args.generations,size=args.size,
                       scale=args.scale,initial=x.tolist(),stop=args.stop,
                       stage=next((k for k in ('retry','launch','align','finish','compress') if getattr(args,k)), 'motion'),
                       hypothesis=args.title,ranges="4 段 80～340 ms，关节限位内扰动。")
        if args.adjust:
            options["stage"]=args.adjust
            options["ranges"]=ADJUST[args.adjust]
        if args.retry:
            options["ranges"]="仰卧回落后静止等待 160～720 ms，每 20 ms 一档"
        with search(args.title,script=__file__,options=options) as log, \
                ProcessPoolExecutor(6,mp_context=get_context("fork")) as pool:
            print(log.id,flush=True)
            best = float("inf")
            elite = [x]
            for g in range(args.generations):
                group = []
                for j in range(args.size):
                    if args.retry:
                        group.append(np.array([(j+8)/50]))
                        continue
                    b = (x if j%3==0 else elite[rng.integers(len(elite))]).copy()
                    if args.compress and g==0:
                        b[:,0] = rng.integers([4,6,6,6],[13,16,16,16])/50
                    if not g and not j:
                        b = x
                    else:
                        b = mutate(b,rng,rng.choice([.025,.06,.12,.26,.43])*args.scale)
                    if args.adjust:
                        limit = ADJUST[args.adjust][-1]
                        b = np.clip(b,-limit,limit)
                        if args.adjust == "extend":
                            b = np.clip(b.reshape(-1,5),[-1.56,-1.55,-1.56,-1.56,-1.56],
                                        [1.56,1.55,1.56,1.04,1.56]).ravel()
                    if args.finish:
                        b[:2] = x[:2]
                        if rng.random()<.65:
                            b[2:,0] = x[2:,0]
                    if args.align or args.launch:
                        b[1:] = x[1:]
                        b[0,0] = x[0,0]
                    group.append(b)
                scores = []
                for j,(loss,metrics,raw) in enumerate(pool.map(evaluate,[(b,cases,args.frames,args.align) for b in group])):
                    reason = "新最优，待完整回归" if loss<best else "轨迹偏差未降低" if args.align else "初姿未恢复" if not metrics[0]["passed"] else "综合代价未下降"
                    log.append(f"try-{g+1}-{j}.bin",dict(params=group[j].tolist(),metrics=metrics,
                               loss=loss,reason=reason),raw)
                    scores.append(loss)
                    if loss<best:
                        best,x,observed = loss,group[j],metrics
                elite = [x]+[group[j] for j in np.argsort(scores)[:5]]
                print(g+1,round(best,5),[round(r["pitchError"],4) if args.align else r["score"] for r in observed],x.tolist(),flush=True)
                if args.stop and len(observed)==len(cases) and all((r["score"] or 10)<args.stop for r in observed):
                    break


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("title")
    p.add_argument("--seed",type=int,default=860)
    p.add_argument("--generations",type=int,default=20)
    p.add_argument("--frames",type=int,default=100)
    p.add_argument("--size",type=int,default=42)
    p.add_argument("--initial")
    p.add_argument("--scale",type=float,default=1.)
    p.add_argument("--stop",type=float)
    mode = p.add_mutually_exclusive_group()
    for stage in ("compress","finish","launch","align","retry"):
        mode.add_argument("--"+stage,action="store_true")
    mode.add_argument("--adjust",choices=ADJUST)
    mode.add_argument("--brake",dest="adjust",action="store_const",const="settle",help="Alias for --adjust settle")
    mode.add_argument("--feedback",dest="adjust",action="store_const",const="track",help="Alias for --adjust track")
    subset = p.add_mutually_exclusive_group()
    subset.add_argument("--cases")
    subset.add_argument("--short",action="store_true")
    args = p.parse_args()
    if args.retry:
        args.size, args.generations, args.frames = 29, 1, 325
    if args.frames < 65 or args.size < 1 or args.generations < 1 or args.scale < 0:
        p.error("require >=65 frames, positive size and generations, non-negative scale")
    optimize(args)
