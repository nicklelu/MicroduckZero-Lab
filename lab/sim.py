import math
from pathlib import Path
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np

from lab import ROOT
from lab.policy import JOINTS, Zero

HZ = 50

MODEL = ROOT / 'model'


def model():
    root = ET.parse(MODEL / 'robot_walk.xml').getroot()
    for body in root.iter('body'):
        for geom in body.findall("geom[@class='visual']"):
            body.remove(geom)
    keep = {g.get('mesh') for g in root.iter('geom')}
    assets = root.find('asset')
    for mesh in assets.findall('mesh'):
        if Path(mesh.get('file')).stem not in keep:
            assets.remove(mesh)
    root.find('compiler').set('meshdir', str(MODEL / "assets"))
    scene = ET.parse(MODEL / 'scene_walk.xml').getroot()
    for el in scene:
        if el.tag != 'include':
            root.append(el)
    m = mj.MjModel.from_xml_string(ET.tostring(root, encoding='unicode'))
    m.opt.timestep = .005
    if (tuple(m.joint(i).name for i in range(1, m.njnt)) != JOINTS
            or tuple(m.joint(j).name for j in m.actuator_trnid[:, 0]) != JOINTS):
        raise ValueError("Unexpected joint or actuator order")
    return m


def reset(m):
    d = mj.MjData(m)
    mj.mj_resetDataKeyframe(m, d, m.key('STAND').id)
    mj.mj_forward(m, d)
    return d


def run(m, task, reference=False, push=(0., 0.), push_start=3., limit=80., trace=None, original=False, gait=None):
    if task not in ("walk", "stand", "squat", "left", "right", "sprint"):
        raise ValueError(f"Unknown task: {task}")
    if task == "sprint" and reference:
        raise ValueError("Sprint uses the Zero controller")
    if original and (reference or task != "walk"):
        raise ValueError("The initial gait is only available for the Zero walking trial")
    if gait is not None and (reference or original or task != "walk"):
        raise ValueError("Gait parameters apply only to Zero walking")
    d = reset(m)
    floor = m.geom('floor').id
    left = m.geom('left_foot_collision').id
    right = m.geom('right_foot_collision').id
    home = m.key('STAND').ctrl.copy()
    if reference:
        from lab.baseline import Alpha
        name = 'walking' if task in ('walk', 'left', 'right') else 'stand'
        policy = Alpha(home, MODEL.parent / '.cache' / f'alpha_{name}.onnx', task)
    else:
        policy = Zero(home, "initial" if original else task, gait)
    dt_us = 1_000_000 // HZ
    push_tick = round(push_start * HZ)
    substeps = round(1 / (HZ * m.opt.timestep))
    if not math.isclose(substeps * m.opt.timestep, 1 / HZ):
        raise ValueError("Physics step must evenly divide the control interval")
    yaw = 0.
    log = []
    for i in range(round(limit * HZ)):
        # The platform supplies measured pose. The controller owns all timing,
        # filtering, feedback, target generation and braking.
        ctrl, finished = policy.step(
            dt_us, d.qpos[7:], d.qvel[6:], d.sensor('imu_ang_vel').data,
            -d.xmat[1, 6:9], d.qpos[0], d.qpos[1], yaw,
        )
        d.ctrl[:] = ctrl
        d.xfrc_applied[1, :2] = push if push_tick <= i < push_tick + round(.1 * HZ) else 0
        mj.mj_step(m, d, substeps)
        mj.mj_forward(m, d)
        R = d.xmat[1]
        yaw = math.atan2(R[3], R[0])
        tilt = math.acos(np.clip(R[8], -1, 1))
        contacts = {b if a == floor else a for a, b in d.contact.geom if a == floor or b == floor}
        if trace:
            trace(d)
        log.append([d.time, *d.qpos[:3], yaw, tilt, *d.qvel[:3],
                    d.site('left_foot').xpos[2], d.site('right_foot').xpos[2],
                    int(left in contacts), int(right in contacts), math.atan2(R[7], R[8]),
                    *d.qpos[7:], *d.ctrl])
        if tilt > .8 or d.qpos[2] < .07 or finished:
            break
    return np.array(log)
