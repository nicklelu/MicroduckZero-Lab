"""Search retry timing only after the original supine recovery failed."""
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from multiprocessing import get_context
import tempfile

import numpy as np

from lab.arena import HOME, arena, start
from lab.benchmarks import ANGLES
from lab.history_store import search
from lab.policy import SOURCE
from lab.tune_recovery import SHIM, build


def score(candidate):
    times = []
    for d0 in initial:
        d = copy(d0)
        a = np.empty((325,5))
        kernel.simulate(robot._address,d._address,HOME.ctypes.data,candidate.ctypes.data,len(a),a.ctypes.data)
        up, z, speed, _, _ = a.T
        upright = (up>np.cos(.12)) & (z>.105) & (speed<.05)
        elapsed = (int(np.flatnonzero(~upright)[-1])+1)/50
        times.append(elapsed if elapsed<=6 else None)
    return times


def optimize():
    global initial, robot, kernel
    code = (SOURCE / "behavior.c").read_text().replace("static const double retry_wait", "static double retry_wait")
    code += SHIM.replace("TARGET","retry_wait").replace("WHEELS","0")
    robot = arena()
    initial = [start("flat",-np.pi/2+v) for v in ANGLES]
    with tempfile.TemporaryDirectory() as folder:
        kernel = build(code,folder)
        options = dict(cases=ANGLES, limit=6, seed=None, ranges="0.2～0.72 秒，间隔 20 ms",
                       hypothesis="前扑后恢复标定目标角，等待俯卧姿态沉降再重试。优先减少跌倒，再缩短总用时。")
        with search("仰卧起身 · 重试等待", options=options, script=__file__) as log, \
                ProcessPoolExecutor(6,mp_context=get_context("fork")) as pool:
            print(log.id,flush=True)
            best = (6,100)
            for step in range(2):
                choices = [np.array([v/50,.5] if not step else [chosen[0],v/50]) for v in range(10,37)]
                for i,times in enumerate(pool.map(score,choices)):
                    cost = (times.count(None),sum(v or 6.5 for v in times))
                    msg = "新最优" if cost<best else "未改善成功数或用时"
                    log.append(f"{step+1}-{i}", dict(params=choices[i].tolist(),metrics=times,reason=msg))
                    if cost<best:
                        chosen,best = choices[i],cost
                        print(chosen,times,flush=True)
                if not best[0] and max(t or 7 for t in score(chosen))<4.5:
                    break
            log.append("best",dict(params=chosen.tolist(),metrics=score(chosen),reason="入选，待复测"))


if __name__ == "__main__":
    optimize()
