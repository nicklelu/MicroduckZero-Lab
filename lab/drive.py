"""Short joystick recordings sent by the local viewer, replayed in simulation only."""
import math

import mujoco as mj
import numpy as np

from lab.arena import HOME, arena, start
from lab.behavior import Behavior


def simulate(samples):
    if not isinstance(samples, list) or len(samples) != 125:
        raise ValueError("Expected a 2.5 second recording")
    axes = np.asarray(samples, dtype=float)
    if axes.shape != (125, 3) or not np.isfinite(axes).all() or np.max(np.abs(axes)) > 1:
        raise ValueError("Invalid axes")
    m, d = arena(), start()
    policy = Behavior(HOME)
    frames = []
    floor = m.geom("floor").id
    feet = [m.geom(f"{s}_foot_collision").id for s in ("left", "right")]
    for tick in range(-50, 200):
        if 0 <= tick < len(axes):
            x, y, turn = axes[tick]
            cmd = ("drive", x*(.135 if x > 0 else .08), y*.06, turn)
        else:
            cmd = ("hold",)
        d.ctrl[:], _, _ = policy.step(20000, d.qpos[7:], d.sensor("imu_ang_vel").data, -d.xmat[1,6:9], *cmd)
        mj.mj_step(m, d, 4)
        mj.mj_forward(m, d)
        r = d.xmat[1]
        contacts = {b if a == floor else a for a,b in d.contact.geom if floor in (a,b)}
        frames.append([d.time, *d.qpos[:3], math.atan2(r[3], r[0]), math.acos(np.clip(r[8],-1,1)),
                       *d.qvel[:3], d.site("left_foot").xpos[2], d.site("right_foot").xpos[2],
                       *(foot in contacts for foot in feet), *np.column_stack((d.xpos,d.xquat)).ravel()])
    return np.asarray(frames, dtype="<f4").tobytes()
