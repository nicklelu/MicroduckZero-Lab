"""Full body and passive-wheel scenes for MuJoCo behavior trials."""
from functools import lru_cache
from xml.etree import ElementTree as ET

import mujoco as mj
import numpy as np

from lab.sim import MODEL
from lab.policy import JOINTS


def add_gripper(root):
    """Approximation only. The 14-axis model fuses both halves of the beak."""
    head = root.find(".//body[@name='jaw_soft']")
    # Replace the rigid jaw mesh by two friction pads at the measured mouth tip.
    head.remove(head.find("geom[@mesh='jaw']"))
    for side, name in ((1, "upper"), (-1, "lower")):
        pad = ET.SubElement(head, "body", name=name, pos=f"{-.00809334 + side*.016} 0 -.084")
        ET.SubElement(pad, "geom", name=name, type="box", size=".002 .011 .004",
                      mass=".0006", friction="1.5 .005 .0001", solref=".005 1")
        ET.SubElement(pad, "joint", name=name, type="slide", axis=f"{-side} 0 0",
                      range="0 .011", damping="1", armature=".003", frictionloss="0")
        ET.SubElement(root.find("actuator"), "position", joint=name, kp="80", kv=".3",
                      ctrlrange="0 .011", forcerange="-.5 .5")
    block = ET.SubElement(root.find("worldbody"), "body", name="block", pos=".11 0 .006")
    ET.SubElement(block, "freejoint")
    ET.SubElement(block, "geom", name="block", type="box", size=".006 .006 .006",
                  mass=".001", friction="1.5 .005 .0001", solref=".005 1")


@lru_cache(maxsize=5)
def arena(kind="flat"):
    if kind not in ("flat", "rollers", "ball", "grip", "box"):
        raise ValueError(kind)
    filename = "robot_allcollisions_rollers.xml" if kind == "rollers" else "robot_allcollisions.xml"
    root = ET.parse(MODEL / filename).getroot()
    root.find("compiler").set("meshdir", str(MODEL / "assets"))
    for body in root.iter("body"):
        for g in body.findall("geom[@class='visual']"):
            body.remove(g)
    keep = {g.get("mesh") for g in root.iter("geom")}
    asset = root.find("asset")
    for mesh in asset.findall("mesh"):
        if mesh.get("file")[:-4] not in keep:
            asset.remove(mesh)
    world = root.find("worldbody")
    ET.SubElement(world, "geom", name="floor", type="plane", size="0 0 0.05")
    if kind == "grip":
        add_gripper(root)
    if kind in ("ball", "box"):
        ball = ET.parse(MODEL / "ball.xml").find("worldbody/body")
        if kind == "box":
            ball.find("geom").attrib.update(type="box", size=".035 .035 .035")
        world.append(ball)
    m = mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
    m.opt.timestep = .005
    ids = m.actuator_trnid[:14, 0]
    if tuple(m.joint(j).name for j in ids) != JOINTS:
        raise ValueError("Unexpected servo order")
    return m


HOME = np.fromstring(ET.parse(MODEL / "scene_walk.xml").find(".//key[@name='STAND']").get("ctrl"), sep=" ")


def start(kind="flat", fallen=0., offset=0.):
    m = arena(kind)
    d = mj.MjData(m)
    d.qpos[m.jnt_qposadr[m.actuator_trnid[:14, 0]]] = HOME
    d.ctrl[:14] = HOME
    if kind == "rollers":
        d.qpos[2] += .024
    if fallen:
        # Place the turned body above the surface. Let gravity settle it
        # before the first controller observation. No reset during a trial.
        d.qpos[3:7] = [np.cos(fallen / 2), 0, np.sin(fallen / 2), 0]
        d.qpos[2] = .16
        mj.mj_step(m, d, 160)
    if kind in ("ball", "box"):
        d.joint("ball_free").qpos[:3] = [.09, offset, .035]
    mj.mj_forward(m, d)
    return d
