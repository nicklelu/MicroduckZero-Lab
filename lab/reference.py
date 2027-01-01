"""Optional official ONNX comparators. Never used to issue a Zero target."""
from functools import lru_cache

import numpy as np

from lab.arena import HOME
from lab import ROOT
from lab.policy import JOINTS


@lru_cache(maxsize=10)
def session(name):
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    path = ROOT / ".cache" / (name + ".onnx")
    net = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
    meta = net.get_modelmeta().custom_metadata_map
    if (tuple(meta["joint_names"].split(",")) != JOINTS or net.get_inputs()[0].shape != [1, 61]
            or net.get_outputs()[0].shape != [1, 14]):
        raise ValueError(f"Unsupported observation layout in {path}")
    # Manifest v11 overrides the exported scale for these two slots.
    scale = .8 if name in ("roller", "roller_crouch") else float(meta["action_scale"])
    return net, scale


class Reference:
    def __init__(self, policy):
        self.policy = policy
        self.home = np.round(HOME, 4)
        self.previous = np.zeros(14)

    def step(self, q, dq, gyro, gravity, tick, command):
        name = self.policy
        action, vx, vy, yaw = command
        cmd = np.zeros(13)
        if name == "alpha_sitstand":
            cmd[0] = np.clip(min(tick, 225-tick) / 100, 0., 1.)
        elif name == "alpha_stand":
            cmd[9] = -.012 if action == "crouch" else 0.
        elif name in ("alpha_ground_pick", "roller_crouch"):
            roller = name == "roller_crouch"
            period = 250 if roller else 200
            if 0 <= tick < .7 * period:
                phase = 2 * np.pi * (tick + 1) / period
                cmd[:2] = np.cos(phase), np.sin(phase)
            else:
                name = "roller" if roller else "velstand"
        elif name.startswith("ball_kick"):
            if not 0 <= tick < 25:
                name = "velstand"
        elif action in ("drive", "skate"):
            cmd[:3] = vx, vy, yaw
        net, scale = session(name)
        obs = np.concatenate((gyro, gravity, q - self.home, dq, self.previous, cmd))
        self.previous = net.run(["actions"], {"obs": obs[None].astype("f")})[0][0]
        return self.home + self.previous * scale
