"""Host adapter for the portable C99 controller. No motion logic lives here."""
import ctypes as ct
from functools import lru_cache
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

JOINTS = (
    'left_hip_yaw', 'left_hip_roll', 'left_hip_pitch', 'left_knee', 'left_ankle',
    'neck_pitch', 'head_pitch', 'head_yaw', 'head_roll',
    'right_hip_yaw', 'right_hip_roll', 'right_hip_pitch', 'right_knee', 'right_ankle',
)
MODES = ("stand", "squat", "walk", "left", "right", "initial", "sprint")
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "components" / "microduck_zero"
JointVector = ct.c_double * len(JOINTS)
Vector3 = ct.c_double * 3


class _Input(ct.Structure):
    _fields_ = [("q", JointVector), ("gyro", Vector3), ("gravity", Vector3),
                ("x_m", ct.c_double), ("y_m", ct.c_double), ("yaw_rad", ct.c_double)]


class _Output(ct.Structure):
    _fields_ = [("target", JointVector), ("finished", ct.c_int32)]


class Gait(ct.Structure):
    names = ("hz", "lift", "stride", "lead", "bias", "sway_s", "sway_c",
             "roll_p", "roll_d", "steer", "track", "yaw_p", "yaw_d", "steer_phase",
             "gain", "pitch_p", "pitch_d", "hip_p", "phase", "delay", "boost", "brake", "settle", "stop_bias",
             "spring_s", "spring_c", "approach", "slow", "plant",
             "lean_limit", "ankle_catch", "hip_catch",
             "lift_taper", "pitch_brake", "hip_brake", "spring_brake", "yaw_limit", "yaw_extra")
    _fields_ = [(name, ct.c_double) for name in names]


def default_gait(*, sprint=False):
    gait = Gait.in_dll(_library(), "zero_sprint_gait" if sprint else "zero_default_gait")
    return {name: getattr(gait, name) for name in Gait.names}


class _State(ct.Structure):
    _fields_ = [("home", JointVector), ("yaw_avg", ct.c_double),
                ("elapsed_us", ct.c_uint64), ("brake_us", ct.c_uint64),
                ("mode", ct.c_int32), ("braking", ct.c_int32), ("last_dt_us", ct.c_uint32)]


@lru_cache(maxsize=1)
def _library():
    compiler = os.environ.get("CC", "cc")
    flags = ["-std=c99", "-pedantic-errors", "-Wall", "-Wextra", "-Werror",
             "-O2", "-ffp-contract=off", "-fno-fast-math", "-fPIC"]
    flags.append("-dynamiclib" if sys.platform == "darwin" else "-shared")
    sources = [SOURCE / name for name in ("zero.c", "behavior.c", "voice.c")]
    digest = hashlib.sha256(repr((compiler, flags, sys.platform, os.uname().machine)).encode())
    for path in [*sources, *sorted(SOURCE.glob("*.h"))]:
        digest.update(path.read_bytes())
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    library = cache / ("zero-" + digest.hexdigest()[:16] + (".dylib" if sys.platform == "darwin" else ".so"))
    if not library.exists():
        with tempfile.TemporaryDirectory(dir=cache) as build:
            output = Path(build) / library.name
            subprocess.run([compiler, *flags, *map(str, sources), "-lm", "-o", str(output)], check=True)
            output.replace(library)
    lib = ct.CDLL(str(library))
    lib.zero_reset.argtypes = [ct.POINTER(_State), ct.c_int32, ct.POINTER(ct.c_double)]
    lib.zero_step.argtypes = [ct.POINTER(_State), ct.POINTER(_Input), ct.c_uint32, ct.POINTER(_Output)]
    lib.zero_step_gait.argtypes = [*lib.zero_step.argtypes, ct.POINTER(Gait)]
    lib.zero_reset.restype = lib.zero_step.restype = lib.zero_step_gait.restype = ct.c_int
    return lib


class Zero:
    def __init__(self, home, task, gait=None):
        self.lib = _library()
        self.state = _State()
        self.inputs = _Input()
        self.output = _Output()
        self.reset(home, task, gait)

    def reset(self, home, task, gait=None):
        if gait is not None:
            if (task != "walk" or gait.keys() != set(Gait.names)
                    or not np.isfinite(list(gait.values())).all() or gait["hz"] <= 0):
                raise ValueError("Invalid walking parameters")

        if len(home) != len(JOINTS):
            raise ValueError("Expected 14 home angles")
        if self.lib.zero_reset(self.state, MODES.index(task), JointVector(*home)):
            raise ValueError("Invalid Zero home angles")
        self.gait = Gait(**gait) if gait is not None else None

    def step(self, dt_us, q, dq, gyro, gravity, x, y, yaw):
        """dq is used by the comparison policy only. Return targets and completion."""
        if not 0 < dt_us <= 0xffffffff:
            raise ValueError("dt_us must be a positive uint32")
        obs = self.inputs
        obs.q[:] = q
        obs.gyro[:] = gyro
        obs.gravity[:] = gravity
        obs.x_m, obs.y_m, obs.yaw_rad = x, y, yaw
        if self.gait is None:
            status = self.lib.zero_step(self.state, obs, dt_us, self.output)
        else:
            status = self.lib.zero_step_gait(self.state, obs, dt_us, self.output, self.gait)
        if status:
            raise ValueError("Rejected Zero observation or time step")
        return np.ctypeslib.as_array(self.output.target).copy(), bool(self.output.finished)
